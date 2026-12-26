
from monitoring.logger import get_logger
from monitoring.event_manager import record_event
from monitoring.tracing import tracer

from datetime import datetime
import uuid
from pathlib import Path

from alert_db_operations import save_alert, recover_alert

from incident_correlator import (
    correlate_alert,
    resolve_incident_if_clear
)

from threading import RLock
from functools import wraps


def synchronized(method):
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return wrapper


class AlertManager:

    def __init__(self):
        self.lock = RLock()
        self.active_alerts = {}
        self.logger = get_logger()

        project_folder = Path(__file__).resolve().parent.parent
        self.log_file = project_folder / "logs" / "alerts.log"
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

        self.restore_active_alerts()


    def restore_active_alerts(self):
        """
        Restore only explicitly classified production alerts.
        Unknown legacy records and test alerts remain in history.
        """

        from database import SessionLocal
        from models import Alert

        db = SessionLocal()

        try:
            records = db.query(Alert).order_by(
                Alert.id.desc()
            ).all()

            restored_resources = set()
            restored_count = 0

            for record in records:

                if record.resource in restored_resources:
                    continue

                restored_resources.add(record.resource)

                if record.status != "ACTIVE":
                    continue

                # Restore only explicitly classified production alerts.
                if record.is_test is not False:
                    continue

                if not record.source:
                    continue

                self.active_alerts[record.resource] = {
                    "alert_id": record.alert_id,
                    "resource": record.resource,
                    "current_value": record.current_value,
                    "severity": record.severity,
                    "message": record.message,
                    "timestamp": record.timestamp,
                    "incident_id": record.incident_id,
                    "source": record.source,
                    "is_test": False
                }

                restored_count += 1

            print(
                f"[STARTUP] Restored "
                f"{restored_count} production active alerts."
            )

        except Exception as error:
            self.logger.error(
                f"Failed to restore active alerts: {error}"
            )

        finally:
            db.close()

    def write_log(self, message):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with open(self.log_file, "a", encoding="utf-8") as file:
            file.write(f"[{timestamp}] {message}\n")

    @synchronized
    def process_alerts(self, alerts, source="threshold"):

        with tracer.start_as_current_span("process_alerts") as span:

            span.set_attribute("alerts.count", len(alerts))
            span.set_attribute("alerts.source", source)

            current_resources = set()

            for alert in alerts:

                resource = alert["resource"]
                current_resources.add(resource)

                span.set_attribute("alert.resource", resource)
                span.set_attribute("alert.severity", alert["severity"])

                is_test = alert.get("is_test", False)

                if resource not in self.active_alerts:

                    alert_record = {
                        "alert_id": str(uuid.uuid4())[:8],
                        "resource": resource,
                        "current_value": alert["current_value"],
                        "severity": alert["severity"],
                        "message": alert["message"],
                        "timestamp": datetime.now().strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                        "is_test": is_test,
                        "source": source
                    }

                    correlation = correlate_alert(alert_record)

                    if not correlation.get("success"):
                        error_message = (
                            "Incident correlation failed for "
                            f"{resource}: {correlation.get('error')}"
                        )

                        self.logger.error(error_message)
                        self.write_log(error_message)

                        continue

                    alert_record["incident_id"] = (
                        correlation["incident_id"]
                    )

                    print("\nINCIDENT CORRELATION:", correlation)

                    record_event(
                        event_type="INCIDENT_CORRELATED",
                        resource=resource,
                        description=correlation["message"],
                        severity=alert_record["severity"],
                        details=correlation
                    )

                    self.active_alerts[resource] = alert_record

                    save_alert(alert_record)

                    print("\nNEW ALERT GENERATED")
                    print(alert_record)

                    self.write_log(f"NEW ALERT: {alert_record}")

                    self.logger.warning(
                        f"NEW ALERT: {alert_record}"
                    )

                    record_event(
                        event_type="ALERT_CREATED",
                        resource=resource,
                        description="A new alert was generated",
                        severity=alert_record["severity"],
                        details=alert_record
                    )

                else:

                    existing_alert = self.active_alerts[resource]

                    previous_severity = existing_alert["severity"]

                    updated_alert = {
                        **existing_alert,
                        "current_value": alert["current_value"],
                        "severity": alert["severity"],
                        "message": alert["message"],
                        "timestamp": datetime.now().strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                        "is_test": is_test,
                        "source": source
                    }

                    correlation = correlate_alert(updated_alert)

                    if not correlation.get("success"):
                        error_message = (
                            "Incident correlation failed for "
                            f"{resource}: {correlation.get('error')}"
                        )

                        self.logger.error(error_message)
                        self.write_log(error_message)

                        continue

                    updated_alert["incident_id"] = (
                        correlation["incident_id"]
                    )

                    record_event(
                        event_type="INCIDENT_CORRELATED",
                        resource=resource,
                        description=correlation["message"],
                        severity=updated_alert["severity"],
                        details=correlation
                    )

                    self.active_alerts[resource] = updated_alert

                    if previous_severity != alert["severity"]:

                        self.write_log(
                            f"SEVERITY CHANGED: {resource} "
                            f"from {previous_severity} to {alert['severity']}"
                        )

                        record_event(
                            event_type="ALERT_SEVERITY_CHANGED",
                            resource=resource,
                            description="Alert severity changed",
                            severity=alert["severity"],
                            details={
                                "previous_severity": previous_severity,
                                "new_severity": alert["severity"],
                                "source": source
                            }
                        )

                    save_alert(updated_alert)

            recovered_resources = {
                resource
                for resource, active_alert in self.active_alerts.items()
                if (
                    active_alert.get("source", "threshold") == source
                    and resource not in current_resources
                    and not active_alert.get("is_test", False)
                )
            }

            for resource in recovered_resources:

                recovered_alert = self.active_alerts[resource]

                print(f"\n[RECOVERED] {resource} is back to normal.")

                recovery_info = recover_alert(
                    resource,
                    recovered_alert.get("incident_id")
                )

                if not recovery_info:

                    error_message = (
                        f"Database recovery failed for {resource}. "
                        "Keeping alert active for retry."
                    )

                    self.logger.error(error_message)
                    self.write_log(f"RECOVERY FAILED: {error_message}")

                    continue

                incident_id = recovery_info["incident_id"]

                self.write_log(
                    f"RECOVERED: {resource} is back to normal."
                )

                self.logger.info(
                    f"RECOVERED: {resource} is back to normal."
                )

                record_event(
                    event_type="ALERT_RECOVERED",
                    resource=resource,
                    description="Alert resource has returned to normal",
                    severity="INFO",
                    details={
                        "alert_id": recovery_info["alert_id"],
                        "incident_id": incident_id,
                        "previous_severity": recovered_alert["severity"],
                        "source": source
                    }
                )

                if incident_id:
                    resolve_incident_if_clear(incident_id)

                del self.active_alerts[resource]
