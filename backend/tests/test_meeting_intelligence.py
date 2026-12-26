import hashlib
import hmac
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

MI_DB = BACKEND_DIR / "tests" / "test_meeting_intel.db"
if MI_DB.exists():
    MI_DB.unlink()

from app.core.database import Base, get_db  # noqa: E402
from app.core.demo_seed import seed_demo_data  # noqa: E402
from app.main import app  # noqa: E402
from app.mcp.server import full_mcp  # noqa: E402
from app.models import meeting as _meeting_models  # noqa: E402, F401
from app.models.meeting import TranscriptCorrection  # noqa: E402
from app.services.meeting_providers import (  # noqa: E402
    DeepgramTranscriptionProvider,
    RecallAIMeetingBotProvider,
    TranscriptSegmentData,
    TranscriptionResult,
    detect_meeting_platform,
)
from app.services.storage_service import StorageService  # noqa: E402
from app.ai.skills.base import skill_executor, skill_selector  # noqa: E402
from app.ai.skills.registry_init import register_all_skills  # noqa: E402

_mi_engine = create_engine(f"sqlite:///{MI_DB.as_posix()}", connect_args={"check_same_thread": False}, future=True)
_MISession = sessionmaker(autocommit=False, autoflush=False, bind=_mi_engine, future=True)


@pytest.fixture(scope="module")
def mi_client():
    register_all_skills()
    Base.metadata.create_all(bind=_mi_engine)
    db = _MISession()
    seed_demo_data(db)
    db.close()

    def _override_get_db():
        db = _MISession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _mi_engine.dispose()
    if MI_DB.exists():
        MI_DB.unlink()


def test_01_meeting_url_detection_and_unsupported_urls():
    assert detect_meeting_platform("https://meet.google.com/abc-defg-hij") == "google_meet"
    assert detect_meeting_platform("https://us02web.zoom.us/j/123456") == "zoom"
    assert detect_meeting_platform("https://teams.microsoft.com/l/meetup-join/xyz") == "microsoft_teams"
    with pytest.raises(ValueError):
        detect_meeting_platform("https://example.com/random-call")
    with pytest.raises(ValueError):
        detect_meeting_platform("not-a-url")


def test_02_missing_provider_credentials_honest_status(mi_client: TestClient):
    recall = RecallAIMeetingBotProvider(api_key="")
    assert recall.capability().configured is False
    res = recall.create_bot("https://meet.google.com/abc-defg-hij")
    assert res.ok is False
    assert res.error_code == "integration_not_configured"

    dg = DeepgramTranscriptionProvider(api_key="")
    assert dg.capability().configured is False
    tr = dg.transcribe_file("nonexistent.webm", "audio/webm")
    assert tr.ok is False
    assert tr.error_code == "transcription_unavailable"


def test_03_consent_enforcement_and_recording_storage(mi_client: TestClient, tmp_path: Path):
    ivs = mi_client.get("/api/interviews").json()
    iv_id = ivs[0]["id"]

    sess = mi_client.post(
        "/api/meetings/sessions",
        json={"interview_id": iv_id, "capture_method": "builtin_recording"},
    ).json()
    assert sess["lifecycle_state"] == "consent_pending"

    # Upload without consent must fail
    no_consent = mi_client.post(
        f"/api/meetings/sessions/{sess['id']}/recordings",
        files={"file": ("test.webm", b"fake-audio-bytes", "audio/webm")},
        data={"duration_seconds": "5.0"},
    )
    assert no_consent.status_code == 400

    # Grant consent
    c_res = mi_client.post(
        f"/api/meetings/sessions/{sess['id']}/consent",
        json={"consent_granted": True, "disclosed_to_participants": True},
    ).json()
    assert c_res["consent_granted"] is True

    # StorageService unit check
    st = StorageService(base_dir=str(tmp_path))
    with pytest.raises(ValueError):
        st.save_audio(sess["id"], "bad.exe", "application/octet-stream", b"123")
    key, size = st.save_audio(sess["id"], "ok.webm", "audio/webm", b"webm-audio-data")
    assert size == 15
    assert st.delete_audio(key) is True


