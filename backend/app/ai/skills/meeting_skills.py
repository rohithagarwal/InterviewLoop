from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.mcp.server import full_mcp
from app.security.permissions import Role
from app.ai.skills.base import BaseSkill, SkillInput, SkillOutput


class MeetingSessionSkill(BaseSkill):
    name = "MeetingSessionSkill"
    description = "Creates and inspects Meeting Intelligence sessions."
    supported_intents = {"meeting_session"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        if entities.get("session_id"):
            res = full_mcp.invoke("get_meeting_status", {"session_id": entities["session_id"]}, db=db)
            return {"status": "completed", "message": f"Meeting session #{res['id']} is '{res['lifecycle_state']}'.", "data": res, "tool_calls": [{"tool": "get_meeting_status"}]}
        return {"status": "completed", "message": "Specify a meeting session_id to inspect.", "data": {}, "tool_calls": []}


class MeetingBotManagementSkill(BaseSkill):
    name = "MeetingBotManagementSkill"
    description = "Requests or terminates external meeting bot participation (consent-gated)."
    supported_intents = {"meeting_bot"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        sid = entities.get("session_id")
        if not sid:
            return {"status": "waiting_for_input", "message": "Please specify a meeting session ID.", "data": {}, "tool_calls": []}
        if entities.get("action") == "leave":
            res = full_mcp.invoke("end_bot_participation", {"session_id": sid}, db=db)
            return {"status": "completed", "message": f"Bot leave requested for session #{sid}.", "data": res, "tool_calls": [{"tool": "end_bot_participation"}]}
        res = full_mcp.invoke("request_bot_participation", {"session_id": sid}, db=db)
        return {"status": "completed" if res.get("ok") else "failed", "message": res.get("message", ""), "data": res, "tool_calls": [{"tool": "request_bot_participation"}]}


class InterviewRecordingSkill(BaseSkill):
    name = "InterviewRecordingSkill"
    description = "Inspects built-in recording assets and consent status for a meeting session."
    supported_intents = {"interview_recording"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        sid = entities.get("session_id")
        if not sid:
            return {"status": "waiting_for_input", "message": "Please specify a meeting session ID.", "data": {}, "tool_calls": []}
        res = full_mcp.invoke("get_meeting_status", {"session_id": sid}, db=db)
        return {"status": "completed", "message": f"Session #{sid} has {len(res.get('recordings', []))} recording(s).", "data": res, "tool_calls": [{"tool": "get_meeting_status"}]}


class TranscriptionSkill(BaseSkill):
    name = "TranscriptionSkill"
    description = "Retrieves transcription jobs and segments for a meeting session."
    supported_intents = {"transcription"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        sid = entities.get("session_id")
        if not sid:
            return {"status": "waiting_for_input", "message": "Please specify a meeting session ID.", "data": {}, "tool_calls": []}
        res = full_mcp.invoke("get_meeting_transcript_segments", {"session_id": sid}, db=db)
        return {"status": "completed", "message": f"Retrieved {res['count']} transcript segment(s).", "data": res, "tool_calls": [{"tool": "get_meeting_transcript_segments"}]}


class TranscriptManagementSkill(BaseSkill):
    name = "TranscriptManagementSkill"
    description = "Manages unified transcript segments and corrections."
    supported_intents = {"transcript_management"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return TranscriptionSkill().execute(db, params, context)


class SpeakerMappingSkill(BaseSkill):
    name = "SpeakerMappingSkill"
    description = "Inspects speaker diarization mappings for a meeting session."
    supported_intents = {"speaker_mapping"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        sid = entities.get("session_id")
        if not sid:
            return {"status": "waiting_for_input", "message": "Please specify a meeting session ID.", "data": {}, "tool_calls": []}
        res = full_mcp.invoke("get_meeting_status", {"session_id": sid}, db=db)
        return {"status": "completed", "message": f"Session #{sid} has {len(res.get('speaker_mappings', []))} speaker mapping(s).", "data": res, "tool_calls": [{"tool": "get_meeting_status"}]}


class InterviewAnalysisSkill(BaseSkill):
    name = "InterviewAnalysisSkill"
    description = "Runs grounded AI analysis on a finalized meeting transcript."
    supported_intents = {"interview_analysis"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        sid = entities.get("session_id")
        if not sid:
            return {"status": "waiting_for_input", "message": "Please specify a meeting session ID to analyze.", "data": {}, "tool_calls": []}
        res = full_mcp.invoke("start_meeting_analysis", {"session_id": sid}, db=db)
        return {"status": "completed", "message": f"Completed grounded AI analysis for meeting session #{sid}.", "data": res, "tool_calls": [{"tool": "start_meeting_analysis"}]}
