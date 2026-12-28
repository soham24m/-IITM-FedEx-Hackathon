"""Level 02: recommend a fix and stop at a human approval gate. Nothing is executed."""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Generic failure classes, matched on the text of the root cause evidence.
PLAYBOOKS = {
    "resource_exhaustion": (("pool", "exhaust", "out of memory", "disk full"), {
        "action": "Review limits and resource lifecycle for the component; adjust capacity only after checking headroom.",
        "risks": ["Raising a limit can move saturation to a downstream system", "A restart drops active sessions"],
        "validation": ["Reproduce under load in staging", "Watch utilisation and error rate against baseline"],
        "rollback": ["Record the current limits first", "Restore them if errors or latency rise"]}),
    "change_regression": (("deploy", "release", "commit", "config", "schema"), {
        "action": "Review the change and prepare a revert or a forward fix.",
        "risks": ["A revert can remove unrelated fixes", "Data written by the new version may not suit the old one"],
        "validation": ["Run tests on the reverted or fixed build", "Release to a small share of traffic first"],
        "rollback": ["Keep the current build available", "Redeploy it if the errors persist"]}),
    "access_failure": (("permission", "denied", "unauthorized", "expired", "forbidden"), {
        "action": "Check the failing identity and restore only the access it needs.",
        "risks": ["Granting broad access weakens security"],
        "validation": ["Confirm the one failing request now succeeds", "Review the access audit log"],
        "rollback": ["Remove the new grant"]}),
}
FALLBACK = {"action": "Escalate to the component owner for manual investigation.",
            "risks": ["Acting without a matched playbook can make the incident worse"],
            "validation": ["Confirm the cause by hand before any change"],
            "rollback": ["Not applicable until a change is proposed"]}
DECISIONS = {"approve": "approved", "reject": "rejected", "send_back": "sent_back"}


def build_package(report: dict) -> dict:
    root = report.get("root_cause")
    if not root:
        raise ValueError("No root cause is established, so no remediation can be recommended")
    cited = [e for e in report["evidence"] if e["id"] in root["evidence_ids"]]
    text = " ".join(e["finding"].lower() for e in cited)
    hits = {name: sum(word in text for word in words) for name, (words, _) in PLAYBOOKS.items()}
    failure_class = max(hits, key=hits.get) if any(hits.values()) else "unclassified"
    plan = PLAYBOOKS[failure_class][1] if failure_class in PLAYBOOKS else FALLBACK
    chain = report["causal_chain"]
    return {"package_id": uuid.uuid4().hex, "incident_id": report["incident_id"],
            "created_at": datetime.now(timezone.utc).isoformat(), "status": "pending_approval",
            "root_cause": root["component"], "failure_class": failure_class,
            "evidence_score": report["confidence_score"], "evidence_ids": root["evidence_ids"],
            "recommendation": plan["action"], "risks": plan["risks"],
            "impact": {"affected_components": chain,
                       "summary": f"{len(chain)} components are on the failure path: {', '.join(chain)}"},
            "validation": plan["validation"], "rollback": plan["rollback"],
            "executed": False, "decisions": []}


class ApprovalStore:
    """Keeps packages and human decisions. It has no way to run a change."""

    def __init__(self, path: Path):
        self.path = path

    def _load(self) -> dict:
        return json.loads(self.path.read_text()) if self.path.exists() else {}

    def save(self, package: dict) -> dict:
        items = self._load()
        items[package["package_id"]] = package
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(items, indent=2))
        return package

    def get(self, package_id: str) -> dict | None:
        return self._load().get(package_id)

    def decide(self, package_id: str, decision: str, reviewer: str, comment: str = "") -> dict:
        package = self.get(package_id)
        if package is None:
            raise KeyError(package_id)
        if package["status"] != "pending_approval":
            raise ValueError("This package has already been decided")
        package["status"] = DECISIONS[decision]
        package["decisions"].append({"decision": decision, "reviewer": reviewer, "comment": comment,
                                     "at": datetime.now(timezone.utc).isoformat()})
        return self.save(package)


def to_markdown(package: dict) -> str:
    lines = [f"# Approval package {package['incident_id']}", "",
             f"Status: {package['status']} (nothing has been executed)",
             f"Root cause: {package['root_cause']} ({package['failure_class']})",
             f"Evidence score: {package['evidence_score']}/100", f"Evidence: {', '.join(package['evidence_ids'])}",
             "", "## Recommendation", "", package["recommendation"], "", "## Impact", "", package["impact"]["summary"]]
    for title in ("risks", "validation", "rollback"):
        lines += ["", f"## {title.title()}", ""] + [f"- {item}" for item in package[title]]
    return "\n".join(lines) + "\n"