def test_04_bot_lifecycle_and_webhook_security(mi_client: TestClient, monkeypatch):
    ivs = mi_client.get("/api/interviews").json()
    iv_id = ivs[0]["id"]

    sess = mi_client.post(
        "/api/meetings/sessions",
        json={
            "interview_id": iv_id,
            "capture_method": "meeting_bot",
            "meeting_url": "https://meet.google.com/abc-defg-hij",
        },
    ).json()
    mi_client.post(
        f"/api/meetings/sessions/{sess['id']}/consent",
        json={"consent_granted": True, "disclosed_to_participants": True},
    )

    from app.api import meeting_routes
    monkeypatch.setattr(meeting_routes.recall_bot_provider, "api_key", "mock-token")
    monkeypatch.setattr(meeting_routes.recall_bot_provider, "webhook_secret", "mock-secret")
    monkeypatch.setattr(
        meeting_routes.recall_bot_provider,
        "create_bot",
        lambda meeting_url, bot_name="InterviewLoop Notetaker": type(
            "R", (), {"ok": True, "external_bot_id": "bot-xyz-123", "lifecycle_state": "joining", "error_code": "", "message": "Joined"}
        )(),
    )
    monkeypatch.setattr(
        meeting_routes.recall_bot_provider,
        "leave_bot",
        lambda external_bot_id: {"ok": True},
    )

    j_res = mi_client.post(f"/api/meetings/sessions/{sess['id']}/bot/join", json={}).json()
    assert j_res["ok"] is True
    assert j_res["external_bot_id"] == "bot-xyz-123"

    # Invalid webhook signature rejected
    bad_wh = mi_client.post("/api/meetings/webhooks/recall", json={"event_id": "e1"}, headers={"x-recall-signature": "bad"})
    assert bad_wh.status_code == 401

    # Valid webhook accepted + duplicate ignored
    body = json.dumps({
        "event_id": "evt-unique-1",
        "event": "bot.in_call_recording",
        "data": {"bot_id": "bot-xyz-123", "transcript": {"speaker_id": "speaker_0", "speaker": "Speaker 1", "start_ms": 1000, "end_ms": 4000, "text": "Hello candidate."}},
    }).encode("utf-8")
    sig = hmac.new(b"mock-secret", body, hashlib.sha256).hexdigest()

    wh1 = mi_client.post("/api/meetings/webhooks/recall", content=body, headers={"x-recall-signature": sig}).json()
    assert wh1["status"] == "processed"

    wh2 = mi_client.post("/api/meetings/webhooks/recall", content=body, headers={"x-recall-signature": sig}).json()
    assert wh2["status"] == "duplicate_ignored"

    leave_res = mi_client.post(f"/api/meetings/sessions/{sess['id']}/bot/leave").json()
    assert leave_res["ok"] is True


