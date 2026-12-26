
"""
OpsPilot - Predefined Remediation Action Registry

This registry describes permitted action types.
It does NOT execute remediation actions.
"""

ACTIONS = {
    "COLLECT_LOGS": {
        "name": "Collect Application Logs",
        "description": "Collect diagnostic logs for incident investigation.",
        "risk_level": "LOW",
        "category": "DIAGNOSTICS",
        "requires_approval": False,
        "destructive": False,
        "enabled": True,
    },

    "RESTART_DEV_POD": {
        "name": "Restart Development Pod",
        "description": "Request a restart of a development Kubernetes pod.",
        "risk_level": "MEDIUM",
        "category": "KUBERNETES",
        "requires_approval": False,
        "destructive": False,
        "enabled": True,
    },

    "RESTART_PROD_SERVICE": {
        "name": "Restart Production Service",
        "description": "Request a restart of a production service.",
        "risk_level": "HIGH",
        "category": "SERVICE_MANAGEMENT",
        "requires_approval": True,
        "destructive": False,
        "enabled": True,
    },

    "DELETE_PRODUCTION_DATABASE": {
        "name": "Delete Production Database",
        "description": "Destructive database deletion operation.",
        "risk_level": "CRITICAL",
        "category": "DATABASE",
        "requires_approval": True,
        "destructive": True,
        "enabled": False,
    },
}


def get_action(action_id):
    """Return action metadata if the action is registered."""
    return ACTIONS.get(action_id)


def list_actions():
    """Return all registered actions."""
    return [
        {
            "action_id": action_id,
            **details,
        }
        for action_id, details in ACTIONS.items()
    ]
