from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.mcp.registry import mcp_registry
from app.security.permissions import Role
from app.ai.providers.llm_service import llm_service
from app.ai.skills.base import BaseSkill


class InterviewIntegritySkill(BaseSkill):
    name = "InterviewIntegritySkill"
    description = "Manages transparent browser integrity events, human-reviewable reports, and contextual follow-up probes."

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        action = params.get("action", "report")
        interview_id = params.get("interview_id")
        if not interview_id:
            return {"status": "needs_clarification", "message": "Please specify an interview ID for Integrity Mode."}

        if action == "follow_up":
            question = params.get("question", "")
            answer = params.get("candidate_answer", "")
            follow_up = self.generate_follow_up(question, answer)
            return {"status": "completed", "follow_up_question": follow_up}

        report = mcp_registry.execute("generate_integrity_report", db, Role.RECRUITER, interview_id=interview_id)
        return {"status": "completed", "report": report}

    def generate_follow_up(self, question: str, candidate_answer: str) -> str:
        llm_out = llm_service.generate_json(
            prompt=(
                f"Question asked: {question}\nCandidate answer: {candidate_answer}\n"
                "Generate one concise practical follow-up question to verify real understanding. "
                "Return JSON: {\"follow_up_question\": \"...\"}"
            ),
            system_instruction="You are an interview integrity follow-up assistant.",
        )
        if llm_out and llm_out.get("follow_up_question"):
            return llm_out["follow_up_question"]

        q_lower = question.lower()
        if "decorator" in q_lower:
            return "Can you demonstrate a decorator that measures function execution time and preserves metadata with functools.wraps?"
        if "async" in q_lower:
            return "What happens to concurrent requests if a blocking HTTP call is made inside that async function, and how would you fix it?"
        if "react" in q_lower or "hook" in q_lower:
            return "How would you prevent unnecessary re-renders if this component receives a new callback prop on every parent render?"
        return "Can you walk through a concrete code example or edge case that illustrates your explanation?"
