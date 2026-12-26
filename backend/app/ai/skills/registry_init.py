from app.ai.skills.base import skill_registry
from app.ai.skills.copilot_skill import InterviewCopilotSkill
from app.ai.skills.domain_skills import (
    CandidateSearchSkill,
    InterviewerAvailabilitySkill,
    JobManagementSkill,
)
from app.ai.skills.email_skill import CandidateEmailSkill
from app.ai.skills.integrity_skill import InterviewIntegritySkill
from app.ai.skills.meeting_skills import (
    InterviewAnalysisSkill,
    InterviewRecordingSkill,
    MeetingBotManagementSkill,
    MeetingSessionSkill,
    SpeakerMappingSkill,
    TranscriptionSkill,
    TranscriptManagementSkill,
)
from app.ai.skills.preparation_skill import InterviewPreparationSkill
from app.ai.skills.scheduling_skill import InterviewSchedulingSkill
from app.ai.skills.summary_skill import InterviewSummarySkill
from app.ai.orchestration.recruiter_assistant import WorkplaceRecruiterAssistantSkill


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
