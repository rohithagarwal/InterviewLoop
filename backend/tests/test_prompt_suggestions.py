import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

SUGG_DB = BACKEND_DIR / "tests" / "test_prompt_suggestions.db"
if SUGG_DB.exists():
    SUGG_DB.unlink()

from app.core.database import Base, get_db  # noqa: E402
from app.core.demo_seed import seed_demo_data  # noqa: E402
from app.main import app  # noqa: E402
from app.ai.skills.registry_init import register_all_skills  # noqa: E402

_s_engine = create_engine(f"sqlite:///{SUGG_DB.as_posix()}", connect_args={"check_same_thread": False}, future=True)
_SSession = sessionmaker(autocommit=False, autoflush=False, bind=_s_engine, future=True)


@pytest.fixture(scope="module")
def sugg_client():
    register_all_skills()
    Base.metadata.create_all(bind=_s_engine)

    def _override_get_db():
        db = _SSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _s_engine.dispose()
    if SUGG_DB.exists():
        SUGG_DB.unlink()


def test_01_empty_db_has_no_fabricated_names(sugg_client: TestClient):
    res = sugg_client.get("/api/agent/suggestions").json()
    assert "InterviewLoop AI Coordinator" in res["welcome_message"]
    assert len(res["categories"]) == 6
    all_prompts = " ".join(p for c in res["categories"] for p in c["prompts"])
    assert "Rahul Sharma" not in all_prompts
    assert "Backend Developer" not in all_prompts


def test_02_seeded_suggestions_and_followup_context(sugg_client: TestClient):
    db = _SSession()
    seed_demo_data(db)
    db.close()

    res = sugg_client.get("/api/agent/suggestions").json()
    assert res["context_summary"]["open_jobs_count"] >= 1
    assert res["context_summary"]["candidates_count"] >= 1

    # Verify every suggested prompt executes through the real AI Coordinator without unknown intent
    for cat in res["categories"]:
        for idx, prompt in enumerate(cat["prompts"]):
            chat = sugg_client.post(
                "/api/agent/chat",
                json={"message": prompt, "session_id": f"sugg-{cat['id']}-{idx}"},
            ).json()
            assert chat["intent"] != "unknown", f"Prompt '{prompt}' returned unknown intent"
            assert chat["status"] in {"completed", "waiting_for_approval", "waiting_for_input", "clarification_needed"}
            assert isinstance(chat.get("suggested_followups"), list)
            assert 1 <= len(chat["suggested_followups"]) <= 3

    # Verify multi-turn follow-up context retention
    sid = "sugg-context-chain"
    r1 = sugg_client.post("/api/agent/chat", json={"message": "Show all open jobs.", "session_id": sid}).json()
    assert r1["intent"] == "job_management"
    assert "Find candidates for the first one." in r1["suggested_followups"]

    r2 = sugg_client.post("/api/agent/chat", json={"message": "Find candidates for the first one.", "session_id": sid}).json()
    assert r2["intent"] == "candidate_management"
    assert r2["context"].get("job_id") is not None
    assert len(r2["suggested_followups"]) >= 2
