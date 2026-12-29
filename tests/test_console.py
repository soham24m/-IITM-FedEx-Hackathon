from fastapi.testclient import TestClient

import app as api
from causalmind import live
from causalmind.remediation import ApprovalStore
from demo_controller.simulator import app as simulator


def test_console_is_served():
    assert "incident console" in TestClient(api.app).get("/").text


def test_live_incident_reaches_the_approval_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("FAULT", "database")
    monkeypatch.setattr(live, "client_for", lambda _: TestClient(simulator))
    monkeypatch.setattr(api, "approvals", ApprovalStore(tmp_path / "a.json"))
    client = TestClient(api.app)
    report = client.post("/api/live/investigate/web").json()
    package = client.post(f"/api/live/remediation/{report['incident_id']}").json()
    assert package["status"] == "pending_approval" and package["root_cause"] == "database"
