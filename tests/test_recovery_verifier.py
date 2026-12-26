
from unittest.mock import patch

from remediation.recovery_verifier import verify_recovery


@patch("remediation.recovery_verifier.collect_metrics")
def test_recovery_success(mock_metrics):
    mock_metrics.side_effect = [
        {"cpu_usage": 20},
        {"cpu_usage": 30},
        {"cpu_usage": 25},
    ]

    result = verify_recovery(
        resource="cpu_usage",
        sample_count=3,
        sample_interval=0
    )

    assert result["status"] == "RECOVERED"
    assert result["statistics"]["sample_count"] == 3


@patch("remediation.recovery_verifier.collect_metrics")
def test_recovery_not_recovered(mock_metrics):
    mock_metrics.side_effect = [
        {"cpu_usage": 50},
        {"cpu_usage": 90},
        {"cpu_usage": 40},
    ]

    result = verify_recovery(
        resource="cpu_usage",
        sample_count=3,
        sample_interval=0
    )

    assert result["status"] == "NOT_RECOVERED"


@patch("remediation.recovery_verifier.collect_metrics")
def test_recovery_inconclusive(mock_metrics):
    mock_metrics.side_effect = [
        {"cpu_usage": 50},
        {"cpu_usage": 75},
        {"cpu_usage": 40},
    ]

    result = verify_recovery(
        resource="cpu_usage",
        sample_count=3,
        sample_interval=0
    )

    assert result["status"] == "INCONCLUSIVE"
