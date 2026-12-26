
import time
from pathlib import Path
from db_operations import save_metric

from monitoring.metrics_collector import collect_metrics
from monitoring.threshold_checker import check_thresholds
from monitoring.alert_manager import AlertManager

from config import MONITOR_INTERVAL


# Locate the project's logs folder
PROJECT_FOLDER = Path(__file__).resolve().parent
LOG_FOLDER = PROJECT_FOLDER / "logs"

METRICS_LOG = LOG_FOLDER / "metrics.log"


def save_metrics(metrics):

    with open(METRICS_LOG, "a", encoding="utf-8") as file:

        file.write(
            f"{metrics['timestamp']} | "
            f"CPU: {metrics['cpu_usage']}% | "
            f"RAM: {metrics['ram_usage']}% | "
            f"Disk: {metrics['disk_usage']}%\n"
        )


def display_metrics(metrics):

    print("\n========== OpsPilot ==========")
    print("SYSTEM MONITORING REPORT")
    print("==============================")

    print(f"Timestamp: {metrics['timestamp']}")
    print(f"CPU Usage: {metrics['cpu_usage']}%")
    print(f"RAM Usage: {metrics['ram_usage']}%")
    print(f"Disk Usage: {metrics['disk_usage']}%")

    print("==============================")


def start_monitoring(alert_manager=None, stop_event=None):

    if alert_manager is None:
        alert_manager = AlertManager()
        if stop_event is None:
            stop_event = __import__("threading").Event()

    print("\n================================")
    print("       OpsPilot Started")
    print("================================")
    print(f"Monitoring interval: {MONITOR_INTERVAL} seconds")
    print("Press CTRL + C to stop monitoring.")

    try:

        while not stop_event.is_set():

            # Step 1: Collect system metrics
            metrics = collect_metrics()

            # Step 2: Save metrics to database
            save_metric(metrics)

            # Step 3: Display system metrics
            display_metrics(metrics)

            # Step :4 Save metrics to file
            save_metrics(metrics)

            # Step 5: Check thresholds
            alerts = check_thresholds(metrics)

            # Step 6: Manage alerts
            alert_manager.process_alerts(alerts)

            if not alerts:
                print("System Status: NORMAL")

            # Step 6: Wait before next reading
            time.sleep(MONITOR_INTERVAL)

    except KeyboardInterrupt:

        print("\n\nOpsPilot monitoring stopped safely.")

    except Exception as error:

        print(f"\nMonitoring error: {error}")


if __name__ == "__main__":
    start_monitoring()
