import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

PHASE2_DB = BACKEND_DIR / "tests" / "test_phase2_runtime.db"
if PHASE2_DB.exists():
    PHASE2_DB.unlink()

from app.ai.intent.intent import DetectedIntent, IntentType  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.mcp.server import ListJobsInput, read_only_mcp  # noqa: E402
from app.security.permissions import Role  # noqa: E402
from app.ai.providers.llm_service import GeminiLLMProvider, LLMProvider, LLMResult, llm_service  # noqa: E402
from app.ai.skills.base import skill_executor, skill_selector  # noqa: E402
from app.ai.skills.registry_init import register_all_skills  # noqa: E402

_p2_engine = create_engine(f"sqlite:///{PHASE2_DB.as_posix()}", connect_args={"check_same_thread": False}, future=True)
_P2Session = sessionmaker(autocommit=False, autoflush=False, bind=_p2_engine, future=True)


class MockMalformedLLMProvider(LLMProvider):
    name = "mock-malformed"

    @property
    def is_available(self) -> bool:
        return True

    def generate_structured(self, prompt, response_schema, system_instruction="", timeout_seconds=15.0):
        return LLMResult(
            ok=False,
            error_code="malformed_response",
            error_message="LLM returned malformed JSON.",
            provider=self.name,
        )

    def generate_text(self, prompt, system_instruction="", timeout_seconds=15.0):
        return LLMResult(
            ok=False,
            error_code="malformed_response",
            error_message="LLM returned malformed JSON.",
            provider=self.name,
        )


@pytest.fixture(scope="module")
def phase2_client():
    register_all_skills()
    Base.metadata.create_all(bind=_p2_engine)

    def _override_get_db():
        db = _P2Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _p2_engine.dispose()
    if PHASE2_DB.exists():
        PHASE2_DB.unlink()


def test_01_intent_detection_schema_validation():
    parsed = DetectedIntent.model_validate(
        {"intent": "job_management", "confidence": 0.95, "entities": {"job_title": "Backend Developer"}}
    )
    assert parsed.intent == IntentType.JOB_MANAGEMENT
    with pytest.raises(ValidationError):
        DetectedIntent.model_validate({"intent": "not_a_real_intent", "confidence": 2.0})


def test_02_no_fabricated_records_when_empty(phase2_client: TestClient):
    res = phase2_client.post(
        "/api/agent/chat",
        json={"message": "Show me all open jobs.", "session_id": "empty-sess"},
    ).json()
    assert res["intent"] == "job_management"
    assert res["status"] == "completed"
    assert "no open job positions" in res["message"].lower()
    assert res["data"]["items"] == []


def test_03_missing_parameter_clarification(phase2_client: TestClient):
    res = phase2_client.post(
        "/api/agent/chat",
        json={"message": "Give me the details of this candidate.", "session_id": "clarify-sess"},
    ).json()
    assert res["status"] == "clarification_needed"
    assert "which candidate" in res["message"].lower()


def test_04_real_db_retrieval_and_followup_resolution(phase2_client: TestClient):
    # Seed isolated test records via real API
    job = phase2_client.post(
        "/api/jobs",
        json={
            "title": "Backend Developer",
            "department": "Platform",
            "required_skills": ["Python", "FastAPI"],
            "description": "Build APIs.",
        },
    ).json()
    cand = phase2_client.post(
        "/api/candidates",
        json={
            "full_name": "Rahul Sharma",
            "email": "rahul.phase2@example.com",
            "skills": ["Python", "FastAPI"],
            "job_id": job["id"],
            "interview_status": "shortlisted",
        },
    ).json()
    iv = phase2_client.post(
        "/api/interviewers",
        json={
            "full_name": "Ananya Iyer",
            "email": "ananya.phase2@example.com",
            "role_title": "Staff Engineer",
            "specialisations": ["Python", "FastAPI"],
        },
    ).json()
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    phase2_client.post(
        f"/api/interviewers/{iv['id']}/availability",
        json={"start_time": tomorrow.isoformat(), "end_time": (tomorrow + timedelta(hours=2)).isoformat()},
    )

    # Turn 1: Show open jobs
    r1 = phase2_client.post(
        "/api/agent/chat",
        json={"message": "Show me all open jobs.", "session_id": "flow-sess"},
    ).json()
    assert r1["workflow_used"] == "WorkplaceRecruiterAssistantWorkflow"
    assert "Backend Developer" in r1["message"]

    # Turn 2: Ordinal follow-up ("the first one")
    r2 = phase2_client.post(
        "/api/agent/chat",
        json={"message": "Prepare interview questions for the first one.", "session_id": "flow-sess"},
    ).json()
    assert r2["intent"] == "interview_preparation"
    assert "Backend Developer" in r2["message"]

    # Turn 3: Candidate follow-up for this position
    r3 = phase2_client.post(
        "/api/agent/chat",
        json={"message": "Find candidates for this position.", "session_id": "flow-sess"},
    ).json()
    assert r3["intent"] == "candidate_management"
    assert cand["full_name"] in r3["message"]

    # Turn 4: Availability query
    r4 = phase2_client.post(
        "/api/agent/chat",
        json={"message": "Who is available tomorrow?", "session_id": "flow-sess"},
    ).json()
    assert r4["intent"] == "availability_management"
    assert "Ananya Iyer" in r4["message"]


def test_05_session_isolation(phase2_client: TestClient):
    # Session A has Backend Developer in context; Session B must NOT inherit it
    r_b = phase2_client.post(
        "/api/agent/chat",
        json={"message": "Prepare interview questions for the first one.", "session_id": "isolated-sess-b"},
    ).json()
    assert r_b["status"] == "clarification_needed"


def test_06_skill_registration_and_mcp_validation():
    skill = skill_selector.select("job_management")
    assert skill.name == "JobManagementSkill"

    db = _P2Session()
    try:
        # Unauthorized role should be blocked
        with pytest.raises(PermissionError):
            skill_executor.execute(
                skill,
                db=db,
                params={"intent": "job_management", "entities": {}, "message": "Show jobs"},
                role=Role.CANDIDATE,
            )

        # Non-read-only tool must be blocked by ReadOnlyMCPToolbox
        with pytest.raises(PermissionError):
            read_only_mcp.invoke("create_candidate", {}, db=db)

        # Pydantic input validation
        valid = ListJobsInput.model_validate({"status": "open"})
        assert valid.status == "open"
    finally:
        db.close()


def test_07_llm_unavailable_and_malformed_handling(phase2_client: TestClient):
    unavailable = GeminiLLMProvider(api_key="")
    res_unavail = unavailable.generate_structured("hi", DetectedIntent)
    assert res_unavail.ok is False
    assert res_unavail.error_code == "llm_unavailable"

    original = llm_service.provider
    llm_service.set_provider(MockMalformedLLMProvider())
    try:
        # Agent still falls back safely to deterministic read-only execution without fabricating records
        res = phase2_client.post(
            "/api/agent/chat",
            json={"message": "Show me available interviewers.", "session_id": "mock-err-sess"},
        ).json()
        assert res["intent"] == "interviewer_management"
        assert "Ananya Iyer" in res["message"]
    finally:
        llm_service.set_provider(original)


def test_08_observability_traces_and_tools_endpoints(phase2_client: TestClient):
    tools = phase2_client.get("/api/agent/tools").json()
    assert len(tools) >= 8
    assert any(t["mode"] == "read_only" for t in tools)

    traces = phase2_client.get("/api/agent/traces?session_id=flow-sess").json()
    assert len(traces) >= 4
    assert all(t["session_id"] == "flow-sess" for t in traces)
