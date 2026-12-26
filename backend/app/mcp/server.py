from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.entities import Availability, Candidate, IntegrityEvent, Interview, Interviewer, Job, ReferenceDocument
from app.security.permissions import Role, check_tool_permission
from app.ai.rag.rag_service import rag_retriever
from app.services.scheduling_engine import find_common_available_slots, propose_interviews_for_candidates


# ---- Strict Pydantic Input & Output Schemas ----

class ListJobsInput(BaseModel):
    status: Optional[str] = "open"


class JobSummaryOut(BaseModel):
    id: int
    title: str
    department: str
    location: str
    experience_level: str
    required_skills: List[str]
    status: str


class GetJobDetailsInput(BaseModel):
    job_id: Optional[int] = None
    title_query: Optional[str] = None


class JobDetailsOut(JobSummaryOut):
    description: str
    reference_material: List[Dict[str, Any]] = Field(default_factory=list)


class ListCandidatesInput(BaseModel):
    job_id: Optional[int] = None
    status: Optional[str] = None
    name_query: Optional[str] = None


class CandidateSummaryOut(BaseModel):
    id: int
    full_name: str
    email: str
    location: str
    years_experience: int
    skills: List[str]
    job_id: Optional[int]
    job_title: Optional[str] = None
    interview_status: str


class GetCandidateDetailsInput(BaseModel):
    candidate_id: Optional[int] = None
    name_query: Optional[str] = None


class CandidateDetailsOut(CandidateSummaryOut):
    phone: str
    notes: str
    interviews: List[Dict[str, Any]] = Field(default_factory=list)


class ListInterviewersInput(BaseModel):
    skill_query: Optional[str] = None
    job_id: Optional[int] = None


class InterviewerSummaryOut(BaseModel):
    id: int
    full_name: str
    email: str
    role_title: str
    specialisations: List[str]
    eligible_rounds: List[str]
    working_hours: Dict[str, Any]
    is_active: bool


class GetInterviewerAvailabilityInput(BaseModel):
    interviewer_id: Optional[int] = None
    job_id: Optional[int] = None
    date_reference: Optional[str] = None


class AvailabilitySlotOut(BaseModel):
    id: int
    interviewer_id: int
    interviewer_name: str
    start_time: str
    end_time: str
    note: str


class ListInterviewsInput(BaseModel):
    status: Optional[str] = None
    candidate_id: Optional[int] = None
    date_reference: Optional[str] = None


class InterviewSummaryOut(BaseModel):
    id: int
    candidate_id: int
    candidate_name: Optional[str]
    interviewer_id: Optional[int]
    interviewer_name: Optional[str]
    job_id: Optional[int]
    job_title: Optional[str]
    round_name: str
    scheduled_start: Optional[str]
    scheduled_end: Optional[str]
    duration_minutes: int
    status: str


class GetInterviewDetailsInput(BaseModel):
    interview_id: int


# ---- Protocol-Compatible MCP Server (Official `mcp` SDK) ----

mcp_server = MCPServer("InterviewLoop-ReadOnly-MCP")


