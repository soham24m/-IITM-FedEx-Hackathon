from dataclasses import dataclass, asdict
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
    source: str
    query: str
    time_range: str
    retrieved_at: str
    content: str
    digest: str

    @classmethod
    def create(cls, source: str, query: str, time_range: str, retrieved_at: str, content: str):
        content = mask_text(content)
        digest = sha256(content.encode()).hexdigest()
        return cls("ev-" + digest[:12], source, query, time_range, retrieved_at, content, digest)

class ReadOnlyGateway:
    """Fixed-operation query facade with an audit trail and no write method."""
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
    baseline = sorted(values[:-1])
    n = len(baseline)
    median = baseline[n // 2] if n % 2 else (baseline[n//2-1] + baseline[n//2]) / 2
    deviations = sorted(abs(x - median) for x in baseline)
    mad = deviations[len(deviations)//2]
    if mad == 0: return 0.0 if values[-1] == median else 10.0
    return 0.6745 * (values[-1] - median) / mad

def diagnose(signal: dict[str, Any], evidence: list[Evidence], dependencies=None):
    target = signal.get("component", "unknown")
    relevant = [e for e in evidence if target.lower() in e.content.lower() or
                any(w in e.content.lower() for w in ("timeout", "error", "failed", "latency", "saturation"))]
    if not relevant:
        return {"status": "undetermined", "summary": "Insufficient retrieved evidence to support a root-cause claim.",
                "root_cause": None, "evidence_ids": [], "confidence_score": 0,
                "missing_information": ["direct logs or traces", "dependency and temporal evidence"]}
    item = relevant[0]
    hypothesis = Hypothesis("Evidence-led candidate", target,
        f"Retrieved telemetry mentions a relevant failure condition: {item.content[:240]}", [item.id])
    validate_citations([hypothesis], evidence)
    return {"status": "probable", "summary": "A candidate cause is supported by retrieved evidence and requires critic review.",
            "root_cause": asdict(hypothesis), "causal_chain": [target, *(dependencies or {}).get(target, [])],
            "evidence_ids": [item.id], "confidence_score": 40, "confidence_label": "weak or incomplete",
            "confidence_is_probability": False, "missing_information": ["independent corroboration", "validated start-time ordering"]}
