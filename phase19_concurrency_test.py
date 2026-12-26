from concurrent.futures import ThreadPoolExecutor
from monitoring.alert_manager import AlertManager

manager = AlertManager()

resource = "phase19_concurrency_resource"

alerts = [
    {
        "resource": resource,
        "current_value": 85,
        "severity": "WARNING",
        "message": f"Concurrent test alert {i}"
    }
    for i in range(10)
]

def submit_alert(alert):
    manager.process_alerts([alert], source="phase19_concurrency_test")

with ThreadPoolExecutor(max_workers=10) as executor:
    list(executor.map(submit_alert, alerts))

print("\nCONCURRENT ALERT TEST")
print("Active alert resources:", list(manager.active_alerts.keys()))
print("Final alert:", manager.active_alerts.get(resource))

assert resource in manager.active_alerts

print("\nTEST PASSED")