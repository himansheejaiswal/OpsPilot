from monitoring.alert_manager import AlertManager

manager = AlertManager()

alert = [{
    "resource": "ram_usage",
    "current_value": 80,
    "severity": "WARNING",
    "message": "Phase 18 isolated RAM recovery test"
}]

manager.process_alerts(alert, source="phase18_test")

print("\nPHASE 18 TEST ALERT CREATED")
print("Incident ID:", manager.active_alerts["ram_usage"]["incident_id"])
print("Alert ID:", manager.active_alerts["ram_usage"]["alert_id"])
