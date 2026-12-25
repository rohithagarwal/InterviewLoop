from datetime import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), nullable=False)
    department = Column(String(100), nullable=False)
    location = Column(String(100), default="Remote / Hybrid")
    experience_level = Column(String(80), nullable=False)
    required_skills = Column(JSON, default=list)
    description = Column(Text, nullable=False)
    reference_material = Column(JSON, default=list)
    status = Column(String(40), default="open")
    is_synthetic = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    candidates = relationship("Candidate", back_populates="job")
    interviews = relationship("Interview", back_populates="job")


class Candidate(Base):
    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False, index=True)
    email = Column(String(180), unique=True, nullable=False, index=True)
    phone = Column(String(50), default="")
    location = Column(String(100), default="")
    years_experience = Column(Integer, default=0)
    skills = Column(JSON, default=list)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    interview_status = Column(String(50), default="shortlisted")
    notes = Column(Text, default="")
    is_synthetic = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("Job", back_populates="candidates")
    interviews = relationship("Interview", back_populates="candidate")


class Interviewer(Base):
    __tablename__ = "interviewers"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(180), unique=True, nullable=False)
    role_title = Column(String(120), nullable=False)
    specialisations = Column(JSON, default=list)
    eligible_rounds = Column(JSON, default=list)
    working_hours = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True)
    is_synthetic = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    availability_slots = relationship("Availability", back_populates="interviewer", cascade="all, delete-orphan")
    interviews = relationship("Interview", back_populates="interviewer")


class Availability(Base):
    __tablename__ = "availability"

    id = Column(Integer, primary_key=True, index=True)
    interviewer_id = Column(Integer, ForeignKey("interviewers.id", ondelete="CASCADE"), nullable=False)
    start_time = Column(DateTime, nullable=False, index=True)
    end_time = Column(DateTime, nullable=False, index=True)
    is_available = Column(Boolean, default=True)
    note = Column(String(200), default="")
    is_synthetic = Column(Boolean, default=True)

    interviewer = relationship("Interviewer", back_populates="availability_slots")


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False)
    interviewer_id = Column(Integer, ForeignKey("interviewers.id", ondelete="SET NULL"), nullable=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    round_name = Column(String(80), default="First Round Technical")
    scheduled_start = Column(DateTime, nullable=True, index=True)
    scheduled_end = Column(DateTime, nullable=True)
    duration_minutes = Column(Integer, default=30)
    status = Column(String(50), default="pending_approval")
    meeting_link = Column(String(255), default="")
    integrity_mode_enabled = Column(Boolean, default=False)
    copilot_notes = Column(Text, default="")
    covered_questions = Column(JSON, default=list)
    is_synthetic = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    candidate = relationship("Candidate", back_populates="interviews")
    interviewer = relationship("Interviewer", back_populates="interviews")
    job = relationship("Job", back_populates="interviews")
    booking = relationship("InterviewBooking", back_populates="interview", uselist=False, cascade="all, delete-orphan")
    guide = relationship("InterviewGuide", back_populates="interview", uselist=False, cascade="all, delete-orphan")
    transcript = relationship("InterviewTranscript", back_populates="interview", uselist=False, cascade="all, delete-orphan")
    summary = relationship("InterviewSummary", back_populates="interview", uselist=False, cascade="all, delete-orphan")
    feedback = relationship("InterviewFeedback", back_populates="interview", uselist=False, cascade="all, delete-orphan")
    integrity_events = relationship("IntegrityEvent", back_populates="interview", cascade="all, delete-orphan")


class InterviewBooking(Base):
    __tablename__ = "interview_bookings"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, nullable=False)
    interviewer_id = Column(Integer, ForeignKey("interviewers.id", ondelete="CASCADE"), nullable=False)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    approval_status = Column(String(40), default="pending")
    approved_by = Column(String(120), default="")
    approved_at = Column(DateTime, nullable=True)
    idempotency_key = Column(String(120), unique=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    interview = relationship("Interview", back_populates="booking")


class InterviewGuide(Base):
    __tablename__ = "interview_guides"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    duration_minutes = Column(Integer, default=45)
    agenda = Column(JSON, default=list)
    technical_questions = Column(JSON, default=list)
    practical_scenarios = Column(JSON, default=list)
    behavioural_questions = Column(JSON, default=list)
    follow_up_questions = Column(JSON, default=list)
    expected_answer_indicators = Column(JSON, default=list)
    sources = Column(JSON, default=list)
    interviewer_notes = Column(Text, default="")
    research_trace = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    interview = relationship("Interview", back_populates="guide")


class InterviewTranscript(Base):
    __tablename__ = "interview_transcripts"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, nullable=False)
    source_type = Column(String(40), default="text")
    consent_recorded = Column(Boolean, default=True)
    raw_text = Column(Text, nullable=False)
    segments = Column(JSON, default=list)
    is_synthetic = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    interview = relationship("Interview", back_populates="transcript")


