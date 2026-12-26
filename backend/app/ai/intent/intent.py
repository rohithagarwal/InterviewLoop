import re
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.context.context_manager import ContextState, context_manager
from app.models.entities import Candidate, Interview, Interviewer, Job
from app.security.permissions import Role
from app.ai.providers.llm_service import llm_service


class IntentType(str, Enum):
    CANDIDATE_MANAGEMENT = "candidate_management"
    JOB_MANAGEMENT = "job_management"
    INTERVIEWER_MANAGEMENT = "interviewer_management"
    AVAILABILITY_MANAGEMENT = "availability_management"
    INTERVIEW_SCHEDULING = "interview_scheduling"
    INTERVIEW_PREPARATION = "interview_preparation"
    INTERVIEW_COPILOT = "interview_copilot"
    INTERVIEW_SUMMARIZATION = "interview_summarization"
    INTERVIEW_INTEGRITY = "interview_integrity"
    CANDIDATE_EMAIL = "candidate_email"
    GENERAL_QUESTION = "general_question"
    CLARIFICATION_REQUIRED = "clarification_required"
    UNKNOWN = "unknown"


class ExtractedEntities(BaseModel):
    candidate_name: Optional[str] = None
    candidate_id: Optional[int] = None
    job_title: Optional[str] = None
    job_id: Optional[int] = None
    interviewer_name: Optional[str] = None
    interviewer_id: Optional[int] = None
    interview_id: Optional[int] = None
    date_reference: Optional[str] = None
    time_reference: Optional[str] = None
    duration_minutes: Optional[int] = None
    interview_type: Optional[str] = None
    requested_action: Optional[str] = None


class DetectedIntent(BaseModel):
    intent: IntentType
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    entities: ExtractedEntities = Field(default_factory=ExtractedEntities)
    clarification_question: Optional[str] = None
    detection_source: str = "deterministic"


class ValidationResult(BaseModel):
    valid: bool
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    missing_field: Optional[str] = None
    error_message: Optional[str] = None
    resolved_entities: ExtractedEntities = Field(default_factory=ExtractedEntities)
    read_only_notice: Optional[str] = None


