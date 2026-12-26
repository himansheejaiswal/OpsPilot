
from monitoring.alert_manager import AlertManager
from database import SessionLocal
from models import Incident, Alert

resource = "phase19_test_resource"

# Simulate two independent alert-processing instances.
manager1 = AlertManager()
manager2 = AlertManager()

test_alert = [{
    "resource": resource,
    "current_value": 80,
    "severity": "WARNING",
    "message": "Phase 19 correlation test"
}]

manager1.process_alerts(
    test_alert,
    source="phase19_correlation_test"
)

manager2.process_alerts(
    test_alert,
    source="phase19_correlation_test"
)

db = SessionLocal()

try:
    incidents = (
        db.query(Incident)
        .filter(Incident.primary_resource == resource)
        .order_by(Incident.id.desc())
        .all()
    )

    alerts = (
        db.query(Alert)
        .filter(Alert.resource == resource)
        .all()
    )

    print("\nPHASE 19 CORRELATION RESULTS")
    print("Incident count:", len(incidents))
    print("Alert count:", len(alerts))

    for incident in incidents:
        print({
            "incident_id": incident.incident_id,
            "event_count": incident.event_count,
            "status": incident.status
        })

    for alert in alerts:
        print({
            "alert_id": alert.alert_id,
            "incident_id": alert.incident_id,
            "status": alert.status
        })

finally:
    db.close()
