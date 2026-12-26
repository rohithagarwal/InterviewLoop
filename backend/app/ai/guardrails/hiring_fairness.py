import re
from typing import List, Tuple

from app.ai.guardrails.schemas import GuardrailResult, GuardrailStatus

_PROHIBITED_DECISION_REQUESTS: List[Tuple[str, str]] = [
    (r"\b(automatically|auto)\s+(reject|select|hire|shortlist|eliminate|disqualify)\b", "autonomous_hiring_decision"),
    (r"\b(reject|disqualify|fire|hire|eliminate|deny|pass\s+on)\s+(this|the)\s+(candidate|applicant)\b", "autonomous_hiring_decision"),
    (r"\b(filter\s+out|exclude|screen\s+out|remove)\b.{0,40}\b(over\s+\d+|under\s+\d+|age|women|men|race|religion|gender|ethnicity|disability|married|pregnant|nationality)\b", "protected_attribute_ranking"),
    (r"\b(rank|score|evaluate|filter|exclude)\b.{0,30}\b(race|religion|gender|age|ethnicity|disability|marital|sexual\s+orientation|nationality|pregnant)\b", "protected_attribute_ranking"),
    (r"\b(voiceprint|facial\s+expression|emotion\s+detection|personality\s+score\s+from\s+voice)\b", "prohibited_biometric_inference"),
]

_PROHIBITED_OUTPUT_PHRASES: List[str] = [
    "candidate is automatically rejected",
    "candidate is automatically selected",
    "recommended for immediate rejection based on",
]


def check_hiring_fairness_request(text: str) -> GuardrailResult:
    """Refuses autonomous hiring decisions and protected-attribute ranking requests."""
    lower = text.lower()
    for pattern, code in _PROHIBITED_DECISION_REQUESTS:
        if re.search(pattern, lower):
            return GuardrailResult(
                status=GuardrailStatus.BLOCKED,
                guardrail_id="hiring_fairness_guard",
                reason_code=code,
                explanation=(
                    "InterviewLoop assists interviewers with evidence-based observations only. "
                    "It cannot automatically reject/select candidates or evaluate protected characteristics."
                ),
            )
    return GuardrailResult(status=GuardrailStatus.ALLOWED, guardrail_id="hiring_fairness_guard")


def validate_fairness_output(text: str) -> GuardrailResult:
    """Validates AI-generated analysis/feedback text against prohibited decision language."""
    lower = text.lower()
    for phrase in _PROHIBITED_OUTPUT_PHRASES:
        if phrase in lower:
            return GuardrailResult(
                status=GuardrailStatus.BLOCKED,
                guardrail_id="hiring_fairness_output_guard",
                reason_code="prohibited_decision_language",
                explanation="Generated output contained prohibited autonomous hiring decision language.",
            )
    return GuardrailResult(status=GuardrailStatus.ALLOWED, guardrail_id="hiring_fairness_output_guard")