class ReadOnlyMCPToolbox:
    """Read-only MCP-compatible tool server with strict schema validation, authorization, and DB isolation."""

    READ_ONLY_TOOLS = {
        "list_jobs",
        "get_job_details",
        "list_candidates",
        "get_candidate_details",
        "list_interviewers",
        "get_interviewer_availability",
        "list_interviews",
        "get_interview_details",
    }

    def list_tools(self) -> List[Dict[str, str]]:
        return [
            {"name": "list_jobs", "category": "job", "mode": "read_only", "description": "List jobs filtered by status."},
            {"name": "get_job_details", "category": "job", "mode": "read_only", "description": "Get full job description and skills."},
            {"name": "list_candidates", "category": "candidate", "mode": "read_only", "description": "List candidates by job, status, or name."},
            {"name": "get_candidate_details", "category": "candidate", "mode": "read_only", "description": "Get candidate profile and interview history."},
            {"name": "list_interviewers", "category": "interviewer", "mode": "read_only", "description": "List active interviewers and specialisations."},
            {"name": "get_interviewer_availability", "category": "availability", "mode": "read_only", "description": "Get real interviewer availability windows."},
            {"name": "list_interviews", "category": "interview", "mode": "read_only", "description": "List scheduled interviews with optional filters."},
            {"name": "get_interview_details", "category": "interview", "mode": "read_only", "description": "Get details for a specific interview."},
        ]

    def invoke(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        db: Session,
        role: Role = Role.RECRUITER,
    ) -> Dict[str, Any]:
        if tool_name not in self.READ_ONLY_TOOLS:
            raise PermissionError(f"Tool '{tool_name}' is not permitted in read-only Phase 2 runtime.")

        # Reuse existing permission matrix (map new read-only names to existing permission rules)
        perm_alias = {
            "list_jobs": "get_job_details",
            "list_candidates": "get_candidates",
            "list_interviewers": "get_interviewers",
            "list_interviews": "get_interview_details",
        }.get(tool_name, tool_name)
        check_tool_permission(perm_alias, role)

        handlers = {
            "list_jobs": self._list_jobs,
            "get_job_details": self._get_job_details,
            "list_candidates": self._list_candidates,
            "get_candidate_details": self._get_candidate_details,
            "list_interviewers": self._list_interviewers,
            "get_interviewer_availability": self._get_interviewer_availability,
            "list_interviews": self._list_interviews,
            "get_interview_details": self._get_interview_details,
        }
        return handlers[tool_name](db=db, arguments=arguments)

    def _list_jobs(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = ListJobsInput.model_validate(arguments)
        q = db.query(Job)
        if inp.status:
            q = q.filter(Job.status == inp.status)
        rows = q.order_by(Job.id.asc()).all()
        items = [
            JobSummaryOut(
                id=j.id,
                title=j.title,
                department=j.department,
                location=j.location,
                experience_level=j.experience_level,
                required_skills=list(j.required_skills or []),
                status=j.status,
            ).model_dump()
            for j in rows
        ]
        return {"items": items, "count": len(items)}

    def _get_job_details(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = GetJobDetailsInput.model_validate(arguments)
        q = db.query(Job)
        if inp.job_id is not None:
            j = q.filter(Job.id == inp.job_id).first()
        elif inp.title_query:
            j = q.filter(Job.title.ilike(f"%{inp.title_query}%")).first()
        else:
            return {"found": False, "item": None}
        if not j:
            return {"found": False, "item": None}
        item = JobDetailsOut(
            id=j.id,
            title=j.title,
            department=j.department,
            location=j.location,
            experience_level=j.experience_level,
            required_skills=list(j.required_skills or []),
            status=j.status,
            description=j.description,
            reference_material=list(j.reference_material or []),
        ).model_dump()
        return {"found": True, "item": item}

    def _list_candidates(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = ListCandidatesInput.model_validate(arguments)
        q = db.query(Candidate)
        if inp.job_id is not None:
            q = q.filter(Candidate.job_id == inp.job_id)
        if inp.status:
            q = q.filter(Candidate.interview_status == inp.status)
        if inp.name_query:
            q = q.filter(Candidate.full_name.ilike(f"%{inp.name_query}%"))
        rows = q.order_by(Candidate.id.asc()).all()
        items = [
            CandidateSummaryOut(
                id=c.id,
                full_name=c.full_name,
                email=c.email,
                location=c.location,
                years_experience=c.years_experience,
                skills=list(c.skills or []),
                job_id=c.job_id,
                job_title=c.job.title if c.job else None,
                interview_status=c.interview_status,
            ).model_dump()
            for c in rows
        ]
        return {"items": items, "count": len(items)}

    def _get_candidate_details(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = GetCandidateDetailsInput.model_validate(arguments)
        q = db.query(Candidate)
        if inp.candidate_id is not None:
            c = q.filter(Candidate.id == inp.candidate_id).first()
        elif inp.name_query:
            c = q.filter(Candidate.full_name.ilike(f"%{inp.name_query}%")).first()
        else:
            return {"found": False, "item": None}
        if not c:
            return {"found": False, "item": None}
        interviews = [
            {
                "id": iv.id,
                "round_name": iv.round_name,
                "status": iv.status,
                "scheduled_start": iv.scheduled_start.isoformat() if iv.scheduled_start else None,
            }
            for iv in db.query(Interview).filter(Interview.candidate_id == c.id).all()
        ]
        item = CandidateDetailsOut(
            id=c.id,
            full_name=c.full_name,
            email=c.email,
            location=c.location,
            years_experience=c.years_experience,
            skills=list(c.skills or []),
            job_id=c.job_id,
            job_title=c.job.title if c.job else None,
            interview_status=c.interview_status,
            phone=c.phone,
            notes=c.notes,
            interviews=interviews,
        ).model_dump()
        return {"found": True, "item": item}

    def _list_interviewers(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = ListInterviewersInput.model_validate(arguments)
        rows = db.query(Interviewer).filter(Interviewer.is_active.is_(True)).order_by(Interviewer.id.asc()).all()
        req_skills: List[str] = []
        if inp.job_id is not None:
            job = db.query(Job).filter(Job.id == inp.job_id).first()
            if job:
                req_skills = [s.lower() for s in (job.required_skills or [])]
        if inp.skill_query:
            req_skills.append(inp.skill_query.lower())

        items = []
        for iv in rows:
            specs_lower = [s.lower() for s in (iv.specialisations or [])]
            if req_skills and not any(rs in specs_lower for rs in req_skills):
                continue
            items.append(
                InterviewerSummaryOut(
                    id=iv.id,
                    full_name=iv.full_name,
                    email=iv.email,
                    role_title=iv.role_title,
                    specialisations=list(iv.specialisations or []),
                    eligible_rounds=list(iv.eligible_rounds or []),
                    working_hours=dict(iv.working_hours or {}),
                    is_active=iv.is_active,
                ).model_dump()
            )
        return {"items": items, "count": len(items)}

    def _get_interviewer_availability(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = GetInterviewerAvailabilityInput.model_validate(arguments)
        q = db.query(Availability).join(Interviewer).filter(Availability.is_available.is_(True), Interviewer.is_active.is_(True))

        if inp.interviewer_id is not None:
            q = q.filter(Availability.interviewer_id == inp.interviewer_id)

        if inp.job_id is not None:
            job = db.query(Job).filter(Job.id == inp.job_id).first()
            if job and job.required_skills:
                req = {s.lower() for s in job.required_skills}
                matching_ids = [
                    iv.id
                    for iv in db.query(Interviewer).filter(Interviewer.is_active.is_(True)).all()
                    if req.intersection({s.lower() for s in (iv.specialisations or [])})
                ]
                if not matching_ids:
                    return {"items": [], "count": 0}
                q = q.filter(Availability.interviewer_id.in_(matching_ids))

        now = datetime.utcnow()
        if inp.date_reference == "tomorrow":
            start_day = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            end_day = start_day + timedelta(days=1)
            q = q.filter(Availability.start_time >= start_day, Availability.start_time < end_day)
        elif inp.date_reference == "today":
            start_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end_day = start_day + timedelta(days=1)
            q = q.filter(Availability.start_time >= start_day, Availability.start_time < end_day)

        rows = q.order_by(Availability.start_time.asc()).all()
        items = [
            AvailabilitySlotOut(
                id=r.id,
                interviewer_id=r.interviewer_id,
                interviewer_name=r.interviewer.full_name if r.interviewer else "Unknown",
                start_time=r.start_time.isoformat(),
                end_time=r.end_time.isoformat(),
                note=r.note,
            ).model_dump()
            for r in rows
        ]
        return {"items": items, "count": len(items)}

    def _list_interviews(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = ListInterviewsInput.model_validate(arguments)
        q = db.query(Interview)
        if inp.status:
            q = q.filter(Interview.status == inp.status)
        if inp.candidate_id is not None:
            q = q.filter(Interview.candidate_id == inp.candidate_id)

        now = datetime.utcnow()
        if inp.date_reference == "this week":
            week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            week_end = week_start + timedelta(days=7)
            q = q.filter(Interview.scheduled_start >= week_start, Interview.scheduled_start < week_end)
        elif inp.date_reference == "tomorrow":
            day_start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)
            q = q.filter(Interview.scheduled_start >= day_start, Interview.scheduled_start < day_end)

        rows = q.order_by(Interview.scheduled_start.asc()).all()
        items = [
            InterviewSummaryOut(
                id=iv.id,
                candidate_id=iv.candidate_id,
                candidate_name=iv.candidate.full_name if iv.candidate else None,
                interviewer_id=iv.interviewer_id,
                interviewer_name=iv.interviewer.full_name if iv.interviewer else None,
                job_id=iv.job_id,
                job_title=iv.job.title if iv.job else None,
                round_name=iv.round_name,
                scheduled_start=iv.scheduled_start.isoformat() if iv.scheduled_start else None,
                scheduled_end=iv.scheduled_end.isoformat() if iv.scheduled_end else None,
                duration_minutes=iv.duration_minutes,
                status=iv.status,
            ).model_dump()
            for iv in rows
        ]
        return {"items": items, "count": len(items)}

    def _get_interview_details(self, db: Session, arguments: Dict[str, Any]) -> Dict[str, Any]:
        inp = GetInterviewDetailsInput.model_validate(arguments)
        iv = db.query(Interview).filter(Interview.id == inp.interview_id).first()
        if not iv:
            return {"found": False, "item": None}
        item = InterviewSummaryOut(
            id=iv.id,
            candidate_id=iv.candidate_id,
            candidate_name=iv.candidate.full_name if iv.candidate else None,
            interviewer_id=iv.interviewer_id,
            interviewer_name=iv.interviewer.full_name if iv.interviewer else None,
            job_id=iv.job_id,
            job_title=iv.job.title if iv.job else None,
            round_name=iv.round_name,
            scheduled_start=iv.scheduled_start.isoformat() if iv.scheduled_start else None,
            scheduled_end=iv.scheduled_end.isoformat() if iv.scheduled_end else None,
            duration_minutes=iv.duration_minutes,
            status=iv.status,
        ).model_dump()
        return {"found": True, "item": item}


class FullMCPToolbox(ReadOnlyMCPToolbox):
    """Full Mentor-Demo MCP Toolbox including Research RAG, Scheduling, Transcript, and Integrity tools."""

    ALL_TOOLS = ReadOnlyMCPToolbox.READ_ONLY_TOOLS | {
        "find_available_slots",
        "create_interview_booking",
        "get_reference_materials",
        "search_reference_materials",
        "retrieve_job_requirements",
        "get_transcript",
        "get_integrity_report",
        "create_meeting_session",
        "get_meeting_status",
        "request_bot_participation",
        "end_bot_participation",
        "get_meeting_transcript_segments",
        "start_meeting_analysis",
        "draft_candidate_email",
        "send_candidate_email",
        "list_candidate_emails",
    }

    def list_tools(self) -> List[Dict[str, str]]:
        base = super().list_tools()
        extra = [
            {"name": "find_available_slots", "category": "interview", "mode": "read_only", "description": "Calculate conflict-free interview slots."},
            {"name": "create_interview_booking", "category": "interview", "mode": "approval_gated", "description": "Create a pending_approval interview proposal."},
            {"name": "get_reference_materials", "category": "research", "mode": "read_only", "description": "List reference documents for a job."},
            {"name": "search_reference_materials", "category": "research", "mode": "read_only", "description": "Search chunked RAG reference materials."},
            {"name": "retrieve_job_requirements", "category": "research", "mode": "read_only", "description": "Retrieve job skills and competencies."},
            {"name": "get_transcript", "category": "transcript", "mode": "read_only", "description": "Retrieve transcript for an interview."},
            {"name": "get_integrity_report", "category": "integrity", "mode": "read_only", "description": "Retrieve browser integrity event timeline."},
            {"name": "create_meeting_session", "category": "meeting", "mode": "write", "description": "Create a meeting capture session."},
            {"name": "get_meeting_status", "category": "meeting", "mode": "read_only", "description": "Check meeting session lifecycle & consent status."},
            {"name": "request_bot_participation", "category": "meeting", "mode": "approval_gated", "description": "Request external bot to join (requires consent)."},
            {"name": "end_bot_participation", "category": "meeting", "mode": "write", "description": "Stop external bot participation."},
            {"name": "get_meeting_transcript_segments", "category": "meeting", "mode": "read_only", "description": "Retrieve timestamped transcript segments."},
            {"name": "start_meeting_analysis", "category": "meeting", "mode": "write", "description": "Run grounded AI analysis on meeting transcript."},
            {"name": "draft_candidate_email", "category": "email", "mode": "write", "description": "Create or update a candidate email draft."},
            {"name": "send_candidate_email", "category": "email", "mode": "approval_gated", "description": "Send an explicitly approved candidate email."},
            {"name": "list_candidate_emails", "category": "email", "mode": "read_only", "description": "List persisted email drafts and sent emails for a candidate."},
        ]
        return base + extra

    def invoke(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        db: Session,
        role: Role = Role.RECRUITER,
    ) -> Dict[str, Any]:
        if tool_name in self.READ_ONLY_TOOLS:
            return super().invoke(tool_name, arguments, db, role)
        if tool_name not in self.ALL_TOOLS:
            raise PermissionError(f"Unknown or unauthorized MCP tool '{tool_name}'.")

        perm_alias = {
            "get_reference_materials": "retrieve_interview_reference",
            "search_reference_materials": "retrieve_interview_reference",
            "retrieve_job_requirements": "search_job_knowledge",
            "get_transcript": "get_interview_transcript",
            "get_integrity_report": "generate_integrity_report",
        }.get(tool_name, tool_name)
        check_tool_permission(perm_alias, role)

        if tool_name == "find_available_slots":
            slots = find_common_available_slots(
                db,
                interviewer_id=int(arguments["interviewer_id"]),
                duration_minutes=int(arguments.get("duration_minutes", 30)),
                days_ahead=int(arguments.get("days_ahead", 10)),
                candidate_id=arguments.get("candidate_id"),
            )
            return {"items": slots, "count": len(slots)}

        if tool_name == "create_interview_booking":
            cands = db.query(Candidate).filter(Candidate.id.in_(arguments["candidate_ids"])).all()
            proposed, conflicts = propose_interviews_for_candidates(
                db,
                candidates=cands,
                duration_minutes=int(arguments.get("duration_minutes", 30)),
                round_name=arguments.get("round_name", "First Round Technical"),
            )
            return {"proposed": proposed, "conflicts": conflicts, "count": len(proposed)}

        if tool_name == "get_reference_materials":
            q = db.query(ReferenceDocument)
            if arguments.get("job_id") is not None:
                q = q.filter((ReferenceDocument.job_id == arguments["job_id"]) | (ReferenceDocument.job_id.is_(None)))
            docs = q.all()
            return {
                "items": [{"id": d.id, "title": d.title, "source_type": d.source_type, "chunk_count": len(d.chunks or [])} for d in docs],
                "count": len(docs),
            }

        if tool_name == "search_reference_materials":
            hits = rag_retriever.search(
                db,
                query=arguments.get("query", ""),
                job_id=arguments.get("job_id"),
                top_k=int(arguments.get("top_k", 4)),
            )
            return {"items": hits, "count": len(hits)}

        if tool_name == "retrieve_job_requirements":
            job = db.query(Job).filter(Job.id == int(arguments["job_id"])).first()
            if not job:
                return {"found": False, "item": None}
            return {
                "found": True,
                "item": {
                    "id": job.id,
                    "title": job.title,
                    "required_skills": list(job.required_skills or []),
                    "description": job.description,
                },
            }

        if tool_name == "get_transcript":
            from app.models.entities import InterviewTranscript
            tr = db.query(InterviewTranscript).filter(InterviewTranscript.interview_id == int(arguments["interview_id"])).first()
            if not tr:
                return {"found": False, "item": None}
            return {"found": True, "item": {"id": tr.id, "interview_id": tr.interview_id, "raw_text": tr.raw_text}}

        if tool_name == "get_integrity_report":
            events = (
                db.query(IntegrityEvent)
                .filter(IntegrityEvent.interview_id == int(arguments["interview_id"]))
                .order_by(IntegrityEvent.occurred_at.asc())
                .all()
            )
            return {
                "items": [{"id": e.id, "event_type": e.event_type, "severity": e.severity, "occurred_at": e.occurred_at.isoformat()} for e in events],
                "count": len(events),
            }

        if tool_name == "create_meeting_session":
            from app.api.meeting_routes import MeetingSessionCreate, create_meeting_session as _create_ms
            return _create_ms(MeetingSessionCreate(**arguments), db=db)

        if tool_name == "get_meeting_status":
            from app.api.meeting_routes import get_meeting_session as _get_ms
            return _get_ms(int(arguments["session_id"]), db=db)

        if tool_name == "request_bot_participation":
            from app.api.meeting_routes import BotJoinRequest, join_meeting_bot as _join_bot
            return _join_bot(int(arguments["session_id"]), BotJoinRequest(bot_name=arguments.get("bot_name", "InterviewLoop Notetaker")), db=db)

        if tool_name == "end_bot_participation":
            from app.api.meeting_routes import leave_meeting_bot as _leave_bot
            return _leave_bot(int(arguments["session_id"]), db=db)

        if tool_name == "get_meeting_transcript_segments":
            from app.models.meeting import TranscriptSegment
            segs = (
                db.query(TranscriptSegment)
                .filter(TranscriptSegment.meeting_session_id == int(arguments["session_id"]))
                .order_by(TranscriptSegment.start_ms.asc())
                .all()
            )
            return {"items": [{"id": s.id, "speaker_label": s.speaker_label, "start_ms": s.start_ms, "text": s.text} for s in segs], "count": len(segs)}

        if tool_name == "start_meeting_analysis":
            from app.api.meeting_routes import analyze_meeting_transcript as _analyze_ms
            return _analyze_ms(int(arguments["session_id"]), db=db)

        if tool_name == "draft_candidate_email":
            from app.models.email import EmailMessage, compute_email_content_hash
            cand_id = int(arguments["candidate_id"])
            cand = db.query(Candidate).filter(Candidate.id == cand_id).first()
            if not cand:
                raise ValueError(f"Candidate #{cand_id} not found.")
            subject = str(arguments["subject"]).strip()
            body = str(arguments["body"]).strip()
            c_hash = compute_email_content_hash(cand.email, subject, body)
            draft_id = arguments.get("draft_id")
            if draft_id:
                em = db.query(EmailMessage).filter(EmailMessage.id == int(draft_id)).first()
                if not em:
                    raise ValueError(f"Email draft #{draft_id} not found.")
                em.subject = subject
                em.body = body
                em.content_hash = c_hash
                em.status = "draft"
                em.approval_id = None  # Editing invalidates any prior approval
            else:
                em = EmailMessage(
                    candidate_id=cand.id,
                    interview_id=arguments.get("interview_id"),
                    session_id=str(arguments.get("session_id") or "default"),
                    recipient_email=cand.email,
                    recipient_name=cand.full_name,
                    subject=subject,
                    body=body,
                    content_hash=c_hash,
                    status="draft",
                )
                db.add(em)
            db.commit()
            db.refresh(em)
            return {
                "draft_id": em.id,
                "candidate_id": em.candidate_id,
                "recipient_name": em.recipient_name,
                "recipient_email": em.recipient_email,
                "subject": em.subject,
                "body": em.body,
                "content_hash": em.content_hash,
                "status": em.status,
            }

        if tool_name == "send_candidate_email":
            from app.ai.guardrails.approval import approval_service
            from app.ai.guardrails.audit import record_guardrail_event
            from app.models.email import EmailMessage, compute_email_content_hash
            from app.services.email_service import email_provider

            draft_id = int(arguments["draft_id"])
            approval_id = int(arguments["approval_id"])
            em = db.query(EmailMessage).filter(EmailMessage.id == draft_id).first()
            if not em:
                raise ValueError(f"Email draft #{draft_id} not found.")

            # Verify content hash matches what was approved
            current_hash = compute_email_content_hash(em.recipient_email, em.subject, em.body)
            if current_hash != em.content_hash:
                raise PermissionError("Email content changed after draft hash; new approval required.")

            approval_service.approve_and_verify(
                db=db,
                approval_id=approval_id,
                approver=str(arguments.get("approver") or "Recruiter"),
                expected_parameters={
                    "draft_id": em.id,
                    "recipient_email": em.recipient_email,
                    "subject": em.subject,
                    "body": em.body,
                },
            )
            send_res = email_provider.send_email(em.recipient_email, em.subject, em.body)
            em.approval_id = approval_id
            em.provider_name = send_res.provider_name
            if send_res.ok:
                em.status = "sent"
                em.provider_message_id = send_res.provider_message_id
                em.sent_at = datetime.utcnow()
                em.error_message = ""
            elif send_res.error_code == "email_provider_not_configured":
                em.status = "unconfigured"
                em.error_message = send_res.message
            else:
                em.status = "failed"
                em.error_message = send_res.message

            approval_service.mark_executed(db, approval_id, {"status": em.status, "email_id": em.id})
            record_guardrail_event(
                db=db,
                correlation_id=f"email-{em.id}",
                event_type="email_submission",
                guardrail_id="hitl_email_approval_guard",
                outcome="allowed" if send_res.ok else "degraded",
                reason_code=send_res.error_code or "sent",
                actor=str(arguments.get("approver") or "Recruiter"),
                entity_ref=f"email:{em.id}",
            )
            db.commit()
            return {
                "ok": send_res.ok,
                "email_id": em.id,
                "status": em.status,
                "provider_name": em.provider_name,
                "provider_message_id": em.provider_message_id,
                "error_code": send_res.error_code,
                "message": send_res.message,
                "recipient_email": em.recipient_email,
                "subject": em.subject,
            }

        if tool_name == "list_candidate_emails":
            from app.models.email import EmailMessage
            q = db.query(EmailMessage)
            if arguments.get("candidate_id") is not None:
                q = q.filter(EmailMessage.candidate_id == int(arguments["candidate_id"]))
            rows = q.order_by(EmailMessage.id.desc()).limit(10).all()
            return {
                "items": [
                    {
                        "id": r.id,
                        "candidate_id": r.candidate_id,
                        "recipient_name": r.recipient_name,
                        "recipient_email": r.recipient_email,
                        "subject": r.subject,
                        "body": r.body,
                        "status": r.status,
                        "sent_at": r.sent_at.isoformat() if r.sent_at else None,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in rows
                ],
                "count": len(rows),
            }

        raise ValueError(f"Unhandled tool '{tool_name}'.")


read_only_mcp = ReadOnlyMCPToolbox()
full_mcp = FullMCPToolbox()


# Register the 8 tools on the official FastMCP server instance for protocol transport compatibility
@mcp_server.tool()
def list_jobs(status: Optional[str] = "open") -> Dict[str, Any]:
    """List jobs filtered by status."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("list_jobs", {"status": status}, db)
    finally:
        db.close()


@mcp_server.tool()
def get_job_details(job_id: Optional[int] = None, title_query: Optional[str] = None) -> Dict[str, Any]:
    """Get full job description and required skills."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("get_job_details", {"job_id": job_id, "title_query": title_query}, db)
    finally:
        db.close()


@mcp_server.tool()
def list_candidates(job_id: Optional[int] = None, status: Optional[str] = None, name_query: Optional[str] = None) -> Dict[str, Any]:
    """List candidates filtered by job, status, or name."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("list_candidates", {"job_id": job_id, "status": status, "name_query": name_query}, db)
    finally:
        db.close()


@mcp_server.tool()
def get_candidate_details(candidate_id: Optional[int] = None, name_query: Optional[str] = None) -> Dict[str, Any]:
    """Get candidate profile and interview history."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("get_candidate_details", {"candidate_id": candidate_id, "name_query": name_query}, db)
    finally:
        db.close()


@mcp_server.tool()
def list_interviewers(skill_query: Optional[str] = None, job_id: Optional[int] = None) -> Dict[str, Any]:
    """List active interviewers and specialisations."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("list_interviewers", {"skill_query": skill_query, "job_id": job_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def get_interviewer_availability(interviewer_id: Optional[int] = None, job_id: Optional[int] = None, date_reference: Optional[str] = None) -> Dict[str, Any]:
    """Get interviewer availability windows."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("get_interviewer_availability", {"interviewer_id": interviewer_id, "job_id": job_id, "date_reference": date_reference}, db)
    finally:
        db.close()


@mcp_server.tool()
def list_interviews(status: Optional[str] = None, candidate_id: Optional[int] = None, date_reference: Optional[str] = None) -> Dict[str, Any]:
    """List scheduled interviews."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("list_interviews", {"status": status, "candidate_id": candidate_id, "date_reference": date_reference}, db)
    finally:
        db.close()


@mcp_server.tool()
def get_interview_details(interview_id: int) -> Dict[str, Any]:
    """Get details for a specific interview."""
    db = SessionLocal()
    try:
        return read_only_mcp.invoke("get_interview_details", {"interview_id": interview_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def find_available_slots(interviewer_id: int, duration_minutes: int = 30, days_ahead: int = 10, candidate_id: Optional[int] = None) -> Dict[str, Any]:
    """Calculate conflict-free interview slots."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("find_available_slots", {"interviewer_id": interviewer_id, "duration_minutes": duration_minutes, "days_ahead": days_ahead, "candidate_id": candidate_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def create_interview_booking(candidate_ids: List[int], duration_minutes: int = 30, round_name: str = "First Round Technical") -> Dict[str, Any]:
    """Create a pending_approval interview proposal."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("create_interview_booking", {"candidate_ids": candidate_ids, "duration_minutes": duration_minutes, "round_name": round_name}, db)
    finally:
        db.close()


@mcp_server.tool()
def get_reference_materials(job_id: Optional[int] = None) -> Dict[str, Any]:
    """List RAG reference documents for a job."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("get_reference_materials", {"job_id": job_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def search_reference_materials(query: str, job_id: Optional[int] = None, top_k: int = 4) -> Dict[str, Any]:
    """Search chunked RAG reference materials."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("search_reference_materials", {"query": query, "job_id": job_id, "top_k": top_k}, db)
    finally:
        db.close()


@mcp_server.tool()
def retrieve_job_requirements(job_id: int) -> Dict[str, Any]:
    """Retrieve job skills and description."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("retrieve_job_requirements", {"job_id": job_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def get_transcript(interview_id: int) -> Dict[str, Any]:
    """Retrieve transcript for an interview."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("get_transcript", {"interview_id": interview_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def get_integrity_report(interview_id: int) -> Dict[str, Any]:
    """Retrieve browser integrity event timeline."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("get_integrity_report", {"interview_id": interview_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def draft_candidate_email(candidate_id: int, subject: str, body: str, draft_id: Optional[int] = None) -> Dict[str, Any]:
    """Create or update a candidate email draft."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("draft_candidate_email", {"candidate_id": candidate_id, "subject": subject, "body": body, "draft_id": draft_id}, db)
    finally:
        db.close()


@mcp_server.tool()
def send_candidate_email(draft_id: int, approval_id: int, approver: str = "Recruiter") -> Dict[str, Any]:
    """Send an explicitly approved candidate email."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("send_candidate_email", {"draft_id": draft_id, "approval_id": approval_id, "approver": approver}, db)
    finally:
        db.close()


@mcp_server.tool()
def list_candidate_emails(candidate_id: Optional[int] = None) -> Dict[str, Any]:
    """List persisted email drafts and sent emails for a candidate."""
    db = SessionLocal()
    try:
        return full_mcp.invoke("list_candidate_emails", {"candidate_id": candidate_id}, db)
    finally:
        db.close()
