# Prompts and configuration

This prototype does not call an LLM and has no prompts, model provider, model version, sampling seed, or token usage. The deterministic no-key diagnostic is in `backend/causalmind/core.py`. A future LLM integration must version prompts, use environment-based provider configuration, bound time/tokens/tool calls, and treat telemetry as untrusted data.
