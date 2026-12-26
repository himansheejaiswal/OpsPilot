
"""
OpsPilot - Recovery Verification Engine.

Collects post-remediation telemetry and checks whether
the affected resource has returned to an acceptable state.

This module does not execute remediation actions.
"""

import time
from datetime import datetime, timezone

from config import THRESHOLDS
from monitoring.metrics_collector import collect_metrics


VALID_STATUSES = {
    "RECOVERED",
    "NOT_RECOVERED",
    "INCONCLUSIVE",
}


def verify_recovery(
    resource,
    sample_count=3,
    sample_interval=2,
):
    """
    Verify recovery using repeated telemetry samples.

    RECOVERED:
        Every sample is below the warning threshold.

    NOT_RECOVERED:
        At least one sample reaches the critical threshold.

    INCONCLUSIVE:
        Results remain in the warning range or are inconsistent.
    """

    resource = str(resource or "").strip().lower()

    if resource not in THRESHOLDS:
        raise ValueError(
            f"Unsupported resource: {resource}"
        )

    if not isinstance(sample_count, int) or isinstance(sample_count, bool):
        raise ValueError("sample_count must be an integer.")

    if sample_count < 1 or sample_count > 10:
        raise ValueError(
            "sample_count must be between 1 and 10."
        )

    if not isinstance(sample_interval, (int, float)):
        raise ValueError(
            "sample_interval must be numeric."
        )

    if sample_interval < 0 or sample_interval > 30:
        raise ValueError(
            "sample_interval must be between 0 and 30 seconds."
        )

    limits = THRESHOLDS[resource]

    samples = []

    for index in range(sample_count):

        metrics = collect_metrics()

        value = metrics.get(resource)

        if value is None:
            raise ValueError(
                f"Metric '{resource}' was not collected."
            )

        samples.append({
            "sample": index + 1,
            "timestamp": metrics.get("timestamp"),
            "value": value,
            "unit": "percent",
        })

        if index < sample_count - 1:
            time.sleep(sample_interval)

    values = [sample["value"] for sample in samples]

    maximum = max(values)
    minimum = min(values)
    average = round(sum(values) / len(values), 2)

    if all(value < limits["warning"] for value in values):
        status = "RECOVERED"
        reason = (
            "All verification samples are below the warning threshold."
        )

    elif any(value >= limits["critical"] for value in values):
        status = "NOT_RECOVERED"
        reason = (
            "At least one verification sample reached the critical threshold."
        )

    else:
        status = "INCONCLUSIVE"
        reason = (
            "Resource usage remains in the warning range or "
            "the recovery evidence is inconsistent."
        )

    return {
        "success": True,
        "resource": resource,
        "status": status,
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "thresholds": {
            "warning": limits["warning"],
            "critical": limits["critical"],
        },
        "statistics": {
            "sample_count": len(samples),
            "minimum": minimum,
            "maximum": maximum,
            "average": average,
        },
        "samples": samples,
        "reason": reason,
    }
