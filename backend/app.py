"""Local API for running the deterministic, read-only demo investigation."""
from pathlib import Path
import json
import os
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from causalmind.core import investigate
from causalmind.detection import detect
from causalmind.digest import router as digest_router
from causalmind.export import router as export_router
from causalmind.history import IncidentHistory
from causalmind.live import router as live_router
from causalmind.report import to_markdown
from causalmind.remediation import ApprovalStore, build_package
from causalmind.remediation import to_markdown as package_markdown
from causalmind.summary import router as summary_router

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "data"
history = IncidentHistory(ROOT / ".data" / "history.sqlite3")
app = FastAPI(title="CAUSALMIND demo API", version="0.2.0",
              description="Fixture-backed evidence investigation. No production integrations or mutation tools.")

@app.exception_handler(RequestValidationError)
def invalid_request(request, exc: RequestValidationError):
    errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)

class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class SignalInput(RequestModel):
    incident_id: str | None = Field(default=None, min_length=1, max_length=128)
    component: str = Field(min_length=1, max_length=128)
    observed_at: datetime
    summary: str = Field(min_length=1, max_length=2000)
    severity: Literal["low", "medium", "high", "critical"] | None = None

class EvidenceInput(RequestModel):
    id: str = Field(min_length=1, max_length=128)
    type: Literal["metric", "log", "trace", "change", "dependency", "history"]
    source: str = Field(min_length=1, max_length=256)
    component: str = Field(min_length=1, max_length=128)
    observed_at: datetime
    finding: str = Field(min_length=1, max_length=10000)
    stance: Literal["supports", "contradicts", "neutral", "insufficient"] = "neutral"
    severity: int = Field(default=50, ge=0, le=100)
    direct: bool = False

class DependencyInput(RequestModel):
    from_component: str = Field(alias="from", min_length=1, max_length=128)
    to_component: str = Field(alias="to", min_length=1, max_length=128)
    kind: str | None = Field(default=None, max_length=128)

class InvestigationInput(RequestModel):
    mode: Literal["demo", "supplied-bundle"] = "supplied-bundle"
    incident_id: str | None = Field(default=None, min_length=1, max_length=128)
    signal: SignalInput
    evidence: list[EvidenceInput] = Field(default_factory=list, max_length=500)
    dependencies: list[DependencyInput] = Field(default_factory=list, max_length=1000)

class DetectionInput(RequestModel):
    values: list[FiniteFloat] = Field(min_length=1, max_length=10000)
    threshold: float = Field(default=3.5, gt=0)
    sustain: int = Field(default=2, ge=1, le=100)

def fixture(name: str) -> dict[str, Any]:
    path = FIXTURES / f"{name}.json"
    if not path.is_file(): raise HTTPException(404, "Unknown demo incident")
    return json.loads(path.read_text())

def configured(name: str) -> bool:
    variable = {"Prometheus": "PROMETHEUS_URL", "Grafana Loki": "LOKI_URL", "Jaeger": "JAEGER_URL"}.get(name)
    return bool(variable and os.environ.get(variable))

@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "fixture-demo", "providers_connected": 0,
            "providers_configured": sum(map(configured, ("Prometheus", "Grafana Loki", "Jaeger"))),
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
        bundle = payload.model_dump(mode="json", by_alias=True)
        if payload.incident_id and not bundle["signal"].get("incident_id"):
            bundle["signal"]["incident_id"] = payload.incident_id
        return investigate(bundle, historical_records=history.all())
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)) from exc

@app.post("/api/investigations/report.md", response_class=PlainTextResponse)
def supplied_report(payload: InvestigationInput):
    """Investigate supplied evidence and return a report people can share."""
    return to_markdown(run_investigation(payload))

@app.post("/api/incidents/{fixture_name}/investigate")
def investigate_fixture(fixture_name: str):
    try:
        report = investigate(fixture(fixture_name), historical_records=history.all())
        history.record(report)
        return report
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, str(exc)) from exc

@app.get("/api/integrations")
def integrations():
    return {"mode": "demo-fixture", "items": [
        {"name": name, "status": "configured" if configured(name) else "not_configured", "endpoint": None,
         "available_data": [kind], "note": "URL set; reachability is not checked here." if configured(name)
                 else "Fixture data only; no external connection was attempted."}
        for name, kind in (("Prometheus", "metrics"), ("Grafana Loki", "logs"),
                           ("Jaeger", "traces"), ("OpenTelemetry", "traces"))]}

@app.get("/api/history")
def list_history(component: str | None = None, status: str | None = None, since: datetime | None = None, limit: int = Query(default=100, ge=1, le=500)):
    items = history.for_component(component) if component else history.all()
    if since:
        start = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
        items = [item for item in items if datetime.fromisoformat(item["recorded_at"]) >= start]
    if status:
        items = [item for item in items if item["status"] == status]
    return {"items": items[-limit:], "total": len(items)}

@app.post("/api/detect")
def detect_anomaly(payload: DetectionInput):
    return detect(payload.values, payload.threshold, payload.sustain)

@app.get("/api/incidents/{fixture_name}/report.md", response_class=PlainTextResponse)
def markdown_report(fixture_name: str):
    return to_markdown(investigate(fixture(fixture_name), historical_records=history.all()))

app.state.history = history
app.state.reports = {}
app.include_router(live_router)
app.include_router(summary_router)
app.include_router(export_router)
app.include_router(digest_router)

@app.get("/api/history/{incident_id}")
def history_entry(incident_id: str):
    for entry in history.all():
        if entry["incident_id"] == incident_id:
            return entry
    raise HTTPException(404, "Unknown incident")

approvals = ApprovalStore(Path(os.environ.get("APPROVALS_PATH", ".data/approvals.json")))

class DecisionInput(RequestModel):
    decision: Literal["approve", "reject", "send_back"]
    reviewer: str = Field(min_length=1, max_length=100)
    comment: str = Field(default="", max_length=1000)

def stored_package(package_id: str) -> dict:
    package = approvals.get(package_id)
    if package is None:
        raise HTTPException(404, "Unknown approval package")
    return package

@app.post("/api/incidents/{fixture_name}/remediation")
def recommend(fixture_name: str):
    report = investigate(fixture(fixture_name), historical_records=history.all())
    try:
        return approvals.save(build_package(report))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

@app.get("/api/approvals/{package_id}")
def approval(package_id: str):
    return stored_package(package_id)

@app.get("/api/approvals/{package_id}/report.md", response_class=PlainTextResponse)
def approval_report(package_id: str):
    return package_markdown(stored_package(package_id))

@app.post("/api/approvals/{package_id}/decision")
def decide(package_id: str, payload: DecisionInput):
    stored_package(package_id)
    try:
        return approvals.decide(package_id, payload.decision, payload.reviewer, payload.comment)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def console():
    return (Path(__file__).parent / "causalmind" / "console.html").read_text(encoding="utf-8")

@app.post("/api/live/remediation/{incident_id}")
def recommend_live(incident_id: str):
    report = app.state.reports.get(incident_id)
    if report is None:
        raise HTTPException(404, "Investigate this incident again first")
    try:
        return approvals.save(build_package(report))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
