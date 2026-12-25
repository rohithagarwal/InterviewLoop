# Hiring Fairness & Non-Discrimination

- **Concept:** Ensuring AI never autonomously rejects/selects candidates or evaluates protected characteristics.
- **Implementation:** [`backend/app/guardrails/hiring_fairness.py`](../../backend/app/guardrails/hiring_fairness.py) (`check_hiring_fairness_request`, `validate_fairness_output`).
- **Enforcement Points:** `GuardrailPipeline.check_agent_input()`, `GuardrailPipeline.check_agent_output()`, `InterviewAnalysisService.analyze()`.
- **Tests:** `test_hiring_fairness_autonomous_rejection_blocked`.
