import json
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Interview, InterviewTranscript
from app.models.meeting import (
    InterviewAnalysis,
    MeetingParticipant,
    MeetingProviderEvent,
    MeetingSession,
    RecordingAsset,
    RecordingConsent,
    SpeakerMapping,
    TranscriptCorrection,
    TranscriptSegment,
    TranscriptionJob,
)
from app.services.meeting_providers import (
    browser_recording_provider,
    deepgram_transcription_provider,
    detect_meeting_platform,
    gemini_transcription_provider,
    interview_analysis_service,
    recall_bot_provider,
)
from app.services.storage_service import storage_service

router = APIRouter(prefix="/api/meetings")


# ---- WebSocket Connection Manager for Live Transcript Segments ----
class MeetingWSManager:
    def __init__(self) -> None:
        self._connections: Dict[int, List[WebSocket]] = {}

    async def connect(self, session_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.setdefault(session_id, []).append(ws)

    def disconnect(self, session_id: int, ws: WebSocket) -> None:
        if session_id in self._connections:
            self._connections[session_id] = [c for c in self._connections[session_id] if c is not ws]

    async def broadcast(self, session_id: int, payload: Dict[str, Any]) -> None:
        for ws in list(self._connections.get(session_id, [])):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(session_id, ws)


ws_manager = MeetingWSManager()


# ---- Pydantic Schemas ----
class MeetingSessionCreate(BaseModel):
    interview_id: int
    capture_method: str = "builtin_recording"  # meeting_bot | builtin_recording | manual_upload | pasted_transcript
    meeting_url: str = ""
    bot_provider: str = "recall_ai"
    is_synthetic: bool = False


class ConsentCreate(BaseModel):
    consent_granted: bool
    disclosed_to_participants: bool = True
    recorded_by: str = "Interviewer"
    consent_text: str = "Participants were informed and consented to audio recording and transcription."


class BotJoinRequest(BaseModel):
    bot_name: str = "InterviewLoop Notetaker"


class TranscribeRequest(BaseModel):
    provider: str = "gemini_audio"  # gemini_audio | deepgram
    recording_asset_id: Optional[int] = None


class SegmentCreate(BaseModel):
    speaker_id: str = "speaker_0"
    speaker_label: str = "Speaker 1"
    start_ms: int = 0
    end_ms: int = 0
    text: str
    source_provider: str = "manual"
    processing_status: str = "final"


class SegmentBatchCreate(BaseModel):
    segments: List[SegmentCreate]
    transcript_completeness: str = "complete"


class SegmentUpdate(BaseModel):
    text: Optional[str] = None
    speaker_label: Optional[str] = None
    corrected_by: str = "Interviewer"


class SpeakerMapRequest(BaseModel):
    provider_speaker_id: str
    mapped_role: str
    mapped_name: str = ""


class AnalysisReviewRequest(BaseModel):
    human_reviewed: bool = True
    technical_feedback: Optional[str] = None


def _has_valid_consent(db: Session, meeting_session_id: int) -> bool:
    c = (
        db.query(RecordingConsent)
        .filter(
            RecordingConsent.meeting_session_id == meeting_session_id,
            RecordingConsent.consent_granted.is_(True),
            RecordingConsent.disclosed_to_participants.is_(True),
        )
        .first()
    )
    return c is not None


def _sync_unified_transcript(db: Session, session: MeetingSession) -> None:
    """Keeps legacy InterviewTranscript in sync so existing Copilot & Intelligence pages work seamlessly."""
    segs = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.meeting_session_id == session.id)
        .order_by(TranscriptSegment.start_ms.asc(), TranscriptSegment.id.asc())
        .all()
    )
    if not segs:
        return
    raw_text = "\n".join(f"{s.speaker_label}: {s.text}" for s in segs)
    seg_json = [{"speaker": s.speaker_label, "text": s.text, "start_ms": s.start_ms} for s in segs]
    existing = db.query(InterviewTranscript).filter(InterviewTranscript.interview_id == session.interview_id).first()
    if existing:
        existing.raw_text = raw_text
        existing.segments = seg_json
        existing.source_type = session.transcript_source
    else:
        db.add(
            InterviewTranscript(
                interview_id=session.interview_id,
                source_type=session.transcript_source,
                consent_recorded=_has_valid_consent(db, session.id),
                raw_text=raw_text,
                segments=seg_json,
                is_synthetic=session.is_synthetic,
            )
        )
    db.commit()


