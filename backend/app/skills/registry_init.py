from app.skills.base import skill_registry
from app.skills.copilot_skill import InterviewCopilotSkill
from app.skills.domain_skills import (
    CandidateSearchSkill,
    InterviewerAvailabilitySkill,
    JobManagementSkill,
)
from app.skills.email_skill import CandidateEmailSkill
from app.skills.integrity_skill import InterviewIntegritySkill
from app.skills.meeting_skills import (
    InterviewAnalysisSkill,
    InterviewRecordingSkill,
    MeetingBotManagementSkill,
    MeetingSessionSkill,
    SpeakerMappingSkill,
    TranscriptionSkill,
    TranscriptManagementSkill,
)
from app.skills.preparation_skill import InterviewPreparationSkill
from app.skills.scheduling_skill import InterviewSchedulingSkill
from app.skills.summary_skill import InterviewSummarySkill
from app.workflows.recruiter_assistant import WorkplaceRecruiterAssistantSkill


def register_all_skills() -> None:
    for skill_cls in (
        CandidateSearchSkill,
        JobManagementSkill,
        InterviewerAvailabilitySkill,
        CandidateEmailSkill,
        WorkplaceRecruiterAssistantSkill,
        InterviewSchedulingSkill,
        InterviewPreparationSkill,
        InterviewCopilotSkill,
        InterviewSummarySkill,
        InterviewIntegritySkill,
        MeetingSessionSkill,
        MeetingBotManagementSkill,
        InterviewRecordingSkill,
        TranscriptionSkill,
        TranscriptManagementSkill,
        SpeakerMappingSkill,
        InterviewAnalysisSkill,
    ):
        skill_registry.register(skill_cls())
