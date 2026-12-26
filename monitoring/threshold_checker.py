
from config import THRESHOLDS


def check_thresholds(metrics):

    alerts = []

    for resource, limits in THRESHOLDS.items():

        current_value = metrics[resource]

        if current_value >= limits["critical"]:

            alerts.append({
                "resource": resource,
                "current_value": current_value,
                "severity": "CRITICAL",
                "message": f"{resource} usage is critically high!"
            })

        elif current_value >= limits["warning"]:

            alerts.append({
                "resource": resource,
                "current_value": current_value,
                "severity": "WARNING",
                "message": f"{resource} usage is above normal."
            })

    return alerts
