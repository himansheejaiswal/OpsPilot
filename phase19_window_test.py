from incident_correlator import correlate_alert
from database import SessionLocal
from models import Incident

resource = "phase19_window_test_resource"

first_alert = {
    "resource": resource,
    "timestamp": "2026-12-24 10:00:00",
    "severity": "WARNING",
    "message": "First test alert"
}

second_alert = {
    "resource": resource,
    "timestamp": "2026-12-24 10:06:00",
    "severity": "WARNING",
    "message": "Alert outside correlation window"
}

first_result = correlate_alert(first_alert)
second_result = correlate_alert(second_alert)

print("\nCORRELATION WINDOW TEST")
print("First alert:", first_result)
print("Second alert:", second_result)

assert first_result["created"] is True
assert second_result["created"] is True
assert first_result["incident_id"] != second_result["incident_id"]

print("\nTEST PASSED")