"""Evidence-first, deterministic CAUSALMIND investigation primitives.

The demo workflow consumes supplied observations; it does not query production
systems, call an LLM, or make changes to infrastructure.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any, Iterable
import re

_RULES = [
    (re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)\S+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(password|token|api[_-]?key|secret)(\s*[=:]\s*)[^\s,;]+"), r"\1\2[REDACTED]"),
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[EMAIL_REDACTED]"),
]

def mask_text(value: str) -> str:
    for pattern, replacement in _RULES:
        value = pattern.sub(replacement, value)
    return value

@dataclass(frozen=True)
class Evidence:
    id: str
    type: str
    source: str
    component: str
    observed_at: str
    finding: str
    stance: str = "neutral"
    severity: int = 0
    direct: bool = False
    digest: str = ""

    @property
    def content(self) -> str:
        """Compatibility alias for consumers of the original evidence model."""
        return self.finding

    @classmethod
    def create(cls, source: str, query: str, time_range: str, retrieved_at: str, content: str):
        safe = mask_text(content)
        digest = sha256(safe.encode()).hexdigest()
        return cls("ev-" + digest[:12], "log", source, "unknown", retrieved_at,
                   safe, "neutral", 0, False, digest)

class ReadOnlyGateway:
    """Fixed-operation query facade. This type exposes no mutation method."""
    ALLOWED = {"metrics", "logs", "traces", "pipeline_runs", "changes", "metadata"}

    def __init__(self, providers: dict[str, Any]):
        self._providers, self.audit = providers, []

    def query(self, source: str, operation: str, params: dict[str, Any]):
        if operation not in self.ALLOWED or source not in self._providers:
            raise PermissionError("operation is not allowlisted")
        self.audit.append({"source": source, "operation": operation})
        return self._providers[source].read(operation, params)

@dataclass
class Hypothesis:
    title: str
    cause_component: str
    explanation: str
    evidence_ids: list[str]

def validate_citations(hypotheses: Iterable[Hypothesis], evidence: Iterable[Evidence]):
    ids = {item.id for item in evidence}
    for hypothesis in hypotheses:
        if not hypothesis.evidence_ids or any(item_id not in ids for item_id in hypothesis.evidence_ids):
            raise ValueError(f"invalid evidence citations for {hypothesis.title}")

def robust_z_score(values: list[float]) -> float:
    if len(values) < 4: return 0.0
    baseline = sorted(values[:-1]); n = len(baseline)
    median = baseline[n // 2] if n % 2 else (baseline[n//2-1] + baseline[n//2]) / 2
    deviations = sorted(abs(x - median) for x in baseline)
    mad = deviations[len(deviations)//2]
    if mad == 0: return 0.0 if values[-1] == median else 10.0
    return 0.6745 * (values[-1] - median) / mad

def _time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)

def _path(edges: list[dict[str, str]], start: str, end: str) -> list[str] | None:
    queue = [(start, [start])]; seen = {start}
    while queue:
        node, path = queue.pop(0)
        if node == end: return path
        for edge in edges:
            if edge["from"] == node and edge["to"] not in seen:
                seen.add(edge["to"]); queue.append((edge["to"], path + [edge["to"]]))
    return None

def investigate(payload: dict[str, Any]) -> dict[str, Any]:
    """Run observable deterministic workers on a validated evidence bundle."""
    signal, raw, edges = payload.get("signal"), payload.get("evidence"), payload.get("dependencies")
    if not isinstance(signal, dict) or not isinstance(raw, list) or not isinstance(edges, list):
        raise ValueError("Input requires signal, evidence array, and dependencies array")
    target, signal_time = signal.get("component"), signal.get("observed_at")
    if not target or not signal_time: raise ValueError("Signal requires component and observed_at")
    _time(signal_time)
    required = {"id", "type", "source", "component", "observed_at", "finding"}
    ids = set()
    for item in raw:
        if not isinstance(item, dict) or not required.issubset(item): raise ValueError("Evidence item is missing required fields")
        if item["id"] in ids: raise ValueError("Evidence IDs must be unique")
        ids.add(item["id"]); _time(item["observed_at"])
        if item.get("stance", "neutral") not in {"supports", "contradicts", "neutral", "insufficient"}:
            raise ValueError("Evidence stance is invalid")
    for edge in edges:
        if not isinstance(edge, dict) or not edge.get("from") or not edge.get("to"):
            raise ValueError("Each dependency requires from and to")

    # Real local workers classify the evidence by declared type and return a trace.
    workers = []
    by_type = {}
    for evidence_type in ("metric", "log", "trace", "change", "dependency", "history"):
        found = [item for item in raw if item["type"] == evidence_type]
        if found:
            by_type[evidence_type] = found
            workers.append({"worker": f"{evidence_type.title()} analyst", "status": "completed",
                            "records_examined": len(found), "evidence_ids": [e["id"] for e in found]})
        else:
            workers.append({"worker": f"{evidence_type.title()} analyst", "status": "unavailable",
                            "records_examined": 0, "reason": "No source data of this type was supplied"})

    components = sorted({item["component"] for item in raw if item["component"] != target})
    ranked = []
    for component in components:
        items = [item for item in raw if item["component"] == component]
        path = _path(edges, component, target)
        first = min((_time(item["observed_at"]) for item in items), default=_time(signal_time))
        temporal = 100 if first <= _time(signal_time) else 0
        dependency = 100 if path else 0
        relevant = [item for item in items if item.get("stance", "neutral") == "supports"]
        direct = round(sum(max(0, min(100, int(item.get("severity", 50)))) for item in relevant) / len(relevant)) if relevant else 0
        independent = min(100, len({item["source"] for item in relevant}) * 50)
        historical = 0  # no history store is connected in this implementation
        base = round(.25*temporal + .20*dependency + .20*direct + .20*independent + .15*historical)
        contradictions = [item for item in items if item.get("stance") == "contradicts"]
        score = max(0, base - min(60, 25*len(contradictions)))
        ranked.append({"component": component, "score": score,
                       "breakdown": {"temporal": temporal, "dependency": dependency, "direct": direct,
                                     "independent": independent, "history": historical},
                       "path": path, "evidence_ids": [item["id"] for item in relevant],
                       "contradictions": [item["id"] for item in contradictions]})
    ranked.sort(key=lambda row: (-row["score"], row["component"]))
    best = ranked[0] if ranked else None
    supported = bool(best and best["path"] and best["evidence_ids"] and best["score"] >= 40 and not best["contradictions"])
    root = ({"component": best["component"], "claim": f"{best['component']} is a probable upstream contributor to the observed signal.",
             "evidence_ids": best["evidence_ids"]} if supported else None)
    status = "probable" if supported else "insufficient_evidence"
    critic = {"worker": "Evidence critic", "status": "completed",
              "result": "candidate retained with caveats" if supported else "diagnosis rejected: evidence threshold or causal path not met",
              "checks": ["evidence citations resolve", "dependency path exists", "contradictory evidence reviewed"]}
    workers.extend([{"worker": "Causal analyst", "status": "completed", "candidates_evaluated": len(ranked)}, critic,
                    {"worker": "Report generator", "status": "completed"}])
    return {"incident_id": signal.get("incident_id", "demo-incident"), "status": status, "signal": signal,
            "summary": (f"Evidence supports {best['component']} as a probable upstream contributor; human review is required."
                        if supported else "Root cause could not be established with sufficient evidence."),
            "root_cause": root, "causal_chain": best["path"] if supported else [],
            "ranked_hypotheses": ranked,
            "evidence": [{**item, "stance": item.get("stance", "neutral")} for item in raw],
            "confidence_score": best["score"] if supported else 0, "confidence_is_probability": False,
            "score_breakdown": best["breakdown"] if supported else None,
            "alternatives_considered": ranked[1:],
            "contradictions": best["contradictions"] if supported else [],
            "missing_information": (["Live provider observations and independent corroboration", "Connected incident history"]
                                    if supported else ["Direct supporting metric, log, or trace evidence", "A supported dependency path", "Independent corroboration"]),
            "verification_status": "not_verified", "workers": workers,
            "audit": {"mode": "demo-fixture" if payload.get("mode") == "demo" else "supplied-bundle",
                      "infrastructure_mutations": 0, "external_calls": 0}}

def diagnose(signal: dict[str, Any], evidence: list[Evidence], dependencies=None):
    """Compatibility wrapper for the original core API."""
    bundle = {"signal": {**signal, "observed_at": signal.get("observed_at", "2026-01-01T00:00:00Z")},
              "evidence": [{"id": e.id, "type": "log", "source": e.source, "component": signal.get("component", "unknown"),
                            "observed_at": signal.get("observed_at", "2026-01-01T00:00:00Z"), "finding": e.content,
                            "stance": "supports", "severity": 40, "direct": True} for e in evidence],
              "dependencies": [{"from": a, "to": b} for a, targets in (dependencies or {}).items() for b in targets]}
    result = investigate(bundle)
    return {"status": "undetermined" if result["status"] == "insufficient_evidence" else "probable",
            "summary": result["summary"], "root_cause": result["root_cause"], "causal_chain": result["causal_chain"],
            "evidence_ids": result["root_cause"]["evidence_ids"] if result["root_cause"] else [],
            "confidence_score": result["confidence_score"], "confidence_label": "support score, not probability",
            "confidence_is_probability": False, "missing_information": result["missing_information"]}
