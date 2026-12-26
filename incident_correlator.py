
from datetime import datetime, timedelta
import uuid

from database import SessionLocal
from models import Incident, Alert
from monitoring.event_manager import (
    record_event,
    get_events_for_incident
)


CORRELATION_WINDOW_MINUTES = 5

SEVERITY_PRIORITY = {
    "INFO": 0,
    "NORMAL": 0,
    "WARNING": 1,
    "CRITICAL": 2
}


def parse_timestamp(value):
    return datetime.strptime(
        value,
        "%Y-%m-%d %H:%M:%S"
    )


def correlate_alert(alert_record):
    """
    Find the most recently active OPEN incident for the same
    resource within the configured correlation window.

    SQLite BEGIN IMMEDIATE serializes concurrent writers so
    another transaction must wait before checking incidents.
    """

    required_fields = [
        "resource",
        "timestamp",
        "severity",
        "message"
    ]

    for field in required_fields:
        if not alert_record.get(field):
            return {
                "success": False,
                "error": f"Missing required field: {field}"
            }

    severity = alert_record["severity"]

    if severity not in SEVERITY_PRIORITY:
        return {
            "success": False,
            "error": f"Invalid severity: {severity}"
        }

    try:
        current_time = parse_timestamp(alert_record["timestamp"])
    except (ValueError, TypeError) as error:
        return {
            "success": False,
            "error": str(error)
        }

    db = SessionLocal()

    try:
        # Acquire SQLite write reservation BEFORE reading incidents.
        connection = db.connection()

        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("BEGIN IMMEDIATE")

        resource = alert_record["resource"]
        timestamp = alert_record["timestamp"]

        cutoff = current_time - timedelta(
            minutes=CORRELATION_WINDOW_MINUTES
        )

        open_incidents = (
            db.query(Incident)
            .filter(
                Incident.primary_resource == resource,
                Incident.status == "OPEN",
                Incident.is_test == alert_record.get("is_test")
            )
            .all()
        )

        eligible_incidents = []

        for incident in open_incidents:
            last_seen = parse_timestamp(incident.last_seen)

            if cutoff <= last_seen <= current_time:
                eligible_incidents.append(incident)

        if eligible_incidents:

            existing_incident = max(
                eligible_incidents,
                key=lambda incident: parse_timestamp(
                    incident.last_seen
                )
            )

            existing_incident.last_seen = timestamp
            existing_incident.event_count += 1

            if (
                SEVERITY_PRIORITY[severity]
                >
                SEVERITY_PRIORITY.get(
                    existing_incident.severity, 0
                )
            ):
                existing_incident.severity = severity

            db.commit()

            return {
                "success": True,
                "created": False,
                "incident_id": existing_incident.incident_id,
                "message": "Alert correlated with existing incident"
            }

        incident_id = str(uuid.uuid4())[:8]

        new_incident = Incident(
            incident_id=incident_id,
            title=f"Incident involving {resource}",
            description=alert_record["message"],
            status="OPEN",
            severity=severity,
            primary_resource=resource,
            first_seen=timestamp,
            last_seen=timestamp,
            event_count=1,
            is_test=alert_record.get("is_test"),
            source=alert_record.get("source"),
        )

        db.add(new_incident)
        db.commit()

        return {
            "success": True,
            "created": True,
            "incident_id": incident_id,
            "message": "New incident created"
        }

    except Exception as error:
        db.rollback()

        return {
            "success": False,
            "error": str(error)
        }

    finally:
        db.close()


def resolve_incident_if_clear(incident_id):
    """
    Resolve an incident only when:
    1. It exists and is OPEN.
    2. All linked alerts are RECOVERED.
    3. Every linked resource has a successful recovery
        verification recorded after its alert recovery.
    """

    if not incident_id:
        return {
            "success": False,
            "message": "Incident ID is required."
        }

    db = SessionLocal()

    try:
        incident = (
            db.query(Incident)
            .filter(
                Incident.incident_id == incident_id
            )
            .first()
        )

        if not incident:
            return {
                "success": False,
                "message": "Incident not found."
            }

        if incident.status != "OPEN":
            return {
                "success": False,
                "message": "Incident is not OPEN."
            }

        linked_alerts = (
            db.query(Alert)
            .filter(
                Alert.incident_id == incident_id
            )
            .all()
        )

        if not linked_alerts:
            return {
                "success": False,
                "message": "No linked alerts found."
            }

        active_alerts = [
            alert for alert in linked_alerts
            if alert.status == "ACTIVE"
        ]

        if active_alerts:
            return {
                "success": False,
                "message": "Active alerts still exist.",
                "active_alert_count": len(active_alerts)
            }

        events = get_events_for_incident(incident_id)

        for alert in linked_alerts:

            recovery_events = [
                event for event in events
                if (
                    event.get("event_type") == "ALERT_RECOVERED"
                    and event.get("details", {}).get("alert_id")
                    == alert.alert_id
                )
            ]

            if not recovery_events:
                return {
                    "success": False,
                    "message": (
                        f"Recovery event missing for alert "
                        f"{alert.alert_id}."
                    )
                }

            latest_recovery = max(
                recovery_events,
                key=lambda event: datetime.fromisoformat(
                    event["timestamp"]
                )
            )

            recovery_timestamp = datetime.fromisoformat(
                latest_recovery["timestamp"]
            )

            verification_events = [
                event for event in events
                if (
                    event.get("event_type")
                    == "RECOVERY_VERIFICATION_COMPLETED"
                    and event.get("details", {}).get("incident_id")
                    == incident_id
                    and event.get("details", {}).get("resource")
                    == alert.resource
                    and event.get("details", {}).get(
                        "verification_status"
                    ) == "RECOVERED"
                )
            ]

            valid_verification = False

            for event in verification_events:
                verification_timestamp = datetime.fromisoformat(
                    event["timestamp"]
                )

                if verification_timestamp > recovery_timestamp:
                    valid_verification = True
                    break

            if not valid_verification:
                return {
                    "success": False,
                    "message": (
                        f"Successful recovery verification missing "
                        f"after recovery of {alert.resource}."
                    )
                }

        incident.status = "RESOLVED"
        db.commit()

        record_event(
            event_type="INCIDENT_RESOLVED",
            resource=incident_id,
            description="Incident passed controlled resolution checks.",
            severity="INFO",
            details={
                "incident_id": incident_id,
                "resolved_at": datetime.now().astimezone().isoformat(),
                "resolution_method": "VERIFIED_AUTOMATIC",
                "linked_alert_count": len(linked_alerts),
                "resolved_alert_ids": [
                    alert.alert_id for alert in linked_alerts
                ]
            }
        )

        print(f"Incident resolved: {incident_id}")

        return {
            "success": True,
            "incident_id": incident_id,
            "status": "RESOLVED",
            "message": "Incident passed all resolution checks."
        }

    except Exception as error:
        db.rollback()
        print(f"Incident resolution error: {error}")

        return {
            "success": False,
            "message": "Incident resolution failed."
        }

    finally:
        db.close()
