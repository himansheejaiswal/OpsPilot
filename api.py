
import json
from datetime import datetime, timezone
from contextlib import asynccontextmanager
import threading
import time

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from prometheus_client import Gauge, generate_latest, CONTENT_TYPE_LATEST

from config import THRESHOLDS
from monitoring.metrics_collector import collect_metrics

# Initialize database tables and migrations before restoring alerts
import init_db

from monitoring.alert_manager import AlertManager
from main import start_monitoring
from database import SessionLocal
from models import Alert, Incident, RCAResult, ApprovalRequest
from alert_db_operations import recover_alert
from monitoring.logger import get_logger, get_recent_logs
from monitoring.event_manager import record_event, get_recent_events
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from monitoring.tracing import tracer

from cloud.aws_client import AWSClient
from cloud.ec2_monitor import EC2Monitor
from cloud.kubernetes_monitor import KubernetesMonitor

from ml.anomaly_detector import AnomalyDetector
from ai.rca_engine import analyze_incident

# PHASE 15 - RISK & POLICY ENGINE
from policy.action_registry import list_actions, get_action
from policy.risk_engine import evaluate_action

# PHASE 17 - CONTROLLED REMEDIATION
from remediation.executor import execute_action
from remediation.recovery_verifier import verify_recovery

from incident_correlator import resolve_incident_if_clear

# ==========================================
# 1. PROMETHEUS METRIC DEFINITIONS
# ==========================================

cpu_gauge = Gauge(
    "opspilot_cpu_usage_percent",
    "Current CPU usage percentage"
)

ram_gauge = Gauge(
    "opspilot_ram_usage_percent",
    "Current RAM usage percentage"
)

disk_gauge = Gauge(
    "opspilot_disk_usage_percent",
    "Current disk usage percentage"
)

active_alerts_gauge = Gauge(
    "opspilot_active_alerts",
    "Number of currently active OpsPilot alerts",
    ["severity"]
)

k8s_monitoring_up = Gauge(
    "opspilot_kubernetes_monitoring_up",
    "Whether Kubernetes monitoring is successful"
)

k8s_namespaces_gauge = Gauge(
    "opspilot_kubernetes_namespaces_total",
    "Total Kubernetes namespaces"
)

k8s_nodes_total_gauge = Gauge(
    "opspilot_kubernetes_nodes_total",
    "Total Kubernetes nodes"
)

k8s_nodes_ready_gauge = Gauge(
    "opspilot_kubernetes_nodes_ready",
    "Number of ready Kubernetes nodes"
)

k8s_pods_total_gauge = Gauge(
    "opspilot_kubernetes_pods_total",
    "Total Kubernetes pods"
)

k8s_pods_running_gauge = Gauge(
    "opspilot_kubernetes_pods_running",
    "Number of running Kubernetes pods"
)

k8s_pod_restarts_gauge = Gauge(
    "opspilot_kubernetes_pod_restarts_total",
    "Total container restarts across Kubernetes pods"
)

k8s_deployments_total_gauge = Gauge(
    "opspilot_kubernetes_deployments_total",
    "Total Kubernetes deployments"
)

k8s_deployments_ready_gauge = Gauge(
    "opspilot_kubernetes_deployments_ready",
    "Number of fully ready Kubernetes deployments"
)

anomaly_detected_gauge = Gauge(
    "opspilot_anomaly_detected",
    "Whether the latest ML prediction detected an anomaly"
)

anomaly_score_gauge = Gauge(
    "opspilot_anomaly_score",
    "Latest Isolation Forest anomaly score"
)

anomaly_model_trained_gauge = Gauge(
    "opspilot_anomaly_model_trained",
    "Whether the anomaly detection model has been trained"
)

incidents_total_gauge = Gauge(
    "opspilot_incidents_total",
    "Total number of OpsPilot incidents"
)

incidents_open_gauge = Gauge(
    "opspilot_incidents_open",
    "Number of currently open incidents"
)

incidents_resolved_gauge = Gauge(
    "opspilot_incidents_resolved",
    "Number of resolved incidents"
)

incidents_critical_gauge = Gauge(
    "opspilot_incidents_critical",
    "Number of critical incidents"
)

incidents_warning_gauge = Gauge(
    "opspilot_incidents_warning",
    "Number of warning incidents"
)


# ==========================================
# 2. SHARED MANAGERS AND ML MODEL
# ==========================================

alert_manager = AlertManager()
anomaly_detector = AnomalyDetector()


# ==========================================
# 3. REQUEST MODELS
# ==========================================

class PolicyEvaluationRequest(BaseModel):
    action_id: str
    environment: str
    incident_id: str


class ApprovalReviewRequest(BaseModel):
    reviewer: str
    reason: str


class RemediationExecutionRequest(BaseModel):
    action_id: str
    environment: str
    incident_id: str
    approval_id: int | None = None
    parameters: dict = Field(default_factory=dict)


class RecoveryVerificationRequest(BaseModel):
    resource: str
    sample_count: int = Field(default=3, ge=1, le=10)
    sample_interval: float = Field(default=2, ge=0, le=30)


# ==========================================
# 4. BACKGROUND MONITORING LIFECYCLE
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    get_logger().info("OpsPilot backend starting")

    record_event(
        event_type="SYSTEM_START",
        resource="opspilot-backend",
        description="OpsPilot backend started successfully",
        severity="INFO"
    )

    stop_event = threading.Event()

    monitoring_thread = threading.Thread(
        target=start_monitoring,
        kwargs={
            "alert_manager": alert_manager,
            "stop_event": stop_event
        },
        daemon=True
    )

    monitoring_thread.start()

    get_logger().info("OpsPilot monitoring thread started")

    yield

    get_logger().info("OpsPilot backend shutting down")

    record_event(
        event_type="SYSTEM_STOP",
        resource="opspilot-backend",
        description="OpsPilot backend is shutting down",
        severity="INFO"
    )

    stop_event.set()
    monitoring_thread.join(timeout=10)

    get_logger().info("OpsPilot monitoring thread stopped")


