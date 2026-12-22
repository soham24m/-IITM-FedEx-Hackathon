# CAUSALMIND

Evidence-first, read-only root-cause investigation prototype. This checkout contains a Level 01 investigation core and safety primitives. It does not claim a platform or telemetry backend is connected until configured with real provider adapters.

## Current scope

- Robust median/MAD anomaly score helper.
- Typed evidence records with source, query, time range, retrieval time, masked content, and SHA-256 hash.
- Allowlisted read-only gateway with audit records and no write method.
- Citation validation and a deterministic no-key diagnostic that returns `undetermined` when evidence is missing.

## Run

```bash
python3 -m pip install -r requirements.txt
PYTHONPATH=backend python3 -m pytest -q
```

## Limitations

Provider adapters, live detection, orchestration, critic loop, dashboard, Docker platform, scenario injection, and measured evaluation remain unimplemented. The evidence score is not calibrated probability. Read [docs/design.md](docs/design.md), its [PDF version](docs/design.pdf), and [docs/security.md](docs/security.md).

## Example artifacts

- [Sample report](reports/sample_undetermined.md) and [JSON report](reports/sample_undetermined.json) show the safe output when no evidence is available.
- [Reasoning trace](reasoning_traces/sample_undetermined.json) records the local no-evidence decision and explicitly reports zero external calls and zero model tokens.
- [Approval package template](approval_packages/template.json) defines a human review record. [Blocked example](approval_packages/sample_blocked.json) shows that no remediation package is produced without a supported diagnosis.

These examples are local fixtures. They are not live telemetry, incident results, or measured evaluation.
