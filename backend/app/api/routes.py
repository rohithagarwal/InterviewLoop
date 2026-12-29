import csv
import io
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.ai.coordinator.agent import agent
from app.ai.coordinator.prompt_suggestions import get_initial_prompt_categories
from app.core.database import get_db
from app.core.demo_seed import get_demo_status, reset_demo_data, seed_demo_data
from app.ai.guardrails.approval import approval_service
from app.ai.guardrails.audit import record_guardrail_event
from app.ai.guardrails.rate_limits import MAX_TRANSCRIPT_CHARS
from app.mcp.registry import mcp_registry
from app.mcp.server import full_mcp, read_only_mcp
from app.models.guardrail import ApprovalRequest, GuardrailAuditLog
from app.models.entities import (
    AgentExecutionTrace,
    Availability,
    Candidate,
    Interview,
    InterviewFeedback,
    InterviewGuide,
    InterviewSummary,
    InterviewTranscript,
    Interviewer,
    Job,
    ReferenceDocument,
    ResearchExecution,
    WorkflowExecution,
)
from app.schemas.domain import (
    AgentChatRequest,
    ApproveScheduleRequest,
    AvailabilityCreate,
    CandidateCreate,
    CandidateOut,
    CandidateUpdate,
    CopilotNotesUpdate,
    FeedbackUpdateRequest,
    FollowUpAnswerRequest,
    GuideUpdateRequest,
    IntegrityEventCreate,
    InterviewOut,
    InterviewerCreate,
    InterviewerOut,
    JobCreate,
    JobOut,
    JobUpdate,
    PreparationRequest,
    RescheduleRequest,
    ScheduleProposalRequest,
    SummaryUpdateRequest,
    TranscriptUploadRequest,
)
from app.security.permissions import Role
from app.services.scheduling_engine import propose_interviews_for_candidates
from app.ai.skills.base import skill_registry
from app.ai.skills.integrity_skill import InterviewIntegritySkill

router = APIRouter(prefix="/api")


def _serialize_interview(iv: Interview) -> Dict[str, Any]:
    return {
        "id": iv.id,
        "candidate_id": iv.candidate_id,
        "interviewer_id": iv.interviewer_id,
        "job_id": iv.job_id,
        "round_name": iv.round_name,
        "scheduled_start": iv.scheduled_start,
        "scheduled_end": iv.scheduled_end,
        "duration_minutes": iv.duration_minutes,
        "status": iv.status,
        "meeting_link": iv.meeting_link,
        "integrity_mode_enabled": iv.integrity_mode_enabled,
        "copilot_notes": iv.copilot_notes,
        "covered_questions": iv.covered_questions or [],
        "is_synthetic": iv.is_synthetic,
        "candidate_name": iv.candidate.full_name if iv.candidate else None,
        "interviewer_name": iv.interviewer.full_name if iv.interviewer else None,
        "job_title": iv.job.title if iv.job else None,
    }


@router.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "InterviewLoop"}


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)) -> Dict[str, Any]:
    interviews = db.query(Interview).order_by(Interview.scheduled_start.asc()).all()
    upcoming = [_serialize_interview(iv) for iv in interviews if iv.status == "confirmed"]
    pending = [_serialize_interview(iv) for iv in interviews if iv.status == "pending_approval"]
    completed_ids = {iv.id for iv in interviews if iv.status == "completed"}
    finalised_fb_ids = {
        fb.interview_id
        for fb in db.query(InterviewFeedback).filter(InterviewFeedback.status == "finalised").all()
    }
    awaiting_feedback = [
        _serialize_interview(iv)
        for iv in interviews
        if iv.id in completed_ids and iv.id not in finalised_fb_ids
    ]
    shortlisted_count = db.query(Candidate).filter(Candidate.interview_status == "shortlisted").count()
    total_candidates = db.query(Candidate).count()

    return {
        "metrics": {
            "total_candidates": total_candidates,
            "shortlisted_candidates": shortlisted_count,
            "upcoming_interviews": len(upcoming),
            "pending_approvals": len(pending),
            "awaiting_feedback": len(awaiting_feedback),
        },
        "upcoming_interviews": upcoming,
        "pending_confirmations": pending,
        "awaiting_feedback": awaiting_feedback,
    }


