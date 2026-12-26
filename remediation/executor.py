
"""
OpsPilot - Controlled Remediation Executor.

Only predefined, allowlisted handlers can execute.
No arbitrary shell commands are permitted.
"""

from datetime import datetime, timezone

from policy.action_registry import get_action
from remediation.action_handlers import collect_logs


# Only actions with implemented handlers can execute.
HANDLERS = {
    "COLLECT_LOGS": collect_logs,
}


def execute_action(
    action_id,
    parameters=None,
    policy_decision=None,
    approval_status=None,
):
    """Execute an allowlisted action after authorization."""

    action_id = str(action_id or "").strip().upper()
    parameters = parameters or {}

    if not isinstance(parameters, dict):
        return {
            "success": False,
            "action_id": action_id,
            "execution_performed": False,
            "message": "Parameters must be an object.",
        }

    action = get_action(action_id)

    if action is None:
        return {
            "success": False,
            "action_id": action_id,
            "execution_performed": False,
            "message": "Action is not registered.",
        }

    if not action.get("enabled", False):
        return {
            "success": False,
            "action_id": action_id,
            "execution_performed": False,
            "message": "Action is disabled.",
        }

    handler = HANDLERS.get(action_id)

    if handler is None:
        return {
            "success": False,
            "action_id": action_id,
            "execution_performed": False,
            "message": "No executor is implemented for this action.",
        }

    policy_decision = str(
        policy_decision or ""
    ).strip().upper()

    approval_status = str(
        approval_status or ""
    ).strip().upper()

    authorized = (
        policy_decision == "AUTO"
        or approval_status == "APPROVED"
    )

    if not authorized:
        return {
            "success": False,
            "action_id": action_id,
            "execution_performed": False,
            "message": "Execution denied. AUTO policy decision or APPROVED human approval required.",
        }

    try:
        result = handler(**parameters)

        return {
            "success": True,
            "action_id": action_id,
            "execution_performed": True,
            "executed_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "result": result,
            "message": "Predefined action handler completed.",
        }

    except Exception as exc:
        return {
            "success": False,
            "action_id": action_id,
            "execution_performed": False,
            "message": (
                f"Action handler failed: "
                f"{type(exc).__name__}: {exc}"
            ),
        }
