"""Local API for running the deterministic, read-only demo investigation."""
from pathlib import Path
import json
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from causalmind.core import investigate

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "data"
app = FastAPI(title="CAUSALMIND demo API", version="0.2.0",
              description="Fixture-backed evidence investigation. No production integrations or mutation tools.")

class InvestigationInput(BaseModel):
    mode: str = "supplied-bundle"
    incident_id: str = "custom-incident"
    signal: dict[str, Any]
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    dependencies: list[dict[str, Any]] = Field(default_factory=list)

def fixture(name: str) -> dict[str, Any]:
    path = FIXTURES / f"{name}.json"
    if not path.is_file(): raise HTTPException(404, "Unknown demo incident")
    return json.loads(path.read_text())

@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "fixture-demo", "providers_connected": 0,
            "read_only": True, "infrastructure_mutations": 0}

@app.get("/api/incidents")
def incidents():
    result = []
    for path in sorted(FIXTURES.glob("*.json")):
        data = json.loads(path.read_text())
        result.append({"incident_id": data["incident_id"], "signal": data["signal"],
                       "fixture": path.stem, "evidence_count": len(data["evidence"]), "mode": "demo-fixture"})
    return {"items": result, "total": len(result)}

@app.get("/api/incidents/{fixture_name}")
def get_incident(fixture_name: str):
    return fixture(fixture_name)

@app.post("/api/investigations")
def run_investigation(payload: InvestigationInput):
    try:
        return investigate(payload.model_dump())
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)) from exc

@app.post("/api/incidents/{fixture_name}/investigate")
def investigate_fixture(fixture_name: str):
    try:
        return investigate(fixture(fixture_name))
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)) from exc

@app.get("/api/integrations")
def integrations():
    return {"mode": "demo-fixture", "items": [
        {"name": name, "status": "not_configured", "endpoint": None,
         "available_data": [kind], "note": "Fixture data only; no external connection was attempted."}
        for name, kind in (("Prometheus", "metrics"), ("Grafana Loki", "logs"),
                           ("Jaeger", "traces"), ("OpenTelemetry", "traces"))]}
