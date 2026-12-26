
"""
OpsPilot - Safe, Predefined Remediation Action Handlers.

The initial action is read-only. It retrieves recent application
logs without modifying infrastructure or executing shell commands.
"""

from monitoring.logger import get_recent_logs


def collect_logs(limit=20):
    """Retrieve a bounded number of recent OpsPilot application logs."""

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise ValueError("limit must be an integer.")

    if limit < 1 or limit > 50:
        raise ValueError("limit must be between 1 and 50.")

    logs = get_recent_logs(limit=limit)

    return {
        "action_id": "COLLECT_LOGS",
        "collected_count": len(logs),
        "requested_limit": limit,
        "logs": logs,
        "read_only": True,
    }
