from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.mcp.registry import mcp_registry
from app.security.permissions import Role
from app.ai.skills.base import BaseSkill


class InterviewCopilotSkill(BaseSkill):
    name = "InterviewCopilotSkill"
    description = "Assists interviewers during live sessions with guide access, note taking, and dynamic follow-up suggestions."

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        interview_id = params.get("interview_id")
        if not interview_id:
            return {"status": "needs_clarification", "message": "Please specify an interview ID for Copilot."}

        details = mcp_registry.execute("get_interview_details", db, Role.INTERVIEWER, interview_id=interview_id)
        if not details:
            return {"status": "not_found", "message": f"Interview #{interview_id} not found."}

        return {
            "status": "completed",
            "interview": details,
            "suggested_follow_ups": [
                "Ask for a concrete production example or edge case.",
                "Probe how they would test and monitor this behaviour.",
            ],
        }
