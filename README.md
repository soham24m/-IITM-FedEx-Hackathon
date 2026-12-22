# -IITM-FedEx-Hackathon

CAUSALMIND is intended to investigate failures in live data platforms by checking logs, metrics, traces, and recent changes, then reporting a supported diagnosis with evidence. This checkout currently contains a Level 01 investigation core and safety primitives. Live platform adapters and end-to-end investigations are not connected yet.

## Hosted demo

Open the [interactive CAUSALMIND demo](https://soham24m.github.io/-IITM-FedEx-Hackathon/) or run it locally with `python3 -m http.server 8765 --directory docs` and visit `http://127.0.0.1:8765/`. The browser model ranks editable evidence and exports JSON or Markdown reports. Its starter records are clearly marked example fixtures, not live telemetry.

## Current scope

- Robust median/MAD anomaly score helper.
- Typed evidence records with source, query, time range, retrieval time, masked content, and SHA-256 hash.
- Allowlisted read-only gateway with audit records and no write method.
- Citation validation and a deterministic no-key diagnostic that returns `undetermined` when evidence is missing.
- Interactive browser UI for evidence input, timeline, dependency paths, candidate ranking, and report download.

## Run

```bash
python3 -m pip install -r requirements.txt
PYTHONPATH=backend python3 -m pytest -q
```

## Limitations

Provider adapters, live detection, orchestration, critic loop, dashboard, Docker platform, scenario injection, and measured evaluation remain unimplemented. The evidence score is not calibrated probability. Read [docs/design.md](docs/design.md), its [PDF version](docs/design.pdf), and [docs/security.md](docs/security.md).

## Example artifacts

- [Sample report](reports/sample_undetermined.md) and [JSON report](reports/sample_undetermined.json) show the safe output when no evidence is available.
- [Reasoning trace](reasoning_traces/sample_undetermined.json) records the local no-evidence decision and reports zero external calls and zero model tokens.
- [Approval package template](approval_packages/template.json) defines a human review record. [Blocked example](approval_packages/sample_blocked.json) shows that no remediation package is produced without a supported diagnosis.

These examples are local fixtures. They are not live telemetry, incident results, or measured evaluation.
