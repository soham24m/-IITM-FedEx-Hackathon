"""Live read-only access to configured telemetry backends.

URLs come from the environment and queries are fixed here, so callers cannot
supply an address or a query expression.
"""
import os
import re
import time

import httpx
from fastapi import APIRouter, HTTPException, Request

from .connectors.jaeger import dependencies, failure_origins
from .connectors.loki import log_entries, log_lines
from .connectors.prometheus import points, series
from .core import investigate
from .detection import detect
from .evidence_builder import log_evidence, metric_evidence, trace_evidence, upstream
from .report import to_markdown

router = APIRouter(prefix="/api/live")


def client_for(variable: str) -> httpx.Client:
    url = os.environ.get(variable)
    if not url:
        raise HTTPException(503, f"{variable} is not configured")
    return httpx.Client(base_url=url, timeout=10)


def guarded(call):
    try:
        return call()
    except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
        raise HTTPException(502, f"telemetry backend error: {type(exc).__name__}") from exc


@router.get("/dependencies")
def live_dependencies():
    with client_for("JAEGER_URL") as client:
        return {"items": guarded(lambda: dependencies(client, int(time.time() * 1000)))}


METRICS = {
    "error_rate": 'sum(rate(http_requests_total{status=~"5.."}[1m]))',
    "latency_p95": "histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))",
}


@router.get("/detect/{metric}")
def live_detect(metric: str):
    if metric not in METRICS:
        raise HTTPException(404, "Unknown metric")
    end = time.time()
    with client_for("PROMETHEUS_URL") as client:
        values = guarded(lambda: series(client, METRICS[metric], end - 900, end))
    return {"metric": metric, **detect(values)}


@router.get("/logs/errors")
def live_error_logs():
    end = time.time_ns()
    with client_for("LOKI_URL") as client:
        return {"items": guarded(lambda: log_lines(client, '{job=~".+"} |~ "(?i)error|timeout"',
                                                   end - 900 * 10**9, end))}


SERVICE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}")


@router.post("/investigate/{component}")
def live_investigate(component: str, request: Request):
    # The name is placed inside fixed queries, so only plain service names pass.
    if not SERVICE_NAME.fullmatch(component):
        raise HTTPException(422, "Invalid service name")
    end = time.time()
    with client_for("JAEGER_URL") as jaeger, client_for("PROMETHEUS_URL") as prometheus, \
            client_for("LOKI_URL") as loki:
        edges = guarded(lambda: dependencies(jaeger, int(end * 1000)))
        evidence = []
        origins = guarded(lambda: failure_origins(jaeger, component, int((end - 900) * 1e6),
                                                  int(end * 1e6)))
        for name in upstream(edges, component)[:20]:
            query = f'sum(rate(http_requests_total{{service="{name}",status=~"5.."}}[1m]))'
            metric = metric_evidence(name, guarded(lambda: points(prometheus, query, end - 900, end)))
            logs = log_evidence(name, guarded(lambda: log_entries(
                loki, f'{{service="{name}"}} |~ "(?i)error|timeout"',
                int((end - 900) * 1e9), int(end * 1e9))))
            traced = trace_evidence(name, origins)
            evidence += [item for item in (metric, logs, traced) if item]
    signal = next((e for e in evidence if e["component"] == component
                   and e["type"] == "metric" and e["stance"] == "supports"), None)
    if signal is None:
        return {"status": "no_incident", "component": component, "evidence": evidence}
    report = investigate({"signal": {"component": component, "observed_at": signal["observed_at"],
                                     "incident_id": f"live-{component}-{int(end)}"},
                          "evidence": evidence, "dependencies": edges},
                         historical_records=request.app.state.history.all())
    request.app.state.history.record(report)
    request.app.state.reports[report["incident_id"]] = report
    report["report_markdown"] = to_markdown(report)
    report["audit"] = {"mode": "live-read-only", "infrastructure_mutations": 0}
    return report
