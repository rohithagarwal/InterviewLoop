import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.guardrails.approval import approval_service
from app.mcp.server import full_mcp
from app.models.email import EmailMessage
from app.models.entities import Interview
from app.security.permissions import Role
from app.ai.providers.llm_service import llm_service
from app.ai.skills.base import BaseSkill, SkillInput, SkillOutput


class _DraftSchema(BaseModel):
    subject: str
    body: str


class CandidateEmailSkill(BaseSkill):
    name = "CandidateEmailSkill"
    description = "Drafts, refines, sends (with explicit approval), and retrieves candidate emails inside the AI Coordinator."
    supported_intents = {"candidate_email"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        message = params.get("message", "")
        session_id = params.get("session_id", "default")
        last_entities = (context or {}).get("last_entities") or {}
        action = entities.get("requested_action") or "draft"
        tool_calls: List[Dict[str, Any]] = []

        cand_id = entities.get("candidate_id") or last_entities.get("candidate_id")
        draft_id = entities.get("active_email_draft_id") or last_entities.get("active_email_draft_id")

        # 1. History lookup ("Show me what we sent him.")
        if action == "history":
            res = full_mcp.invoke("list_candidate_emails", {"candidate_id": cand_id}, db=db)
            tool_calls.append({"tool": "list_candidate_emails", "count": res["count"]})
            items = res["items"]
            if not items:
                return {
                    "status": "completed",
                    "message": "No email drafts or sent emails were found for this candidate.",
                    "data": {"kind": "email_history", "items": []},
                    "tool_calls": tool_calls,
                    "result_items": [],
                }
            lines = [f"- #{em['id']} [{em['status']}] {em['subject']} (to {em['recipient_email']})" for em in items]
            return {
                "status": "completed",
                "message": "Email activity:\n" + "\n".join(lines),
                "data": {"kind": "email_history", "items": items},
                "tool_calls": tool_calls,
                "result_items": [],
            }

        # 2. Explicit send confirmation ("Yes, send it.") — only when an active draft exists
        # If user says "Send Rahul an interview confirmation" with no active draft, create the draft first!
        if action == "send" and not draft_id and cand_id:
            action = "draft"

        if action == "send":
            if not draft_id:
                return {
                    "status": "waiting_for_input",
                    "message": "There is no active email draft to send. Ask me to draft an email for a candidate first.",
                    "data": {},
                    "tool_calls": tool_calls,
                    "result_items": [],
                }
            em = db.query(EmailMessage).filter(EmailMessage.id == int(draft_id)).first()
            if not em:
                return {"status": "failed", "message": "Active email draft was not found.", "data": {}, "tool_calls": tool_calls, "result_items": []}
            app_req = approval_service.create_request(
                db=db,
                action_type="send_candidate_email",
                requested_operation=f"Send email '{em.subject}' to {em.recipient_email}",
                entity_type="email_message",
                entity_id=em.id,
                parameters={
                    "draft_id": em.id,
                    "recipient_email": em.recipient_email,
                    "subject": em.subject,
                    "body": em.body,
                },
                requesting_user="Recruiter",
            )
            send_res = full_mcp.invoke(
                "send_candidate_email",
                {"draft_id": em.id, "approval_id": app_req.id, "approver": "Recruiter"},
                db=db,
            )
            tool_calls.append({"tool": "send_candidate_email", "status": send_res["status"]})
            return {
                "status": "completed" if send_res["ok"] else "degraded",
                "message": send_res["message"],
                "data": {"kind": "email_sent", "result": send_res},
                "tool_calls": tool_calls,
                "result_items": [],
            }

        # 3. Draft or Refine email
        if not cand_id and not draft_id:
            return {
                "status": "waiting_for_input",
                "message": "Which candidate should I draft this email for?",
                "data": {},
                "tool_calls": tool_calls,
                "result_items": [],
            }

        cand_res = full_mcp.invoke("get_candidate_details", {"candidate_id": cand_id}, db=db) if cand_id else {"found": False}
        tool_calls.append({"tool": "get_candidate_details", "candidate_id": cand_id})
        cand = cand_res.get("item")
        if not cand and draft_id:
            em_existing = db.query(EmailMessage).filter(EmailMessage.id == int(draft_id)).first()
            if em_existing:
                cand = full_mcp.invoke("get_candidate_details", {"candidate_id": em_existing.candidate_id}, db=db).get("item")

        if not cand:
            return {"status": "failed", "message": "Candidate record not found.", "data": {}, "tool_calls": tool_calls, "result_items": []}

        latest_iv = (
            db.query(Interview)
            .filter(Interview.candidate_id == cand["id"])
            .order_by(Interview.id.desc())
            .first()
        )
        existing_draft = db.query(EmailMessage).filter(EmailMessage.id == int(draft_id)).first() if (action == "refine" and draft_id) else None

        subject, body = self._compose_draft(cand, latest_iv, message, existing_draft)

        saved = full_mcp.invoke(
            "draft_candidate_email",
            {
                "candidate_id": cand["id"],
                "interview_id": latest_iv.id if latest_iv else None,
                "session_id": session_id,
                "subject": subject,
                "body": body,
                "draft_id": existing_draft.id if existing_draft else None,
            },
            db=db,
        )
        tool_calls.append({"tool": "draft_candidate_email", "draft_id": saved["draft_id"]})

        return {
            "status": "waiting_for_approval",
            "message": f"Prepared an email draft for {cand['full_name']} ({cand['email']}). Review or edit it below, then approve to send.",
            "data": {"kind": "email_draft", "draft": saved},
            "tool_calls": tool_calls,
            "result_items": [{"type": "candidate", "id": cand["id"], "label": cand["full_name"]}],
        }

    def _compose_draft(
        self,
        cand: Dict[str, Any],
        iv: Optional[Interview],
        instruction: str,
        existing_draft: Optional[EmailMessage],
    ) -> tuple[str, str]:
        iv_info = (
            f"Round: {iv.round_name}, Time: {iv.scheduled_start.isoformat() if iv.scheduled_start else 'TBD'}, "
            f"Meeting Link: {iv.meeting_link or 'TBD'}"
            if iv
            else "No scheduled interview yet."
        )
        if llm_service.is_gemini_enabled:
            prior = f"Current Subject: {existing_draft.subject}\nCurrent Body:\n{existing_draft.body}\n\n" if existing_draft else ""
            res = llm_service.generate_structured(
                prompt=(
                    f"Write or refine a recruiter email to {cand['full_name']} ({cand['email']}) "
                    f"for role {cand.get('job_title') or 'the position'}.\n"
                    f"Verified interview details: {iv_info}\n"
                    f"{prior}Recruiter instruction: {instruction}\n"
                    "Do not invent meeting links or dates not in the verified details unless the recruiter explicitly requested a new time."
                ),
                response_schema=_DraftSchema,
                system_instruction="You are InterviewLoop's Candidate Email Assistant. Output strict JSON with subject and body.",
            )
            if res.ok and res.data is not None:
                parsed: _DraftSchema = res.data  # type: ignore
                return parsed.subject, parsed.body

        # Deterministic grounded draft / refinement fallback
        if existing_draft:
            subject = existing_draft.subject
            body = existing_draft.body
            lower = instruction.lower()
            if "meeting link" in lower and iv and iv.meeting_link and iv.meeting_link not in body:
                body += f"\nMeeting Link: {iv.meeting_link}"
            if "professional" in lower:
                body = body.replace("Hi ", "Dear ").replace("Thanks,", "Best regards,\nThe InterviewLoop Recruiting Team")
            time_match = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b", lower)
            if time_match:
                new_time = time_match.group(1).upper()
                body = re.sub(r"Time:\s*[^\n]+", f"Time: {new_time}", body)
                if "Time:" not in body:
                    body += f"\nUpdated Time: {new_time}"
            return subject, body

        role = cand.get("job_title") or "your application"
        when = iv.scheduled_start.strftime("%Y-%m-%d %H:%M UTC") if (iv and iv.scheduled_start) else "to be confirmed"
        subject = f"Interview Confirmation: {role} — {cand['full_name']}"
        body = (
            f"Hi {cand['full_name']},\n\n"
            f"We are pleased to confirm your interview for the {role} position.\n"
            f"Time: {when}\n"
            + (f"Meeting Link: {iv.meeting_link}\n" if (iv and iv.meeting_link and "link" in instruction.lower()) else "")
            + "\nPlease let us know if you need any accommodations.\n\nThanks,\nRecruiting Team"
        )
        return subject, body
