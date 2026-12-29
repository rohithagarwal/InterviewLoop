import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend/ is on sys.path and use an isolated test SQLite DB
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

TEST_DB = BACKEND_DIR / "tests" / "test_interviewloop.db"
if TEST_DB.exists():
    TEST_DB.unlink()

from app.main import app  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.core.seed import seed_database  # noqa: E402
from app.ai.skills.registry_init import register_all_skills  # noqa: E402

_il_engine = create_engine(
    f"sqlite:///{TEST_DB.as_posix()}",
    connect_args={"check_same_thread": False},
    future=True,
)
_ILSession = sessionmaker(autocommit=False, autoflush=False, bind=_il_engine, future=True)


@pytest.fixture(scope="module")
def client():
    register_all_skills()
    Base.metadata.create_all(bind=_il_engine)
    db = _ILSession()
    seed_database(db)
    db.close()

    def _override_get_db():
        db = _ILSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _il_engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()


def test_health_and_seed_data(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    cands = client.get("/api/candidates").json()
    assert len(cands) == 10
    assert any(c["full_name"] == "Rahul Sharma" for c in cands)

    interviewers = client.get("/api/interviewers").json()
    assert len(interviewers) == 3


def test_scheduling_proposal_approval_and_duplicate_prevention(client: TestClient):
    # Propose first-round interviews for shortlisted Python candidates
    prop = client.post(
        "/api/scheduling/propose",
        json={"job_title_query": "Python", "duration_minutes": 30},
    ).json()
    assert len(prop["proposed"]) >= 1
    proposed_ids = [p["interview_id"] for p in prop["proposed"]]

    # Attempting to propose again immediately should prevent duplicate bookings
    prop_again = client.post(
        "/api/scheduling/propose",
        json={"job_title_query": "Python", "duration_minutes": 30},
    ).json()
    assert len(prop_again["proposed"]) == 0
    assert len(prop_again["conflicts"]) >= 1

    # Approve proposed bookings
    app_res = client.post("/api/scheduling/approve", json={"interview_ids": proposed_ids}).json()
    assert app_res["approved_count"] == len(proposed_ids)


def test_rescheduling_single_interview(client: TestClient):
    interviews = client.get("/api/interviews").json()
    rahul_iv = next(iv for iv in interviews if iv["candidate_name"] == "Rahul Sharma")
    res = client.post(
        "/api/scheduling/reschedule",
        json={"interview_id": rahul_iv["id"], "preferred_day": "tuesday"},
    ).json()
    assert res["rescheduled"] is True
    assert res["status"] == "pending_approval"


def test_interview_preparation_grounded_guide(client: TestClient):
    cands = client.get("/api/candidates").json()
    rahul = next(c for c in cands if c["full_name"] == "Rahul Sharma")
    res = client.post(
        "/api/preparation/generate",
        json={"candidate_id": rahul["id"], "duration_minutes": 45},
    ).json()
    assert res["status"] == "completed"
    guide = res["guide"]
    assert guide["duration_minutes"] == 45
    assert len(guide["technical_questions"]) >= 1
    assert len(guide["sources"]) >= 1
    assert "planner" in guide["research_trace"]


def test_transcript_summarisation_and_feedback_editing(client: TestClient):
    interviews = client.get("/api/interviews").json()
    target = next(iv for iv in interviews if iv["candidate_name"] == "Divya Bansal")

    tr_res = client.post(
        "/api/intelligence/transcripts",
        json={
            "interview_id": target["id"],
            "raw_text": (
                "Interviewer: Explain React reconciliation.\n"
                "Candidate: React uses a virtual DOM diffing algorithm with keys to update only changed nodes."
            ),
            "consent_recorded": True,
        },
    )
    assert tr_res.status_code == 200

    sum_res = client.post(f"/api/intelligence/summarise/{target['id']}").json()
    assert sum_res["status"] == "completed"
    assert sum_res["feedback_draft"]["status"] == "draft"
    criteria = sum_res["feedback_draft"]["evaluation_criteria"]
    assert 4 <= len(criteria) <= 5
    assert all(0 <= c["score"] <= 10 for c in criteria)
    assert len(sum_res["feedback_draft"]["improvement_suggestions"]) >= 1

    criteria[0]["score"] = 9.0
    fb_res = client.patch(
        f"/api/intelligence/feedback/{target['id']}",
        json={
            "technical_feedback": "Clear explanation of virtual DOM.",
            "evaluation_criteria": criteria,
            "improvement_suggestions": ["Practice fiber scheduling internals."],
            "status": "finalised",
            "reviewed_by": "Meera",
        },
    ).json()
    assert fb_res["status"] == "finalised"
    intel = client.get(f"/api/intelligence/interviews/{target['id']}").json()
    assert intel["feedback"]["evaluation_criteria"][0]["score"] == 9.0
    assert intel["feedback"]["improvement_suggestions"] == ["Practice fiber scheduling internals."]


def test_integrity_events_and_report(client: TestClient):
    interviews = client.get("/api/interviews").json()
    iv_id = interviews[0]["id"]

    ev1 = client.post(
        "/api/integrity/events",
        json={
            "interview_id": iv_id,
            "event_type": "consent_granted",
            "severity": "info",
            "details": {"note": "Consent ok"},
            "consent_acknowledged": True,
        },
    )
    assert ev1.status_code == 200

    ev2 = client.post(
        "/api/integrity/events",
        json={
            "interview_id": iv_id,
            "event_type": "fullscreen_exited",
            "severity": "warning",
            "details": {"note": "Exited fullscreen"},
            "consent_acknowledged": True,
        },
    )
    assert ev2.status_code == 200

    rep = client.get(f"/api/integrity/report/{iv_id}").json()
    assert rep["consent_recorded"] is True
    assert rep["fullscreen_exits"] >= 1
    assert "human review" in rep["disclaimer"].lower()


def test_agent_conversational_context_and_skills(client: TestClient):
    r1 = client.post(
        "/api/agent/chat",
        json={"message": "Prepare interview questions for Rahul Sharma.", "session_id": "ctx-test"},
    ).json()
    assert r1["intent"] == "interview_preparation"
    assert r1["skill_used"] == "WorkplaceRecruiterAssistantSkill"
    assert r1["context"]["candidate_name"] == "Rahul Sharma"

    # Follow-up using pronoun "his"
    r2 = client.post(
        "/api/agent/chat",
        json={"message": "Give me details about him.", "session_id": "ctx-test"},
    ).json()
    assert r2["intent"] == "candidate_management"
    assert "Rahul Sharma" in r2["message"]
