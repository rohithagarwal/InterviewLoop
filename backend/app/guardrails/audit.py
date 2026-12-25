from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.guardrail import GuardrailAuditLog


def record_guardrail_event(
    db: Session,
    correlation_id: str,
    event_type: str,
    guardrail_id: str,
    outcome: str,
    reason_code: str = "",
    session_id: str = "default",
    actor: str = "recruiter",
    entity_ref: str = "",
    details: Optional[Dict[str, Any]] = None,
) -> GuardrailAuditLog:
    """Appends an immutable guardrail audit record (never logs secrets or full transcripts)."""
    safe_details = {
        k: v
        for k, v in (details or {}).items()
        if k.lower() not in {"api_key", "token", "secret", "password", "raw_text", "transcript"}
    }
    row = GuardrailAuditLog(
        correlation_id=correlation_id,
        session_id=session_id,
        actor=actor,
        event_type=event_type,
        guardrail_id=guardrail_id,
        outcome=outcome,
        reason_code=reason_code,
        entity_ref=entity_ref,
        details=safe_details,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
