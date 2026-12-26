
"""
OpsPilot - Risk and Policy Engine

Evaluates remediation requests and returns:
AUTO, APPROVAL, or BLOCK.

This module never executes remediation actions.
"""

from policy.action_registry import get_action


VALID_ENVIRONMENTS = {
    "DEVELOPMENT",
    "STAGING",
    "PRODUCTION",
}

VALID_CONFIDENCE_LEVELS = {
    "LOW",
    "MEDIUM",
    "HIGH",
}


def make_decision(
    decision,
    action_id,
    environment,
    risk_level,
    reason,
    requires_approval=False,
):
    """Build a consistent policy decision response."""

    return {
        "success": True,
        "action_id": action_id,
        "environment": environment,
        "decision": decision,
        "risk_level": risk_level,
        "requires_approval": requires_approval,
        "reason": reason,
        "execution_allowed": decision == "AUTO",
        "execution_performed": False,
    }


def evaluate_action(
    action_id,
    environment,
    confidence="LOW",
    evidence_verified=False,
):
    """
    Evaluate whether a registered remediation action is permitted.

    Parameters:
        action_id: Registered action identifier.
        environment: DEVELOPMENT, STAGING or PRODUCTION.
        confidence: LOW, MEDIUM or HIGH.
        evidence_verified: Whether supporting evidence was verified.
    """

    environment = str(environment).strip().upper()
    confidence = str(confidence).strip().upper()

    # 1. Validate environment.
    if environment not in VALID_ENVIRONMENTS:
        return make_decision(
            "BLOCK",
            action_id,
            environment,
            "UNKNOWN",
            "Unknown or unsupported environment.",
        )

    # 2. Validate confidence.
    if confidence not in VALID_CONFIDENCE_LEVELS:
        return make_decision(
            "BLOCK",
            action_id,
            environment,
            "UNKNOWN",
            "Invalid confidence level.",
        )

    # 3. Check action registry.
    action = get_action(action_id)

    if action is None:
        return make_decision(
            "BLOCK",
            action_id,
            environment,
            "UNKNOWN",
            "Action is not registered in the predefined action registry.",
        )

    # 4. Check whether the action is enabled.
    if not action["enabled"]:
        return make_decision(
            "BLOCK",
            action_id,
            environment,
            action["risk_level"],
            "This action is disabled by the action registry.",
        )

    # 5. Block destructive actions.
    if action["destructive"]:
        return make_decision(
            "BLOCK",
            action_id,
            environment,
            action["risk_level"],
            "Destructive actions are prohibited by the current policy.",
        )

    # 6. Diagnostic actions can run automatically.
    if action_id == "COLLECT_LOGS":
        return make_decision(
            "AUTO",
            action_id,
            environment,
            action["risk_level"],
            "Non-destructive diagnostic action is permitted.",
        )

    # 7. Production actions always require human approval.
    if environment == "PRODUCTION":
        return make_decision(
            "APPROVAL",
            action_id,
            environment,
            action["risk_level"],
            "Production remediation requires explicit human approval.",
            requires_approval=True,
        )

    # 8. Development pod restart requires verified evidence.
    if action_id == "RESTART_DEV_POD":

        if not evidence_verified:
            return make_decision(
                "APPROVAL",
                action_id,
                environment,
                action["risk_level"],
                "Supporting evidence has not been verified. Human review is required.",
                requires_approval=True,
            )

        if confidence == "LOW":
            return make_decision(
                "APPROVAL",
                action_id,
                environment,
                action["risk_level"],
                "LOW RCA confidence is insufficient for automatic remediation.",
                requires_approval=True,
            )

        return make_decision(
            "AUTO",
            action_id,
            environment,
            action["risk_level"],
            "Development action is permitted with verified evidence and sufficient confidence.",
        )

    # 9. All other actions require manual review.
    return make_decision(
        "APPROVAL",
        action_id,
        environment,
        action["risk_level"],
        "Action requires human review under the current policy.",
        requires_approval=True,
    )
