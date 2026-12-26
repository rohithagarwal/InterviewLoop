from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.mcp.registry import mcp_registry
from app.security.permissions import Role
from app.ai.skills.base import BaseSkill
from app.ai.orchestration.orchestrator import WorkflowStep, orchestrator


class InterviewSchedulingSkill(BaseSkill):
    name = "InterviewSchedulingSkill"
    description = "Coordinates shortlisted candidate retrieval, interviewer matching, slot finding, approval proposals, and rescheduling."

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        action = params.get("action", "schedule_batch")

        if action == "reschedule":
            candidate_name = params.get("candidate_name")
            interview_id = params.get("interview_id")
            preferred_day = params.get("preferred_day")

            if not interview_id and candidate_name:
                cand = mcp_registry.execute("get_candidate_details", db, Role.RECRUITER, name_query=candidate_name)
                if not cand:
                    return {"status": "needs_clarification", "message": f"Could not find candidate '{candidate_name}'."}
                active_ivs = [
                    iv for iv in cand.get("interviews", [])
                    if iv["status"] in ("pending_approval", "confirmed", "rescheduled")
                ]
                if not active_ivs:
                    return {"status": "not_found", "message": f"{cand['full_name']} has no active interview to reschedule."}
                interview_id = active_ivs[-1]["id"]

            if not interview_id:
                return {"status": "needs_clarification", "message": "Please specify which candidate or interview ID to reschedule."}

            res = mcp_registry.execute(
                "reschedule_interview",
                db,
                Role.RECRUITER,
                interview_id=interview_id,
                preferred_day=preferred_day,
            )
            return {
                "status": "awaiting_approval" if res.get("rescheduled") else "conflict",
                "action": "reschedule",
                "reschedule_result": res,
                "message": (
                    f"Found a new slot for Interview #{interview_id} at {res.get('new_start')}. Please approve to confirm."
                    if res.get("rescheduled")
                    else res.get("reason", "No alternative slot available.")
                ),
            }

        if action == "cancel":
            interview_id = params.get("interview_id")
            if not interview_id:
                return {"status": "needs_clarification", "message": "Please specify which interview ID to cancel."}
            res = mcp_registry.execute("cancel_interview", db, Role.RECRUITER, interview_id=interview_id)
            return {"status": "completed", "action": "cancel", "result": res}

        # Default: schedule_batch via WorkflowOrchestrator
        job_query = params.get("job_title_query") or "Python"
        duration = int(params.get("duration_minutes", 30))
        round_name = params.get("round_name", "First Round Technical")

        steps = [
            WorkflowStep(
                name="shortlisted",
                fn=lambda _ctx: mcp_registry.execute(
                    "get_shortlisted_candidates", db, Role.RECRUITER, title_query=job_query
                ),
            ),
            WorkflowStep(
                name="interviewers",
                fn=lambda _ctx: mcp_registry.execute("get_interviewers", db, Role.RECRUITER),
            ),
            WorkflowStep(
                name="proposals",
                depends_on=["shortlisted", "interviewers"],
                fn=lambda ctx: mcp_registry.execute(
                    "create_interview_booking",
                    db,
                    Role.RECRUITER,
                    candidate_ids=[c["id"] for c in (ctx.get("shortlisted") or [])],
                    duration_minutes=duration,
                    round_name=round_name,
                )
                if ctx.get("shortlisted")
                else {"proposed": [], "conflicts": []},
            ),
        ]

        wf = orchestrator.run(
            db=db,
            workflow_name="batch_interview_scheduling",
            intent_name="schedule_interviews",
            steps=steps,
            requires_approval=True,
        )
        prop_res = wf["results"].get("proposals") or {"proposed": [], "conflicts": []}
        return {
            "status": "awaiting_approval" if prop_res["proposed"] else "no_proposals",
            "action": "schedule_batch",
            "workflow_execution_id": wf["execution_id"],
            "proposed": prop_res["proposed"],
            "conflicts": prop_res["conflicts"],
            "message": (
                f"Prepared {len(prop_res['proposed'])} interview proposal(s) awaiting recruiter approval."
                if prop_res["proposed"]
                else "No new shortlisted candidates could be scheduled without conflicts."
            ),
        }