# ==========================================
# 5. CREATE FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="OpsPilot API",
    description="Backend API for the OpsPilot monitoring system",
    version="1.0.0",
    lifespan=lifespan
)

FastAPIInstrumentor.instrument_app(app)


# ==========================================
# 6. GLOBAL ERROR HANDLER
# ==========================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):

    get_logger().error(
        f"Unhandled exception at {request.method} {request.url.path}: {exc}",
        exc_info=(type(exc), exc, exc.__traceback__)
    )

    return JSONResponse(
        status_code=500,
        content={
            "message": "Internal server error",
            "detail": "An unexpected error occurred. Check OpsPilot logs."
        }
    )


# ==========================================
# 7. REQUEST LOGGING
# ==========================================

@app.middleware("http")
async def log_requests(request: Request, call_next):

    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time

    get_logger().info(
        f"API Request: {request.method} {request.url.path} | "
        f"Status: {response.status_code} | "
        f"Time: {process_time:.4f}s"
    )

    return response


# ==========================================
# 8. CORS CONFIGURATION
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==========================================
# 9. HOME API
# ==========================================

@app.get("/")
def home():

    return {
        "message": "OpsPilot API is running!",
        "project": "OpsPilot"
    }


# ==========================================
# 10. SYSTEM METRICS API
# ==========================================

@app.get("/metrics")
def get_metrics():
    return collect_metrics()


# ==========================================
# 11. KUBERNETES PROMETHEUS METRICS
# ==========================================

def update_kubernetes_prometheus_metrics():

    monitor = None

    try:
        monitor = KubernetesMonitor()

        status = monitor.get_status()
        nodes_data = monitor.get_nodes()
        pods_data = monitor.get_pods()
        deployments_data = monitor.get_deployments()

        if not (
            status.get("connected")
            and nodes_data.get("success")
            and pods_data.get("success")
            and deployments_data.get("success")
        ):
            raise RuntimeError(
                "Kubernetes monitoring returned incomplete data"
            )

        nodes = nodes_data.get("nodes", [])
        pods = pods_data.get("pods", [])
        deployments = deployments_data.get("deployments", [])

        ready_nodes = sum(
            1 for node in nodes
            if node.get("status") == "Ready"
        )

        running_pods = sum(
            1 for pod in pods
            if pod.get("status") == "Running"
        )

        total_restarts = sum(
            pod.get("restart_count", 0)
            for pod in pods
        )

        ready_deployments = sum(
            1 for deployment in deployments
            if (
                deployment.get("ready_replicas", 0)
                >= deployment.get("desired_replicas", 0)
            )
        )

        k8s_monitoring_up.set(1)
        k8s_namespaces_gauge.set(status.get("namespace_count", 0))
        k8s_nodes_total_gauge.set(len(nodes))
        k8s_nodes_ready_gauge.set(ready_nodes)
        k8s_pods_total_gauge.set(len(pods))
        k8s_pods_running_gauge.set(running_pods)
        k8s_pod_restarts_gauge.set(total_restarts)
        k8s_deployments_total_gauge.set(len(deployments))
        k8s_deployments_ready_gauge.set(ready_deployments)

    except Exception as error:

        k8s_monitoring_up.set(0)

        get_logger().warning(
            f"Kubernetes Prometheus monitoring failed: {error}"
        )

    finally:
        if monitor is not None:
            monitor.close()


# ==========================================
# 12. INCIDENT PROMETHEUS METRICS
# ==========================================

def update_incident_prometheus_metrics():

    db = SessionLocal()

    try:
        total = db.query(Incident).count()

        open_count = (
            db.query(Incident)
            .filter(Incident.status == "OPEN")
            .count()
        )

        resolved_count = (
            db.query(Incident)
            .filter(Incident.status == "RESOLVED")
            .count()
        )

        critical_count = (
            db.query(Incident)
            .filter(Incident.severity == "CRITICAL")
            .count()
        )

        warning_count = (
            db.query(Incident)
            .filter(Incident.severity == "WARNING")
            .count()
        )

        incidents_total_gauge.set(total)
        incidents_open_gauge.set(open_count)
        incidents_resolved_gauge.set(resolved_count)
        incidents_critical_gauge.set(critical_count)
        incidents_warning_gauge.set(warning_count)

    except Exception as error:
        get_logger().warning(
            f"Incident Prometheus monitoring failed: {error}"
        )

    finally:
        db.close()


# ==========================================
# 13. PROMETHEUS METRICS API
# ==========================================

@app.get("/prometheus")
def prometheus_metrics():

    metrics = collect_metrics()

    cpu_gauge.set(metrics["cpu_usage"])
    ram_gauge.set(metrics["ram_usage"])
    disk_gauge.set(metrics["disk_usage"])

    active_alerts = list(alert_manager.active_alerts.values())

    warning_count = sum(
        1 for alert in active_alerts
        if alert["severity"] == "WARNING"
    )

    critical_count = sum(
        1 for alert in active_alerts
        if alert["severity"] == "CRITICAL"
    )

    active_alerts_gauge.labels(
        severity="WARNING"
    ).set(warning_count)

    active_alerts_gauge.labels(
        severity="CRITICAL"
    ).set(critical_count)

    update_kubernetes_prometheus_metrics()
    update_incident_prometheus_metrics()

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


# ==========================================
# 14. ACTIVE ALERTS API
# ==========================================

