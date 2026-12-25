from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, JSON, String, Text

from app.core.database import Base


class GuardrailAuditLog(Base):
    __tablename__ = "guardrail_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    correlation_id = Column(String(64), nullable=False, index=True)
    session_id = Column(String(120), default="default", index=True)
    actor = Column(String(80), default="recruiter")
    event_type = Column(String(80), nullable=False, index=True)
    guardrail_id = Column(String(80), nullable=False, index=True)
    outcome = Column(String(40), nullable=False)  # allowed | blocked | requires_approval | requires_clarification | degraded
    reason_code = Column(String(80), default="")
    entity_ref = Column(String(120), default="")
    details = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    action_type = Column(String(80), nullable=False, index=True)
    requested_operation = Column(String(160), nullable=False)
    requesting_user = Column(String(120), default="recruiter")
    entity_type = Column(String(60), nullable=False)
    entity_id = Column(Integer, nullable=False, index=True)
    operation_hash = Column(String(64), nullable=False, index=True)
    parameters = Column(JSON, default=dict)
    status = Column(String(40), default="pending", index=True)  # pending | approved | rejected | expired | cancelled | executed | failed
    approver = Column(String(120), default="")
    execution_result = Column(JSON, default=dict)
    audit_ref = Column(String(64), default="")
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
