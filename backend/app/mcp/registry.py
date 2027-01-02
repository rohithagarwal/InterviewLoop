from datetime import datetime
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.entities import (
    Availability,
    Candidate,
    IntegrityEvent,
    Interview,
    InterviewBooking,
    InterviewFeedback,
    InterviewGuide,
    InterviewSummary,
    InterviewTranscript,
    Interviewer,
    Job,
)
from app.security.permissions import Role, check_tool_permission
from app.services.scheduling_engine import (
    find_common_available_slots,
    propose_interviews_for_candidates,
)


class MCPToolDefinition(BaseModel):
    name: str
    category: str
    description: str


class MCPToolRegistry:
    """Central registry of typed, permission-checked MCP tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, Callable[..., Any]] = {}
        self._meta: Dict[str, MCPToolDefinition] = {}
        self._register_builtin_tools()

    def register(self, name: str, category: str, description: str, fn: Callable[..., Any]) -> None:
        self._tools[name] = fn
        self._meta[name] = MCPToolDefinition(name=name, category=category, description=description)

    def list_tools(self) -> List[Dict[str, str]]:
        return [m.model_dump() for m in self._meta.values()]

    def execute(self, name: str, db: Session, role: Role = Role.RECRUITER, **kwargs: Any) -> Any:
        check_tool_permission(name, role)
        fn = self._tools.get(name)
        if not fn:
            raise ValueError(f"Tool '{name}' is not registered.")
        return fn(db=db, **kwargs)

    def _register_builtin_tools(self) -> None:
        # Candidate operations
        self.register("get_candidates", "candidate", "List candidates with optional status or job filter.", self._get_candidates)
        self.register("get_candidate_details", "candidate", "Retrieve candidate profile and interview history.", self._get_candidate_details)
        self.register("create_candidate", "candidate", "Create a new candidate record.", self._create_candidate)
        self.register("update_candidate", "candidate", "Update an existing candidate record.", self._update_candidate)

        # Job operations
        self.register("get_job_details", "job", "Retrieve job description, required skills, and references.", self._get_job_details)
        self.register("get_shortlisted_candidates", "job", "Retrieve shortlisted candidates for a job.", self._get_shortlisted_candidates)

        # Interview operations
        self.register("get_interviewers", "interview", "List active interviewers and specialisations.", self._get_interviewers)
        self.register("get_interviewer_availability", "interview", "Retrieve interviewer availability windows.", self._get_interviewer_availability)
        self.register("find_available_slots", "interview", "Find conflict-free time slots for an interviewer.", self._find_available_slots)
        self.register("create_interview_booking", "interview", "Propose or confirm interview bookings.", self._create_interview_booking)
        self.register("reschedule_interview", "interview", "Reschedule an existing interview to a free slot.", self._reschedule_interview)
        self.register("cancel_interview", "interview", "Cancel an existing interview booking.", self._cancel_interview)
        self.register("get_interview_details", "interview", "Retrieve full details for an interview.", self._get_interview_details)

        # Preparation operations
        self.register("search_job_knowledge", "preparation", "Search job skills and technical requirements.", self._search_job_knowledge)
        self.register("retrieve_interview_reference", "preparation", "Retrieve grounded reference material for a job.", self._retrieve_interview_reference)
        self.register("save_interview_guide", "preparation", "Save a structured interview guide.", self._save_interview_guide)

        # Intelligence operations
        self.register("store_interview_transcript", "intelligence", "Store an interview transcript.", self._store_interview_transcript)
        self.register("get_interview_transcript", "intelligence", "Retrieve an interview transcript.", self._get_interview_transcript)
        self.register("save_interview_summary", "intelligence", "Save a grounded interview summary.", self._save_interview_summary)
        self.register("save_interviewer_feedback", "intelligence", "Save structured interviewer feedback.", self._save_interviewer_feedback)

        # Integrity operations
        self.register("record_integrity_event", "integrity", "Record a transparent browser integrity event.", self._record_integrity_event)
        self.register("get_integrity_events", "integrity", "Retrieve integrity events for an interview.", self._get_integrity_events)
        self.register("generate_integrity_report", "integrity", "Generate a human-reviewable integrity report.", self._generate_integrity_report)

    # ---- Implementations ----
    def _get_candidates(self, db: Session, status: Optional[str] = None, job_id: Optional[int] = None) -> List[Dict[str, Any]]:
        q = db.query(Candidate)
        if status:
            q = q.filter(Candidate.interview_status == status)
        if job_id:
            q = q.filter(Candidate.job_id == job_id)
        return [
            {
                "id": c.id,
                "full_name": c.full_name,
                "email": c.email,
                "skills": c.skills,
                "years_experience": c.years_experience,
                "job_id": c.job_id,
                "interview_status": c.interview_status,
            }
            for c in q.order_by(Candidate.id.asc()).all()
        ]

    def _get_candidate_details(self, db: Session, candidate_id: Optional[int] = None, name_query: Optional[str] = None) -> Optional[Dict[str, Any]]:
        q = db.query(Candidate)
        if candidate_id:
            c = q.filter(Candidate.id == candidate_id).first()
        elif name_query:
            c = q.filter(Candidate.full_name.ilike(f"%{name_query}%")).first()
        else:
            c = None
        if not c:
            return None
        interviews = db.query(Interview).filter(Interview.candidate_id == c.id).all()
        return {
            "id": c.id,
            "full_name": c.full_name,
            "email": c.email,
            "phone": c.phone,
            "location": c.location,
            "years_experience": c.years_experience,
            "skills": c.skills,
            "job_id": c.job_id,
            "interview_status": c.interview_status,
            "notes": c.notes,
            "interviews": [
                {
                    "id": iv.id,
                    "round_name": iv.round_name,
                    "status": iv.status,
                    "scheduled_start": iv.scheduled_start.isoformat() if iv.scheduled_start else None,
                    "interviewer_id": iv.interviewer_id,
                }
                for iv in interviews
            ],
        }

    def _create_candidate(self, db: Session, **kwargs: Any) -> Dict[str, Any]:
        cand = Candidate(**kwargs, is_synthetic=False)
        db.add(cand)
        db.commit()
        db.refresh(cand)
        return {"id": cand.id, "full_name": cand.full_name, "email": cand.email}

    def _update_candidate(self, db: Session, candidate_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
        if not cand:
            return None
        for k, v in updates.items():
            if hasattr(cand, k) and v is not None:
                setattr(cand, k, v)
        db.commit()
        db.refresh(cand)
        return {"id": cand.id, "full_name": cand.full_name, "interview_status": cand.interview_status}

    def _get_job_details(self, db: Session, job_id: Optional[int] = None, title_query: Optional[str] = None) -> Optional[Dict[str, Any]]:
        q = db.query(Job)
        if job_id:
            j = q.filter(Job.id == job_id).first()
        elif title_query:
            j = q.filter(Job.title.ilike(f"%{title_query}%")).first()
        else:
            j = q.first()
        if not j:
            return None
        return {
            "id": j.id,
            "title": j.title,
            "department": j.department,
            "experience_level": j.experience_level,
            "required_skills": j.required_skills,
            "description": j.description,
            "reference_material": j.reference_material,
        }

    def _get_shortlisted_candidates(self, db: Session, job_id: Optional[int] = None, title_query: Optional[str] = None) -> List[Dict[str, Any]]:
        if not job_id and title_query:
            job = db.query(Job).filter(Job.title.ilike(f"%{title_query}%")).first()
            job_id = job.id if job else None
        q = db.query(Candidate).filter(Candidate.interview_status == "shortlisted")
        if job_id:
            q = q.filter(Candidate.job_id == job_id)
        return [
            {
                "id": c.id,
                "full_name": c.full_name,
                "email": c.email,
                "skills": c.skills,
                "job_id": c.job_id,
                "years_experience": c.years_experience,
            }
            for c in q.all()
        ]

    def _get_interviewers(self, db: Session) -> List[Dict[str, Any]]:
        rows = db.query(Interviewer).filter(Interviewer.is_active.is_(True)).all()
        return [
            {
                "id": iv.id,
                "full_name": iv.full_name,
                "role_title": iv.role_title,
                "specialisations": iv.specialisations,
                "eligible_rounds": iv.eligible_rounds,
            }
            for iv in rows
        ]

    def _get_interviewer_availability(self, db: Session, interviewer_id: int) -> List[Dict[str, Any]]:
        rows = (
            db.query(Availability)
            .filter(Availability.interviewer_id == interviewer_id, Availability.is_available.is_(True))
            .order_by(Availability.start_time.asc())
            .all()
        )
        return [
            {
                "id": r.id,
                "start_time": r.start_time.isoformat(),
                "end_time": r.end_time.isoformat(),
                "note": r.note,
            }
            for r in rows
        ]

    def _find_available_slots(
        self,
        db: Session,
        interviewer_id: int,
        duration_minutes: int = 30,
        days_ahead: int = 10,
        preferred_day: Optional[str] = None,
        candidate_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        return find_common_available_slots(
            db,
            interviewer_id=interviewer_id,
            duration_minutes=duration_minutes,
            days_ahead=days_ahead,
            preferred_day=preferred_day,
            candidate_id=candidate_id,
        )

    def _create_interview_booking(
        self,
        db: Session,
        candidate_ids: List[int],
        duration_minutes: int = 30,
        round_name: str = "First Round Technical",
        days_ahead: int = 10,
    ) -> Dict[str, Any]:
        cands = db.query(Candidate).filter(Candidate.id.in_(candidate_ids)).all()
        proposed, conflicts = propose_interviews_for_candidates(
            db,
            candidates=cands,
            duration_minutes=duration_minutes,
            round_name=round_name,
            days_ahead=days_ahead,
        )
        return {"proposed": proposed, "conflicts": conflicts}

    def _reschedule_interview(
        self,
        db: Session,
        interview_id: int,
        preferred_day: Optional[str] = None,
        new_start: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        interview = db.query(Interview).filter(Interview.id == interview_id).first()
        if not interview:
            raise ValueError(f"Interview #{interview_id} not found.")

        if new_start is not None:
            from datetime import timedelta
            end_dt = new_start + timedelta(minutes=interview.duration_minutes)
            chosen = {"start_time": new_start.isoformat(), "end_time": end_dt.isoformat()}
        else:
            interviewer_id = interview.interviewer_id
            if not interviewer_id:
                iv = db.query(Interviewer).filter(Interviewer.is_active.is_(True)).first()
                interviewer_id = iv.id if iv else 1
            slots = find_common_available_slots(
                db,
                interviewer_id=interviewer_id,
                duration_minutes=interview.duration_minutes,
                days_ahead=14,
                preferred_day=preferred_day,
                candidate_id=interview.candidate_id,
            )
            # Exclude the current slot if it matches
            slots = [
                s for s in slots
                if not (interview.scheduled_start and s["start_time"] == interview.scheduled_start.isoformat())
            ]
            if not slots:
                return {"rescheduled": False, "reason": "No alternative slots found matching constraints."}
            chosen = slots[0]

        start_dt = datetime.fromisoformat(chosen["start_time"])
        end_dt = datetime.fromisoformat(chosen["end_time"])
        interview.scheduled_start = start_dt
        interview.scheduled_end = end_dt
        interview.status = "pending_approval"

        if interview.booking:
            interview.booking.start_time = start_dt
            interview.booking.end_time = end_dt
            interview.booking.approval_status = "pending"

        db.commit()
        return {
            "rescheduled": True,
            "interview_id": interview.id,
            "new_start": start_dt.isoformat(),
            "new_end": end_dt.isoformat(),
            "status": interview.status,
        }

    def _cancel_interview(self, db: Session, interview_id: int) -> Dict[str, Any]:
        interview = db.query(Interview).filter(Interview.id == interview_id).first()
        if not interview:
            raise ValueError(f"Interview #{interview_id} not found.")
        interview.status = "cancelled"
        if interview.booking:
            interview.booking.approval_status = "cancelled"
        db.commit()
        return {"cancelled": True, "interview_id": interview.id}

    def _get_interview_details(self, db: Session, interview_id: int) -> Optional[Dict[str, Any]]:
        iv = db.query(Interview).filter(Interview.id == interview_id).first()
        if not iv:
            return None
        return {
            "id": iv.id,
            "candidate_id": iv.candidate_id,
            "candidate_name": iv.candidate.full_name if iv.candidate else None,
            "interviewer_id": iv.interviewer_id,
            "interviewer_name": iv.interviewer.full_name if iv.interviewer else None,
            "job_id": iv.job_id,
            "job_title": iv.job.title if iv.job else None,
            "round_name": iv.round_name,
            "scheduled_start": iv.scheduled_start.isoformat() if iv.scheduled_start else None,
            "scheduled_end": iv.scheduled_end.isoformat() if iv.scheduled_end else None,
            "duration_minutes": iv.duration_minutes,
            "status": iv.status,
            "integrity_mode_enabled": iv.integrity_mode_enabled,
        }

    def _search_job_knowledge(self, db: Session, job_id: int) -> Dict[str, Any]:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            return {"required_skills": [], "description": ""}
        return {
            "job_id": job.id,
            "title": job.title,
            "required_skills": job.required_skills,
            "description": job.description,
        }

    def _retrieve_interview_reference(self, db: Session, job_id: int) -> List[Dict[str, Any]]:
        job = db.query(Job).filter(Job.id == job_id).first()
        return list(job.reference_material or []) if job else []

    def _save_interview_guide(self, db: Session, **kwargs: Any) -> Dict[str, Any]:
        interview_id = kwargs.get("interview_id")
        existing = None
        if interview_id:
            existing = db.query(InterviewGuide).filter(InterviewGuide.interview_id == interview_id).first()
        if existing:
            for k, v in kwargs.items():
                if hasattr(existing, k) and v is not None:
                    setattr(existing, k, v)
            guide = existing
        else:
            guide = InterviewGuide(**kwargs)
            db.add(guide)
        db.commit()
        db.refresh(guide)
        return {"guide_id": guide.id, "interview_id": guide.interview_id}

    def _store_interview_transcript(self, db: Session, interview_id: int, raw_text: str, source_type: str = "text", consent_recorded: bool = True) -> Dict[str, Any]:
        existing = db.query(InterviewTranscript).filter(InterviewTranscript.interview_id == interview_id).first()
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        segments = []
        for ln in lines:
            if ":" in ln:
                speaker, text = ln.split(":", 1)
                segments.append({"speaker": speaker.strip(), "text": text.strip()})
            else:
                segments.append({"speaker": "Participant", "text": ln})
        if existing:
            existing.raw_text = raw_text
            existing.source_type = source_type
            existing.consent_recorded = consent_recorded
            existing.segments = segments
            tr = existing
        else:
            tr = InterviewTranscript(
                interview_id=interview_id,
                source_type=source_type,
                consent_recorded=consent_recorded,
                raw_text=raw_text,
                segments=segments,
                is_synthetic=False,
            )
            db.add(tr)
        db.commit()
        db.refresh(tr)
        return {"transcript_id": tr.id, "interview_id": interview_id, "segment_count": len(segments)}

    def _get_interview_transcript(self, db: Session, interview_id: int) -> Optional[Dict[str, Any]]:
        tr = db.query(InterviewTranscript).filter(InterviewTranscript.interview_id == interview_id).first()
        if not tr:
            return None
        return {
            "id": tr.id,
            "interview_id": tr.interview_id,
            "source_type": tr.source_type,
            "consent_recorded": tr.consent_recorded,
            "raw_text": tr.raw_text,
            "segments": tr.segments,
        }

    def _save_interview_summary(self, db: Session, interview_id: int, **kwargs: Any) -> Dict[str, Any]:
        existing = db.query(InterviewSummary).filter(InterviewSummary.interview_id == interview_id).first()
        if existing:
            for k, v in kwargs.items():
                if hasattr(existing, k) and v is not None:
                    setattr(existing, k, v)
            summary = existing
        else:
            summary = InterviewSummary(interview_id=interview_id, **kwargs)
            db.add(summary)
        db.commit()
        db.refresh(summary)
        return {"summary_id": summary.id, "interview_id": interview_id}

    def _save_interviewer_feedback(self, db: Session, interview_id: int, **kwargs: Any) -> Dict[str, Any]:
        existing = db.query(InterviewFeedback).filter(InterviewFeedback.interview_id == interview_id).first()
        if existing:
            for k, v in kwargs.items():
                if hasattr(existing, k) and v is not None:
                    setattr(existing, k, v)
            fb = existing
        else:
            fb = InterviewFeedback(interview_id=interview_id, **kwargs)
            db.add(fb)
        db.commit()
        db.refresh(fb)
        return {"feedback_id": fb.id, "interview_id": interview_id, "status": fb.status}

    def _record_integrity_event(
        self,
        db: Session,
        interview_id: int,
        event_type: str,
        severity: str = "info",
        details: Optional[Dict[str, Any]] = None,
        consent_acknowledged: bool = False,
    ) -> Dict[str, Any]:
        ev = IntegrityEvent(
            interview_id=interview_id,
            event_type=event_type,
            severity=severity,
            details=details or {},
            consent_acknowledged=consent_acknowledged,
        )
        db.add(ev)
        db.commit()
        db.refresh(ev)
        return {"event_id": ev.id, "event_type": ev.event_type, "severity": ev.severity}

    def _get_integrity_events(self, db: Session, interview_id: int) -> List[Dict[str, Any]]:
        rows = (
            db.query(IntegrityEvent)
            .filter(IntegrityEvent.interview_id == interview_id)
            .order_by(IntegrityEvent.occurred_at.asc())
            .all()
        )
        return [
            {
                "id": r.id,
                "event_type": r.event_type,
                "severity": r.severity,
                "details": r.details,
                "consent_acknowledged": r.consent_acknowledged,
                "occurred_at": r.occurred_at.isoformat(),
            }
            for r in rows
        ]

    def _generate_integrity_report(self, db: Session, interview_id: int) -> Dict[str, Any]:
        events = self._get_integrity_events(db, interview_id)
        counts: Dict[str, int] = {}
        for ev in events:
            et = ev["event_type"]
            counts[et] = counts.get(et, 0) + 1

        consent_ok = any(ev["consent_acknowledged"] for ev in events)
        preflight_events = [
            ev for ev in events if ev["event_type"] in {"preflight_extension_check", "preflight_desktop_check"}
        ]
        preflight_flags = sum(1 for ev in preflight_events if ev.get("severity") == "warning")
        return {
            "interview_id": interview_id,
            "consent_recorded": consent_ok,
            "total_events": len(events),
            "event_counts": counts,
            "fullscreen_exits": counts.get("fullscreen_exited", 0),
            "tab_visibility_changes": counts.get("tab_visibility_hidden", 0),
            "focus_changes": counts.get("window_blur", 0),
            "clipboard_events": counts.get("clipboard_paste", 0) + counts.get("clipboard_copy", 0),
            "response_latency_flags": counts.get("response_latency_flag", 0),
            "devtools_shortcuts": counts.get("devtools_shortcut_pressed", 0),
            "preflight_checks_count": len(preflight_events),
            "preflight_flags_count": preflight_flags,
            "timeline": events,
            "disclaimer": (
                "Integrity signals and pre-flight checks are provided strictly for human review. "
                "Automated signals alone must never be used to automatically disqualify a candidate."
            ),
        }


mcp_registry = MCPToolRegistry()