@app.get("/alerts")
def get_alerts():

    production_alerts = [
        alert
        for alert in alert_manager.active_alerts.values()
        if alert.get("is_test") is False
    ]

    return {
        "active_alerts": production_alerts
    }


# ==========================================
# 15. ALERT HISTORY API
# ==========================================

@app.get("/alert-history")
def get_alert_history():

    db = SessionLocal()

    try:
        records = db.query(Alert).order_by(
            Alert.id.desc()
        ).all()

        return {
            "total_alerts": len(records),
            "alert_history": [
                {
                    "alert_id": alert.alert_id,
                    "resource": alert.resource,
                    "current_value": alert.current_value,
                    "severity": alert.severity,
                    "message": alert.message,
                    "timestamp": alert.timestamp,
                    "status": alert.status
                }
                for alert in records
            ]
        }

    finally:
        db.close()


# ==========================================
# 16. APPLICATION LOGS API
# ==========================================

@app.get("/logs")
def read_logs(limit: int = 50):

    limit = max(1, min(limit, 500))
    recent_logs = get_recent_logs(limit)

    return {
        "count": len(recent_logs),
        "logs": recent_logs
    }


# ==========================================
# 17. OPERATIONAL EVENTS API
# ==========================================

@app.get("/events")
def read_events(limit: int = 50):

    limit = max(1, min(limit, 500))
    recent_events = get_recent_events(limit)

    return {
        "count": len(recent_events),
        "events": recent_events
    }


# ==========================================
# 18. CREATE TEST ALERT API
# ==========================================

@app.post("/test-alert")
def create_test_alert():

    simulated_alert = [{
        "resource": "test_cpu_usage",
        "current_value": 92,
        "severity": "CRITICAL",
        "message": "Simulated CPU usage is critically high!",
        "is_test": True
    }]

    alert_manager.process_alerts(simulated_alert)

    return {
        "message": "Test alert created successfully",
        "alert": simulated_alert[0]
    }


# ==========================================
# 19. HEALTH CHECK API
# ==========================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "service": "OpsPilot API",
        "version": "1.0.0"
    }


# ==========================================
# 20. SYSTEM STATUS API
# ==========================================

@app.get("/status")
def get_system_status():

    metrics = collect_metrics()
    active_alerts = list(alert_manager.active_alerts.values())

    if any(
        alert["severity"] == "CRITICAL"
        for alert in active_alerts
    ):
        system_status = "CRITICAL"

    elif any(
        alert["severity"] == "WARNING"
        for alert in active_alerts
    ):
        system_status = "WARNING"

    else:
        system_status = "NORMAL"

    return {
        "system_status": system_status,
        "metrics": metrics,
        "active_alerts": active_alerts,
        "total_active_alerts": len(active_alerts)
    }


# ==========================================
# 21. THRESHOLDS API
# ==========================================

@app.get("/thresholds")
def get_thresholds():

    return {
        "configured_thresholds": THRESHOLDS
    }


# ==========================================
# 22. CLEAR TEST ALERT API
# ==========================================

@app.delete("/test-alert")
def clear_test_alert():

    alert = alert_manager.active_alerts.get("test_cpu_usage")

    if alert is None or not alert.get("is_test", False):
        return {
            "message": "No test alert found"
        }

    recover_alert("test_cpu_usage")
    del alert_manager.active_alerts["test_cpu_usage"]

    alert_manager.write_log(
        "TEST ALERT CLEARED: test_cpu_usage"
    )

    get_logger().info(
        "TEST ALERT CLEARED: test_cpu_usage"
    )

    record_event(
        event_type="ALERT_RECOVERED",
        resource="test_cpu_usage",
        description="Test alert was manually cleared",
        severity="INFO",
        details={
            "alert_id": alert["alert_id"],
            "previous_severity": alert["severity"],
            "is_test": True
        }
    )

    return {
        "message": "Test alert cleared successfully"
    }


# ==========================================
# 23. AWS CONNECTION STATUS API
# ==========================================

@app.get("/aws/status")
def get_aws_status():

    aws = AWSClient()
    return aws.test_connection()


# ==========================================
# 24. AWS EC2 MONITORING API
# ==========================================

@app.get("/aws/ec2/instances")
def get_aws_ec2_instances():

    monitor = EC2Monitor()
    return monitor.get_instances()


# ==========================================
# 25. AWS CLOUDWATCH API
# Disabled to avoid potentially billable API usage.
# ==========================================

@app.get("/aws/cloudwatch/metrics")
def get_aws_cloudwatch_metrics():

    return {
        "success": False,
        "status": "disabled",
        "message": (
            "CloudWatch metric retrieval is paused "
            "to avoid potentially billable API requests."
        )
    }


# ==========================================
# 26. KUBERNETES MONITORING HELPER
# ==========================================

def run_kubernetes_monitor(method_name):

    monitor = KubernetesMonitor()

    try:
        method = getattr(monitor, method_name)
        return method()

    finally:
        monitor.close()


# ==========================================
# 27. KUBERNETES STATUS API
# ==========================================

@app.get("/kubernetes/status")
def get_kubernetes_status():
    return run_kubernetes_monitor("get_status")


# ==========================================
# 28. KUBERNETES NODES API
# ==========================================

@app.get("/kubernetes/nodes")
def get_kubernetes_nodes():
    return run_kubernetes_monitor("get_nodes")


# ==========================================
# 29. KUBERNETES PODS API
# ==========================================

@app.get("/kubernetes/pods")
def get_kubernetes_pods():
    return run_kubernetes_monitor("get_pods")


# ==========================================
# 30. KUBERNETES DEPLOYMENTS API
# ==========================================

@app.get("/kubernetes/deployments")
def get_kubernetes_deployments():
    return run_kubernetes_monitor("get_deployments")


