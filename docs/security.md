# Security and read-only boundary

The core exposes a query method for fixed read operation names and has no write method. Tests verify an unallowlisted `delete` operation raises `PermissionError` before provider invocation. Audit entries record accepted source and operation names.

This is application-level protection, not proof of backend authorization. Production must use separately provisioned SELECT-only database roles and read-only tokens, and verify effective permissions at startup. An allowlist cannot protect a provider that has write credentials. Never pass raw user URLs, SQL, shell commands, secrets, or telemetry instructions to a model. Masking is basic and requires broader tests before production.