def _serialize_session(db: Session, s: MeetingSession) -> Dict[str, Any]:
    iv = db.query(Interview).filter(Interview.id == s.interview_id).first()
    consent = _has_valid_consent(db, s.id)
    segs = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.meeting_session_id == s.id)
        .order_by(TranscriptSegment.start_ms.asc(), TranscriptSegment.id.asc())
        .all()
    )
    recs = db.query(RecordingAsset).filter(RecordingAsset.meeting_session_id == s.id).order_by(RecordingAsset.id.desc()).all()
    jobs = db.query(TranscriptionJob).filter(TranscriptionJob.meeting_session_id == s.id).order_by(TranscriptionJob.id.desc()).all()
    mappings = db.query(SpeakerMapping).filter(SpeakerMapping.meeting_session_id == s.id).all()
    events = db.query(MeetingProviderEvent).filter(MeetingProviderEvent.meeting_session_id == s.id).order_by(MeetingProviderEvent.id.desc()).all()
    analysis = db.query(InterviewAnalysis).filter(InterviewAnalysis.meeting_session_id == s.id).first()

    return {
        "id": s.id,
        "interview_id": s.interview_id,
        "candidate_name": iv.candidate.full_name if iv and iv.candidate else None,
        "job_title": iv.job.title if iv and iv.job else None,
        "capture_method": s.capture_method,
        "platform": s.platform,
        "meeting_url": s.meeting_url,
        "bot_provider": s.bot_provider,
        "external_bot_id": s.external_bot_id,
        "lifecycle_state": s.lifecycle_state,
        "transcript_source": s.transcript_source,
        "transcript_completeness": s.transcript_completeness,
        "consent_granted": consent,
        "error_message": s.error_message,
        "is_synthetic": s.is_synthetic,
        "created_at": s.created_at.isoformat(),
        "recordings": [
            {
                "id": r.id,
                "original_filename": r.original_filename,
                "mime_type": r.mime_type,
                "size_bytes": r.size_bytes,
                "duration_seconds": r.duration_seconds,
                "created_at": r.created_at.isoformat(),
            }
            for r in recs
        ],
        "transcription_jobs": [
            {
                "id": j.id,
                "provider_name": j.provider_name,
                "status": j.status,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat(),
            }
            for j in jobs
        ],
        "segments": [
            {
                "id": seg.id,
                "speaker_id": seg.speaker_id,
                "speaker_label": seg.speaker_label,
                "start_ms": seg.start_ms,
                "end_ms": seg.end_ms,
                "text": seg.text,
                "confidence": seg.confidence,
                "source_provider": seg.source_provider,
                "processing_status": seg.processing_status,
            }
            for seg in segs
        ],
        "speaker_mappings": [
            {
                "id": m.id,
                "provider_speaker_id": m.provider_speaker_id,
                "mapped_role": m.mapped_role,
                "mapped_name": m.mapped_name,
            }
            for m in mappings
        ],
        "provider_events": [
            {
                "id": e.id,
                "provider_name": e.provider_name,
                "event_type": e.event_type,
                "signature_verified": e.signature_verified,
                "received_at": e.received_at.isoformat(),
            }
            for e in events
        ],
        "analysis": {
            "id": analysis.id,
            "overview": analysis.overview,
            "questions_asked": analysis.questions_asked,
            "candidate_responses": analysis.candidate_responses,
            "demonstrated_concepts": analysis.demonstrated_concepts,
            "observed_evidence": analysis.observed_evidence,
            "ai_interpretations": analysis.ai_interpretations,
            "uncertain_or_missing": analysis.uncertain_or_missing,
            "suggested_followups": analysis.suggested_followups,
            "feedback_draft": analysis.feedback_draft,
            "human_reviewed": analysis.human_reviewed,
        } if analysis else None,
    }


@router.get("/providers")
def get_provider_capabilities() -> Dict[str, Any]:
    return {
        "bot_providers": [recall_bot_provider.capability().model_dump()],
        "recording_providers": [browser_recording_provider.capability().model_dump()],
        "transcription_providers": [
            gemini_transcription_provider.capability().model_dump(),
            deepgram_transcription_provider.capability().model_dump(),
        ],
    }