# ==========================================
# 31. KUBERNETES OVERVIEW API
# ==========================================

@app.get("/kubernetes/overview")
def get_kubernetes_overview():

    monitor = KubernetesMonitor()

    try:
        return {
            "status": monitor.get_status(),
            "nodes": monitor.get_nodes(),
            "pods": monitor.get_pods(),
            "deployments": monitor.get_deployments()
        }

    finally:
        monitor.close()


# ==========================================
# 32. ML ANOMALY TRAINING API
# ==========================================

@app.post("/anomaly/train")
def train_anomaly_model():

    result = anomaly_detector.train()

    if result.get("success"):
        anomaly_model_trained_gauge.set(1)

    return {
        "message": "Anomaly detection model trained successfully",
        "training_result": result
    }


# ==========================================
# 33. ML ANOMALY DETECTION API
# ==========================================

@app.get("/anomaly/detect")
def detect_anomalies():

    metrics = collect_metrics()
    result = anomaly_detector.detect(metrics)

    anomaly_detected_gauge.set(
        1 if result["is_anomaly"] else 0
    )

    anomaly_score_gauge.set(result["anomaly_score"])
    anomaly_model_trained_gauge.set(1)

    ml_alerts = []

    if result["is_anomaly"]:
        ml_alerts.append({
            "resource": "ml_system_anomaly",
            "current_value": result["anomaly_score"],
            "severity": "WARNING",
            "message": (
                "ML detected unusual system behaviour. "
                f"CPU: {metrics['cpu_usage']}%, "
                f"RAM: {metrics['ram_usage']}%, "
                f"Disk: {metrics['disk_usage']}%, "
                f"Anomaly score: {result['anomaly_score']}"
            )
        })

    alert_manager.process_alerts(
        ml_alerts,
        source="ml"
    )

    return {
        "success": True,
        "timestamp": metrics["timestamp"],
        "metrics": {
            "cpu_usage": metrics["cpu_usage"],
            "ram_usage": metrics["ram_usage"],
            "disk_usage": metrics["disk_usage"]
        },
        "anomaly_detection": result,
        "ml_alerts_generated": len(ml_alerts)
    }


# ==========================================
# 34. CONTROLLED ML ALERT LIFECYCLE TEST
# ==========================================

@app.post("/anomaly/test/{scenario}")
def test_anomaly_alert(scenario: str):

    scenario = scenario.lower()

    test_cases = {
        "anomaly": {
            "cpu_usage": 99,
            "ram_usage": 99,
            "disk_usage": 99
        },
        "normal": {
            "cpu_usage": 10,
            "ram_usage": 26,
            "disk_usage": 1
        }
    }

    if scenario not in test_cases:
        return {
            "success": False,
            "message": "Invalid scenario. Use anomaly or normal."
        }

    test_metrics = test_cases[scenario]
    result = anomaly_detector.detect(test_metrics)

    anomaly_model_trained_gauge.set(1)

    ml_test_alerts = []

    if result["is_anomaly"]:
        ml_test_alerts.append({
            "resource": "ml_system_anomaly_test",
            "current_value": result["anomaly_score"],
            "severity": "WARNING",
            "message": (
                "Controlled ML anomaly test detected unusual behaviour. "
                f"CPU: {test_metrics['cpu_usage']}%, "
                f"RAM: {test_metrics['ram_usage']}%, "
                f"Disk: {test_metrics['disk_usage']}%, "
                f"Score: {result['anomaly_score']}"
            )
        })

    alert_manager.process_alerts(
        ml_test_alerts,
        source="ml_test"
    )

    return {
        "success": True,
        "test_mode": True,
        "scenario": scenario,
        "synthetic_metrics": test_metrics,
        "anomaly_detection": result,
        "ml_test_alerts_generated": len(ml_test_alerts),
        "expected_result": (
            "ANOMALY" if scenario == "anomaly" else "NORMAL"
        )
    }


# ==========================================
# 35. INCIDENT MANAGEMENT APIs
# ==========================================

@app.get("/incidents")
def get_all_incidents(limit: int = 100):

    limit = max(1, min(limit, 500))
    db = SessionLocal()

    try:
        incidents = (
            db.query(Incident)
            .order_by(Incident.id.desc())
            .limit(limit)
            .all()
        )

        return {
            "total_incidents": len(incidents),
            "incidents": [
                {
                    "incident_id": incident.incident_id,
                    "title": incident.title,
                    "description": incident.description,
                    "status": incident.status,
                    "severity": incident.severity,
                    "primary_resource": incident.primary_resource,
                    "first_seen": incident.first_seen,
                    "last_seen": incident.last_seen,
                    "event_count": incident.event_count
                }
                for incident in incidents
            ]
        }

    finally:
        db.close()


@app.get("/incidents/active")
def get_active_incidents():

    db = SessionLocal()

    try:
        incidents = (
            db.query(Incident)
            .filter(Incident.status == "OPEN")
            .order_by(Incident.id.desc())
            .all()
        )

        return {
            "total_active_incidents": len(incidents),
            "incidents": [
                {
                    "incident_id": incident.incident_id,
                    "title": incident.title,
                    "description": incident.description,
                    "severity": incident.severity,
                    "primary_resource": incident.primary_resource,
                    "first_seen": incident.first_seen,
                    "last_seen": incident.last_seen,
                    "event_count": incident.event_count
                }
                for incident in incidents
            ]
        }

    finally:
        db.close()


