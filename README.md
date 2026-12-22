# CAUSALMIND

### Evidence-first root-cause investigation for data platforms

CAUSALMIND helps an on-call engineer move from an abnormal signal to an evidence-backed explanation. Give it a signal, timestamped telemetry evidence, and service dependency edges. The current no-key model checks which evidence came first, whether a dependency path reaches the affected component, how direct the evidence is, and whether independent sources agree. It returns a cited upstream candidate or says **undetermined** when support is weak.

The investigator is designed to be read-only. It does not change services or apply remediation. Evidence scores are support scores, not calibrated probabilities.

![CAUSALMIND takes a signal through evidence collection and causal ranking to a cited candidate or an undetermined result](docs/assets/causalmind-evidence-flow.svg)

## Try the working demo

Open the [hosted interactive demo](https://soham24m.github.io/-IITM-FedEx-Hackathon/). It runs in the browser with no API key and no external calls. Visitors can edit a signal, evidence records, timestamps, and dependency edges, then inspect the investigation timeline, candidate ranking, and evidence citations. Reports download as JSON or Markdown.

The preloaded records are labeled simulated examples. The demo shows the investigation logic and interface. Live Prometheus, Loki, Jaeger, database, and source-control connectors are not yet connected.

## What is implemented

- A browser-based investigation demo with monitoring, investigation, causal graph, verification, and report views.
- A deterministic ranking model that weighs temporal order, dependency paths, direct evidence, independent source count, and historical support. Historical support is zero because no incident store is connected.
- Candidate claims linked to submitted evidence IDs, with an undetermined result when the evidence cannot support an upstream path.
- A Python evidence core with basic token and email masking, content hashes, citation validation, a median/MAD anomaly-score helper, and a fixed-operation read-only gateway.
- GitHub Pages publishing through GitHub Actions.

## Agentic workflow direction

The target architecture uses a Sentinel to detect a signal, a Planner to choose read-only evidence workers, a hypothesis builder to test possible causes, and a Critic that looks for contradictions or asks for more evidence. The workflow ends with a cited diagnosis or an undetermined result. The live multi-agent orchestration and telemetry workers shown below are planned. The current browser demo uses deterministic local rules.

![Planned CAUSALMIND agent workflow with read-only evidence workers and a critic loop](docs/assets/causalmind-agent-workflow.svg)

## Run locally

```bash
python3 -m http.server 8765 --directory docs
```

Then open `http://127.0.0.1:8765/` and select **Run investigation**. No build step or API key is required.

To run the Python core tests:

```bash
python3 -m pip install -r requirements.txt
PYTHONPATH=backend python3 -m pytest -q
```

## Reports and project notes

- [Design overview](docs/design.md) and [PDF](docs/design.pdf)
- [Security boundary](docs/security.md)
- [Usage declaration](docs/usage_declaration.md)
- [Demo walkthrough](docs/demo_script.md)
- [Sample diagnosis report](reports/sample_undetermined.md)
- [Reasoning trace](reasoning_traces/sample_undetermined.json)
- [Approval package template](approval_packages/template.json)

## Current limits

This is a prototype, not a live RCA service. The Docker shop platform, authenticated telemetry connectors, LangGraph workflow, LLM planner and critic, persistent audit store, and measured scenario evaluation are not implemented. The included web demo uses editable fixture data and a local deterministic model. See the security document before connecting any provider.
