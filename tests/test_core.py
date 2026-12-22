import pytest
import json
from pathlib import Path
from causalmind.core import Evidence, ReadOnlyGateway, Hypothesis, diagnose, investigate, robust_z_score, validate_citations

def test_write_refused():
    class P:
        def read(self, operation, params): return []
    gateway = ReadOnlyGateway({"demo": P()})
    with pytest.raises(PermissionError): gateway.query("demo", "delete", {})
    assert gateway.audit == []

def test_masking_and_hash():
    e = Evidence.create("logs", "q", "5m", "now", "token=secret me@example.com")
    assert "secret" not in e.content and "me@example.com" not in e.content and len(e.digest) == 64

def test_citations_and_weak_evidence():
    with pytest.raises(ValueError): validate_citations([Hypothesis("h", "x", "y", ["missing"])], [])
    assert diagnose({"component": "payment"}, [])["status"] == "undetermined"

def test_robust_outlier():
    assert robust_z_score([1, 1, 1, 1, 1, 50]) == 10.0

ROOT = Path(__file__).resolve().parents[1]

def load_fixture(name):
    return json.loads((ROOT / "docs" / "data" / f"{name}.json").read_text())

def test_database_exhaustion_scenario_has_cited_upstream_candidate():
    report = investigate(load_fixture("db-connection-exhaustion"))
    assert report["status"] == "probable"
    assert report["root_cause"]["component"] == "orders-db"
    assert report["causal_chain"] == ["orders-db", "payment-api"]
    assert {"metric", "log", "trace", "dependency", "change"} <= {e["type"] for e in report["evidence"]}
    known = {e["id"] for e in report["evidence"]}
    assert set(report["root_cause"]["evidence_ids"]) <= known
    assert report["confidence_is_probability"] is False
    assert report["verification_status"] == "not_verified"

def test_sparse_scenario_refuses_root_cause():
    report = investigate(load_fixture("insufficient-evidence"))
    assert report["status"] == "insufficient_evidence"
    assert report["root_cause"] is None
    assert report["confidence_score"] == 0

def test_invalid_time_and_stance_are_rejected():
    bundle = load_fixture("insufficient-evidence")
    bundle["evidence"][0]["stance"] = "certain"
    with pytest.raises(ValueError): investigate(bundle)

def test_fixture_api_routes_are_not_mutating_infrastructure():
    for name in ("db-connection-exhaustion", "insufficient-evidence"):
        result = investigate(load_fixture(name))
        assert result["audit"]["infrastructure_mutations"] == 0
        assert result["audit"]["external_calls"] == 0
        assert all(worker["status"] in {"completed", "unavailable"} for worker in result["workers"])

def test_http_api_serves_fixtures_and_reports_unconfigured_integrations():
    from fastapi.testclient import TestClient
    from app import app
    client = TestClient(app)
    assert client.get("/api/health").json()["providers_connected"] == 0
    response = client.post("/api/incidents/db-connection-exhaustion/investigate")
    assert response.status_code == 200
    assert response.json()["root_cause"]["component"] == "orders-db"
    integrations = client.get("/api/integrations").json()["items"]
    assert all(item["status"] == "not_configured" for item in integrations)
