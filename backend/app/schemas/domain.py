from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class JobCreate(BaseModel):
    title: str
    department: str
    location: str = "Remote / Hybrid"
    experience_level: str = "Mid-Level"
    required_skills: List[str] = Field(default_factory=list)
    description: str
    reference_material: List[Dict[str, Any]] = Field(default_factory=list)
    status: str = "open"


class JobUpdate(BaseModel):
    title: Optional[str] = None
    department: Optional[str] = None
    location: Optional[str] = None
    experience_level: Optional[str] = None
    required_skills: Optional[List[str]] = None
    description: Optional[str] = None
    status: Optional[str] = None


class JobOut(BaseModel):
    id: int
    title: str
    department: str
    location: str
    experience_level: str
    required_skills: List[str]
    description: str
    reference_material: List[Dict[str, Any]]
    status: str
    is_synthetic: bool

    model_config = {"from_attributes": True}


class InterviewerCreate(BaseModel):
    full_name: str
    email: str
    role_title: str
    specialisations: List[str] = Field(default_factory=list)
    eligible_rounds: List[str] = Field(default_factory=lambda: ["First Round Technical"])
    working_hours: Dict[str, Any] = Field(default_factory=lambda: {"timezone": "UTC", "start": "09:00", "end": "17:00"})


class AvailabilityCreate(BaseModel):
    start_time: datetime
    end_time: datetime
    note: str = ""


class CandidateBase(BaseModel):
    full_name: str
    email: str
    phone: str = ""
    location: str = ""
    years_experience: int = 0
    skills: List[str] = Field(default_factory=list)
    job_id: Optional[int] = None
    interview_status: str = "shortlisted"
    notes: str = ""


class CandidateCreate(CandidateBase):
    pass


class CandidateUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    years_experience: Optional[int] = None
    skills: Optional[List[str]] = None
    job_id: Optional[int] = None
    interview_status: Optional[str] = None
    notes: Optional[str] = None


class CandidateOut(CandidateBase):
    id: int
    is_synthetic: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AvailabilityOut(BaseModel):
    id: int
    interviewer_id: int
    start_time: datetime
    end_time: datetime
    is_available: bool
    note: str
    is_synthetic: bool

    model_config = {"from_attributes": True}


class InterviewerOut(BaseModel):
    id: int
    full_name: str
    email: str
    role_title: str
    specialisations: List[str]
    eligible_rounds: List[str]
    working_hours: Dict[str, Any]
    is_active: bool
    is_synthetic: bool
    availability_slots: List[AvailabilityOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class InterviewOut(BaseModel):
    id: int
    candidate_id: int
    interviewer_id: Optional[int]
    job_id: Optional[int]
    round_name: str
    scheduled_start: Optional[datetime]
    scheduled_end: Optional[datetime]
    duration_minutes: int
    status: str
    meeting_link: str
    integrity_mode_enabled: bool
    copilot_notes: str
    covered_questions: List[str]
    is_synthetic: bool
    candidate_name: Optional[str] = None
    interviewer_name: Optional[str] = None
    job_title: Optional[str] = None

    model_config = {"from_attributes": True}


class ScheduleProposalRequest(BaseModel):
    job_title_query: Optional[str] = None
    candidate_ids: Optional[List[int]] = None
    duration_minutes: int = 30
    round_name: str = "First Round Technical"
    days_ahead: int = 10


class ApproveScheduleRequest(BaseModel):
    interview_ids: List[int]
    approved_by: str = "Recruiter"


class RescheduleRequest(BaseModel):
    interview_id: int
    preferred_day: Optional[str] = None
    new_start: Optional[datetime] = None


class PreparationRequest(BaseModel):
    candidate_id: int
    job_id: Optional[int] = None
    interview_id: Optional[int] = None
    duration_minutes: int = 45


class GuideUpdateRequest(BaseModel):
    agenda: Optional[List[Dict[str, Any]]] = None
    technical_questions: Optional[List[Dict[str, Any]]] = None
    practical_scenarios: Optional[List[Dict[str, Any]]] = None
    behavioural_questions: Optional[List[Dict[str, Any]]] = None
    follow_up_questions: Optional[List[str]] = None
    interviewer_notes: Optional[str] = None


class TranscriptUploadRequest(BaseModel):
    interview_id: int
    raw_text: str
    source_type: str = "text"
    consent_recorded: bool = True


class SummaryUpdateRequest(BaseModel):
    concise_summary: Optional[str] = None
    technical_observations: Optional[Dict[str, Any]] = None
    areas_requiring_assessment: Optional[List[str]] = None
    suggested_follow_up_questions: Optional[List[str]] = None
    human_reviewed: Optional[bool] = None


class FeedbackUpdateRequest(BaseModel):
    observed_strengths: Optional[List[str]] = None
    areas_of_concern: Optional[List[str]] = None
    technical_feedback: Optional[str] = None
    additional_notes: Optional[str] = None
    evaluation_criteria: Optional[List[Dict[str, Any]]] = None
    improvement_suggestions: Optional[List[str]] = None
    status: Optional[str] = None
    reviewed_by: Optional[str] = None


class IntegrityEventCreate(BaseModel):
    interview_id: int
    event_type: str
    severity: str = "info"
    details: Dict[str, Any] = Field(default_factory=dict)
    consent_acknowledged: bool = False


class CopilotNotesUpdate(BaseModel):
    copilot_notes: Optional[str] = None
    covered_questions: Optional[List[str]] = None
    integrity_mode_enabled: Optional[bool] = None


class FollowUpAnswerRequest(BaseModel):
    interview_id: int
    question: str
    candidate_answer: str


class AgentChatRequest(BaseModel):
    message: str
    session_id: str = "default"
