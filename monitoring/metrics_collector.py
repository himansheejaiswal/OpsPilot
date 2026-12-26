
import psutil
import os
from datetime import datetime


def collect_metrics():
    """
    Collect CPU, RAM and disk usage of the system.
    Works on both Windows and Linux.
    """

    cpu_usage = psutil.cpu_percent(interval=1)

    memory = psutil.virtual_memory()
    ram_usage = memory.percent

    # Select disk path based on operating system
    if os.name == "nt":
        disk_path = os.environ.get("SystemDrive", "C:") + "\\"
    else:
        disk_path = "/"

    disk = psutil.disk_usage(disk_path)
    disk_usage = disk.percent

    metrics = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cpu_usage": cpu_usage,
        "ram_usage": ram_usage,
        "total_ram_gb": round(memory.total / (1024 ** 3), 2),
        "available_ram_gb": round(memory.available / (1024 ** 3), 2),
        "disk_usage": disk_usage,
        "total_disk_gb": round(disk.total / (1024 ** 3), 2),
        "free_disk_gb": round(disk.free / (1024 ** 3), 2)
    }

    return metrics
