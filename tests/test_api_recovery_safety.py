
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

import api


class FakeQuery:
    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return SimpleNamespace(status="OPEN")


class FakeDB:
    def query(self, model):
        return FakeQuery()

    def close(self):
        pass


def test_incident_stays_open_when_alert_recovery_fails():

    fake_db = FakeDB()

    with (
        patch.object(api, "SessionLocal", return_value=fake_db),
        patch.object(
            api,
            "verify_recovery",
            return_value={
                "success": True,
                "resource": "cpu_usage",
                "status": "RECOVERED",
                "statistics": {"sample_count": 3},
                "thresholds": {"warning": 70, "critical": 85},
            }
        ),
        patch.object(api, "recover_alert", return_value=None),
        patch.object(api, "record_event"),
        patch.object(api, "resolve_incident_if_clear") as resolve_mock,
    ):

        client = TestClient(api.app)

        response = client.post(
            "/incidents/test-incident/verify-recovery",
            json={
                "resource": "cpu_usage",
                "sample_count": 3,
                "sample_interval": 0
            }
        )

        assert response.status_code == 200

        data = response.json()

        assert data["incident_status"] == "OPEN"
        assert data["incident_auto_resolved"] is False

        resolve_mock.assert_not_called()
