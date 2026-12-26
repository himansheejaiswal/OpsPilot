
from monitoring.threshold_checker import check_thresholds

# Simulated system metrics for testing
test_metrics = {
    "cpu_usage": 92,
    "ram_usage": 80,
    "disk_usage": 50
}

alerts = check_thresholds(test_metrics)

print("\n========== OpsPilot Alert Test ==========")

if alerts:
    for alert in alerts:
        print(f"\n[{alert['severity']}] {alert['resource']}")
        print(f"Current Usage: {alert['current_value']}%")
        print(f"Message: {alert['message']}")
else:
    print("System Status: NORMAL")

print("\n=========================================")
