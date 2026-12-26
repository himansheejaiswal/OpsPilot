
from datetime import datetime, timedelta
from statistics import mean

from database import SessionLocal
from models import Incident, Alert, Metric
from monitoring.logger import get_recent_logs
from monitoring.event_manager import get_recent_events


def parse_timestamp(value):
    """Parse OpsPilot timestamps into local, timezone-naive datetimes."""
    if not value:
        return None

    try:
        result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

        if result.tzinfo is not None:
            result = result.astimezone().replace(tzinfo=None)

        return result

    except (ValueError, TypeError):
        return None


def is_in_window(timestamp, start, end):
    parsed = parse_timestamp(timestamp)
    return parsed is not None and start <= parsed <= end


def collect_incident_evidence(incident_id):
    """
    Collect verified database, log and event evidence
    for one incident.
    """

    db = SessionLocal()

    try:
        incident = (
            db.query(Incident)
            .filter(Incident.incident_id == incident_id)
            .first()
        )

        if not incident:
            return {
                "success": False,
                "error": f"Incident {incident_id} was not found."
            }

        first_seen = parse_timestamp(incident.first_seen)
        last_seen = parse_timestamp(incident.last_seen)

        if not first_seen or not last_seen:
            return {
                "success": False,
                "error": "Incident timestamps could not be parsed."
            }

        # Include a small period before and after the incident.
        window_start = first_seen - timedelta(minutes=5)
        window_end = last_seen + timedelta(minutes=5)

        # 1. Retrieve alerts linked to this incident.
        alerts = (
            db.query(Alert)
            .filter(Alert.incident_id == incident_id)
            .order_by(Alert.id.asc())
            .all()
        )

        alert_evidence = [
            {
                "alert_id": alert.alert_id,
                "resource": alert.resource,
                "severity": alert.severity,
                "value": alert.current_value,
                "message": alert.message,
                "timestamp": alert.timestamp,
                "status": alert.status
            }
            for alert in alerts
        ]

        # 2. Retrieve recent metrics and filter by incident time.
        metric_records = (
            db.query(Metric)
            .order_by(Metric.id.desc())
            .limit(5000)
            .all()
        )

        matching_metrics = [
            metric for metric in metric_records
            if is_in_window(
                metric.timestamp,
                window_start,
                window_end
            )
        ]

        matching_metrics.reverse()

        metric_samples = [
            {
                "timestamp": metric.timestamp,
                "cpu_usage": metric.cpu_usage,
                "ram_usage": metric.ram_usage,
                "disk_usage": metric.disk_usage
            }
            for metric in matching_metrics[-30:]
        ]

        metric_summary = {}

        for field in ("cpu_usage", "ram_usage", "disk_usage"):
            values = [
                getattr(metric, field)
                for metric in matching_metrics
            ]

            metric_summary[field] = {
                "average": round(mean(values), 2) if values else None,
                "minimum": round(min(values), 2) if values else None,
                "maximum": round(max(values), 2) if values else None,
                "samples": len(values)
            }

        # 3. Retrieve relevant application logs.
        logs = get_recent_logs(limit=500)

        matching_logs = []

        for log in logs:
            if not is_in_window(
                log.get("timestamp"),
                window_start,
                window_end
            ):
                continue

            message = str(log.get("message", ""))
            logger_name = str(log.get("logger", ""))
            level = str(log.get("level", "")).upper()

            resource_match = incident.primary_resource.lower() in (
                message + " " + logger_name
            ).lower()

            important_level = level in ("ERROR", "WARNING", "CRITICAL")

            if resource_match or important_level:
                matching_logs.append(log)

        # 4. Retrieve relevant operational events.
        events = get_recent_events(limit=500)

        matching_events = [
            event for event in events
            if is_in_window(
                event.get("timestamp"),
                window_start,
                window_end
            )
            and (
                event.get("resource") == incident.primary_resource
                or incident.primary_resource.lower()
                in str(event.get("description", "")).lower()
            )
        ]

        return {
            "success": True,
            "incident": {
                "incident_id": incident.incident_id,
                "title": incident.title,
                "description": incident.description,
                "status": incident.status,
                "severity": incident.severity,
                "primary_resource": incident.primary_resource,
                "first_seen": incident.first_seen,
                "last_seen": incident.last_seen,
                "event_count": incident.event_count
            },
            "evidence_window": {
                "start": window_start.isoformat(),
                "end": window_end.isoformat()
            },
            "alerts": alert_evidence,
            "metrics": {
                "summary": metric_summary,
                "samples": metric_samples
            },
            "logs": matching_logs,
            "events": matching_events,
            "evidence_counts": {
                "alerts": len(alert_evidence),
                "metrics": len(matching_metrics),
                "logs": len(matching_logs),
                "events": len(matching_events)
            }
        }

    except Exception as error:
        return {
            "success": False,
            "error": f"Evidence collection failed: {error}"
        }

    finally:
        db.close()