class InterviewSummary(Base):
    __tablename__ = "interview_summaries"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, nullable=False)
    overview = Column(JSON, default=dict)
    discussion_summary = Column(JSON, default=dict)
    technical_observations = Column(JSON, default=dict)
    areas_requiring_assessment = Column(JSON, default=list)
    suggested_follow_up_questions = Column(JSON, default=list)
    concise_summary = Column(Text, default="")
    human_reviewed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    interview = relationship("Interview", back_populates="summary")


class InterviewFeedback(Base):
    __tablename__ = "interview_feedback"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, nullable=False)
    observed_strengths = Column(JSON, default=list)
    areas_of_concern = Column(JSON, default=list)
    technical_feedback = Column(Text, default="")
    additional_notes = Column(Text, default="")
    status = Column(String(40), default="draft")
    reviewed_by = Column(String(120), default="")
    finalised_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    interview = relationship("Interview", back_populates="feedback")


class IntegrityEvent(Base):
    __tablename__ = "integrity_events"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(80), nullable=False)
    severity = Column(String(30), default="info")
    details = Column(JSON, default=dict)
    consent_acknowledged = Column(Boolean, default=False)
    occurred_at = Column(DateTime, default=datetime.utcnow)

    interview = relationship("Interview", back_populates="integrity_events")


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"

    id = Column(Integer, primary_key=True, index=True)
    workflow_name = Column(String(120), nullable=False)
    intent_name = Column(String(120), nullable=False)
    status = Column(String(40), default="completed")
    requires_approval = Column(Boolean, default=False)
    approved = Column(Boolean, default=False)
    steps_log = Column(JSON, default=list)
    input_payload = Column(JSON, default=dict)
    output_payload = Column(JSON, default=dict)
    error_message = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(120), unique=True, nullable=False, index=True)
    last_intent = Column(String(80), nullable=True)
    last_entities = Column(JSON, default=dict)
    last_result_list = Column(JSON, default=list)
    pending_clarification = Column(JSON, nullable=True)
    history = Column(JSON, default=list)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AgentExecutionTrace(Base):
    __tablename__ = "agent_execution_traces"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(64), unique=True, nullable=False, index=True)
    session_id = Column(String(120), nullable=False, index=True)
    detected_intent = Column(String(80), nullable=False)
    selected_workflow = Column(String(120), nullable=True)
    selected_skill = Column(String(120), nullable=True)
    mcp_tool_calls = Column(JSON, default=list)
    execution_trace = Column(JSON, default=list)
    execution_status = Column(String(40), nullable=False)
    duration_ms = Column(Integer, default=0)
    failure_reason = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class ResearchExecution(Base):
    __tablename__ = "research_executions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(120), default="default", index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    execution_status = Column(String(40), default="completed")
    research_plan = Column(JSON, default=dict)
    retrieved_evidence = Column(JSON, default=list)
    evaluation = Column(JSON, default=dict)
    final_report = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReferenceDocument(Base):
    __tablename__ = "reference_documents"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    source_type = Column(String(60), default="internal_reference")
    content = Column(Text, nullable=False)
    chunks = Column(JSON, default=list)
    doc_metadata = Column(JSON, default=dict)
    is_synthetic = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
