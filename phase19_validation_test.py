from incident_correlator import correlate_alert

invalid_alert = {
    "resource": "phase19_missing_field_resource",
    "timestamp": "2026-12-24 07:00:00",
    "severity": "WARNING"
}

result = correlate_alert(invalid_alert)

print("\nMISSING FIELD TEST")
print(result)

assert result["success"] is False
assert "Missing required field: message" in result["error"]

print("\nTEST PASSED")