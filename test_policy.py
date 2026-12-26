
from policy.action_registry import list_actions
from policy.risk_engine import evaluate_action


print("\n========== OPSPILOT POLICY ENGINE TEST ==========\n")

print("REGISTERED ACTIONS:")

for action in list_actions():
    print(
        action["action_id"],
        "| Risk:",
        action["risk_level"],
        "| Enabled:",
        action["enabled"],
    )


test_cases = [
    {
        "name": "Collect logs",
        "action_id": "COLLECT_LOGS",
        "environment": "DEVELOPMENT",
        "confidence": "LOW",
        "evidence_verified": False,
    },
    {
        "name": "Restart development pod with verified evidence",
        "action_id": "RESTART_DEV_POD",
        "environment": "DEVELOPMENT",
        "confidence": "HIGH",
        "evidence_verified": True,
    },
    {
        "name": "Restart production service",
        "action_id": "RESTART_PROD_SERVICE",
        "environment": "PRODUCTION",
        "confidence": "HIGH",
        "evidence_verified": True,
    },
    {
        "name": "Delete production database",
        "action_id": "DELETE_PRODUCTION_DATABASE",
        "environment": "PRODUCTION",
        "confidence": "HIGH",
        "evidence_verified": True,
    },
    {
        "name": "Unknown shell command",
        "action_id": "EXECUTE_SHELL_COMMAND",
        "environment": "DEVELOPMENT",
        "confidence": "HIGH",
        "evidence_verified": True,
    },
    {
        "name": "Restart development pod with low confidence",
        "action_id": "RESTART_DEV_POD",
        "environment": "DEVELOPMENT",
        "confidence": "LOW",
        "evidence_verified": True,
    },
]


print("\nPOLICY DECISIONS:\n")

for test in test_cases:

    result = evaluate_action(
        action_id=test["action_id"],
        environment=test["environment"],
        confidence=test["confidence"],
        evidence_verified=test["evidence_verified"],
    )

    print("Test:", test["name"])
    print("Decision:", result["decision"])
    print("Risk:", result["risk_level"])
    print("Reason:", result["reason"])
    print("Execution performed:", result["execution_performed"])
    print("-" * 60)


print("\nPOLICY ENGINE TEST COMPLETED.")
