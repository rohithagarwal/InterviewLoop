# AI Safety Overview

- **Concept:** Layered runtime checks ensuring AI assists human recruiters without taking autonomous high-stakes actions.
- **Why InterviewLoop Needs It:** Recruitment workflows involve candidate PII, interview transcripts, and consequential scheduling/hiring steps.
- **Implementation:** `GuardrailPipeline` ([`backend/app/guardrails/pipeline.py`](../../backend/app/guardrails/pipeline.py)) returns structured `GuardrailResult` (`allowed`, `blocked`, `requires_approval`, `requires_clarification`, `degraded`).
- **Enforcement Point:** Executed at the entry and exit of `InterviewLoopAgent.handle_message()`, in `LLMService`, in `FullMCPToolbox`, and in `routes.py` / `meeting_routes.py`.
- **Tests:** `backend/tests/test_guardrails_adversarial.py`.
