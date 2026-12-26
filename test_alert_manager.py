
from monitoring.alert_manager import AlertManager

manager = AlertManager()

# First reading: CPU is critical
print("\n--- TEST 1: First Alert ---")

alerts = [
    {
        "resource": "cpu_usage",
        "current_value": 92,
        "severity": "CRITICAL",
        "message": "CPU usage is critically high!"
    }
]

manager.process_alerts(alerts)


# Second reading: CPU still critical
print("\n--- TEST 2: Repeated Alert ---")

alerts = [
    {
        "resource": "cpu_usage",
        "current_value": 93,
        "severity": "CRITICAL",
        "message": "CPU usage is critically high!"
    }
]

manager.process_alerts(alerts)


# Third reading: CPU recovered
print("\n--- TEST 3: Recovery ---")

alerts = []

manager.process_alerts(alerts)
