from monitoring.alert_manager import AlertManager
from database import SessionLocal
from models import Incident

manager = AlertManager()
resource = "phase19_final_severity_test"

for severity, value in [
    ("WARNING", 80),
    ("CRITICAL", 99),
    ("WARNING", 75)
]:
    manager.process_alerts(
        [{
            "resource": resource,
            "current_value": value,
            "severity": severity,
            "message": "Phase 19 final severity test"
        }],
        source="phase19_final_test"
    )

db = SessionLocal()

try:
    incidents = db.query(Incident).filter(
        Incident.primary_resource == resource
    ).all()

    for incident in incidents:
        print({
            "incident_id": incident.incident_id,
            "severity": incident.severity,
            "event_count": incident.event_count,
            "status": incident.status
        })
finally:
    db.close()