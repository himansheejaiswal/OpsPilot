from monitoring.alert_manager import AlertManager
from monitoring.event_manager import get_events_for_incident

manager = AlertManager()

alert = [{
    "resource": "ram_usage",
    "current_value": 80,
    "severity": "WARNING",
    "message": "Phase 18 automatic recovery test"
}]

# Step 1: Create and correlate the alert.
manager.process_alerts(alert, source="phase18_auto_test")

incident_id = manager.active_alerts["ram_usage"]["incident_id"]
alert_id = manager.active_alerts["ram_usage"]["alert_id"]

print("\nCREATED INCIDENT:", incident_id)
print("CREATED ALERT:", alert_id)

# Step 2: Simulate the resource returning to normal.
manager.process_alerts([], source="phase18_auto_test")

# Step 3: Inspect the automatically recorded events.
events = get_events_for_incident(incident_id)

print("\nAUTOMATIC RECOVERY EVENTS:")
for event in events:
    print(event["event_type"], event.get("details", {}).get("alert_id"))

print("\nREMAINING ACTIVE ALERTS:", manager.active_alerts)