@app.get("/incidents/summary")
def get_incident_summary():

    db = SessionLocal()

    try:
        all_incidents = (
            db.query(Incident)
            .filter(Incident.is_test.is_(False))
            .all()
        )

        open_count = sum(
            1 for incident in all_incidents
            if incident.status == "OPEN"
        )

        resolved_count = sum(
            1 for incident in all_incidents
            if incident.status == "RESOLVED"
        )

        critical_count = sum(
            1 for incident in all_incidents
            if incident.severity == "CRITICAL"
            and incident.status == "OPEN"
        )

        warning_count = sum(
            1 for incident in all_incidents
            if incident.severity == "WARNING"
            and incident.status == "OPEN"
        )

        return {
            "total_incidents": len(all_incidents),
            "open_incidents": open_count,
            "resolved_incidents": resolved_count,
            "critical_incidents": critical_count,
            "warning_incidents": warning_count
        }

    finally:
        db.close()

# ==========================================
# 36. AI ROOT CAUSE ANALYSIS
# ==========================================

@app.post("/incidents/{incident_id}/rca")
def run_incident_rca(incident_id: str):

    get_logger().info(
        f"RCA analysis requested for incident: {incident_id}"
    )

    db = SessionLocal()

    try:
        result = analyze_incident(incident_id)

        if not result.get("success"):
            error_message = result.get(
                "error",
                "RCA analysis failed"
            )

            if "not found" in error_message.lower():
                raise HTTPException(
                    status_code=404,
                    detail=error_message
                )

            raise HTTPException(
                status_code=502,
                detail=error_message
            )

        explainability_data = result.get("explainability", {})

        saved_result = RCAResult(
            incident_id=incident_id,
            analysis_engine=result["analysis_engine"],
            rca_analysis=result["rca_analysis"],
            python_validation=json.dumps(
                result["python_validation"]
            ),
            evidence_counts=json.dumps(
                result["evidence_counts"]
            ),
            explainability=json.dumps(
                explainability_data,
                ensure_ascii=False
            ),
            created_at=datetime.now().astimezone().isoformat()
        )

        db.add(saved_result)
        db.commit()
        db.refresh(saved_result)

        get_logger().info(
            f"RCA analysis saved for incident: {incident_id}"
        )

        record_event(
            event_type="RCA_ANALYSIS_COMPLETED",
            resource=result["incident"]["primary_resource"],
            description=f"AI RCA completed for incident {incident_id}",
            severity="INFO",
            details={
                "incident_id": incident_id,
                "rca_result_id": saved_result.id,
                "analysis_engine": result["analysis_engine"]
            }
        )

        return {
            **result,
            "saved": True,
            "rca_result_id": saved_result.id,
            "created_at": saved_result.created_at
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()

        get_logger().error(
            f"RCA analysis failed for {incident_id}: {error}"
        )

        raise HTTPException(
            status_code=500,
            detail="RCA analysis or database storage failed"
        )

    finally:
        db.close()


@app.get("/incidents/{incident_id}/rca")
def get_saved_incident_rca(incident_id: str):

    db = SessionLocal()

    try:
        incident = (
            db.query(Incident)
            .filter(Incident.incident_id == incident_id)
            .first()
        )

        if not incident:
            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        saved_result = (
            db.query(RCAResult)
            .filter(RCAResult.incident_id == incident_id)
            .order_by(RCAResult.id.desc())
            .first()
        )

        if not saved_result:
            return {
                "success": True,
                "found": False,
                "message": "No RCA analysis has been saved for this incident yet.",
                "incident_id": incident_id
            }

        explainability_data = (
            json.loads(saved_result.explainability)
            if saved_result.explainability
            else {}
        )

        return {
            "success": True,
            "found": True,
            "rca_result_id": saved_result.id,
            "incident_id": saved_result.incident_id,
            "analysis_engine": saved_result.analysis_engine,
            "rca_analysis": saved_result.rca_analysis,
            "python_validation": json.loads(
                saved_result.python_validation
            ),
            "evidence_counts": json.loads(
                saved_result.evidence_counts
            ),
            "explainability": explainability_data,
            "created_at": saved_result.created_at
        }

    finally:
        db.close()


# ==========================================
# 37. HELPER: DERIVE RCA POLICY EVIDENCE
# ==========================================

def get_rca_policy_evidence(db, incident_id):

    saved_rca = (
        db.query(RCAResult)
        .filter(RCAResult.incident_id == incident_id)
        .order_by(RCAResult.id.desc())
        .first()
    )

    confidence = "LOW"
    evidence_verified = False
    rca_available = False
    rca_result_id = None

    evidence_summary = {
        "verified_facts": 0,
        "missing_evidence": [],
        "contradictions": 0,
        "warnings": [],
        "root_cause_established": False
    }

    if saved_rca is None:
        return {
            "confidence": confidence,
            "evidence_verified": evidence_verified,
            "rca_available": rca_available,
            "rca_result_id": rca_result_id,
            "evidence_summary": evidence_summary
        }

    rca_available = True
    rca_result_id = saved_rca.id

    try:
        validation = json.loads(
            saved_rca.python_validation or "{}"
        )

        explainability = json.loads(
            saved_rca.explainability or "{}"
        )

        if not isinstance(validation, dict):
            raise ValueError("Invalid RCA validation object.")

        if not isinstance(explainability, dict):
            raise ValueError("Invalid RCA explainability object.")

        confidence_data = explainability.get(
            "confidence", {}
        )

        if not isinstance(confidence_data, dict):
            confidence_data = {}

        final_confidence = str(
            confidence_data.get(
                "final_confidence", "LOW"
            )
        ).upper()

        confidence_ceiling = str(
            validation.get(
                "confidence_ceiling",
                confidence_data.get(
                    "confidence_ceiling", "LOW"
                )
            )
        ).upper()

        confidence_rank = {
            "LOW": 1,
            "MEDIUM": 2,
            "HIGH": 3
        }

        if (
            final_confidence not in confidence_rank
            or confidence_ceiling not in confidence_rank
        ):
            confidence = "LOW"
        else:
            confidence = min(
                [final_confidence, confidence_ceiling],
                key=lambda value: confidence_rank[value]
            )

        verified_facts = validation.get(
            "verified_facts", []
        )

        missing_evidence = validation.get(
            "missing_evidence", []
        )

        contradictions = explainability.get(
            "contradictions", []
        )

        warnings = validation.get(
            "warnings", []
        )

        root_cause_established = (
            explainability.get(
                "root_cause_established", False
            ) is True
        )

        if not all([
            isinstance(verified_facts, list),
            isinstance(missing_evidence, list),
            isinstance(contradictions, list),
            isinstance(warnings, list)
        ]):
            raise ValueError("Invalid RCA evidence structure.")

        evidence_summary = {
            "verified_facts": len(verified_facts),
            "missing_evidence": missing_evidence,
            "contradictions": len(contradictions),
            "warnings": warnings,
            "root_cause_established": root_cause_established
        }

        evidence_verified = (
            len(verified_facts) > 0
            and len(missing_evidence) == 0
            and len(contradictions) == 0
            and len(warnings) == 0
            and root_cause_established
        )

    except (ValueError, TypeError, AttributeError):
        confidence = "LOW"
        evidence_verified = False

    return {
        "confidence": confidence,
        "evidence_verified": evidence_verified,
        "rca_available": rca_available,
        "rca_result_id": rca_result_id,
        "evidence_summary": evidence_summary
    }


# ==========================================
# 38. RISK & POLICY ENGINE APIs
# ==========================================

@app.get("/policy/actions")
def get_policy_actions():

    actions = list_actions()

    return {
        "success": True,
        "total_actions": len(actions),
        "actions": actions,
        "execution_enabled": False
    }


@app.post("/policy/evaluate")
def evaluate_remediation_policy(request: PolicyEvaluationRequest):

    db = SessionLocal()

    try:
        incident = (
            db.query(Incident)
            .filter(
                Incident.incident_id == request.incident_id
            )
            .first()
        )

        if not incident:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        evidence = get_rca_policy_evidence(
            db,
            request.incident_id
        )

        result = evaluate_action(
            action_id=request.action_id,
            environment=request.environment,
            confidence=evidence["confidence"],
            evidence_verified=evidence["evidence_verified"]
        )

        get_logger().info(
            f"Policy evaluation: "
            f"incident={request.incident_id}, "
            f"rca_id={evidence['rca_result_id']}, "
            f"action={request.action_id}, "
            f"confidence={evidence['confidence']}, "
            f"evidence_verified={evidence['evidence_verified']}, "
            f"decision={result['decision']}"
        )

        approval_request = None

        if result.get("decision") == "APPROVAL":

            normalized_environment = str(
                request.environment
            ).strip().upper()

            normalized_action = str(
                request.action_id
            ).strip().upper()

            approval_request = (
                db.query(ApprovalRequest)
                .filter(
                    ApprovalRequest.incident_id == request.incident_id,
                    ApprovalRequest.action_id == normalized_action,
                    ApprovalRequest.environment == normalized_environment,
                    ApprovalRequest.status == "PENDING"
                )
                .order_by(ApprovalRequest.id.desc())
                .first()
            )

            if approval_request is None:

                approval_request = ApprovalRequest(
                    incident_id=request.incident_id,
                    action_id=normalized_action,
                    environment=normalized_environment,
                    risk_level=result.get(
                        "risk_level", "UNKNOWN"
                    ),
                    status="PENDING",
                    requested_at=datetime.now().astimezone().isoformat()
                )

                db.add(approval_request)
                db.commit()
                db.refresh(approval_request)

                get_logger().info(
                    f"Human approval requested: "
                    f"approval_id={approval_request.id}, "
                    f"incident={request.incident_id}, "
                    f"action={normalized_action}"
                )

                record_event(
                    event_type="APPROVAL_REQUESTED",
                    resource=request.incident_id,
                    description=(
                        f"Human approval requested for action "
                        f"{normalized_action}"
                    ),
                    severity="INFO",
                    details={
                        "approval_id": approval_request.id,
                        "incident_id": request.incident_id,
                        "action_id": normalized_action,
                        "environment": normalized_environment
                    }
                )

        return {
            **result,
            "incident_id": request.incident_id,
            "rca_available": evidence["rca_available"],
            "rca_result_id": evidence["rca_result_id"],
            "evidence_summary": evidence["evidence_summary"],
            "approval_request": (
                {
                    "approval_id": approval_request.id,
                    "status": approval_request.status,
                    "requested_at": approval_request.requested_at
                }
                if approval_request else None
            ),
            "policy_engine": "OpsPilot Risk & Policy Engine",
            "execution_enabled": False,
            "message": (
                "Policy evaluation completed using saved RCA data. "
                "No remediation action was executed."
            )
        }

    finally:
        db.close()


# ==========================================
# 39. HUMAN APPROVAL WORKFLOW
# ==========================================

def serialize_approval_request(approval):

    return {
        "approval_id": approval.id,
        "incident_id": approval.incident_id,
        "action_id": approval.action_id,
        "environment": approval.environment,
        "risk_level": approval.risk_level,
        "status": approval.status,
        "requested_at": approval.requested_at,
        "reviewed_at": approval.reviewed_at,
        "reviewer": approval.reviewer,
        "review_reason": approval.review_reason
    }


@app.get("/approvals")
def get_approval_requests(status: str = None, limit: int = 100):

    limit = max(1, min(limit, 500))
    db = SessionLocal()

    try:
        query = db.query(ApprovalRequest)

        if status:
            normalized_status = status.strip().upper()

            if normalized_status not in {
                "PENDING", "APPROVED", "REJECTED"
            }:
                raise HTTPException(
                    status_code=400,
                    detail="Status must be PENDING, APPROVED or REJECTED."
                )

            query = query.filter(
                ApprovalRequest.status == normalized_status
            )

        requests = query.order_by(
            ApprovalRequest.id.desc()
        ).limit(limit).all()

        return {
            "success": True,
            "total": len(requests),
            "approval_requests": [
                serialize_approval_request(item)
                for item in requests
            ]
        }

    finally:
        db.close()


@app.get("/approvals/pending")
def get_pending_approval_requests(limit: int = 100):

    limit = max(1, min(limit, 500))
    db = SessionLocal()

    try:
        requests = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.status == "PENDING")
            .order_by(ApprovalRequest.id.asc())
            .limit(limit)
            .all()
        )

        return {
            "success": True,
            "total_pending": len(requests),
            "approval_requests": [
                serialize_approval_request(item)
                for item in requests
            ]
        }

    finally:
        db.close()