@router.get("/jobs", response_model=List[JobOut])
def list_jobs(db: Session = Depends(get_db)):
    return db.query(Job).order_by(Job.id.asc()).all()


@router.post("/jobs", response_model=JobOut)
def create_job(payload: JobCreate, db: Session = Depends(get_db)):
    if not payload.title.strip() or not payload.description.strip():
        raise HTTPException(status_code=400, detail="Job title and description are required.")
    job = Job(**payload.model_dump(), is_synthetic=False)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.patch("/jobs/{job_id}", response_model=JobOut)
def update_job(job_id: int, payload: JobUpdate, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(job, k, v)
    db.commit()
    db.refresh(job)
    return job


@router.delete("/jobs/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    db.delete(job)
    db.commit()
    return {"deleted": True, "job_id": job_id}


# ---- Candidates ----
@router.get("/candidates", response_model=List[CandidateOut])
def list_candidates(status: Optional[str] = None, job_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Candidate)
    if status:
        q = q.filter(Candidate.interview_status == status)
    if job_id:
        q = q.filter(Candidate.job_id == job_id)
    return q.order_by(Candidate.id.asc()).all()


@router.post("/candidates", response_model=CandidateOut)
def create_candidate(payload: CandidateCreate, db: Session = Depends(get_db)):
    existing = db.query(Candidate).filter(Candidate.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="A candidate with this email already exists.")
    cand = Candidate(**payload.model_dump(), is_synthetic=False)
    db.add(cand)
    db.commit()
    db.refresh(cand)
    return cand


@router.patch("/candidates/{candidate_id}", response_model=CandidateOut)
def update_candidate(candidate_id: int, payload: CandidateUpdate, db: Session = Depends(get_db)):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cand, k, v)
    db.commit()
    db.refresh(cand)
    return cand


@router.delete("/candidates/{candidate_id}")
def delete_candidate(candidate_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    db.delete(cand)
    db.commit()
    return {"deleted": True, "candidate_id": candidate_id}


@router.post("/candidates/import-csv")
async def import_candidates_csv(file: UploadFile = File(...), db: Session = Depends(get_db)) -> Dict[str, Any]:
    raw = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw))
    created = 0
    skipped = 0
    for row in reader:
        email = (row.get("email") or "").strip()
        full_name = (row.get("full_name") or "").strip()
        if not email or not full_name:
            skipped += 1
            continue
        if db.query(Candidate).filter(Candidate.email == email).first():
            skipped += 1
            continue
        skills_raw = row.get("skills") or ""
        skills = [s.strip() for s in skills_raw.split("|") if s.strip()] or [s.strip() for s in skills_raw.split(",") if s.strip()]
        cand = Candidate(
            full_name=full_name,
            email=email,
            phone=(row.get("phone") or "").strip(),
            location=(row.get("location") or "").strip(),
            years_experience=int(row.get("years_experience") or 0),
            skills=skills,
            job_id=int(row["job_id"]) if row.get("job_id") else None,
            interview_status=(row.get("interview_status") or "shortlisted").strip(),
            notes=(row.get("notes") or "").strip(),
            is_synthetic=False,
        )
        db.add(cand)
        created += 1
    db.commit()
    return {"created": created, "skipped": skipped}


