from datetime import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class MeetingSession(Base):
    __tablename__ = "meeting_sessions"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, index=True)
    capture_method = Column(String(40), nullable=False, default="builtin_recording")  # meeting_bot | builtin_recording | manual_upload | pasted_transcript
    platform = Column(String(40), default="browser_mic")  # google_meet | zoom | microsoft_teams | browser_mic
    meeting_url = Column(String(500), default="")
    bot_provider = Column(String(60), default="recall_ai")
    external_bot_id = Column(String(160), nullable=True, index=True)
    lifecycle_state = Column(String(50), default="draft", index=True)
    transcript_source = Column(String(40), default="builtin_recording")
    transcript_completeness = Column(String(30), default="none")  # none | partial | complete
    provider_metadata = Column(JSON, default=dict)
    error_message = Column(Text, default="")
    is_synthetic = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    participants = relationship("MeetingParticipant", back_populates="session", cascade="all, delete-orphan")
    recordings = relationship("RecordingAsset", back_populates="session", cascade="all, delete-orphan")
    transcription_jobs = relationship("TranscriptionJob", back_populates="session", cascade="all, delete-orphan")
    segments = relationship("TranscriptSegment", back_populates="session", cascade="all, delete-orphan")
    speaker_mappings = relationship("SpeakerMapping", back_populates="session", cascade="all, delete-orphan")
    provider_events = relationship("MeetingProviderEvent", back_populates="session", cascade="all, delete-orphan")
    consents = relationship("RecordingConsent", back_populates="session", cascade="all, delete-orphan")
    analysis = relationship("InterviewAnalysis", back_populates="session", uselist=False, cascade="all, delete-orphan")


class MeetingParticipant(Base):
    __tablename__ = "meeting_participants"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    display_name = Column(String(150), nullable=False)
    role = Column(String(50), default="participant")  # interviewer | candidate | participant
    joined_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("MeetingSession", back_populates="participants")


class RecordingConsent(Base):
    __tablename__ = "recording_consents"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_granted = Column(Boolean, default=False, nullable=False)
    disclosed_to_participants = Column(Boolean, default=False, nullable=False)
    recorded_by = Column(String(120), default="Interviewer")
    consent_text = Column(Text, default="")
    granted_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("MeetingSession", back_populates="consents")


class RecordingAsset(Base):
    __tablename__ = "recording_assets"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    storage_backend = Column(String(40), default="local")
    storage_key = Column(String(300), nullable=False)
    original_filename = Column(String(200), default="recording.webm")
    mime_type = Column(String(80), default="audio/webm")
    size_bytes = Column(Integer, default=0)
    duration_seconds = Column(Float, default=0.0)
    retention_policy = Column(String(60), default="local_30_days")
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("MeetingSession", back_populates="recordings")


class TranscriptionJob(Base):
    __tablename__ = "transcription_jobs"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    recording_asset_id = Column(Integer, ForeignKey("recording_assets.id", ondelete="SET NULL"), nullable=True)
    provider_name = Column(String(60), nullable=False)
    mode = Column(String(30), default="post_recording")  # streaming | post_recording
    status = Column(String(40), default="pending")  # pending | running | completed | failed | unavailable
    language = Column(String(20), default="en")
    error_message = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    session = relationship("MeetingSession", back_populates="transcription_jobs")


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    speaker_id = Column(String(80), default="speaker_unknown")
    speaker_label = Column(String(120), default="Unknown Speaker")
    start_ms = Column(Integer, default=0)
    end_ms = Column(Integer, default=0)
    text = Column(Text, nullable=False)
    confidence = Column(Float, nullable=True)
    language = Column(String(20), default="en")
    source_provider = Column(String(60), default="manual")
    processing_status = Column(String(40), default="final")  # partial | final
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("MeetingSession", back_populates="segments")
    corrections = relationship("TranscriptCorrection", back_populates="segment", cascade="all, delete-orphan")


class TranscriptCorrection(Base):
    __tablename__ = "transcript_corrections"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("transcript_segments.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_text = Column(Text, nullable=False)
    new_text = Column(Text, nullable=False)
    previous_speaker_label = Column(String(120), default="")
    new_speaker_label = Column(String(120), default="")
    corrected_by = Column(String(120), default="Interviewer")
    corrected_at = Column(DateTime, default=datetime.utcnow)

    segment = relationship("TranscriptSegment", back_populates="corrections")


class SpeakerMapping(Base):
    __tablename__ = "speaker_mappings"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_speaker_id = Column(String(80), nullable=False)
    mapped_role = Column(String(60), nullable=False)  # Interviewer | Candidate | Participant
    mapped_name = Column(String(150), default="")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    session = relationship("MeetingSession", back_populates="speaker_mappings")


class MeetingProviderEvent(Base):
    __tablename__ = "meeting_provider_events"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    provider_name = Column(String(60), nullable=False)
    event_type = Column(String(100), nullable=False)
    idempotency_key = Column(String(160), unique=True, nullable=False, index=True)
    signature_verified = Column(Boolean, default=False)
    payload = Column(JSON, default=dict)
    received_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("MeetingSession", back_populates="provider_events")


class InterviewAnalysis(Base):
    __tablename__ = "interview_analyses"

    id = Column(Integer, primary_key=True, index=True)
    meeting_session_id = Column(Integer, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), unique=True, nullable=False)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False)
    overview = Column(JSON, default=dict)
    questions_asked = Column(JSON, default=list)
    candidate_responses = Column(JSON, default=list)
    demonstrated_concepts = Column(JSON, default=list)
    observed_evidence = Column(JSON, default=list)
    ai_interpretations = Column(JSON, default=list)
    uncertain_or_missing = Column(JSON, default=list)
    suggested_followups = Column(JSON, default=list)
    feedback_draft = Column(JSON, default=dict)
    human_reviewed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    session = relationship("MeetingSession", back_populates="analysis")
