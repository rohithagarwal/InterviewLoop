import hashlib
from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.core.database import Base


def compute_email_content_hash(recipient_email: str, subject: str, body: str) -> str:
    raw = f"{recipient_email.strip().lower()}||{subject.strip()}||{body.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class EmailMessage(Base):
    __tablename__ = "email_messages"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="SET NULL"), nullable=True)
    session_id = Column(String(120), default="default", index=True)
    recipient_email = Column(String(180), nullable=False)
    recipient_name = Column(String(150), nullable=False)
    subject = Column(String(300), nullable=False)
    body = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False)
    status = Column(String(40), default="draft", index=True)  # draft | approved | sent | failed | unconfigured | discarded
    approval_id = Column(Integer, nullable=True)
    provider_name = Column(String(60), default="smtp")
    provider_message_id = Column(String(160), default="")
    error_message = Column(Text, default="")
    sent_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