@router.get("/candidates/export-csv")
def export_candidates_csv(db: Session = Depends(get_db)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "full_name", "email", "phone", "location", "years_experience", "skills", "job_id", "interview_status"])
    for c in db.query(Candidate).order_by(Candidate.id.asc()).all():
        writer.writerow([
            c.id,
            c.full_name,
            c.email,
            c.phone,
            c.location,
            c.years_experience,
            "|".join(c.skills or []),
            c.job_id or "",
            c.interview_status,
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=interviewloop_candidates.csv"},
    )


# ---- Interviewers ----
@router.get("/interviewers", response_model=List[InterviewerOut])
def list_interviewers(db: Session = Depends(get_db)):
    return db.query(Interviewer).order_by(Interviewer.id.asc()).all()


@router.post("/interviewers", response_model=InterviewerOut)
def create_interviewer(payload: InterviewerCreate, db: Session = Depends(get_db)):
    if db.query(Interviewer).filter(Interviewer.email == payload.email).first():
        raise HTTPException(status_code=400, detail="An interviewer with this email already exists.")
    iv = Interviewer(**payload.model_dump(), is_active=True, is_synthetic=False)
    db.add(iv)
    db.commit()
    db.refresh(iv)
    return iv


@router.delete("/interviewers/{interviewer_id}")
def delete_interviewer(interviewer_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    iv = db.query(Interviewer).filter(Interviewer.id == interviewer_id).first()
    if not iv:
        raise HTTPException(status_code=404, detail="Interviewer not found.")
    db.delete(iv)
    db.commit()
    return {"deleted": True, "interviewer_id": interviewer_id}


@router.post("/interviewers/{interviewer_id}/availability")
def add_availability(interviewer_id: int, payload: AvailabilityCreate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    from datetime import timezone
    iv = db.query(Interviewer).filter(Interviewer.id == interviewer_id).first()
    if not iv:
        raise HTTPException(status_code=404, detail="Interviewer not found.")
    start_dt = payload.start_time.astimezone(timezone.utc).replace(tzinfo=None) if payload.start_time.tzinfo else payload.start_time
    end_dt = payload.end_time.astimezone(timezone.utc).replace(tzinfo=None) if payload.end_time.tzinfo else payload.end_time
    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="End time must be after start time.")
    slot = Availability(
        interviewer_id=interviewer_id,
        start_time=start_dt,
        end_time=end_dt,
        is_available=True,
        note=payload.note,
        is_synthetic=False,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return {"id": slot.id, "interviewer_id": interviewer_id}


@router.delete("/availability/{slot_id}")
def delete_availability(slot_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    slot = db.query(Availability).filter(Availability.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Availability slot not found.")
    db.delete(slot)
    db.commit()
    return {"deleted": True, "slot_id": slot_id}


# ---- Scheduling ----
@router.get("/interviews", response_model=List[InterviewOut])
def list_interviews(db: Session = Depends(get_db)):
    rows = db.query(Interview).order_by(Interview.scheduled_start.asc()).all()
    return [_serialize_interview(r) for r in rows]


@router.post("/scheduling/propose")
def propose_schedule(payload: ScheduleProposalRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    if payload.candidate_ids:
        cands = db.query(Candidate).filter(Candidate.id.in_(payload.candidate_ids)).all()
    else:
        q = db.query(Candidate).filter(Candidate.interview_status == "shortlisted")
        if payload.job_title_query:
            job = db.query(Job).filter(Job.title.ilike(f"%{payload.job_title_query}%")).first()
            if job:
                q = q.filter(Candidate.job_id == job.id)
        cands = q.all()

    proposed, conflicts = propose_interviews_for_candidates(
        db,
        candidates=cands,
        duration_minutes=payload.duration_minutes,
        round_name=payload.round_name,
        days_ahead=payload.days_ahead,
    )
    return {"proposed": proposed, "conflicts": conflicts}


@router.post("/scheduling/approve")
def approve_schedule(payload: ApproveScheduleRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    approved_ids: List[int] = []
    skipped_ids: List[int] = []
    now = datetime.utcnow()
    for iv_id in payload.interview_ids:
        iv = db.query(Interview).filter(Interview.id == iv_id).first()
        if not iv or iv.status != "pending_approval":
            skipped_ids.append(iv_id)
            continue
        # Create and execute a bound ApprovalRequest record for auditability & replay protection
        app_req = approval_service.create_request(
            db=db,
            action_type="approve_interview_booking",
            requested_operation=f"Confirm interview #{iv.id}",
            entity_type="interview",
            entity_id=iv.id,
            parameters={"interview_id": iv.id, "scheduled_start": iv.scheduled_start.isoformat() if iv.scheduled_start else None},
            requesting_user=payload.approved_by,
        )
        approval_service.approve_and_verify(db, app_req.id, approver=payload.approved_by)
        iv.status = "confirmed"
        if iv.candidate and iv.candidate.interview_status == "shortlisted":
            iv.candidate.interview_status = "scheduled"
        if iv.booking:
            iv.booking.approval_status = "approved"
            iv.booking.approved_by = payload.approved_by
            iv.booking.approved_at = now
        approval_service.mark_executed(db, app_req.id, {"interview_id": iv.id, "status": "confirmed"})
        record_guardrail_event(
            db=db,
            correlation_id=f"approval-{app_req.id}",
            event_type="approval_executed",
            guardrail_id="hitl_approval_guard",
            outcome="allowed",
            reason_code="approved_by_human",
            actor=payload.approved_by,
            entity_ref=f"interview:{iv.id}",
        )
        approved_ids.append(iv.id)
    db.commit()
    return {"approved_count": len(approved_ids), "approved_ids": approved_ids, "skipped_ids": skipped_ids}


@router.post("/scheduling/reschedule")
def reschedule_interview(payload: RescheduleRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        return mcp_registry.execute(
            "reschedule_interview",
            db,
            Role.RECRUITER,
            interview_id=payload.interview_id,
            preferred_day=payload.preferred_day,
            new_start=payload.new_start,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/scheduling/cancel/{interview_id}")
def cancel_interview(interview_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        return mcp_registry.execute("cancel_interview", db, Role.RECRUITER, interview_id=interview_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---- Preparation ----
@router.post("/preparation/generate")
def generate_guide(payload: PreparationRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    skill = skill_registry.get("InterviewPreparationSkill")
    return skill.execute(db=db, params=payload.model_dump())


@router.get("/preparation/guides")
def list_guides(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    guides = db.query(InterviewGuide).order_by(InterviewGuide.id.desc()).all()
    out = []
    for g in guides:
        cand = db.query(Candidate).filter(Candidate.id == g.candidate_id).first()
        job = db.query(Job).filter(Job.id == g.job_id).first()
        out.append({
            "id": g.id,
            "interview_id": g.interview_id,
            "candidate_id": g.candidate_id,
            "candidate_name": cand.full_name if cand else "Candidate",
            "job_id": g.job_id,
            "job_title": job.title if job else "Role",
            "duration_minutes": g.duration_minutes,
            "agenda": g.agenda,
            "technical_questions": g.technical_questions,
            "practical_scenarios": g.practical_scenarios,
            "behavioural_questions": g.behavioural_questions,
            "follow_up_questions": g.follow_up_questions,
            "expected_answer_indicators": g.expected_answer_indicators,
            "sources": g.sources,
            "interviewer_notes": g.interviewer_notes,
            "research_trace": g.research_trace,
        })
    return out


@router.patch("/preparation/guides/{guide_id}")
def update_guide(guide_id: int, payload: GuideUpdateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    g = db.query(InterviewGuide).filter(InterviewGuide.id == guide_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Interview guide not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(g, k, v)
    db.commit()
    db.refresh(g)
    return {"updated": True, "guide_id": g.id}


# ---- Copilot ----
@router.patch("/copilot/interviews/{interview_id}")
def update_copilot_notes(interview_id: int, payload: CopilotNotesUpdate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    iv = db.query(Interview).filter(Interview.id == interview_id).first()
    if not iv:
        raise HTTPException(status_code=404, detail="Interview not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(iv, k, v)
    db.commit()
    return {"updated": True, "interview_id": iv.id}


@router.post("/copilot/follow-up")
def generate_dynamic_follow_up(payload: FollowUpAnswerRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    skill: InterviewIntegritySkill = skill_registry.get("InterviewIntegritySkill")  # type: ignore
    follow_up = skill.generate_follow_up(payload.question, payload.candidate_answer)
    return {"interview_id": payload.interview_id, "follow_up_question": follow_up}


# ---- Intelligence (Transcripts, Summaries, Feedback) ----
@router.post("/intelligence/transcripts")
def upload_transcript_text(payload: TranscriptUploadRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    if not payload.consent_recorded:
        raise HTTPException(status_code=400, detail="Participant consent must be recorded before storing transcripts.")
    if len(payload.raw_text) > MAX_TRANSCRIPT_CHARS:
        raise HTTPException(status_code=400, detail=f"Transcript exceeds maximum allowed length ({MAX_TRANSCRIPT_CHARS} characters).")
    return mcp_registry.execute(
        "store_interview_transcript",
        db,
        Role.INTERVIEWER,
        interview_id=payload.interview_id,
        raw_text=payload.raw_text,
        source_type=payload.source_type,
        consent_recorded=payload.consent_recorded,
    )


@router.post("/intelligence/transcripts/upload")
async def upload_transcript_file(
    interview_id: int = Form(...),
    consent_recorded: bool = Form(True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not consent_recorded:
        raise HTTPException(status_code=400, detail="Participant consent must be recorded before uploading transcripts.")
    content = await file.read()
    filename = (file.filename or "").lower()
    if filename.endswith(".pdf"):
        if not content.startswith(b"%PDF"):
            raise HTTPException(status_code=400, detail="Invalid PDF file signature.")
        reader = PdfReader(io.BytesIO(content))
        raw_text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        source_type = "pdf"
    elif filename.endswith((".txt", ".md")):
        raw_text = content.decode("utf-8", errors="replace").strip()
        source_type = "file"
    else:
        raise HTTPException(status_code=400, detail="Unsupported transcript file type. Allowed: .txt, .md, .pdf.")

    if len(raw_text) > MAX_TRANSCRIPT_CHARS:
        raise HTTPException(status_code=400, detail=f"Transcript exceeds maximum allowed length ({MAX_TRANSCRIPT_CHARS} characters).")

    if not raw_text:
        raise HTTPException(status_code=400, detail="Uploaded transcript file contained no readable text.")

    return mcp_registry.execute(
        "store_interview_transcript",
        db,
        Role.INTERVIEWER,
        interview_id=interview_id,
        raw_text=raw_text,
        source_type=source_type,
        consent_recorded=consent_recorded,
    )


@router.get("/intelligence/interviews/{interview_id}")
def get_interview_intelligence(interview_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    iv = db.query(Interview).filter(Interview.id == interview_id).first()
    if not iv:
        raise HTTPException(status_code=404, detail="Interview not found.")
    tr = db.query(InterviewTranscript).filter(InterviewTranscript.interview_id == interview_id).first()
    sm = db.query(InterviewSummary).filter(InterviewSummary.interview_id == interview_id).first()
    fb = db.query(InterviewFeedback).filter(InterviewFeedback.interview_id == interview_id).first()

    return {
        "interview": _serialize_interview(iv),
        "transcript": {
            "id": tr.id,
            "source_type": tr.source_type,
            "consent_recorded": tr.consent_recorded,
            "raw_text": tr.raw_text,
            "segments": tr.segments,
        } if tr else None,
        "summary": {
            "id": sm.id,
            "overview": sm.overview,
            "discussion_summary": sm.discussion_summary,
            "technical_observations": sm.technical_observations,
            "areas_requiring_assessment": sm.areas_requiring_assessment,
            "suggested_follow_up_questions": sm.suggested_follow_up_questions,
            "concise_summary": sm.concise_summary,
            "human_reviewed": sm.human_reviewed,
        } if sm else None,
        "feedback": {
            "id": fb.id,
            "observed_strengths": fb.observed_strengths,
            "areas_of_concern": fb.areas_of_concern,
            "technical_feedback": fb.technical_feedback,
            "additional_notes": fb.additional_notes,
            "evaluation_criteria": (sm.technical_observations or {}).get("evaluation_criteria", []) if sm else [],
            "improvement_suggestions": (sm.technical_observations or {}).get("improvement_suggestions", []) if sm else [],
            "status": fb.status,
            "reviewed_by": fb.reviewed_by,
        } if fb else None,
    }


@router.post("/intelligence/summarise/{interview_id}")
def summarise_interview(interview_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    skill = skill_registry.get("InterviewSummarySkill")
    return skill.execute(db=db, params={"interview_id": interview_id})


@router.patch("/intelligence/summaries/{interview_id}")
def update_summary(interview_id: int, payload: SummaryUpdateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    sm = db.query(InterviewSummary).filter(InterviewSummary.interview_id == interview_id).first()
    if not sm:
        raise HTTPException(status_code=404, detail="Summary not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(sm, k, v)
    db.commit()
    return {"updated": True, "interview_id": interview_id, "human_reviewed": sm.human_reviewed}


@router.patch("/intelligence/feedback/{interview_id}")
def update_feedback(interview_id: int, payload: FeedbackUpdateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    fb = db.query(InterviewFeedback).filter(InterviewFeedback.interview_id == interview_id).first()
    if not fb:
        raise HTTPException(status_code=404, detail="Feedback not found.")
    data = payload.model_dump(exclude_unset=True)
    eval_criteria = data.pop("evaluation_criteria", None)
    improvement_suggestions = data.pop("improvement_suggestions", None)
    for k, v in data.items():
        setattr(fb, k, v)
    if eval_criteria is not None or improvement_suggestions is not None:
        sm = db.query(InterviewSummary).filter(InterviewSummary.interview_id == interview_id).first()
        if sm:
            obs = dict(sm.technical_observations or {})
            if eval_criteria is not None:
                cleaned = []
                for item in eval_criteria[:5]:
                    score = max(0.0, min(10.0, float(item.get("score", 0))))
                    cleaned.append({
                        "criterion": str(item.get("criterion", "Criterion")),
                        "score": round(score, 1),
                        "max_score": 10,
                        "rationale": str(item.get("rationale", "")),
                    })
                obs["evaluation_criteria"] = cleaned
            if improvement_suggestions is not None:
                obs["improvement_suggestions"] = [str(s).strip() for s in improvement_suggestions if str(s).strip()]
            sm.technical_observations = obs
    if payload.status == "finalised":
        fb.finalised_at = datetime.utcnow()
    db.commit()
    return {"updated": True, "interview_id": interview_id, "status": fb.status}


# ---- Integrity Mode ----
@router.post("/integrity/events")
def record_integrity_event(payload: IntegrityEventCreate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return mcp_registry.execute(
        "record_integrity_event",
        db,
        Role.CANDIDATE,
        interview_id=payload.interview_id,
        event_type=payload.event_type,
        severity=payload.severity,
        details=payload.details,
        consent_acknowledged=payload.consent_acknowledged,
    )


@router.get("/integrity/report/{interview_id}")
def get_integrity_report(interview_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return mcp_registry.execute("generate_integrity_report", db, Role.RECRUITER, interview_id=interview_id)


# ---- Agent & Workflows ----
@router.post("/agent/chat")
def agent_chat(payload: AgentChatRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return agent.handle_message(db=db, message=payload.message, session_id=payload.session_id)


@router.get("/agent/suggestions")
def agent_suggestions(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return get_initial_prompt_categories(db)


@router.get("/agent/tools")
def list_mcp_tools() -> List[Dict[str, str]]:
    return full_mcp.list_tools()


@router.get("/agent/skills")
def list_skills() -> List[Dict[str, Any]]:
    return skill_registry.list_skills()


@router.get("/agent/traces")
def list_agent_traces(session_id: Optional[str] = None, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    q = db.query(AgentExecutionTrace)
    if session_id:
        q = q.filter(AgentExecutionTrace.session_id == session_id)
    rows = q.order_by(AgentExecutionTrace.id.desc()).limit(30).all()
    return [
        {
            "request_id": r.request_id,
            "session_id": r.session_id,
            "detected_intent": r.detected_intent,
            "selected_workflow": r.selected_workflow,
            "selected_skill": r.selected_skill,
            "mcp_tool_calls": r.mcp_tool_calls,
            "execution_trace": r.execution_trace or [],
            "execution_status": r.execution_status,
            "duration_ms": r.duration_ms,
            "failure_reason": r.failure_reason,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


# ---- Demo Seed & Reset Management ----
@router.get("/demo/status")
def demo_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return get_demo_status(db)


@router.post("/demo/seed")
def demo_seed(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return seed_demo_data(db)


@router.post("/demo/reset")
def demo_reset(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return reset_demo_data(db)


# ---- RAG Documents & Research Executions ----
@router.get("/rag/documents")
def list_rag_documents(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    docs = db.query(ReferenceDocument).order_by(ReferenceDocument.id.desc()).all()
    return [
        {
            "id": d.id,
            "job_id": d.job_id,
            "title": d.title,
            "source_type": d.source_type,
            "chunk_count": len(d.chunks or []),
            "is_synthetic": d.is_synthetic,
        }
        for d in docs
    ]


@router.get("/research/executions")
def list_research_executions(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(ResearchExecution).order_by(ResearchExecution.id.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "job_id": r.job_id,
            "execution_status": r.execution_status,
            "research_plan": r.research_plan,
            "retrieved_evidence": r.retrieved_evidence,
            "evaluation": r.evaluation,
            "final_report": r.final_report,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


# ---- Guardrails Audit & Approvals ----
@router.get("/guardrails/audit")
def list_guardrail_audit(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(GuardrailAuditLog).order_by(GuardrailAuditLog.id.desc()).limit(40).all()
    return [
        {
            "id": r.id,
            "correlation_id": r.correlation_id,
            "session_id": r.session_id,
            "actor": r.actor,
            "event_type": r.event_type,
            "guardrail_id": r.guardrail_id,
            "outcome": r.outcome,
            "reason_code": r.reason_code,
            "entity_ref": r.entity_ref,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/guardrails/approvals")
def list_approvals(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(ApprovalRequest).order_by(ApprovalRequest.id.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "action_type": r.action_type,
            "requested_operation": r.requested_operation,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "status": r.status,
            "approver": r.approver,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/guardrails/approvals/{approval_id}/reject")
def reject_approval(approval_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        req = approval_service.reject(db, approval_id, approver="Recruiter")
        return {"id": req.id, "status": req.status}
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---- In-Chatbot Candidate Email Preview Edit & Explicit Approval ----
@router.patch("/agent/email/draft/{draft_id}")
def update_email_draft_inline(draft_id: int, payload: Dict[str, Any], db: Session = Depends(get_db)) -> Dict[str, Any]:
    from app.models.email import EmailMessage
    em = db.query(EmailMessage).filter(EmailMessage.id == draft_id).first()
    if not em:
        raise HTTPException(status_code=404, detail="Email draft not found.")
    subject = str(payload.get("subject") if payload.get("subject") is not None else em.subject)
    body = str(payload.get("body") if payload.get("body") is not None else em.body)
    return full_mcp.invoke(
        "draft_candidate_email",
        {"candidate_id": em.candidate_id, "subject": subject, "body": body, "draft_id": draft_id},
        db=db,
    )


@router.post("/agent/email/approve-send")
def approve_and_send_email(payload: Dict[str, Any], db: Session = Depends(get_db)) -> Dict[str, Any]:
    from app.models.email import EmailMessage
    draft_id = int(payload["draft_id"])
    em = db.query(EmailMessage).filter(EmailMessage.id == draft_id).first()
    if not em:
        raise HTTPException(status_code=404, detail="Email draft not found.")

    # If user edited subject/body in the preview card before clicking Approve & Send,
    # persist the final edited draft first so the approval binds to the exact final content.
    edited_subject = payload.get("subject")
    edited_body = payload.get("body")
    if (edited_subject is not None and edited_subject != em.subject) or (edited_body is not None and edited_body != em.body):
        full_mcp.invoke(
            "draft_candidate_email",
            {
                "candidate_id": em.candidate_id,
                "subject": str(edited_subject if edited_subject is not None else em.subject),
                "body": str(edited_body if edited_body is not None else em.body),
                "draft_id": draft_id,
            },
            db=db,
        )
        db.refresh(em)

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
    return full_mcp.invoke(
        "send_candidate_email",
        {"draft_id": em.id, "approval_id": app_req.id, "approver": "Recruiter"},
        db=db,
    )


@router.get("/workflows")
def list_workflows(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(WorkflowExecution).order_by(WorkflowExecution.id.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "workflow_name": r.workflow_name,
            "intent_name": r.intent_name,
            "status": r.status,
            "requires_approval": r.requires_approval,
            "steps_log": r.steps_log,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
