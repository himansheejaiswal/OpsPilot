from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from monitoring.alert_manager import AlertManager

resource = "phase19_multi_instance_fixed_test"
barrier = Barrier(2)

manager1 = AlertManager()
manager2 = AlertManager()

def submit_alert(manager, message):
    barrier.wait()
    return manager.process_alerts(
        [{
            "resource": resource,
            "current_value": 85,
            "severity": "WARNING",
            "message": message
        }],
        source="phase19_multi_instance_test"
    )

with ThreadPoolExecutor(max_workers=2) as executor:
    results = [
        executor.submit(submit_alert, manager1, "Instance 1 alert"),
        executor.submit(submit_alert, manager2, "Instance 2 alert")
    ]

    for result in results:
        print(result.result())

print("\nMULTI-INSTANCE TEST COMPLETED")