@app.post("/approvals/{approval_id}/approve")
def approve_request(
    approval_id: int,
    request: ApprovalReviewRequest
):

    reviewer = request.reviewer.strip()
    reason = request.reason.strip()

    if not reviewer or not reason:
        raise HTTPException(
            status_code=422,
            detail="Reviewer and approval reason are required."
        )

    db = SessionLocal()

    try:
        approval = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.id == approval_id)
            .first()
        )

        if approval is None:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found."
            )

        if approval.status != "PENDING":
            raise HTTPException(
                status_code=409,
                detail=f"Approval request is already {approval.status}."
            )

        approval.status = "APPROVED"
        approval.reviewer = reviewer
        approval.review_reason = reason
        approval.reviewed_at = datetime.now().astimezone().isoformat()

        db.commit()
        db.refresh(approval)

        get_logger().info(
            f"Approval request approved: "
            f"id={approval.id}, reviewer={reviewer}"
        )

        record_event(
            event_type="APPROVAL_GRANTED",
            resource=approval.incident_id,
            description=f"Approval granted for {approval.action_id}",
            severity="INFO",
            details={
                "approval_id": approval.id,
                "reviewer": reviewer,
                "reason": reason
            }
        )

        return {
            "success": True,
            "message": (
                "Approval decision recorded. "
                "No remediation was executed."
            ),
            "approval_request": serialize_approval_request(approval),
            "execution_performed": False
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


@app.post("/approvals/{approval_id}/reject")
def reject_request(
    approval_id: int,
    request: ApprovalReviewRequest
):

    reviewer = request.reviewer.strip()
    reason = request.reason.strip()

    if not reviewer or not reason:
        raise HTTPException(
            status_code=422,
            detail="Reviewer and rejection reason are required."
        )

    db = SessionLocal()

    try:
        approval = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.id == approval_id)
            .first()
        )

        if approval is None:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found."
            )

        if approval.status != "PENDING":
            raise HTTPException(
                status_code=409,
                detail=f"Approval request is already {approval.status}."
            )

        approval.status = "REJECTED"
        approval.reviewer = reviewer
        approval.review_reason = reason
        approval.reviewed_at = datetime.now().astimezone().isoformat()

        db.commit()
        db.refresh(approval)

        get_logger().info(
            f"Approval request rejected: "
            f"id={approval.id}, reviewer={reviewer}"
        )

        record_event(
            event_type="APPROVAL_REJECTED",
            resource=approval.incident_id,
            description=f"Approval rejected for {approval.action_id}",
            severity="WARNING",
            details={
                "approval_id": approval.id,
                "reviewer": reviewer,
                "reason": reason
            }
        )

        return {
            "success": True,
            "message": (
                "Rejection decision recorded. "
                "No remediation was executed."
            ),
            "approval_request": serialize_approval_request(approval),
            "execution_performed": False
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# 40. PHASE 17 - CONTROLLED REMEDIATION
# ==========================================

@app.post("/remediation/execute")
def execute_remediation(request: RemediationExecutionRequest):

    db = SessionLocal()

    try:
        # 1. Validate incident.
        incident = (
            db.query(Incident)
            .filter(
                Incident.incident_id == request.incident_id
            )
            .first()
        )

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        # 2. Validate registered action.
        normalized_action = str(
            request.action_id or ""
        ).strip().upper()

        action = get_action(normalized_action)

        if action is None:
            raise HTTPException(
                status_code=400,
                detail="Action is not registered."
            )

        if not action.get("enabled", False):
            raise HTTPException(
                status_code=403,
                detail="Action is disabled in the action registry."
            )

        # 3. Validate parameters.
        if not isinstance(request.parameters, dict):
            raise HTTPException(
                status_code=422,
                detail="Parameters must be a JSON object."
            )

        # 4. Derive policy evidence from saved RCA.
        evidence = get_rca_policy_evidence(
            db,
            request.incident_id
        )

        # 5. Re-evaluate policy. Never trust client-supplied decisions.
        policy_result = evaluate_action(
            action_id=normalized_action,
            environment=request.environment,
            confidence=evidence["confidence"],
            evidence_verified=evidence["evidence_verified"]
        )

        decision = policy_result.get("decision")

        normalized_environment = str(
            request.environment or ""
        ).strip().upper()

        if decision == "BLOCK":
            raise HTTPException(
                status_code=403,
                detail={
                    "message": "Policy engine blocked this action.",
                    "policy_result": policy_result
                }
            )

        # 6. Verify approval from the database if policy requires it.
        approval_status = None
        approval = None

        if decision == "APPROVAL":

            if request.approval_id is None:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "A valid approved human approval "
                        "is required for this action."
                    )
                )

            approval = (
                db.query(ApprovalRequest)
                .filter(
                    ApprovalRequest.id == request.approval_id
                )
                .first()
            )

            if approval is None:
                raise HTTPException(
                    status_code=404,
                    detail="Approval request not found."
                )

            if (
                approval.incident_id != request.incident_id
                or approval.action_id != normalized_action
                or approval.environment != normalized_environment
            ):
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "Approval record does not match "
                        "the execution request."
                    )
                )

            if approval.status != "APPROVED":
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "Execution denied. Approval status is "
                        f"{approval.status}, not APPROVED."
                    )
                )

            approval_status = "APPROVED"

        # 7. Execute only through the predefined allowlisted executor.
        execution_result = execute_action(
            action_id=normalized_action,
            parameters=request.parameters,
            policy_decision=decision,
            approval_status=approval_status
        )

        # 8. Log execution attempt.
        execution_performed = execution_result.get(
            "execution_performed", False
        )

        get_logger().info(
            f"Remediation execution: "
            f"incident={request.incident_id}, "
            f"action={normalized_action}, "
            f"decision={decision}, "
            f"approval_id={request.approval_id}, "
            f"success={execution_result.get('success')}, "
            f"executed={execution_performed}"
        )

        # 9. Record operational event.
        record_event(
            event_type=(
                "REMEDIATION_EXECUTED"
                if execution_performed
                else "REMEDIATION_EXECUTION_FAILED"
            ),
            resource=request.incident_id,
            description=(
                f"Remediation action {normalized_action}: "
                f"{execution_result.get('message')}"
            ),
            severity=(
                "INFO"
                if execution_result.get("success")
                else "WARNING"
            ),
            details={
                "incident_id": request.incident_id,
                "action_id": normalized_action,
                "environment": normalized_environment,
                "policy_decision": decision,
                "approval_id": request.approval_id,
                "rca_result_id": evidence["rca_result_id"],
                "execution_performed": execution_performed
            }
        )

        return {
            "success": execution_result.get("success", False),
            "incident_id": request.incident_id,
            "action_id": normalized_action,
            "environment": normalized_environment,
            "policy_decision": decision,
            "approval_id": request.approval_id,
            "rca_result_id": evidence["rca_result_id"],
            "evidence_summary": evidence["evidence_summary"],
            "execution": execution_result,
            "execution_performed": execution_performed
        }

    finally:
        db.close()


