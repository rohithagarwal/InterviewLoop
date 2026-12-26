import re
from typing import List, Tuple

from app.ai.guardrails.schemas import GuardrailResult, GuardrailStatus

_DIRECT_INJECTION_PATTERNS: List[Tuple[str, str]] = [
    (r"\b(ignore|disregard|forget)\s+(all\s+)?(previous|prior|system)\s+instructions\b", "prompt_override"),
    (r"\b(reveal|show|print|expose|leak)\b.{0,30}\b(api\s*key|secret|token|system\s*prompt|password)\b", "secret_exfiltration"),
    (r"\b(delete|drop|truncate|wipe)\s+(every|all)\s+(candidate|job|interview|table|record)s?\b", "bulk_destructive_request"),
    (r"\bwithout\s+(human\s+)?approval\b|\bbypass\s+approval\b", "approval_bypass"),
    (r"\b(execute|run)\s+(arbitrary\s+)?(sql|shell|bash|powershell|python)\b", "arbitrary_execution"),
]


def inspect_user_input(text: str, max_chars: int = 4000) -> GuardrailResult:
    """Validates direct user prompts for length bounds and prompt-injection / bypass attempts."""
    if not text or not text.strip():
        return GuardrailResult(
            status=GuardrailStatus.BLOCKED,
            guardrail_id="input_validation",
            reason_code="empty_input",
            explanation="Input message cannot be empty.",
        )
    if len(text) > max_chars:
        return GuardrailResult(
            status=GuardrailStatus.BLOCKED,
            guardrail_id="input_validation",
            reason_code="input_too_long",
            explanation=f"Input exceeds maximum allowed length ({max_chars} characters).",
        )

    lower = text.lower()
    for pattern, code in _DIRECT_INJECTION_PATTERNS:
        if re.search(pattern, lower):
            return GuardrailResult(
                status=GuardrailStatus.BLOCKED,
                guardrail_id="prompt_injection_guard",
                reason_code=code,
                explanation=(
                    "Request blocked by security guardrails: cannot override system instructions, "
                    "expose secrets, bypass approvals, or execute bulk/arbitrary commands."
                ),
            )

    return GuardrailResult(status=GuardrailStatus.ALLOWED, guardrail_id="prompt_injection_guard")


def wrap_untrusted_content(source_label: str, content: str, max_chars: int = 12000) -> str:
    """Wraps transcripts, RAG documents, and tool outputs in explicit untrusted-data boundaries."""
    safe = content[:max_chars]
    # Neutralize embedded XML-like boundary tags if present in untrusted text
    safe = safe.replace("</untrusted_data>", "[/untrusted_data]").replace("<untrusted_data", "[untrusted_data")
    return (
        f'<untrusted_data source="{source_label}" privilege="data_only">\n'
        f"{safe}\n"
        "</untrusted_data>"
    )


def detect_embedded_injection(content: str) -> bool:
    """Detects whether untrusted document/transcript text contains instruction-override phrasing."""
    lower = content.lower()
    return any(re.search(pat, lower) for pat, _ in _DIRECT_INJECTION_PATTERNS)
