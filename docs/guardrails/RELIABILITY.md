# Reliability & Rate Limits

- **Concept:** Protecting the backend and LLM quota from uncontrolled loops, timeouts, and burst traffic.
- **Implementation:** [`backend/app/guardrails/rate_limits.py`](../../backend/app/guardrails/rate_limits.py) (`SlidingWindowRateLimiter`, `agent_rate_limiter`, `llm_rate_limiter`) and [`backend/app/workflows/orchestrator.py`](../../backend/app/workflows/orchestrator.py) (`MAX_STEPS=8`, `TIMEOUT_SECONDS=15.0`).
- **Fallback Transparency:** `IntentDetector` tags fallbacks as `deterministic_fallback (<error_code>)` and records `llm_fallback` in `GuardrailAuditLog`.
- **Tests:** `test_rate_limiter_enforced`, `test_07_llm_unavailable_and_malformed_handling`.
