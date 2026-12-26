import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

MENTOR_DB = BACKEND_DIR / "tests" / "test_mentor_demo.db"
if MENTOR_DB.exists():
    MENTOR_DB.unlink()

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.ai.skills.registry_init import register_all_skills  # noqa: E402

_m_engine = create_engine(f"sqlite:///{MENTOR_DB.as_posix()}", connect_args={"check_same_thread": False}, future=True)
_MSession = sessionmaker(autocommit=False, autoflush=False, bind=_m_engine, future=True)


@pytest.fixture(scope="module")
def mentor_client():
    register_all_skills()
    Base.metadata.create_all(bind=_m_engine)

    def _override_get_db():
        db = _MSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _m_engine.dispose()
    if MENTOR_DB.exists():
        MENTOR_DB.unlink()


def test_demo_seed_idempotency_and_status(mentor_client: TestClient):
    s1 = mentor_client.post("/api/demo/seed").json()
    assert s1["seeded"] is True

    # Running seed again must be idempotent (no duplicates)
    s2 = mentor_client.post("/api/demo/seed").json()
    assert s2["seeded"] is False
    assert s2["already_populated"] is True

    st = mentor_client.get("/api/demo/status").json()
    assert st["has_synthetic_data"] is True
    assert st["counts"]["jobs"] == 5
    assert st["counts"]["candidates"] == 12
    assert st["counts"]["interviewers"] == 6
    assert st["counts"]["availability_slots"] == 24
    assert st["counts"]["interviews"] == 6
    assert st["counts"]["reference_documents"] == 3


def test_workflow_1_candidate_discovery_and_context_followup(mentor_client: TestClient):
    r1 = mentor_client.post(
        "/api/agent/chat",
        json={"message": "Show me all open positions.", "session_id": "mentor-seq"},
    ).json()
    assert r1["intent"] == "job_management"
    assert len(r1["data"]["items"]) == 5

    # Follow-up resolving "the second job" (Frontend Engineer)
    r2 = mentor_client.post(
        "/api/agent/chat",
        json={"message": "Find candidates for the second one.", "session_id": "mentor-seq"},
    ).json()
    assert r2["intent"] == "candidate_management"
    assert "Frontend Engineer" in r2["message"]

    # Explicit candidate discovery for Backend Developer
    r3 = mentor_client.post(
        "/api/agent/chat",
        json={"message": "Find suitable candidates for the Backend Developer position.", "session_id": "mentor-seq"},
    ).json()
    assert "Rahul Sharma" in r3["message"]
    assert "Matched" in r3["message"]


def test_workflow_2_scheduling_with_approval(mentor_client: TestClient):
    r = mentor_client.post(
        "/api/agent/chat",
        json={"message": "Schedule a technical interview for Rahul for the Backend Developer role.", "session_id": "mentor-sched"},
    ).json()
    assert r["intent"] == "interview_scheduling"
    assert r["status"] == "waiting_for_approval"
    assert len(r["data"]["proposed"]) == 1
    iv_id = r["data"]["proposed"][0]["interview_id"]

    app_res = mentor_client.post("/api/scheduling/approve", json={"interview_ids": [iv_id]}).json()
    assert app_res["approved_count"] == 1


def test_workflow_3_research_agent_rag_pipeline(mentor_client: TestClient):
    r = mentor_client.post(
        "/api/agent/chat",
        json={"message": "Prepare a complete interview guide for Backend Developer.", "session_id": "mentor-rag"},
    ).json()
    assert r["intent"] == "interview_preparation"
    assert r["data"]["research_stages"]["researcher_hits"] >= 1
    assert "Backend Developer Technical Assessment Guide" in r["data"]["research_stages"]["sources"]

    runs = mentor_client.get("/api/research/executions").json()
    assert len(runs) >= 1
    assert runs[0]["execution_status"] == "completed"


def test_workflow_5_interview_summarization_and_traces(mentor_client: TestClient):
    r = mentor_client.post(
        "/api/agent/chat",
        json={"message": "Summarize the interview for Rahul.", "session_id": "mentor-sum"},
    ).json()
    assert r["intent"] == "interview_summarization"
    assert "Rahul Sharma" in r["message"]

    traces = mentor_client.get("/api/agent/traces?session_id=mentor-sum").json()
    assert len(traces) >= 1
    assert len(traces[0]["execution_trace"]) >= 5


def test_demo_reset(mentor_client: TestClient):
    res = mentor_client.post("/api/demo/reset").json()
    assert res["reset"] is True
    st = mentor_client.get("/api/demo/status").json()
    assert st["has_synthetic_data"] is False
    assert st["counts"]["jobs"] == 0
    assert st["counts"]["candidates"] == 0
