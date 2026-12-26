
from monitoring.threshold_checker import check_thresholds
from monitoring.alert_manager import AlertManager

manager = AlertManager()


def test_scenario(name, cpu, ram, disk):

    print(f"\n========== {name} ==========")

    # Simulated metrics
    metrics = {
        "cpu_usage": cpu,
        "ram_usage": ram,
        "disk_usage": disk
    }

    print(f"CPU: {cpu}%")
    print(f"RAM: {ram}%")
    print(f"Disk: {disk}%")

    # Check thresholds
    alerts = check_thresholds(metrics)

    # Process alerts
    manager.process_alerts(alerts)

    if not alerts:
        print("System Status: NORMAL")


# Test 1: Normal usage
test_scenario("TEST 1 - NORMAL", 30, 40, 50)

# Test 2: High CPU usage
test_scenario("TEST 2 - CRITICAL CPU", 92, 40, 50)

# Test 3: CPU recovery
test_scenario("TEST 3 - RECOVERY", 30, 40, 50)

print("\nAll test scenarios completed.")
