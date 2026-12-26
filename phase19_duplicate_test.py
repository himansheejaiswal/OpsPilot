from incident_correlator import correlate_alert
from database import SessionLocal
from models import Incident

resource = "phase19_duplicate_test_resource"

alert = {
    "resource": resource,
    "timestamp": "2026-12-24 10:00:00",
    "severity": "WARNING",
    "message": "Duplicate alert test"
}

# Send the same alert three times.
result1 = correlate_alert(alert)
result2 = correlate_alert(alert)
result3 = correlate_alert(alert)

print("\nDUPLICATE ALERT TEST")
print("First:", result1)
print("Second:", result2)
print("Third:", result3)

db = SessionLocal()

incident = db.query(Incident).filter(
    Incident.incident_id == result1["incident_id"]
).first()

print("\nFINAL INCIDENT:")
print({
    "incident_id": incident.incident_id,
    "event_count": incident.event_count,
    "status": incident.status
})

assert result1["created"] is True
assert result2["created"] is False
assert result3["created"] is False
assert result1["incident_id"] == result2["incident_id"] == result3["incident_id"]
assert incident.event_count == 3

db.close()

print("\nTEST PASSED")