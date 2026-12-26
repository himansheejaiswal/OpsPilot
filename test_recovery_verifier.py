
import unittest
from unittest.mock import patch

from remediation.recovery_verifier import verify_recovery


class TestRecoveryVerifier(unittest.TestCase):

    @patch("remediation.recovery_verifier.collect_metrics")
    def test_recovered(self, mock_metrics):

        mock_metrics.side_effect = [
            {"cpu_usage": 30, "timestamp": "test-1"},
            {"cpu_usage": 40, "timestamp": "test-2"},
            {"cpu_usage": 45, "timestamp": "test-3"},
        ]

        result = verify_recovery(
            "cpu_usage",
            sample_count=3,
            sample_interval=0,
        )

        self.assertEqual(result["status"], "RECOVERED")
        self.assertEqual(result["statistics"]["sample_count"], 3)

    @patch("remediation.recovery_verifier.collect_metrics")
    def test_not_recovered(self, mock_metrics):

        mock_metrics.side_effect = [
            {"cpu_usage": 30, "timestamp": "test-1"},
            {"cpu_usage": 90, "timestamp": "test-2"},
            {"cpu_usage": 40, "timestamp": "test-3"},
        ]

        result = verify_recovery(
            "cpu_usage",
            sample_count=3,
            sample_interval=0,
        )

        self.assertEqual(result["status"], "NOT_RECOVERED")

    @patch("remediation.recovery_verifier.collect_metrics")
    def test_inconclusive(self, mock_metrics):

        mock_metrics.side_effect = [
            {"cpu_usage": 72, "timestamp": "test-1"},
            {"cpu_usage": 75, "timestamp": "test-2"},
            {"cpu_usage": 74, "timestamp": "test-3"},
        ]

        result = verify_recovery(
            "cpu_usage",
            sample_count=3,
            sample_interval=0,
        )

        self.assertEqual(result["status"], "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