class IntentDetector:
    """Converts natural-language messages into validated DetectedIntent schemas."""

    def detect(self, message: str, db: Session, ctx: ContextState) -> DetectedIntent:
        text = message.strip()
        lower = text.lower()

        # 1. Check if user is answering a pending clarification
        if ctx.pending_clarification:
            # If user clearly switches topic to a new explicit query, drop stale clarification
            if self._is_explicit_new_topic(lower):
                ctx.pending_clarification = None
            else:
                return self._resolve_pending_clarification(text, db, ctx)

        # 1b. If an email draft is active in this session and user asks to refine/send it, keep context in candidate_email
        if ctx.last_entities.get("active_email_draft_id"):
            if any(k in lower for k in ["yes, send", "yes send", "send it", "send the email", "approve and send"]):
                ent = ExtractedEntities(requested_action="send")
                self._ground_entities_in_db_and_context(ent, text, db, ctx)
                return DetectedIntent(intent=IntentType.CANDIDATE_EMAIL, entities=ent, confidence=0.95, detection_source="context_email_send")
            if any(k in lower for k in ["meeting link", "more professional", "change the time", "make it", "rewrite", "tone"]) and "reschedule" not in lower:
                ent = ExtractedEntities(requested_action="refine")
                self._ground_entities_in_db_and_context(ent, text, db, ctx)
                return DetectedIntent(intent=IntentType.CANDIDATE_EMAIL, entities=ent, confidence=0.95, detection_source="context_email_refine")

        # 2. Optional LLM structured intent detection when configured
        fallback_tag = "deterministic"
        if llm_service.is_gemini_enabled:
            llm_res = llm_service.generate_structured(
                prompt=(
                    "Classify the recruiter's message into one of the allowed InterviewLoop intents and extract entities.\n"
                    "Conventions for entities.requested_action:\n"
                    "- 'list' for listing jobs, candidates, interviewers, interviews, or pending interview approvals\n"
                    "- 'details' for details about a specific candidate or job\n"
                    "- 'schedule' for scheduling/booking a new interview\n"
                    "- 'prepare' for preparing an interview guide or questions\n"
                    "- 'summarise' for summarizing an interview transcript\n"
                    "- 'get_availability' for checking interviewer availability\n"
                    "- 'draft', 'refine', 'send', or 'history' for candidate_email\n"
                    "Do NOT invent any numeric IDs that were not explicitly stated by the user.\n"
                    f"Recent conversation entities: {ctx.last_entities}\n"
                    f"Recent result list: {ctx.last_result_list}\n"
                    f"User message: {text}"
                ),
                response_schema=DetectedIntent,
                system_instruction="You are InterviewLoop's IntentDetector. Output strict JSON matching DetectedIntent.",
            )
            if llm_res.ok and llm_res.data is not None:
                detected: DetectedIntent = llm_res.data  # type: ignore
                detected.detection_source = f"gemini ({llm_service.provider._model})" if hasattr(llm_service.provider, "_model") else "gemini"
                # Ground entities in DB and conversation context (never trust unverified IDs)
                self._ground_entities_in_db_and_context(detected.entities, text, db, ctx)
                return detected
            fallback_tag = f"deterministic_fallback ({llm_res.error_code})"

        # 3. Deterministic intent & entity detection (zero fabrication)
        entities = ExtractedEntities()
        self._ground_entities_in_db_and_context(entities, text, db, ctx)

        dur_match = re.search(r"(\d+)\s*[-\s]?min", lower)
        if dur_match:
            entities.duration_minutes = int(dur_match.group(1))

        for day in ["today", "tomorrow", "this week", "next week", "monday", "tuesday", "wednesday", "thursday", "friday"]:
            if day in lower:
                entities.date_reference = day
                break

        if any(k in lower for k in ["technical", "system design", "behavioural", "behavioral", "screening"]):
            for t in ["technical", "system design", "behavioural", "behavioral", "screening"]:
                if t in lower:
                    entities.interview_type = t
                    break

        # Candidate Email Assistant (in-chatbot)
        has_active_draft = bool(ctx.last_entities.get("active_email_draft_id"))
        if any(k in lower for k in ["what we sent", "emails sent", "email history", "sent him", "sent her"]):
            entities.requested_action = "history"
            return DetectedIntent(intent=IntentType.CANDIDATE_EMAIL, entities=entities, confidence=0.92, detection_source=fallback_tag)

        if has_active_draft and any(k in lower for k in ["yes, send", "yes send", "send it", "send the email", "approve and send"]):
            entities.requested_action = "send"
            return DetectedIntent(intent=IntentType.CANDIDATE_EMAIL, entities=entities, confidence=0.92, detection_source=fallback_tag)

        if has_active_draft and any(k in lower for k in ["meeting link", "more professional", "change the time", "make it", "rewrite", "tone", "add "]):
            entities.requested_action = "refine"
            return DetectedIntent(intent=IntentType.CANDIDATE_EMAIL, entities=entities, confidence=0.9, detection_source=fallback_tag)

        if any(k in lower for k in ["email ", "send ", "draft "]) and any(
            k in lower for k in ["confirmation", "email", "mail", "invite", "invitation", "follow-up", "followup"]
        ):
            entities.requested_action = "draft"
            return DetectedIntent(intent=IntentType.CANDIDATE_EMAIL, entities=entities, confidence=0.92, detection_source=fallback_tag)

        # Intent routing
        if any(k in lower for k in ["available interviewer", "available interviewers", "list interviewer", "show interviewer", "show me interviewer"]) or (
            any(k in lower for k in ["interviewer", "interviewers"]) and not any(
                k in lower for k in ["schedule", "interviewed", "this week", "availability"]
            )
        ):
            entities.requested_action = "list"
            return DetectedIntent(intent=IntentType.INTERVIEWER_MANAGEMENT, entities=entities, confidence=0.9, detection_source=fallback_tag)

        if any(k in lower for k in ["availability", "available", "free slot", "who is available"]) and "candidate" not in lower:
            entities.requested_action = "get_availability"
            return DetectedIntent(intent=IntentType.AVAILABILITY_MANAGEMENT, entities=entities, confidence=0.9, detection_source=fallback_tag)

        if any(k in lower for k in ["open job", "open position", "positions", "jobs", "roles", "role"]) and not any(
            k in lower for k in ["candidate", "candidates", "prepare", "question", "availability", "schedule", "research"]
        ):
            entities.requested_action = "details" if entities.job_id and "detail" in lower else "list"
            return DetectedIntent(intent=IntentType.JOB_MANAGEMENT, entities=entities, confidence=0.9, detection_source=fallback_tag)

        if any(k in lower for k in ["candidate", "candidates", "applicant", "shortlisted"]) or (
            ("detail" in lower or "profile" in lower or "who is" in lower) and entities.candidate_id
        ):
            if any(k in lower for k in ["detail", "profile", "about"]) and not any(
                k in lower for k in ["find candidates", "list candidates", "all candidates", "candidates for", "compare"]
            ):
                entities.requested_action = "details"
            else:
                entities.requested_action = "list"
            return DetectedIntent(intent=IntentType.CANDIDATE_MANAGEMENT, entities=entities, confidence=0.9, detection_source=fallback_tag)

        if any(k in lower for k in ["prepare", "interview question", "technical question", "interview guide", "interview plan", "guide", "research the skills"]):
            entities.requested_action = "prepare"
            return DetectedIntent(intent=IntentType.INTERVIEW_PREPARATION, entities=entities, confidence=0.9, detection_source=fallback_tag)

        if any(k in lower for k in ["what interviews", "scheduled", "upcoming interview", "interviews this week", "pending interview", "interview approval", "approvals", "schedule", "book", "reschedule", "cancel"]):
            if any(k in lower for k in ["what interviews", "upcoming", "pending", "approval", "show", "list", "this week", "scheduled"]):
                entities.requested_action = "list"
            elif "reschedule" in lower or "move" in lower:
                entities.requested_action = "reschedule"
            elif "cancel" in lower:
                entities.requested_action = "cancel"
            else:
                entities.requested_action = "schedule"
            return DetectedIntent(intent=IntentType.INTERVIEW_SCHEDULING, entities=entities, confidence=0.9, detection_source=fallback_tag)

        if any(k in lower for k in ["integrity", "fullscreen", "tab visibility"]):
            entities.requested_action = "report"
            return DetectedIntent(intent=IntentType.INTERVIEW_INTEGRITY, entities=entities, confidence=0.85, detection_source=fallback_tag)

        if any(k in lower for k in ["summari", "summary", "feedback"]):
            entities.requested_action = "summarise"
            return DetectedIntent(intent=IntentType.INTERVIEW_SUMMARIZATION, entities=entities, confidence=0.85, detection_source=fallback_tag)

        if any(k in lower for k in ["copilot", "live session"]):
            entities.requested_action = "assist"
            return DetectedIntent(intent=IntentType.INTERVIEW_COPILOT, entities=entities, confidence=0.85, detection_source=fallback_tag)

        if any(k in lower for k in ["help", "what can you do", "how does"]) or re.search(r"\b(hi|hello)\b", lower):
            return DetectedIntent(intent=IntentType.GENERAL_QUESTION, entities=entities, confidence=0.8, detection_source=fallback_tag)

        return DetectedIntent(intent=IntentType.UNKNOWN, entities=entities, confidence=0.3, detection_source=fallback_tag)

    def _is_explicit_new_topic(self, lower: str) -> bool:
        return any(
            k in lower
            for k in ["show me", "list ", "what interviews", "who is available", "open jobs", "open positions", "help"]
        )

    def _resolve_pending_clarification(self, text: str, db: Session, ctx: ContextState) -> DetectedIntent:
        pending = ctx.pending_clarification or {}
        intent_str = pending.get("intent", IntentType.UNKNOWN.value)
        entities = ExtractedEntities(**(pending.get("partial_entities") or {}))
        missing = pending.get("missing_field")

        if missing == "job_title":
            job = self._match_job(text.lower(), db)
            if job:
                entities.job_id = job.id
                entities.job_title = job.title
            else:
                entities.job_title = text.strip()
        elif missing == "candidate_name":
            cand = self._match_candidate(text.lower(), db)
            if cand:
                entities.candidate_id = cand.id
                entities.candidate_name = cand.full_name
            else:
                entities.candidate_name = text.strip()

        ctx.pending_clarification = None
        return DetectedIntent(
            intent=IntentType(intent_str),
            confidence=0.9,
            entities=entities,
            detection_source="clarification_resolution",
        )

    def _ground_entities_in_db_and_context(
        self, entities: ExtractedEntities, text: str, db: Session, ctx: ContextState
    ) -> None:
        lower = text.lower()

        # Resolve ordinal / pronoun references from last_result_list first
        ref = context_manager.resolve_ordinal_reference(text, ctx)
        if ref:
            if ref.get("type") == "job":
                entities.job_id = ref.get("id")
                entities.job_title = ref.get("label")
            elif ref.get("type") == "candidate":
                entities.candidate_id = ref.get("id")
                entities.candidate_name = ref.get("label")
            elif ref.get("type") == "interviewer":
                entities.interviewer_id = ref.get("id")
                entities.interviewer_name = ref.get("label")

        # Explicit DB matching from text
        cand = self._match_candidate(lower, db)
        if cand:
            entities.candidate_id = cand.id
            entities.candidate_name = cand.full_name
        elif entities.candidate_name:
            # Verify LLM-extracted name against DB
            db_c = db.query(Candidate).filter(Candidate.full_name.ilike(f"%{entities.candidate_name}%")).first()
            if db_c:
                entities.candidate_id = db_c.id
                entities.candidate_name = db_c.full_name
            else:
                entities.candidate_id = None

        job = self._match_job(lower, db)
        if job:
            entities.job_id = job.id
            entities.job_title = job.title
        elif entities.job_title:
            db_j = db.query(Job).filter(Job.title.ilike(f"%{entities.job_title}%")).first()
            if db_j:
                entities.job_id = db_j.id
                entities.job_title = db_j.title
            else:
                entities.job_id = None

        iv = self._match_interviewer(lower, db)
        if iv:
            entities.interviewer_id = iv.id
            entities.interviewer_name = iv.full_name

        # Fallback to context for pronouns ("his", "her", "this position") if not resolved yet
        words = set(re.findall(r"\b\w+\b", lower))
        if not entities.candidate_id and words.intersection({"his", "her", "him", "their"}):
            if ctx.last_entities.get("candidate_id"):
                entities.candidate_id = ctx.last_entities["candidate_id"]
                entities.candidate_name = ctx.last_entities.get("candidate_name")

        if not entities.job_id and any(p in lower for p in ["this position", "that position", "this job", "that job"]):
            if ctx.last_entities.get("job_id"):
                entities.job_id = ctx.last_entities["job_id"]
                entities.job_title = ctx.last_entities.get("job_title")

    def _match_candidate(self, lower: str, db: Session) -> Optional[Candidate]:
        candidates = db.query(Candidate).all()
        for c in candidates:
            if c.full_name.lower() in lower:
                return c
        for c in candidates:
            first = c.full_name.split()[0].lower()
            if len(first) >= 3 and re.search(rf"\b{re.escape(first)}\b", lower):
                return c
        return None

    def _match_job(self, lower: str, db: Session) -> Optional[Job]:
        jobs = db.query(Job).all()
        for j in jobs:
            if j.title.lower() in lower:
                return j
        for j in jobs:
            tokens = [t.lower() for t in j.title.split() if len(t) >= 4]
            if tokens and all(t in lower for t in tokens[:2]):
                return j
        return None

    def _match_interviewer(self, lower: str, db: Session) -> Optional[Interviewer]:
        for iv in db.query(Interviewer).all():
            if iv.full_name.lower() in lower:
                return iv
        return None


