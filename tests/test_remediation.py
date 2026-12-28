import pytest
from fastapi.testclient import TestClient

import app as api
from causalmind.remediation import ApprovalStore


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "approvals", ApprovalStore(tmp_path / "approvals.json"))
    return TestClient(api.app)


def create(client):
    return client.post("/api/incidents/bad-release/remediation").json()


def test_package_has_everything_level_two_asks_for(client):
    package = create(client)
    for key in ("recommendation", "risks", "impact", "validation", "rollback", "evidence_ids"):
        assert package[key]
    assert package["status"] == "pending_approval" and package["executed"] is False


@pytest.mark.parametrize("decision, status", [("approve", "approved"), ("reject", "rejected"),
                                              ("send_back", "sent_back")])
def test_human_decision_is_recorded_and_nothing_runs(client, decision, status):
    url = f"/api/approvals/{create(client)['package_id']}/decision"
    result = client.post(url, json={"decision": decision, "reviewer": "asha"}).json()
    assert result["status"] == status and result["executed"] is False
    assert client.post(url, json={"decision": "approve", "reviewer": "asha"}).status_code == 409


def test_no_recommendation_without_a_root_cause(client):
    assert client.post("/api/incidents/insufficient-evidence/remediation").status_code == 409


def test_readable_package(client):
    text = client.get(f"/api/approvals/{create(client)['package_id']}/report.md").text
    assert "## Rollback" in text and "nothing has been executed" in text
