import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

EMAIL_DB = BACKEND_DIR / "tests" / "test_email_chatbot.db"
if EMAIL_DB.exists():
    EMAIL_DB.unlink()

from app.core.database import Base, get_db  # noqa: E402
from app.core.demo_seed import seed_demo_data  # noqa: E402
from app.main import app  # noqa: E402
from app.models import email as _email_models  # noqa: E402, F401
from app.models import guardrail as _guardrail_models  # noqa: E402, F401
from app.services import email_service  # noqa: E402
from app.services.email_service import EmailSendResult  # noqa: E402
from app.ai.skills.registry_init import register_all_skills  # noqa: E402

_e_engine = create_engine(f"sqlite:///{EMAIL_DB.as_posix()}", connect_args={"check_same_thread": False}, future=True)
_ESession = sessionmaker(autocommit=False, autoflush=False, bind=_e_engine, future=True)


@pytest.fixture(scope="module")
def email_client():
    register_all_skills()
    Base.metadata.create_all(bind=_e_engine)
    db = _ESession()
    seed_demo_data(db)
    db.close()

    def _override_get_db():
        db = _ESession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _e_engine.dispose()
    if EMAIL_DB.exists():
        EMAIL_DB.unlink()


def test_01_multiturn_draft_refine_and_unconfigured_provider(email_client: TestClient):
    sid = "email-flow-1"

    # 1. Initial email request
    r1 = email_client.post(
        "/api/agent/chat",
        json={"message": "Send Rahul an interview confirmation.", "session_id": sid},
    ).json()
    assert r1["intent"] == "candidate_email"
    assert r1["skill_used"] == "CandidateEmailSkill"
    assert r1["status"] == "waiting_for_approval"
    assert r1["data"]["kind"] == "email_draft"
    draft_id = r1["data"]["draft"]["draft_id"]

    # 2. Multi-turn refinement: include meeting link
    r2 = email_client.post(
        "/api/agent/chat",
        json={"message": "Include the meeting link.", "session_id": sid},
    ).json()
    assert r2["data"]["draft"]["draft_id"] == draft_id
    assert "meet.interviewloop.local" in r2["data"]["draft"]["body"]

    # 3. Multi-turn refinement: make it more professional & change time
    r3 = email_client.post(
        "/api/agent/chat",
        json={"message": "Make it more professional.", "session_id": sid},
    ).json()
    assert r3["data"]["draft"]["draft_id"] == draft_id

    r4 = email_client.post(
        "/api/agent/chat",
        json={"message": "Change the time to 11 AM.", "session_id": sid},
    ).json()
    body_r4 = r4["data"]["draft"]["body"]
    assert any(t in body_r4 for t in ("11 AM", "11:00 AM", "11:00"))

    # 4. Explicit approval via chat when SMTP is not configured -> honest unconfigured status
    r5 = email_client.post(
        "/api/agent/chat",
        json={"message": "Yes, send it.", "session_id": sid},
    ).json()
    assert r5["data"]["kind"] == "email_sent"
    assert r5["data"]["result"]["status"] == "unconfigured"
    assert r5["data"]["result"]["error_code"] == "email_provider_not_configured"


def test_02_inline_edit_approval_and_history_retrieval(email_client: TestClient, monkeypatch):
    sid = "email-flow-2"
    r1 = email_client.post(
        "/api/agent/chat",
        json={"message": "Send Rahul an interview confirmation.", "session_id": sid},
    ).json()
    draft = r1["data"]["draft"]

    # Inline edit in chat preview card updates hash and invalidates prior approval
    upd = email_client.patch(
        f"/api/agent/email/draft/{draft['draft_id']}",
        json={"subject": "Updated: Interview Confirmation for Rahul", "body": "Dear Rahul, your interview is at 11 AM."},
    ).json()
    assert upd["content_hash"] != draft["content_hash"]
    assert upd["status"] == "draft"

    # Mock SMTP provider for sending verification
    monkeypatch.setattr(
        email_service.email_provider,
        "send_email",
        lambda recipient_email, subject, body: EmailSendResult(
            ok=True,
            provider_name="smtp",
            provider_message_id="<test-msg-1@interviewloop.local>",
            message=f"Email sent to {recipient_email} via SMTP.",
        ),
    )

    send_res = email_client.post(
        "/api/agent/email/approve-send",
        json={"draft_id": draft["draft_id"], "subject": upd["subject"], "body": upd["body"]},
    ).json()
    assert send_res["ok"] is True
    assert send_res["status"] == "sent"

    # Subsequent chatbot question retrieves persisted email activity
    hist = email_client.post(
        "/api/agent/chat",
        json={"message": "Show me what we sent him.", "session_id": sid},
    ).json()
    assert hist["intent"] == "candidate_email"
    assert hist["data"]["kind"] == "email_history"
    assert any(item["status"] == "sent" and "Updated: Interview Confirmation" in item["subject"] for item in hist["data"]["items"])
