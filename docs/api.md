# Demo API

Start locally with `uvicorn app:app --app-dir backend --reload`. The OpenAPI UI is at `/docs`.

## Routes

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Reports fixture mode and zero connected providers |
| `GET` | `/api/incidents` | Lists checked-in demo fixtures |
| `GET` | `/api/incidents/{fixture_name}` | Returns the raw fixture evidence |
| `POST` | `/api/incidents/{fixture_name}/investigate` | Runs deterministic investigation over a fixture |
| `POST` | `/api/investigations` | Runs against a caller supplied evidence bundle |
| `GET` | `/api/integrations` | Lists integrations as not configured |

Fixture names are `db-connection-exhaustion` and `insufficient-evidence`. A diagnosis response includes status, candidate ranking, citations, causal path, score components, worker trace, missing information and audit mode. A `422` response indicates malformed input; unknown fixture names return `404`.

`POST /api/investigations` accepts:

```json
{
  "mode": "supplied-bundle",
  "incident_id": "INC-123",
  "signal": {"component": "payment-api", "observed_at": "2026-12-22T10:10:00Z", "summary": "Latency increased"},
  "evidence": [{
    "id": "ev-1", "type": "metric", "source": "local-fixture", "component": "orders-db",
    "observed_at": "2026-12-22T10:04:00Z", "finding": "Pool reached 98% utilization",
    "stance": "supports", "severity": 90, "direct": true
  }],
  "dependencies": [{"from": "orders-db", "to": "payment-api"}]
}
```

Evidence `type` can be `metric`, `log`, `trace`, `change`, `dependency` or `history`. Stance is `supports`, `contradicts`, `neutral` or `insufficient`. These fields are validated; they do not establish that the source is genuine. In this release, all observations are demo or caller-supplied data and no provider is queried.

## Read-only boundary

The investigation endpoint only validates and ranks supplied observations. It does not expose a provider write API, remediation action or arbitrary command execution. The standalone `ReadOnlyGateway` has a fixed list of read operations and rejects every other operation before provider access.
