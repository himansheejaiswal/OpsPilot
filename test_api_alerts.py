
from config import THRESHOLDS
from monitoring.threshold_checker import check_thresholds
from monitoring.alert_manager import AlertManager

# Create fake system metrics
fake_metrics = {
    "cpu_usage": 92,
    "ram_usage": 50,
    "disk_usage": 40
}

# Check whether thresholds are crossed
alerts = check_thresholds(fake_metrics)

# Create an alert manager
alert_manager = AlertManager()

# Process the detected alerts
alert_manager.process_alerts(alerts)

# Display active alerts
print("\nACTIVE ALERTS:")
print(alert_manager.active_alerts)

# Verify the result
assert len(alerts) == 1
assert alerts[0]["resource"] == "cpu_usage"
assert alerts[0]["severity"] == "CRITICAL"

print("\nTEST PASSED!")
