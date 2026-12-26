from incident_correlator import correlate_alert

resource = "phase19_boundary_resource"

first = {
    "resource": resource,
    "timestamp": "2026-12-24 10:00:00",
    "severity": "WARNING",
    "message": "Boundary first alert"
}

second = {
    "resource": resource,
    "timestamp": "2026-12-24 10:05:00",
    "severity": "WARNING",
    "message": "Boundary five-minute alert"
}

result1 = correlate_alert(first)
result2 = correlate_alert(second)

print("\nEXACT FIVE-MINUTE BOUNDARY TEST")
print("First:", result1)
print("Second:", result2)

assert result1["created"] is True
assert result2["created"] is False
assert result1["incident_id"] == result2["incident_id"]

print("\nTEST PASSED")