class IntentValidator:
    """Validates detected intents, entity existence in DB, relationships, permissions, and missing parameters."""

    SUPPORTED_READ_ONLY_INTENTS = {
        IntentType.JOB_MANAGEMENT,
        IntentType.CANDIDATE_MANAGEMENT,
        IntentType.INTERVIEWER_MANAGEMENT,
        IntentType.AVAILABILITY_MANAGEMENT,
        IntentType.INTERVIEW_SCHEDULING,
        IntentType.INTERVIEW_PREPARATION,
        IntentType.GENERAL_QUESTION,
    }

    def validate(
        self,
        detected: DetectedIntent,
        db: Session,
        role: Role = Role.RECRUITER,
    ) -> ValidationResult:
        entities = detected.entities.model_copy()

        if role not in {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}:
            return ValidationResult(
                valid=False,
                error_message="You do not have permission to access recruitment operations.",
            )

        if detected.intent == IntentType.UNKNOWN:
            return ValidationResult(
                valid=False,
                needs_clarification=True,
                clarification_question=(
                    "I can help you inspect open jobs, find candidates, check interviewer availability, "
                    "view scheduled interviews, or prepare interview questions. What would you like to check?"
                ),
                resolved_entities=entities,
            )

        # Verify any supplied IDs actually exist in DB (never trust unverified IDs)
        if entities.job_title and entities.job_id is None:
            return ValidationResult(
                valid=False,
                error_message=f"No job position matching '{entities.job_title}' was found in the database.",
            )

        if entities.candidate_name and entities.candidate_id is None and detected.intent in {
            IntentType.CANDIDATE_MANAGEMENT,
            IntentType.INTERVIEW_SCHEDULING,
            IntentType.INTERVIEW_SUMMARIZATION,
        }:
            return ValidationResult(
                valid=False,
                error_message=f"No candidate matching '{entities.candidate_name}' was found in the database.",
            )

        if entities.job_id is not None:
            job = db.query(Job).filter(Job.id == entities.job_id).first()
            if not job:
                return ValidationResult(
                    valid=False,
                    error_message=f"Job ID #{entities.job_id} does not exist in the database.",
                )
            entities.job_title = job.title

        if entities.candidate_id is not None:
            cand = db.query(Candidate).filter(Candidate.id == entities.candidate_id).first()
            if not cand:
                return ValidationResult(
                    valid=False,
                    error_message=f"Candidate ID #{entities.candidate_id} does not exist in the database.",
                )
            entities.candidate_name = cand.full_name
            if entities.job_id is not None and cand.job_id is not None and cand.job_id != entities.job_id:
                return ValidationResult(
                    valid=False,
                    error_message=f"{cand.full_name} is not currently assigned to {entities.job_title}.",
                )

        if entities.interviewer_id is not None:
            iv = db.query(Interviewer).filter(Interviewer.id == entities.interviewer_id).first()
            if not iv:
                return ValidationResult(
                    valid=False,
                    error_message=f"Interviewer ID #{entities.interviewer_id} does not exist in the database.",
                )
            entities.interviewer_name = iv.full_name

        # Missing required parameter checks -> trigger clarification
        if detected.intent == IntentType.CANDIDATE_MANAGEMENT and entities.requested_action == "details":
            if not entities.candidate_id and not entities.candidate_name:
                return ValidationResult(
                    valid=False,
                    needs_clarification=True,
                    missing_field="candidate_name",
                    clarification_question="Which candidate's details would you like to see?",
                    resolved_entities=entities,
                )

        if detected.intent == IntentType.INTERVIEW_SCHEDULING and entities.requested_action == "schedule":
            if entities.candidate_id and not entities.job_id and not entities.job_title:
                cand = db.query(Candidate).filter(Candidate.id == entities.candidate_id).first()
                if cand and cand.job_id:
                    job = db.query(Job).filter(Job.id == cand.job_id).first()
                    if job:
                        entities.job_id = job.id
                        entities.job_title = job.title
                if not entities.job_id:
                    return ValidationResult(
                        valid=False,
                        needs_clarification=True,
                        missing_field="job_title",
                        clarification_question=f"Which position should I associate with {entities.candidate_name}?",
                        resolved_entities=entities,
                    )
            return ValidationResult(
                valid=True,
                resolved_entities=entities,
            )

        if detected.intent == IntentType.INTERVIEW_PREPARATION:
            if not entities.job_id and not entities.candidate_id and not entities.job_title:
                return ValidationResult(
                    valid=False,
                    needs_clarification=True,
                    missing_field="job_title",
                    clarification_question="Which job position or candidate should I prepare interview questions for?",
                    resolved_entities=entities,
                )

        if detected.intent in {IntentType.INTERVIEW_COPILOT, IntentType.INTERVIEW_INTEGRITY}:
            return ValidationResult(
                valid=True,
                resolved_entities=entities,
                read_only_notice="Use the dedicated Interview Copilot or Interview Integrity tab for live browser session controls.",
            )

        return ValidationResult(valid=True, resolved_entities=entities)
