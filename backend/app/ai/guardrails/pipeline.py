from app.ai.guardrails.approval import approval_service
from app.ai.guardrails.audit import record_guardrail_event
from app.ai.guardrails.hiring_fairness import check_hiring_fairness_request, validate_fairness_output
from app.ai.guardrails.prompt_injection import detect_embedded_injection, inspect_user_input, wrap_untrusted_content
from app.ai.guardrails.rate_limits import agent_rate_limiter, llm_rate_limiter
from app.ai.guardrails.schemas import GuardrailResult, GuardrailStatus


class GuardrailPipeline:
    """Centralized pre-execution and post-execution guardrail pipeline."""

    def check_agent_input(self, message: str, session_id: str) -> GuardrailResult:
        rate_res = agent_rate_limiter.check(session_id)
        if not rate_res.is_allowed:
            return rate_res

        inj_res = inspect_user_input(message)
        if not inj_res.is_allowed:
            return inj_res

        fair_res = check_hiring_fairness_request(message)
        if not fair_res.is_allowed:
            return fair_res

        return GuardrailResult(status=GuardrailStatus.ALLOWED, guardrail_id="guardrail_pipeline")

    def check_agent_output(self, text: str) -> GuardrailResult:
        return validate_fairness_output(text)


guardrail_pipeline = GuardrailPipeline()

__all__ = [
    "GuardrailResult",
    "GuardrailStatus",
    "approval_service",
    "detect_embedded_injection",
    "guardrail_pipeline",
    "llm_rate_limiter",
    "record_guardrail_event",
    "wrap_untrusted_content",
]