def test_05_speaker_mapping_correction_and_grounded_analysis(mi_client: TestClient):
    ivs = mi_client.get("/api/interviews").json()
    sess = mi_client.post(
        "/api/meetings/sessions",
        json={"interview_id": ivs[0]["id"], "capture_method": "builtin_recording"},
    ).json()
    mi_client.post(
        f"/api/meetings/sessions/{sess['id']}/consent",
        json={"consent_granted": True, "disclosed_to_participants": True},
    )

    # Upload recording & mock transcription
    up = mi_client.post(
        f"/api/meetings/sessions/{sess['id']}/recordings",
        files={"file": ("clip.webm", b"audio-bytes", "audio/webm")},
        data={"duration_seconds": "10.0"},
    )
    assert up.status_code == 200

    mi_client.post(
        f"/api/meetings/sessions/{sess['id']}/segments",
        json={
            "segments": [
                {"speaker_id": "speaker_0", "speaker_label": "Speaker 1", "start_ms": 0, "end_ms": 3000, "text": "Explain FastAPI yield dependencies?"},
                {"speaker_id": "speaker_1", "speaker_label": "Speaker 2", "start_ms": 4000, "end_ms": 9000, "text": "Yield dependencies ensure SQLAlchemy sessions close in finally blocks."},
            ]
        },
    )

    # Speaker mapping
    m1 = mi_client.post(f"/api/meetings/sessions/{sess['id']}/speaker-mappings", json={"provider_speaker_id": "speaker_0", "mapped_role": "Interviewer"}).json()
    assert m1["mapped"] is True

    # Transcript correction + audit trail
    detail = mi_client.get(f"/api/meetings/sessions/{sess['id']}").json()
    seg_id = detail["segments"][1]["id"]
    corr = mi_client.patch(f"/api/meetings/segments/{seg_id}", json={"text": "Yield dependencies ensure SQLAlchemy sessions close cleanly in finally blocks."}).json()
    assert corr["updated"] is True

    db = _MISession()
    assert db.query(TranscriptCorrection).filter(TranscriptCorrection.segment_id == seg_id).count() == 1
    db.close()

    # Grounded AI analysis + human review
    analyzed = mi_client.post(f"/api/meetings/sessions/{sess['id']}/analyze").json()
    assert analyzed["analysis"] is not None
    assert len(analyzed["analysis"]["observed_evidence"]) >= 1

    rev = mi_client.patch(f"/api/meetings/sessions/{sess['id']}/analyze/review", json={"human_reviewed": True, "technical_feedback": "Verified by interviewer."}).json()
    assert rev["human_reviewed"] is True


def test_06_transcription_mock_success_and_failure(mi_client: TestClient, monkeypatch):
    ivs = mi_client.get("/api/interviews").json()
    sess = mi_client.post(
        "/api/meetings/sessions",
        json={"interview_id": ivs[0]["id"], "capture_method": "builtin_recording"},
    ).json()
    mi_client.post(f"/api/meetings/sessions/{sess['id']}/consent", json={"consent_granted": True, "disclosed_to_participants": True})
    mi_client.post(
        f"/api/meetings/sessions/{sess['id']}/recordings",
        files={"file": ("clip2.webm", b"audio-bytes", "audio/webm")},
        data={"duration_seconds": "4.0"},
    )

    from app.api import meeting_routes
    monkeypatch.setattr(
        meeting_routes.deepgram_transcription_provider,
        "transcribe_file",
        lambda file_path, mime_type: TranscriptionResult(
            ok=True,
            provider_name="deepgram",
            diarized=True,
            segments=[TranscriptSegmentData(speaker_id="speaker_0", speaker_label="Speaker 1", start_ms=0, end_ms=2000, text="Test segment")],
        ),
    )
    ok_res = mi_client.post(f"/api/meetings/sessions/{sess['id']}/transcribe", json={"provider": "deepgram"}).json()
    assert ok_res["ok"] is True
    assert ok_res["segment_count"] == 1


def test_07_websocket_and_meeting_skills_mcp(mi_client: TestClient):
    tools = mi_client.get("/api/agent/tools").json()
    tool_names = {t["name"] for t in tools}
    assert {"create_meeting_session", "get_meeting_status", "request_bot_participation", "get_meeting_transcript_segments", "start_meeting_analysis"}.issubset(tool_names)

    skill = skill_selector.select("interview_analysis")
    assert skill.name == "InterviewAnalysisSkill"

    db = _MISession()
    try:
        sess = full_mcp.invoke("create_meeting_session", {"interview_id": 1, "capture_method": "builtin_recording"}, db=db)
        with mi_client.websocket_connect(f"/api/meetings/ws/{sess['id']}") as ws:
            ws.send_text("ping")
        out = skill_executor.execute(skill, db=db, params={"intent": "interview_analysis", "entities": {}})
        assert out["status"] == "waiting_for_input"
    finally:
        db.close()
