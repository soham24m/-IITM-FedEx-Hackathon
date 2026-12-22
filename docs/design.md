# Design

The core separates collection from reasoning. A provider can be invoked only through `ReadOnlyGateway.query`, which accepts a source and fixed operation name. Returned content is wrapped as evidence with source, query, time range, retrieval time, masked content, and SHA-256 digest. Diagnostic output references evidence IDs and is rejected if a cited ID is absent.

```text
signal -> allowlisted providers -> masked evidence -> candidate diagnosis -> citation validation
```

The no-key path uses deterministic rules and returns `undetermined` without relevant evidence. Its score is a support indicator, not a probability. The prototype does not yet provide end-to-end live telemetry or causal validation.

A deployment should add authenticated Prometheus, Loki, Jaeger, SQL metadata, and source-control read adapters behind this gateway. Add temporal dependency analysis, critic loop, persistence, and UI after adapter permissions are tested. The investigator must not share credentials or network access with fault-injection controls.


## Browser demo

`docs/index.html` is a static, no-key demo that runs in the visitor browser. Visitors can edit the signal, evidence records, and dependency edges. The ranking uses temporal ordering, dependency path, direct evidence, independent source count, and a zero history score. A candidate is only returned if an upstream dependency path exists. Every reported candidate includes the submitted evidence IDs. The starter data is marked simulated. No external service is called, and user-entered data stays in the browser.

The browser interface has five views: monitoring, investigation, causal graph, verification, and reports. It is a static GitHub Pages app. The separate Python core contains the evidence model and gateway boundary. No live connector currently joins the browser app to external systems.