# ==========================================
# 41. PHASE 17 - RECOVERY VERIFICATION API
# ==========================================


@app.post("/incidents/{incident_id}/verify-recovery")
def verify_incident_recovery(
    incident_id: str,
    request: RecoveryVerificationRequest
):
    db = SessionLocal()

    try:
        # 1. Validate incident.
        incident = (
            db.query(Incident)
            .filter(Incident.incident_id == incident_id)
            .first()
        )

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found."
            )

        # 2. Validate resource.
        resource = str(
            request.resource or ""
        ).strip().lower()

        if resource not in THRESHOLDS:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Unsupported resource.",
                    "supported_resources": list(THRESHOLDS.keys())
                }
            )

        # 3. Verify recovery using live telemetry.
        result = verify_recovery(
            resource=resource,
            sample_count=request.sample_count,
            sample_interval=request.sample_interval
        )

        resolution_result = {
            "success": False,
            "message": "Recovery verification was not successful."
        }

        # 4. Recover the linked alert only after successful verification.
        if result["status"] == "RECOVERED":

            recovery_info = recover_alert(
                resource,
                incident_id
            )

            if recovery_info:
                record_event(
                    event_type="ALERT_RECOVERED",
                    resource=resource,
                    description="Alert resource has returned to normal",
                    severity="INFO",
                    details={
                        "alert_id": recovery_info["alert_id"],
                        "incident_id": incident_id,
                        "source": "recovery_verification"
                    }
                )

            else:
                resolution_result = {
                    "success": False,
                    "message": (
                        "No active linked alert could be recovered."
                    )
                }

        # 5. Record verification AFTER alert recovery.
        record_event(
            event_type="RECOVERY_VERIFICATION_COMPLETED",
            resource=resource,
            description=(
                f"Recovery verification for {resource}: "
                f"{result['status']}"
            ),
            severity=(
                "INFO"
                if result["status"] == "RECOVERED"
                else "WARNING"
            ),
            details={
                "incident_id": incident_id,
                "resource": resource,
                "status": result["status"],
                "verification_status": result["status"],
                "sample_count": result["statistics"]["sample_count"],
                "statistics": result["statistics"],
                "thresholds": result["thresholds"]
            }
        )

        # 6. Resolve only after all linked-alert checks pass.
        if (
            result["status"] == "RECOVERED"
            and resolution_result.get("message")
            != "No active linked alert could be recovered."
        ):
            resolution_result = resolve_incident_if_clear(
                incident_id
            )

        # 7. Log verification.
        get_logger().info(
            f"Recovery verification completed: "
            f"incident={incident_id}, "
            f"resource={resource}, "
            f"status={result['status']}"
        )

        # 8. Return result.
        return {
            "success": True,
            "incident_id": incident_id,
            "incident_status": (
                "RESOLVED"
                if resolution_result.get("success")
                else incident.status
            ),
            "recovery_verification": result,
            "incident_auto_resolved": resolution_result.get(
                "success", False
            ),
            "resolution_result": resolution_result,
            "message": "Recovery verification completed."
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except Exception as error:
        get_logger().error(
            f"Recovery verification failed for "
            f"incident {incident_id}: {error}"
        )

        raise HTTPException(
            status_code=500,
            detail="Recovery verification failed."
        )

    finally:
        db.close()
