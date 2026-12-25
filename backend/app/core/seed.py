from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.core.database import Base, engine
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


def _next_weekday(base: datetime, target_weekday: int, hour: int, minute: int = 0) -> datetime:
    days_ahead = (target_weekday - base.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    dt = base + timedelta(days=days_ahead)
    return dt.replace(hour=hour, minute=minute, second=0, microsecond=0)


def seed_database(db: Session) -> None:
    if db.query(Job).count() > 0:
        return

    now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)

    # 1. Two synthetic job positions
    python_job = Job(
        title="Python Developer",
        department="Platform Engineering",
        location="Bengaluru / Hybrid",
        experience_level="Mid-Senior (3-6 years)",
        required_skills=["Python", "FastAPI", "SQLAlchemy", "PostgreSQL", "AsyncIO", "Pytest", "Docker"],
        description=(
            "We are looking for a Python Developer to design and maintain scalable backend APIs, "
            "data pipelines, and microservices using FastAPI, SQLAlchemy, and PostgreSQL. "
            "Strong understanding of Python internals, decorators, async I/O, testing with Pytest, "
            "and clean system architecture is required."
        ),
        reference_material=[
            {
                "id": "ref-py-1",
                "title": "Python Backend Architecture Standards",
                "source": "Internal Engineering Playbook (Synthetic)",
                "highlights": [
                    "Prefer FastAPI dependency injection and Pydantic v2 validation.",
                    "Use async SQLAlchemy sessions carefully; avoid blocking calls inside async event loops.",
                    "Measure endpoint latency with middleware or decorators; enforce structured logging.",
                ],
            },
            {
                "id": "ref-py-2",
                "title": "API Reliability & Testing Rubric",
                "source": "Platform QA Guidelines (Synthetic)",
                "highlights": [
                    "Test idempotency, database transaction rollbacks, and edge-case validation.",
                    "Use pytest fixtures for isolated DB state.",
                ],
            },
        ],
        status="open",
        is_synthetic=True,
    )

    frontend_job = Job(
        title="Frontend Engineer (React & TypeScript)",
        department="Product Experience",
        location="Remote",
        experience_level="Mid-Level (2-5 years)",
        required_skills=["React", "TypeScript", "Tailwind CSS", "Vite", "State Management", "Accessibility"],
        description=(
            "Join our Product Experience team to build responsive, accessible, high-performance web applications "
            "in React, TypeScript, and Tailwind CSS. Candidates should demonstrate strong component architecture, "
            "state management, API integration, and frontend testing skills."
        ),
        reference_material=[
            {
                "id": "ref-fe-1",
                "title": "Frontend Component & Accessibility Checklist",
                "source": "UI Engineering Handbook (Synthetic)",
                "highlights": [
                    "Ensure keyboard navigation, semantic HTML, and clear loading/error states.",
                    "Keep TypeScript strict; avoid `any` in API contracts.",
                ],
            }
        ],
        status="open",
        is_synthetic=True,
    )

    db.add_all([python_job, frontend_job])
    db.flush()

    # 2. Three synthetic interviewers
    ananya = Interviewer(
        full_name="Ananya Iyer",
        email="ananya.iyer@interviewloop.demo",
        role_title="Staff Python Architect",
        specialisations=["Python", "FastAPI", "PostgreSQL", "System Design", "AsyncIO"],
        eligible_rounds=["First Round Technical", "System Design"],
        working_hours={"timezone": "Asia/Kolkata", "start": "09:30", "end": "18:00"},
        is_active=True,
        is_synthetic=True,
    )
    vikram = Interviewer(
        full_name="Vikram Menon",
        email="vikram.menon@interviewloop.demo",
        role_title="Senior Backend Engineer",
        specialisations=["Python", "Django", "FastAPI", "Docker", "Pytest", "SQL"],
        eligible_rounds=["First Round Technical", "Practical Coding"],
        working_hours={"timezone": "Asia/Kolkata", "start": "10:00", "end": "18:30"},
        is_active=True,
        is_synthetic=True,
    )
    meera = Interviewer(
        full_name="Meera Krishnan",
        email="meera.krishnan@interviewloop.demo",
        role_title="Lead Frontend Engineer",
        specialisations=["React", "TypeScript", "Tailwind CSS", "Vite", "Accessibility"],
        eligible_rounds=["First Round Technical", "UI Architecture"],
        working_hours={"timezone": "Asia/Kolkata", "start": "10:00", "end": "18:00"},
        is_active=True,
        is_synthetic=True,
    )
    db.add_all([ananya, vikram, meera])
    db.flush()

    # 3. Availability slots over next 10 days (deterministic blocks)
    availability_rows = []
    for day_offset in range(1, 10):
        day = (now + timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        if day.weekday() >= 5:  # skip Sat/Sun
            continue
        # Ananya: 10:00-12:00 and 14:00-16:00
        availability_rows.append(
            Availability(
                interviewer_id=ananya.id,
                start_time=day.replace(hour=10, minute=0),
                end_time=day.replace(hour=12, minute=0),
                is_available=True,
                note="Morning technical window (Synthetic)",
                is_synthetic=True,
            )
        )
        availability_rows.append(
            Availability(
                interviewer_id=ananya.id,
                start_time=day.replace(hour=14, minute=0),
                end_time=day.replace(hour=16, minute=0),
                is_available=True,
                note="Afternoon technical window (Synthetic)",
                is_synthetic=True,
            )
        )
        # Vikram: 11:00-13:00 and 15:00-17:00
        availability_rows.append(
            Availability(
                interviewer_id=vikram.id,
                start_time=day.replace(hour=11, minute=0),
                end_time=day.replace(hour=13, minute=0),
                is_available=True,
                note="Midday backend slot (Synthetic)",
                is_synthetic=True,
            )
        )
        availability_rows.append(
            Availability(
                interviewer_id=vikram.id,
                start_time=day.replace(hour=15, minute=0),
                end_time=day.replace(hour=17, minute=0),
                is_available=True,
                note="Afternoon backend slot (Synthetic)",
                is_synthetic=True,
            )
        )
        # Meera: 10:30-12:30 and 14:30-16:30
        availability_rows.append(
            Availability(
                interviewer_id=meera.id,
                start_time=day.replace(hour=10, minute=30),
                end_time=day.replace(hour=12, minute=30),
                is_available=True,
                note="Morning frontend slot (Synthetic)",
                is_synthetic=True,
            )
        )
        availability_rows.append(
            Availability(
                interviewer_id=meera.id,
                start_time=day.replace(hour=14, minute=30),
                end_time=day.replace(hour=16, minute=30),
                is_available=True,
                note="Afternoon frontend slot (Synthetic)",
                is_synthetic=True,
            )
        )
    db.add_all(availability_rows)
    db.flush()

    # 4. Ten synthetic candidates
    candidates = [
        Candidate(
            full_name="Rahul Sharma",
            email="rahul.sharma@example.demo",
            phone="+91-98765-11001",
            location="Bengaluru",
            years_experience=4,
            skills=["Python", "FastAPI", "SQLAlchemy", "PostgreSQL", "Pytest", "Docker"],
            job_id=python_job.id,
            interview_status="scheduled",
            notes="Strong FastAPI portfolio; completed take-home assignment.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Priya Nair",
            email="priya.nair@example.demo",
            phone="+91-98765-11002",
            location="Hyderabad",
            years_experience=5,
            skills=["Python", "AsyncIO", "FastAPI", "Redis", "PostgreSQL"],
            job_id=python_job.id,
            interview_status="shortlisted",
            notes="Shortlisted for First Round Technical.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Arjun Deshmukh",
            email="arjun.deshmukh@example.demo",
            phone="+91-98765-11003",
            location="Pune",
            years_experience=3,
            skills=["Python", "Django", "SQL", "Docker", "Pytest"],
            job_id=python_job.id,
            interview_status="shortlisted",
            notes="Shortlisted for First Round Technical.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Sneha Kulkarni",
            email="sneha.kulkarni@example.demo",
            phone="+91-98765-11004",
            location="Bengaluru",
            years_experience=4,
            skills=["Python", "FastAPI", "PostgreSQL", "Kubernetes"],
            job_id=python_job.id,
            interview_status="shortlisted",
            notes="Shortlisted for First Round Technical.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Karthik Subramanian",
            email="karthik.subramanian@example.demo",
            phone="+91-98765-11005",
            location="Chennai",
            years_experience=6,
            skills=["Python", "AsyncIO", "SQLAlchemy", "Kafka", "PostgreSQL"],
            job_id=python_job.id,
            interview_status="completed",
            notes="Completed First Round Technical; awaiting final feedback review.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Neha Verma",
            email="neha.verma@example.demo",
            phone="+91-98765-11006",
            location="Delhi NCR",
            years_experience=2,
            skills=["Python", "Flask", "SQLite"],
            job_id=python_job.id,
            interview_status="screening",
            notes="Resume under initial screening.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Rohan Kapoor",
            email="rohan.kapoor@example.demo",
            phone="+91-98765-11007",
            location="Mumbai",
            years_experience=4,
            skills=["React", "TypeScript", "Tailwind CSS", "Vite", "Redux"],
            job_id=frontend_job.id,
            interview_status="shortlisted",
            notes="Shortlisted for Frontend Engineer round.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Divya Bansal",
            email="divya.bansal@example.demo",
            phone="+91-98765-11008",
            location="Bengaluru",
            years_experience=3,
            skills=["React", "TypeScript", "Accessibility", "CSS", "Vitest"],
            job_id=frontend_job.id,
            interview_status="completed",
            notes="Completed Frontend Engineer round with Integrity Mode.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Aditya Joshi",
            email="aditya.joshi@example.demo",
            phone="+91-98765-11009",
            location="Pune",
            years_experience=5,
            skills=["React", "TypeScript", "Next.js", "Tailwind CSS"],
            job_id=frontend_job.id,
            interview_status="shortlisted",
            notes="Shortlisted for Frontend Engineer round.",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Tanvi Rao",
            email="tanvi.rao@example.demo",
            phone="+91-98765-11010",
            location="Hyderabad",
            years_experience=3,
            skills=["React", "JavaScript", "Tailwind CSS"],
            job_id=frontend_job.id,
            interview_status="screening",
            notes="Portfolio review pending.",
            is_synthetic=True,
        ),
    ]
    db.add_all(candidates)
    db.flush()

    rahul = candidates[0]
    karthik = candidates[4]
    divya = candidates[7]

    # 5. Pre-existing scheduled interview for Rahul Sharma (tomorrow at 10:00)
    tomorrow_10 = (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    if tomorrow_10.weekday() >= 5:
        tomorrow_10 = _next_weekday(now, 0, 10, 0)

    rahul_interview = Interview(
        candidate_id=rahul.id,
        interviewer_id=ananya.id,
        job_id=python_job.id,
        round_name="First Round Technical",
        scheduled_start=tomorrow_10,
        scheduled_end=tomorrow_10 + timedelta(minutes=30),
        duration_minutes=30,
        status="confirmed",
        meeting_link="https://meet.interviewloop.demo/room/rahul-python-r1",
        integrity_mode_enabled=True,
        copilot_notes="Focus on FastAPI dependency injection, decorators, and SQLAlchemy N+1 queries.",
        covered_questions=[],
        is_synthetic=True,
    )
    db.add(rahul_interview)
    db.flush()

    db.add(
        InterviewBooking(
            interview_id=rahul_interview.id,
            interviewer_id=ananya.id,
            candidate_id=rahul.id,
            start_time=rahul_interview.scheduled_start,
            end_time=rahul_interview.scheduled_end,
            approval_status="approved",
            approved_by="Recruiter (Seed)",
            approved_at=now,
            idempotency_key=f"seed-rahul-{rahul_interview.id}",
        )
    )

    # 6. Completed interview for Karthik Subramanian with transcript, summary, feedback
    past_slot = (now - timedelta(days=2)).replace(hour=11, minute=0, second=0, microsecond=0)
    karthik_interview = Interview(
        candidate_id=karthik.id,
        interviewer_id=vikram.id,
        job_id=python_job.id,
        round_name="First Round Technical",
        scheduled_start=past_slot,
        scheduled_end=past_slot + timedelta(minutes=45),
        duration_minutes=45,
        status="completed",
        meeting_link="https://meet.interviewloop.demo/room/karthik-python-r1",
        integrity_mode_enabled=False,
        copilot_notes="Strong async experience. Needed hints on SQLAlchemy connection pooling under load.",
        covered_questions=["Explain Python decorators", "How does AsyncIO handle blocking I/O?"],
        is_synthetic=True,
    )
    db.add(karthik_interview)
    db.flush()

    db.add(
        InterviewBooking(
            interview_id=karthik_interview.id,
            interviewer_id=vikram.id,
            candidate_id=karthik.id,
            start_time=karthik_interview.scheduled_start,
            end_time=karthik_interview.scheduled_end,
            approval_status="approved",
            approved_by="Recruiter (Seed)",
            approved_at=past_slot - timedelta(days=1),
            idempotency_key=f"seed-karthik-{karthik_interview.id}",
        )
    )

    karthik_transcript = (
        "Interviewer (Vikram): Welcome Karthik. Let's start with Python internals. Can you explain how Python decorators work?\n"
        "Candidate (Karthik): Sure. A decorator is a callable that takes a function and returns a wrapper function, "
        "usually preserving metadata with functools.wraps. We used timing decorators in our FastAPI service to log slow endpoints.\n"
        "Interviewer (Vikram): Great. How does AsyncIO handle blocking I/O calls, and how do you avoid stalling the event loop?\n"
        "Candidate (Karthik): AsyncIO runs a single-threaded event loop. If you call a synchronous library like requests or blocking "
        "psycopg2 inside an async def route, it blocks the loop. You should use async drivers like asyncpg or offload blocking work "
        "to a thread pool using asyncio.to_thread.\n"
        "Interviewer (Vikram): What about SQLAlchemy connection pooling when scaling workers?\n"
        "Candidate (Karthik): We configure pool_size and max_overflow, though honestly I haven't tuned PgBouncer transaction pooling directly.\n"
        "Interviewer (Vikram): Noted. Can you describe a production bug you resolved recently?\n"
        "Candidate (Karthik): We had a memory leak from unclosed HTTPX clients; switching to a shared lifespan-managed AsyncClient fixed it."
    )

    db.add(
        InterviewTranscript(
            interview_id=karthik_interview.id,
            source_type="text",
            consent_recorded=True,
            raw_text=karthik_transcript,
            segments=[
                {"speaker": "Interviewer (Vikram)", "text": "Can you explain how Python decorators work?"},
                {"speaker": "Candidate (Karthik)", "text": "A decorator is a callable using functools.wraps; used timing decorators in FastAPI."},
                {"speaker": "Interviewer (Vikram)", "text": "How does AsyncIO handle blocking I/O calls?"},
                {"speaker": "Candidate (Karthik)", "text": "Single-threaded event loop; use async drivers or asyncio.to_thread."},
                {"speaker": "Interviewer (Vikram)", "text": "What about SQLAlchemy connection pooling when scaling workers?"},
                {"speaker": "Candidate (Karthik)", "text": "Configured pool_size/max_overflow; limited experience with PgBouncer."},
            ],
            is_synthetic=True,
        )
    )

    db.add(
        InterviewSummary(
            interview_id=karthik_interview.id,
            overview={
                "candidate": "Karthik Subramanian",
                "job_position": "Python Developer",
                "interview_round": "First Round Technical",
                "interview_date": past_slot.isoformat(),
                "interviewer": "Vikram Menon",
            },
            discussion_summary={
                "topics_covered": ["Python Decorators", "AsyncIO Event Loop", "SQLAlchemy Connection Pooling", "Production Debugging"],
                "questions_asked": [
                    "Can you explain how Python decorators work?",
                    "How does AsyncIO handle blocking I/O calls?",
                    "What about SQLAlchemy connection pooling when scaling workers?",
                    "Can you describe a production bug you resolved recently?",
                ],
                "candidate_response_summaries": [
                    "Accurately explained decorators and functools.wraps with FastAPI timing example.",
                    "Correctly identified event-loop blocking risks and asyncio.to_thread / asyncpg mitigation.",
                    "Familiar with pool_size/max_overflow; candidly noted limited PgBouncer tuning experience.",
                    "Described resolving an HTTPX client leak using FastAPI lifespan management.",
                ],
            },
            technical_observations={
                "concepts_explained_correctly": [
                    "Decorator wrapper pattern and functools.wraps",
                    "AsyncIO event loop blocking and asyncio.to_thread",
                    "Lifespan-managed HTTPX AsyncClient resource cleanup",
                ],
                "incomplete_explanations": [
                    "Database connection pooling at scale (PgBouncer / transaction pooling)",
                ],
                "candidate_examples": [
                    "Used timing decorators in FastAPI service to log slow endpoints.",
                    "Fixed HTTPX client memory leak via shared lifespan-managed AsyncClient.",
                ],
            },
            areas_requiring_assessment=[
                "Deep dive into PostgreSQL connection pooling and PgBouncer in multi-worker deployments.",
            ],
            suggested_follow_up_questions=[
                "How would you design connection pooling for 20 FastAPI workers behind PgBouncer?",
                "Can you write a decorator that retries transient async database errors with exponential backoff?",
            ],
            concise_summary=(
                "Karthik demonstrated solid practical Python and AsyncIO knowledge, backed by real FastAPI debugging examples. "
                "Connection pooling at scale (PgBouncer) remains an area for deeper assessment in the next round."
            ),
            human_reviewed=False,
        )
    )

    db.add(
        InterviewFeedback(
            interview_id=karthik_interview.id,
            observed_strengths=[
                "Clear explanation of AsyncIO event loop and non-blocking I/O.",
                "Practical production debugging experience with FastAPI and HTTPX.",
            ],
            areas_of_concern=[
                "Limited hands-on experience tuning PgBouncer / multi-worker DB pooling.",
            ],
            technical_feedback="Strong core Python & AsyncIO fundamentals. Recommend deeper system design probe on DB scaling.",
            additional_notes="Drafted from transcript; awaiting interviewer final sign-off.",
            status="draft",
            reviewed_by="",
        )
    )

    # 7. Completed interview for Divya Bansal with Integrity Mode events
    divya_slot = (now - timedelta(days=1)).replace(hour=14, minute=30, second=0, microsecond=0)
    divya_interview = Interview(
        candidate_id=divya.id,
        interviewer_id=meera.id,
        job_id=frontend_job.id,
        round_name="First Round Technical",
        scheduled_start=divya_slot,
        scheduled_end=divya_slot + timedelta(minutes=45),
        duration_minutes=45,
        status="completed",
        meeting_link="https://meet.interviewloop.demo/room/divya-fe-r1",
        integrity_mode_enabled=True,
        copilot_notes="Good React hooks and accessibility awareness.",
        covered_questions=["Explain React reconciliation", "How do you make a modal accessible?"],
        is_synthetic=True,
    )
    db.add(divya_interview)
    db.flush()

    db.add(
        InterviewBooking(
            interview_id=divya_interview.id,
            interviewer_id=meera.id,
            candidate_id=divya.id,
            start_time=divya_interview.scheduled_start,
            end_time=divya_interview.scheduled_end,
            approval_status="approved",
            approved_by="Recruiter (Seed)",
            approved_at=divya_slot - timedelta(days=1),
            idempotency_key=f"seed-divya-{divya_interview.id}",
        )
    )

    db.add_all([
        IntegrityEvent(
            interview_id=divya_interview.id,
            event_type="consent_granted",
            severity="info",
            details={"message": "Candidate acknowledged Integrity Mode disclosure and privacy notice."},
            consent_acknowledged=True,
            occurred_at=divya_slot,
        ),
        IntegrityEvent(
            interview_id=divya_interview.id,
            event_type="fullscreen_entered",
            severity="info",
            details={"message": "Assessment fullscreen mode activated."},
            consent_acknowledged=True,
            occurred_at=divya_slot + timedelta(minutes=1),
        ),
        IntegrityEvent(
            interview_id=divya_interview.id,
            event_type="tab_visibility_hidden",
            severity="warning",
            details={"duration_seconds": 6, "note": "Browser tab lost visibility briefly."},
            consent_acknowledged=True,
            occurred_at=divya_slot + timedelta(minutes=14),
        ),
        IntegrityEvent(
            interview_id=divya_interview.id,
            event_type="clipboard_paste",
            severity="info",
            details={"length": 42, "target": "assessment_editor"},
            consent_acknowledged=True,
            occurred_at=divya_slot + timedelta(minutes=22),
        ),
    ])

    # 8. Seed a sample Interview Guide for Rahul Sharma
    db.add(
        InterviewGuide(
            interview_id=rahul_interview.id,
            candidate_id=rahul.id,
            job_id=python_job.id,
            duration_minutes=30,
            agenda=[
                {"section": "Introduction & Background", "minutes": 5},
                {"section": "Core Python & FastAPI", "minutes": 12},
                {"section": "Practical Scenario & Debugging", "minutes": 8},
                {"section": "Behavioural & Candidate Questions", "minutes": 5},
            ],
            technical_questions=[
                {
                    "id": "tq-1",
                    "question": "Explain how Python decorators work and when you use functools.wraps.",
                    "topic": "Python Internals",
                },
                {
                    "id": "tq-2",
                    "question": "How does FastAPI's dependency injection system manage request-scoped resources like DB sessions?",
                    "topic": "FastAPI",
                },
            ],
            practical_scenarios=[
                {
                    "id": "ps-1",
                    "scenario": "An async FastAPI endpoint suddenly spikes in latency under concurrent load. How do you diagnose whether a blocking call is stalling the event loop?",
                    "topic": "AsyncIO & Performance",
                }
            ],
            behavioural_questions=[
                {
                    "id": "bq-1",
                    "question": "Tell me about a time you caught a subtle data integrity bug before it reached production.",
                    "topic": "Ownership & Quality",
                }
            ],
            follow_up_questions=[
                "Can you write a decorator that measures and logs function execution time?",
                "How would you test that dependency override in Pytest?",
            ],
            expected_answer_indicators=[
                "Mentions callable wrappers, closures, and preserving __name__/__doc__ with functools.wraps.",
                "Explains yield dependencies in FastAPI and cleanup in finally blocks.",
            ],
            sources=python_job.reference_material,
            interviewer_notes="Pre-seeded guide for Rahul Sharma (Synthetic).",
            research_trace={
                "planner": ["Python Internals", "FastAPI", "AsyncIO & Performance"],
                "researcher": "Retrieved 2 internal reference documents from Python Developer job record.",
                "evaluator": "Verified relevance to 4 years Python/FastAPI experience; no duplicate questions.",
                "generator": "Structured 30-minute technical interview guide.",
            },
        )
    )

    db.commit()


def init_db_and_seed() -> None:
    Base.metadata.create_all(bind=engine)
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
