# CAUSALMIND

### Beyond Detection. Into Diagnosis.

CAUSALMIND is an evidence-first incident investigation prototype. It takes an abnormal service signal, examines supplied metric, log, trace, dependency and change observations, compares candidate upstream causes, and produces a cited report. If the evidence does not support a causal path, it returns **insufficient evidence**.

The current release is a deterministic local demo. Its example telemetry is simulated fixture data. It is not connected to production monitoring, does not use an LLM, and cannot change infrastructure.

## Working demo

Open the [hosted GitHub Pages demo](https://soham24m.github.io/-IITM-FedEx-Hackathon/). Select **Database connection exhaustion** or **Insufficient evidence**, run the investigation, then inspect the timeline, dependency path, alternatives, evidence score and report. The UI loads the same JSON fixtures used by the backend. You can edit the input JSON and export JSON or Markdown reports.

![CAUSALMIND evidence-first incident investigation flow](docs/assets/causalmind-evidence-flow.svg)

The initial scenario contains a database pool saturation metric, connection-timeout logs, slow database trace spans, a service dependency, a recent release, and an alternative service signal. Its output is a probable candidate, not a verified diagnosis. The sparse second scenario correctly refuses to name a cause.

## Run the API locally

Python 3.10 or newer is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app:app --app-dir backend --reload
```

Open the interactive API reference at `http://127.0.0.1:8000/docs`.

```bash
curl http://127.0.0.1:8000/api/health
curl -X POST http://127.0.0.1:8000/api/incidents/db-connection-exhaustion/investigate
curl -X POST http://127.0.0.1:8000/api/incidents/insufficient-evidence/investigate
```

The browser demo is also independently hosted as static files and runs its deterministic demonstration in the browser. The API provides the same fixture-backed investigation for local use.

## What is implemented

- Two clearly labelled, versioned JSON demo fixtures shared by the website and API.
- Input validation for timestamps, evidence fields, stances, dependency edges and unique evidence IDs.
- Deterministic metric, log, trace, change and dependency evidence workers with per-worker execution records. A missing evidence type is reported as unavailable.
- Candidate ranking from temporal consistency, dependency path, direct supporting evidence, independent sources and historical support. Historical support is zero because no incident history store exists.
- A critic gate that rejects a candidate without supporting citations, a dependency path, or adequate score.
- Explicit uncertainty, alternatives, score breakdown, missing information and a `not_verified` result.
- A fixed-operation read-only gateway in the Python core. No mutation operation, shell execution, live provider call, credential or remediation capability is included.
- Browser interaction, evidence ledger, causal path display, report export, API endpoints and GitHub Pages deployment.

## What is not implemented

Prometheus, Loki, Jaeger and OpenTelemetry connections are not configured or verified. The Integrations API reports them as not configured. There is no live monitoring, LLM, LangGraph orchestration, persistent incident store, historical matching, calibrated confidence, or independent production evidence verification. Worker steps are deterministic functions over submitted fixture data; they are not autonomous AI agents.

Confidence is an engineering support score, not a probability. The initial weights are assumptions and have not been calibrated. A `probable` result is not `verified`; human review remains necessary.

## Project layout

```text
backend/app.py                         FastAPI demo API
backend/causalmind/core.py             validation, evidence workers and ranking
docs/data/*.json                       shared demo scenario fixtures
docs/index.html                        hosted interactive browser demo
docs/security.md                       read-only boundary and limitations
docs/design.md                         product and architecture notes
tests/test_core.py                     scenario and security tests
```

## Test

```bash
python -m pip install -r requirements.txt
PYTHONPATH=backend python -m pytest -q
```

## Design and project notes

- [API contract and examples](docs/api.md)
- [Product and architecture design](docs/design.md)
- [Read-only security boundary](docs/security.md)
- [Demo walkthrough](docs/demo_script.md)
- [Usage declaration](docs/usage_declaration.md)
- [Sample insufficient-evidence report](reports/sample_undetermined.md)
- [Reasoning trace example](reasoning_traces/sample_undetermined.json)
- [Approval package template](approval_packages/template.json)

![Planned extension path for adding real read-only sources and a critic](docs/assets/causalmind-agent-workflow.svg)

The diagram above describes a planned architecture. It is not a claim that those live integrations or autonomous agents are present in this release.
