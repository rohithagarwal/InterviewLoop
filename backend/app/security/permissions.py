from enum import Enum
from typing import Dict, Set


class Role(str, Enum):
    RECRUITER = "recruiter"
    INTERVIEWER = "interviewer"
    CANDIDATE = "candidate"
    SYSTEM = "system"


TOOL_PERMISSIONS: Dict[str, Set[Role]] = {
    "get_candidates": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "get_candidate_details": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "create_candidate": {Role.RECRUITER, Role.SYSTEM},
    "update_candidate": {Role.RECRUITER, Role.SYSTEM},
    "get_job_details": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "get_shortlisted_candidates": {Role.RECRUITER, Role.SYSTEM},
    "get_interviewers": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "get_interviewer_availability": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "find_available_slots": {Role.RECRUITER, Role.SYSTEM},
    "create_interview_booking": {Role.RECRUITER, Role.SYSTEM},
    "reschedule_interview": {Role.RECRUITER, Role.SYSTEM},
    "cancel_interview": {Role.RECRUITER, Role.SYSTEM},
    "get_interview_details": {Role.RECRUITER, Role.INTERVIEWER, Role.CANDIDATE, Role.SYSTEM},
    "search_job_knowledge": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "retrieve_interview_reference": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "save_interview_guide": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "store_interview_transcript": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "get_interview_transcript": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "save_interview_summary": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "save_interviewer_feedback": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "record_integrity_event": {Role.CANDIDATE, Role.INTERVIEWER, Role.RECRUITER, Role.SYSTEM},
    "get_integrity_events": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "generate_integrity_report": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    # Meeting Intelligence MCP tools
    "create_meeting_session": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "get_meeting_status": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "request_bot_participation": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "end_bot_participation": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "get_meeting_transcript_segments": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "start_meeting_analysis": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    # Candidate Email MCP tools
    "draft_candidate_email": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
    "send_candidate_email": {Role.RECRUITER, Role.SYSTEM},
    "list_candidate_emails": {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM},
}


def check_tool_permission(tool_name: str, role: Role = Role.RECRUITER) -> None:
    allowed = TOOL_PERMISSIONS.get(tool_name)
    if allowed is None:
        raise PermissionError(f"Unknown MCP tool '{tool_name}'.")
    if role not in allowed:
        raise PermissionError(f"Role '{role.value}' is not permitted to invoke '{tool_name}'.")