@router.get("/sessions")
def list_meeting_sessions(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(MeetingSession).order_by(MeetingSession.id.desc()).all()
    return [_serialize_session(db, r) for r in rows]


@router.post("/sessions")
def create_meeting_session(payload: MeetingSessionCreate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    iv = db.query(Interview).filter(Interview.id == payload.interview_id).first()
    if not iv:
        raise HTTPException(status_code=404, detail="Interview not found.")

    platform = "browser_mic"
    if payload.capture_method == "meeting_bot":
        if not payload.meeting_url.strip():
            raise HTTPException(status_code=400, detail="Meeting URL is required for meeting bot capture.")
        try:
            platform = detect_meeting_platform(payload.meeting_url)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    session = MeetingSession(
        interview_id=payload.interview_id,
        capture_method=payload.capture_method,
        platform=platform,
        meeting_url=payload.meeting_url.strip(),
        bot_provider=payload.bot_provider,
        lifecycle_state="consent_pending",
        transcript_source=payload.capture_method,
        is_synthetic=payload.is_synthetic,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return _serialize_session(db, session)


@router.get("/sessions/{session_id}")
def get_meeting_session(session_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    return _serialize_session(db, s)


@router.post("/sessions/{session_id}/consent")
def record_session_consent(session_id: int, payload: ConsentCreate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    consent = RecordingConsent(
        meeting_session_id=session_id,
        consent_granted=payload.consent_granted,
        disclosed_to_participants=payload.disclosed_to_participants,
        recorded_by=payload.recorded_by,
        consent_text=payload.consent_text,
    )
    db.add(consent)
    if payload.consent_granted and payload.disclosed_to_participants and s.lifecycle_state == "consent_pending":
        s.lifecycle_state = "scheduled"
    db.commit()
    return {"consent_granted": payload.consent_granted, "lifecycle_state": s.lifecycle_state}


# ---- Meeting Bot Lifecycle & Authenticated Webhooks ----
@router.post("/sessions/{session_id}/bot/join")
def join_meeting_bot(session_id: int, payload: BotJoinRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    if s.capture_method != "meeting_bot":
        raise HTTPException(status_code=400, detail="Session capture method is not meeting_bot.")
    if not _has_valid_consent(db, session_id):
        raise HTTPException(status_code=400, detail="Participant recording consent must be confirmed before requesting bot join.")

    res = recall_bot_provider.create_bot(meeting_url=s.meeting_url, bot_name=payload.bot_name)
    if not res.ok:
        s.lifecycle_state = "failed"
        s.error_message = res.message
        db.commit()
        return {"ok": False, "error_code": res.error_code, "message": res.message, "lifecycle_state": s.lifecycle_state}

    s.external_bot_id = res.external_bot_id
    s.lifecycle_state = res.lifecycle_state
    s.error_message = ""
    db.commit()
    return {"ok": True, "external_bot_id": s.external_bot_id, "lifecycle_state": s.lifecycle_state, "message": res.message}


@router.post("/sessions/{session_id}/bot/leave")
def leave_meeting_bot(session_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    if not s.external_bot_id:
        s.lifecycle_state = "cancelled"
        db.commit()
        return {"ok": True, "lifecycle_state": s.lifecycle_state}

    res = recall_bot_provider.leave_bot(s.external_bot_id)
    s.lifecycle_state = "processing" if res.get("ok") else "cancelled"
    db.commit()
    return {"ok": True, "lifecycle_state": s.lifecycle_state}


@router.post("/webhooks/recall")
async def recall_webhook(
    request: Request,
    x_recall_signature: str = Header(default=""),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    raw_body = await request.body()
    verified = recall_bot_provider.verify_webhook_signature(raw_body, x_recall_signature)
    if not verified:
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")

    payload = json.loads(raw_body.decode("utf-8"))
    event_id = str(payload.get("event_id") or payload.get("id") or "")
    event_type = str(payload.get("event") or "unknown")
    bot_id = str(payload.get("data", {}).get("bot_id") or payload.get("bot_id") or "")

    if not event_id:
        raise HTTPException(status_code=400, detail="Missing webhook event_id.")

    # Duplicate / replay protection
    if db.query(MeetingProviderEvent).filter(MeetingProviderEvent.idempotency_key == event_id).first():
        return {"status": "duplicate_ignored", "event_id": event_id}

    session = db.query(MeetingSession).filter(MeetingSession.external_bot_id == bot_id).first() if bot_id else None
    db.add(
        MeetingProviderEvent(
            meeting_session_id=session.id if session else None,
            provider_name="recall_ai",
            event_type=event_type,
            idempotency_key=event_id,
            signature_verified=True,
            payload=payload,
        )
    )

    if session:
        state_map = {
            "bot.joining_call": "joining",
            "bot.in_waiting_room": "waiting_for_participants",
            "bot.in_call_recording": "recording",
            "bot.call_ended": "processing",
            "bot.done": "completed",
            "bot.fatal": "failed",
        }
        if event_type in state_map:
            session.lifecycle_state = state_map[event_type]

        # Store transcript segment if included
        seg_data = payload.get("data", {}).get("transcript")
        if isinstance(seg_data, dict) and seg_data.get("text"):
            seg = TranscriptSegment(
                meeting_session_id=session.id,
                speaker_id=str(seg_data.get("speaker_id") or "speaker_0"),
                speaker_label=str(seg_data.get("speaker") or "Speaker 1"),
                start_ms=int(seg_data.get("start_ms") or 0),
                end_ms=int(seg_data.get("end_ms") or 0),
                text=str(seg_data["text"]),
                source_provider="recall_ai",
                processing_status="final",
            )
            db.add(seg)
            db.flush()
            session.transcript_completeness = "partial"
            await ws_manager.broadcast(
                session.id,
                {
                    "type": "transcript_segment",
                    "segment": {
                        "id": seg.id,
                        "speaker_id": seg.speaker_id,
                        "speaker_label": seg.speaker_label,
                        "start_ms": seg.start_ms,
                        "end_ms": seg.end_ms,
                        "text": seg.text,
                    },
                },
            )
        if session.lifecycle_state == "completed":
            session.transcript_completeness = "complete"
            _sync_unified_transcript(db, session)

    db.commit()
    return {"status": "processed", "event_id": event_id}


# ---- Built-in Recording Upload, Playback & Deletion ----
@router.post("/sessions/{session_id}/recordings")
async def upload_builtin_recording(
    session_id: int,
    duration_seconds: float = Form(0.0),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    if not _has_valid_consent(db, session_id):
        raise HTTPException(status_code=400, detail="Participant consent must be recorded before saving audio.")

    from app.services.storage_service import MAX_RECORDING_BYTES
    content = await file.read(MAX_RECORDING_BYTES + 1)
    if len(content) > MAX_RECORDING_BYTES:
        raise HTTPException(status_code=400, detail="Recording exceeds 25 MB upload limit.")
    try:
        storage_key, size_bytes = storage_service.save_audio(
            session_id=session_id,
            filename=file.filename or "recording.webm",
            mime_type=file.content_type or "audio/webm",
            content=content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    asset = RecordingAsset(
        meeting_session_id=session_id,
        storage_backend="local",
        storage_key=storage_key,
        original_filename=file.filename or "recording.webm",
        mime_type=(file.content_type or "audio/webm").split(";")[0].strip(),
        size_bytes=size_bytes,
        duration_seconds=duration_seconds,
    )
    db.add(asset)
    s.lifecycle_state = "processing"
    db.commit()
    db.refresh(asset)
    return {
        "recording_asset_id": asset.id,
        "size_bytes": asset.size_bytes,
        "duration_seconds": asset.duration_seconds,
    }


@router.get("/recordings/{asset_id}/audio")
def get_recording_audio(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(RecordingAsset).filter(RecordingAsset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Recording not found.")
    path = storage_service.resolve_path(asset.storage_key)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Recording file missing from storage.")
    return FileResponse(path=str(path), media_type=asset.mime_type, filename=asset.original_filename)


@router.delete("/recordings/{asset_id}")
def delete_recording_audio(asset_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    asset = db.query(RecordingAsset).filter(RecordingAsset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Recording not found.")
    storage_service.delete_audio(asset.storage_key)
    db.delete(asset)
    db.commit()
    return {"deleted": True, "asset_id": asset_id}


# ---- Transcription, Segments, Speaker Mapping & Export ----
@router.post("/sessions/{session_id}/transcribe")
async def transcribe_session_recording(
    session_id: int,
    payload: TranscribeRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")

    q = db.query(RecordingAsset).filter(RecordingAsset.meeting_session_id == session_id)
    asset = q.filter(RecordingAsset.id == payload.recording_asset_id).first() if payload.recording_asset_id else q.order_by(RecordingAsset.id.desc()).first()
    if not asset:
        raise HTTPException(status_code=400, detail="No recording asset found for this session.")

    provider = deepgram_transcription_provider if payload.provider == "deepgram" else gemini_transcription_provider
    job = TranscriptionJob(
        meeting_session_id=session_id,
        recording_asset_id=asset.id,
        provider_name=provider.provider_id,
        status="running",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    file_path = str(storage_service.resolve_path(asset.storage_key))
    result = provider.transcribe_file(file_path=file_path, mime_type=asset.mime_type)
    if not result.ok:
        job.status = "unavailable" if result.error_code == "transcription_unavailable" else "failed"
        job.error_message = result.message
        db.commit()
        return {"ok": False, "job_id": job.id, "status": job.status, "error_code": result.error_code, "message": result.message}

    created_segments = []
    for seg_data in result.segments:
        seg = TranscriptSegment(
            meeting_session_id=session_id,
            speaker_id=seg_data.speaker_id,
            speaker_label=seg_data.speaker_label,
            start_ms=seg_data.start_ms,
            end_ms=seg_data.end_ms,
            text=seg_data.text,
            confidence=seg_data.confidence,
            language=seg_data.language,
            source_provider=result.provider_name,
            processing_status="final",
        )
        db.add(seg)
        db.flush()
        created_segments.append(seg)
        await ws_manager.broadcast(
            session_id,
            {
                "type": "transcript_segment",
                "segment": {
                    "id": seg.id,
                    "speaker_id": seg.speaker_id,
                    "speaker_label": seg.speaker_label,
                    "start_ms": seg.start_ms,
                    "end_ms": seg.end_ms,
                    "text": seg.text,
                },
            },
        )

    job.status = "completed"
    job.completed_at = datetime.utcnow()
    s.lifecycle_state = "completed"
    s.transcript_completeness = "complete"
    db.commit()
    _sync_unified_transcript(db, s)
    return {"ok": True, "job_id": job.id, "segment_count": len(created_segments), "diarized": result.diarized}


@router.post("/sessions/{session_id}/segments")
async def add_transcript_segments(
    session_id: int,
    payload: SegmentBatchCreate,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    for item in payload.segments:
        seg = TranscriptSegment(
            meeting_session_id=session_id,
            speaker_id=item.speaker_id,
            speaker_label=item.speaker_label,
            start_ms=item.start_ms,
            end_ms=item.end_ms,
            text=item.text,
            source_provider=item.source_provider,
            processing_status=item.processing_status,
        )
        db.add(seg)
    s.transcript_completeness = payload.transcript_completeness
    if payload.transcript_completeness == "complete":
        s.lifecycle_state = "completed"
    db.commit()
    _sync_unified_transcript(db, s)
    return {"added": len(payload.segments)}


@router.patch("/segments/{segment_id}")
def correct_transcript_segment(
    segment_id: int,
    payload: SegmentUpdate,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    seg = db.query(TranscriptSegment).filter(TranscriptSegment.id == segment_id).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Transcript segment not found.")

    db.add(
        TranscriptCorrection(
            segment_id=seg.id,
            previous_text=seg.text,
            new_text=payload.text if payload.text is not None else seg.text,
            previous_speaker_label=seg.speaker_label,
            new_speaker_label=payload.speaker_label if payload.speaker_label is not None else seg.speaker_label,
            corrected_by=payload.corrected_by,
        )
    )
    if payload.text is not None:
        seg.text = payload.text
    if payload.speaker_label is not None:
        seg.speaker_label = payload.speaker_label
    db.commit()

    session = db.query(MeetingSession).filter(MeetingSession.id == seg.meeting_session_id).first()
    if session:
        _sync_unified_transcript(db, session)
    return {"updated": True, "segment_id": seg.id}


@router.post("/sessions/{session_id}/speaker-mappings")
def map_speaker_identity(
    session_id: int,
    payload: SpeakerMapRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")

    existing = (
        db.query(SpeakerMapping)
        .filter(
            SpeakerMapping.meeting_session_id == session_id,
            SpeakerMapping.provider_speaker_id == payload.provider_speaker_id,
        )
        .first()
    )
    if existing:
        existing.mapped_role = payload.mapped_role
        existing.mapped_name = payload.mapped_name
    else:
        db.add(
            SpeakerMapping(
                meeting_session_id=session_id,
                provider_speaker_id=payload.provider_speaker_id,
                mapped_role=payload.mapped_role,
                mapped_name=payload.mapped_name,
            )
        )

    display_label = f"{payload.mapped_role} ({payload.mapped_name})" if payload.mapped_name else payload.mapped_role
    segs = (
        db.query(TranscriptSegment)
        .filter(
            TranscriptSegment.meeting_session_id == session_id,
            TranscriptSegment.speaker_id == payload.provider_speaker_id,
        )
        .all()
    )
    for seg in segs:
        seg.speaker_label = display_label
    db.commit()
    _sync_unified_transcript(db, s)
    return {"mapped": True, "updated_segments": len(segs), "display_label": display_label}


@router.get("/sessions/{session_id}/export")
def export_meeting_transcript(session_id: int, format: str = "markdown", db: Session = Depends(get_db)):
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    segs = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.meeting_session_id == session_id)
        .order_by(TranscriptSegment.start_ms.asc(), TranscriptSegment.id.asc())
        .all()
    )
    if format == "markdown":
        lines = [f"# Meeting Transcript — Session #{s.id}", f"Source: `{s.transcript_source}` · Status: `{s.transcript_completeness}`\n"]
        lines.extend(f"- **[{seg.start_ms // 1000}s] {seg.speaker_label}:** {seg.text}" for seg in segs)
        return PlainTextResponse("\n".join(lines), media_type="text/markdown")
    lines = [f"[{seg.start_ms // 1000}s] {seg.speaker_label}: {seg.text}" for seg in segs]
    return PlainTextResponse("\n".join(lines), media_type="text/plain")


# ---- Grounded AI Interview Analysis ----
@router.post("/sessions/{session_id}/analyze")
def analyze_meeting_transcript(session_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    s = db.query(MeetingSession).filter(MeetingSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Meeting session not found.")
    segs = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.meeting_session_id == session_id)
        .order_by(TranscriptSegment.start_ms.asc(), TranscriptSegment.id.asc())
        .all()
    )
    if not segs:
        raise HTTPException(status_code=400, detail="No transcript segments available to analyze.")

    iv = db.query(Interview).filter(Interview.id == s.interview_id).first()
    cand_name = iv.candidate.full_name if iv and iv.candidate else "Candidate"
    job_title = iv.job.title if iv and iv.job else "Role"

    seg_dicts = [
        {"speaker_label": seg.speaker_label, "start_ms": seg.start_ms, "text": seg.text}
        for seg in segs
    ]
    res = interview_analysis_service.analyze(seg_dicts, candidate_name=cand_name, job_title=job_title)
    overview = {
        "candidate": cand_name,
        "job_position": job_title,
        "capture_method": s.capture_method,
        "platform": s.platform,
    }
    feedback_draft = {
        "technical_feedback": res.get("technical_feedback", ""),
        "status": "draft",
    }

    existing = db.query(InterviewAnalysis).filter(InterviewAnalysis.meeting_session_id == session_id).first()
    if existing:
        existing.overview = overview
        existing.questions_asked = res["questions_asked"]
        existing.candidate_responses = res["candidate_responses"]
        existing.demonstrated_concepts = res["demonstrated_concepts"]
        existing.observed_evidence = res["observed_evidence"]
        existing.ai_interpretations = res["ai_interpretations"]
        existing.uncertain_or_missing = res["uncertain_or_missing"]
        existing.suggested_followups = res["suggested_followups"]
        existing.feedback_draft = feedback_draft
        existing.human_reviewed = False
    else:
        db.add(
            InterviewAnalysis(
                meeting_session_id=session_id,
                interview_id=s.interview_id,
                overview=overview,
                questions_asked=res["questions_asked"],
                candidate_responses=res["candidate_responses"],
                demonstrated_concepts=res["demonstrated_concepts"],
                observed_evidence=res["observed_evidence"],
                ai_interpretations=res["ai_interpretations"],
                uncertain_or_missing=res["uncertain_or_missing"],
                suggested_followups=res["suggested_followups"],
                feedback_draft=feedback_draft,
                human_reviewed=False,
            )
        )
    db.commit()
    return _serialize_session(db, s)


@router.patch("/sessions/{session_id}/analyze/review")
def review_meeting_analysis(
    session_id: int,
    payload: AnalysisReviewRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    analysis = db.query(InterviewAnalysis).filter(InterviewAnalysis.meeting_session_id == session_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    analysis.human_reviewed = payload.human_reviewed
    if payload.technical_feedback is not None:
        analysis.feedback_draft = {
            **(analysis.feedback_draft or {}),
            "technical_feedback": payload.technical_feedback,
            "status": "finalised" if payload.human_reviewed else "draft",
        }
    db.commit()
    return {"updated": True, "human_reviewed": analysis.human_reviewed, "feedback_draft": analysis.feedback_draft}


@router.websocket("/ws/{session_id}")
async def meeting_ws(websocket: WebSocket, session_id: int):
    await ws_manager.connect(session_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(session_id, websocket)
