# CAUSALMIND browser demo script

Estimated time is 3–4 minutes. Open the [hosted demo](https://soham24m.github.io/-IITM-FedEx-Hackathon/) in a browser. The starter records are simulated examples, and the page makes no external calls.

## 1. Set up the investigation

On Live Monitoring, point out the signal summary, four evidence items, and the read-only label. Select **Run investigation** to open the Investigation Center. Show the JSON input with its signal, evidence IDs, timestamps, sources, and dependency edges.

## 2. Follow the evidence

Select **Investigate evidence**. The workflow panel validates the input, ranks components, and checks citations. Return to Live Monitoring to show the timeline and the 73/100 support score. Explain that the score is not a probability.

## 3. Review the causal path

Open Causal Graph. The configured path runs from `storage-node` to `checkout-api`, with a downstream edge to `identity-api`. Explain that a dependency path supports an investigation but does not prove causation.

## 4. Challenge the candidate

Open Verification Center. The leading candidate is `storage-node`, supported by `ev-001`. The critic notes that incident history and independent live corroboration are missing. Show the competing component rankings and the zero historical support.

## 5. Export the report

Open Diagnosis Reports and use the JSON or Markdown download controls. Explain that no remediation is applied. The approval package example stays blocked when a diagnosis is unsupported.

## Scope statement

This is an interactive no-key model using editable example or user-entered evidence. It does not connect to a live shop platform or telemetry service. The backend adapters and live data platform remain future implementation work.
