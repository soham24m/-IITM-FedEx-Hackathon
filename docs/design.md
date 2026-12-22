# CAUSALMIND product and architecture

CAUSALMIND is intended to help an infrastructure engineer investigate abnormal behavior, examine evidence and understand a supported root-cause hypothesis. The product boundary is read-only. It should state uncertainty when retrieved evidence is not enough.

## Implemented vertical slice

```text
checked-in evidence fixture -> schema and timestamp validation -> typed evidence workers
 -> ranked upstream candidates -> critic gate -> cited report and execution trace
```

`docs/data/` contains two shared fixtures: a database connection-exhaustion investigation and a sparse signal that should remain undetermined. `backend/causalmind/core.py` validates their structure and timestamps, groups evidence by type, checks dependency paths, ranks upstream candidates and returns evidence IDs, alternatives and reasons. `backend/app.py` exposes the workflow through FastAPI. The Pages client loads the same JSON fixture files and runs its browser demonstration locally.

The metric, log, trace, change and dependency workers are deterministic classification and validation steps. They are not independent LLM agents or live telemetry connectors. An absent evidence type is marked unavailable. The critic rejects an unsupported candidate; the report generator emits a `not_verified` result even when the support score is high.

## Confidence model

The support score uses the initial weights from the project brief:

`C = 0.25T + 0.20D + 0.20E + 0.20I + 0.15H`

- `T`: whether supporting evidence predates or coincides with the symptom.
- `D`: whether a declared dependency path reaches the affected component.
- `E`: severity-weighted direct supporting evidence.
- `I`: count of independent supporting sources, capped at two.
- `H`: historical match. It is zero because no history store is connected.

Contradictory observations penalize the candidate. A candidate must have supporting evidence and a dependency path. The weights and score are uncalibrated engineering assumptions, not probabilities. A candidate with a score is not thereby verified.

## Security design

The core `ReadOnlyGateway` accepts only fixed query operation names. It has no write method and refuses unsupported operation names before calling a provider. No provider or infrastructure credentials are configured in this release. The demo API analyzes only fixture or caller-submitted evidence; its audit output reports zero external calls and zero infrastructure mutations.

This is not a production security certification. The API has no authentication, rate limit, persistent audit store or real provider permission checks. Do not expose it as a multi-tenant production service or submit sensitive telemetry. See [security.md](security.md).

## Next engineering stages

1. Implement authenticated read-only Prometheus, Loki and Jaeger adapters with timeouts, connectivity checks and provider-side least privilege.
2. Add source provenance, robust secret/PII handling and persistent tamper-evident audit records.
3. Implement connector-backed investigations and evaluate ranking against labelled incidents.
4. Add a stateful orchestration layer only where each worker has a tested contract and observable output.
5. Expand the UI to show real provider state, filters and a graph interaction backed by the returned investigation.
