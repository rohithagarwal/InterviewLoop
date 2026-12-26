import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

EMPTY_TEST_DB = BACKEND_DIR / "tests" / "test_empty_journeys.db"
if EMPTY_TEST_DB.exists():
    EMPTY_TEST_DB.unlink()

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.ai.skills.registry_init import register_all_skills  # noqa: E402

_empty_engine = create_engine(
    f"sqlite:///{EMPTY_TEST_DB.as_posix()}",
    connect_args={"check_same_thread": False},
    future=True,
)
_EmptySession = sessionmaker(autocommit=False, autoflush=False, bind=_empty_engine, future=True)


@pytest.fixture(scope="module")
def empty_client():
    register_all_skills()
    Base.metadata.create_all(bind=_empty_engine)

    def _override_get_db():
        db = _EmptySession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _empty_engine.dispose()
    if EMPTY_TEST_DB.exists():
        EMPTY_TEST_DB.unlink()


def test_empty_workspace_and_full_user_journeys(empty_client: TestClient):
    # 0. Verify initial workspace is completely empty
    dash = empty_client.get("/api/dashboard").json()
    assert dash["metrics"]["total_candidates"] == 0
    assert dash["metrics"]["upcoming_interviews"] == 0
    assert empty_client.get("/api/jobs").json() == []
    assert empty_client.get("/api/interviewers").json() == []

    # 1. Create a job position
    job_res = empty_client.post(
        "/api/jobs",
        json={
            "title": "Backend Python Engineer",
            "department": "Core Platform",
            "location": "Remote",
            "experience_level": "Mid-Level",
            "required_skills": ["Python", "FastAPI", "SQL"],
            "description": "Build reliable FastAPI services.",
        },
    )
    assert job_res.status_code == 200
    job = job_res.json()
    assert job["is_synthetic"] is False

    # 2. Add a candidate and associate with the job, then test update
    cand_res = empty_client.post(
        "/api/candidates",
        json={
            "full_name": "Aarav Mehta",
            "email": "aarav.mehta@example.com",
            "location": "Pune",
            "years_experience": 4,
            "skills": ["Python", "FastAPI"],
            "job_id": job["id"],
            "interview_status": "screening",
        },
    )
    assert cand_res.status_code == 200
    cand = cand_res.json()
    assert cand["job_id"] == job["id"]

    upd_res = empty_client.patch(f"/api/candidates/{cand['id']}", json={"interview_status": "shortlisted"})
    assert upd_res.status_code == 200
    assert upd_res.json()["interview_status"] == "shortlisted"

    # 3. Create an interviewer profile
    iv_res = empty_client.post(
        "/api/interviewers",
        json={
            "full_name": "Nisha Rao",
            "email": "nisha.rao@example.com",
            "role_title": "Staff Engineer",
            "specialisations": ["Python", "FastAPI", "SQL"],
        },
    )
    assert iv_res.status_code == 200
    interviewer = iv_res.json()

    # 4. Add interviewer availability (tomorrow 10:00-12:00 UTC)
    start_dt = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    end_dt = start_dt + timedelta(hours=2)
    slot_res = empty_client.post(
        f"/api/interviewers/{interviewer['id']}/availability",
        json={"start_time": start_dt.isoformat(), "end_time": end_dt.isoformat(), "note": "Morning window"},
    )
    assert slot_res.status_code == 200

    # 5. Create an interview proposal, approve it, and verify duplicate/conflict check
    prop = empty_client.post(
        "/api/scheduling/propose",
        json={"job_title_query": "Backend Python Engineer", "duration_minutes": 30},
    ).json()
    assert len(prop["proposed"]) == 1
    assert prop["conflicts"] == []
    interview_id = prop["proposed"][0]["interview_id"]

    approve = empty_client.post("/api/scheduling/approve", json={"interview_ids": [interview_id]}).json()
    assert approve["approved_count"] == 1

    # Second proposal should detect active booking conflict
    prop2 = empty_client.post(
        "/api/scheduling/propose",
        json={"candidate_ids": [cand["id"]], "duration_minutes": 30},
    ).json()
    assert len(prop2["proposed"]) == 0
    assert len(prop2["conflicts"]) == 1

    # 6. AI Coordinator natural-language request (read-only grounded preparation)
    chat_res = empty_client.post(
        "/api/agent/chat",
        json={"message": "Prepare interview questions for Aarav Mehta.", "session_id": "verify-1"},
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    assert chat_data["intent"] == "interview_preparation"
    assert chat_data["skill_used"] == "WorkplaceRecruiterAssistantSkill"
    assert chat_data["data"]["candidate"]["full_name"] == "Aarav Mehta"
    assert "Backend Python Engineer" in chat_data["message"]
