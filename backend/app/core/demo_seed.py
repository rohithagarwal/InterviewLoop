from datetime import datetime, timedelta
from typing import Any, Dict
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import (
    AgentExecutionTrace,
    Availability,
    Candidate,
    ConversationSession,
    IntegrityEvent,
    Interview,
    InterviewBooking,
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
from app.services.rag_service import chunk_text


def get_demo_status(db: Session) -> Dict[str, Any]:
    jobs = db.query(Job).count()
    candidates = db.query(Candidate).count()
    interviewers = db.query(Interviewer).count()
    availability = db.query(Availability).count()
    interviews = db.query(Interview).count()
    docs = db.query(ReferenceDocument).count()
    synthetic_count = (
        db.query(Job).filter(Job.is_synthetic.is_(True)).count()
        + db.query(Candidate).filter(Candidate.is_synthetic.is_(True)).count()
        + db.query(Interviewer).filter(Interviewer.is_synthetic.is_(True)).count()
    )
    db_backend = "PostgreSQL" if "postgres" in settings.database_url.lower() else "SQLite (Local)"
    llm_active = "Gemini (" + settings.gemini_model + ")" if (settings.llm_provider.lower() == "gemini" and settings.gemini_api_key.strip()) else "Local Demo Provider"
    return {
        "has_synthetic_data": synthetic_count > 0,
        "database_backend": db_backend,
        "llm_provider": llm_active,
        "counts": {
            "jobs": jobs,
            "candidates": candidates,
            "interviewers": interviewers,
            "availability_slots": availability,
            "interviews": interviews,
            "reference_documents": docs,
        },
    }


def reset_demo_data(db: Session) -> Dict[str, Any]:
    for model in (
        IntegrityEvent,
        InterviewFeedback,
        InterviewSummary,
        InterviewTranscript,
        InterviewGuide,
        InterviewBooking,
        Interview,
        Availability,
        Interviewer,
        Candidate,
        ResearchExecution,
        ReferenceDocument,
        Job,
        AgentExecutionTrace,
        WorkflowExecution,
        ConversationSession,
    ):
        db.query(model).delete()
    db.commit()
    return {"reset": True, "message": "All workspace records cleared."}


def seed_demo_data(db: Session) -> Dict[str, Any]:
    """Idempotent synthetic mentor-demonstration dataset."""
    if db.query(Job).count() > 0 or db.query(Candidate).count() > 0:
        return {"seeded": False, "already_populated": True, "message": "Database already contains records. Reset first to re-seed."}

    now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)

    # 1. Five Job Openings (3 with rich detailed descriptions)
    jobs = [
        Job(
            title="Backend Developer",
            department="Platform Engineering",
            location="Bengaluru / Hybrid",
            experience_level="Mid-Senior (3-6 years)",
            required_skills=["Python", "FastAPI", "PostgreSQL", "SQLAlchemy", "Docker", "Pytest"],
            description=(
                "Design and operate high-throughput REST APIs and asynchronous background services using Python, FastAPI, "
                "SQLAlchemy, and PostgreSQL. Responsibilities include schema design, query tuning, idempotent workflows, "
                "automated testing with Pytest, and containerized deployments."
            ),
            reference_material=[
                {"title": "Backend API Reliability Guide (Synthetic)", "source": "Internal Engineering Playbook"},
                {"title": "PostgreSQL Connection Pooling Notes (Synthetic)", "source": "Database Operations"},
            ],
            status="open",
            is_synthetic=True,
        ),
        Job(
            title="Frontend Engineer",
            department="Product Experience",
            location="Remote",
            experience_level="Mid-Level (2-5 years)",
            required_skills=["React", "TypeScript", "Tailwind CSS", "Vite", "Accessibility"],
            description=(
                "Build accessible, responsive web interfaces using React, TypeScript, and Tailwind CSS. "
                "Collaborate closely with product designers on component architecture, state management, and performance."
            ),
            reference_material=[
                {"title": "React & Accessibility Rubric (Synthetic)", "source": "Frontend Guild"},
            ],
            status="open",
            is_synthetic=True,
        ),
        Job(
            title="AI / ML Engineer",
            department="Applied AI",
            location="Bengaluru / Hybrid",
            experience_level="Mid-Senior (3-6 years)",
            required_skills=["Python", "LLM Integration", "RAG", "Evaluation", "FastAPI", "Vector Search"],
            description=(
                "Architect production AI workflows including structured outputs, retrieval-augmented generation (RAG), "
                "evaluation pipelines, guardrails, and observability."
            ),
            reference_material=[
                {"title": "RAG & Evaluation Standards (Synthetic)", "source": "Applied AI Playbook"},
            ],
            status="open",
            is_synthetic=True,
        ),
        Job(
            title="Data Engineer",
            department="Analytics Infrastructure",
            location="Hyderabad",
            experience_level="Mid-Level (2-4 years)",
            required_skills=["Python", "SQL", "PostgreSQL", "ETL", "Airflow"],
            description="Develop reliable batch and streaming data pipelines and maintain analytical warehouses.",
            reference_material=[],
            status="open",
            is_synthetic=True,
        ),
        Job(
            title="DevOps Engineer",
            department="Cloud Infrastructure",
            location="Remote",
            experience_level="Senior (4-7 years)",
            required_skills=["Docker", "Kubernetes", "Terraform", "CI/CD", "Linux"],
            description="Automate CI/CD pipelines, container orchestration, and observability across environments.",
            reference_material=[],
            status="open",
            is_synthetic=True,
        ),
    ]
    db.add_all(jobs)
    db.flush()

    backend_job, frontend_job, ai_job, data_job, devops_job = jobs

    # 2. Six Interviewers
    interviewers = [
        Interviewer(
            full_name="Ananya Iyer",
            email="ananya.iyer@interviewloop.synthetic",
            role_title="Staff Backend Architect",
            specialisations=["Python", "FastAPI", "PostgreSQL", "SQLAlchemy", "System Design"],
            eligible_rounds=["First Round Technical", "System Design"],
            working_hours={"timezone": "UTC", "start": "09:00", "end": "17:00"},
            is_active=True,
            is_synthetic=True,
        ),
        Interviewer(
            full_name="Vikram Menon",
            email="vikram.menon@interviewloop.synthetic",
            role_title="Senior Backend Engineer",
            specialisations=["Python", "FastAPI", "Docker", "Pytest", "PostgreSQL"],
            eligible_rounds=["First Round Technical", "Practical Coding"],
            working_hours={"timezone": "UTC", "start": "10:00", "end": "18:00"},
            is_active=True,
            is_synthetic=True,
        ),
        Interviewer(
            full_name="Meera Krishnan",
            email="meera.krishnan@interviewloop.synthetic",
            role_title="Lead Frontend Engineer",
            specialisations=["React", "TypeScript", "Tailwind CSS", "Vite", "Accessibility"],
            eligible_rounds=["First Round Technical", "UI Architecture"],
            working_hours={"timezone": "UTC", "start": "09:30", "end": "17:30"},
            is_active=True,
            is_synthetic=True,
        ),
        Interviewer(
            full_name="Siddharth Bose",
            email="siddharth.bose@interviewloop.synthetic",
            role_title="Principal AI Engineer",
            specialisations=["Python", "LLM Integration", "RAG", "Evaluation", "FastAPI"],
            eligible_rounds=["First Round Technical", "AI Architecture"],
            working_hours={"timezone": "UTC", "start": "09:00", "end": "17:00"},
            is_active=True,
            is_synthetic=True,
        ),
        Interviewer(
            full_name="Kavita Nair",
            email="kavita.nair@interviewloop.synthetic",
            role_title="Lead Data Engineer",
            specialisations=["Python", "SQL", "PostgreSQL", "ETL", "Airflow"],
            eligible_rounds=["First Round Technical"],
            working_hours={"timezone": "UTC", "start": "10:00", "end": "18:00"},
            is_active=True,
            is_synthetic=True,
        ),
        Interviewer(
            full_name="Rohan Kulkarni",
            email="rohan.kulkarni@interviewloop.synthetic",
            role_title="Staff SRE",
            specialisations=["Docker", "Kubernetes", "Terraform", "CI/CD", "Linux"],
            eligible_rounds=["First Round Technical"],
            working_hours={"timezone": "UTC", "start": "09:00", "end": "17:00"},
            is_active=True,
            is_synthetic=True,
        ),
    ]
    db.add_all(interviewers)
    db.flush()

    # 3. 20+ Non-overlapping Availability Records over the next 5 days
    avail_rows = []
    for day_offset in range(1, 5):
        day = (now + timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        for idx, iv in enumerate(interviewers):
            start_h = 9 + (idx % 3) * 2
            avail_rows.append(
                Availability(
                    interviewer_id=iv.id,
                    start_time=day.replace(hour=start_h, minute=0),
                    end_time=day.replace(hour=start_h + 2, minute=0),
                    is_available=True,
                    note="Synthetic demo availability window",
                    is_synthetic=True,
                )
            )
    db.add_all(avail_rows)
    db.flush()

    # 4. Twelve Synthetic Candidates
    candidates = [
        Candidate(
            full_name="Rahul Sharma",
            email="rahul.sharma@example.synthetic",
            phone="+91-98000-00001",
            location="Bengaluru",
            years_experience=4,
            skills=["Python", "FastAPI", "PostgreSQL", "SQLAlchemy", "Pytest", "Docker"],
            job_id=backend_job.id,
            interview_status="shortlisted",
            notes="Strong FastAPI & PostgreSQL experience (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Priya Nair",
            email="priya.nair@example.synthetic",
            phone="+91-98000-00002",
            location="Hyderabad",
            years_experience=5,
            skills=["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
            job_id=backend_job.id,
            interview_status="shortlisted",
            notes="Built high-throughput async APIs (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Arjun Deshmukh",
            email="arjun.deshmukh@example.synthetic",
            phone="+91-98000-00003",
            location="Pune",
            years_experience=3,
            skills=["Python", "Django", "SQLAlchemy", "Pytest"],
            job_id=backend_job.id,
            interview_status="shortlisted",
            notes="Solid backend testing background; learning FastAPI (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Karthik Subramanian",
            email="karthik.s@example.synthetic",
            phone="+91-98000-00004",
            location="Chennai",
            years_experience=6,
            skills=["Python", "FastAPI", "PostgreSQL", "SQLAlchemy", "Docker"],
            job_id=backend_job.id,
            interview_status="completed",
            notes="Completed technical interview (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Neha Verma",
            email="neha.verma@example.synthetic",
            phone="+91-98000-00005",
            location="Delhi NCR",
            years_experience=2,
            skills=["Python", "Flask", "SQLite"],
            job_id=backend_job.id,
            interview_status="screening",
            notes="Early-career backend candidate (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Divya Bansal",
            email="divya.bansal@example.synthetic",
            phone="+91-98000-00006",
            location="Bengaluru",
            years_experience=4,
            skills=["React", "TypeScript", "Tailwind CSS", "Vite", "Accessibility"],
            job_id=frontend_job.id,
            interview_status="completed",
            notes="Completed Frontend round with Integrity Mode (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Aditya Joshi",
            email="aditya.joshi@example.synthetic",
            phone="+91-98000-00007",
            location="Pune",
            years_experience=3,
            skills=["React", "TypeScript", "Tailwind CSS"],
            job_id=frontend_job.id,
            interview_status="shortlisted",
            notes="Strong React component design (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Tanvi Rao",
            email="tanvi.rao@example.synthetic",
            phone="+91-98000-00008",
            location="Hyderabad",
            years_experience=4,
            skills=["Python", "LLM Integration", "RAG", "FastAPI", "Evaluation"],
            job_id=ai_job.id,
            interview_status="shortlisted",
            notes="Built RAG evaluation pipelines (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Ishaan Gupta",
            email="ishaan.gupta@example.synthetic",
            phone="+91-98000-00009",
            location="Bengaluru",
            years_experience=5,
            skills=["Python", "LLM Integration", "Vector Search", "PyTorch"],
            job_id=ai_job.id,
            interview_status="scheduled",
            notes="Scheduled for AI Engineering round (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Meghna Das",
            email="meghna.das@example.synthetic",
            phone="+91-98000-00010",
            location="Kolkata",
            years_experience=3,
            skills=["Python", "SQL", "PostgreSQL", "ETL", "Airflow"],
            job_id=data_job.id,
            interview_status="shortlisted",
            notes="Data pipeline specialist (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Varun Shetty",
            email="varun.shetty@example.synthetic",
            phone="+91-98000-00011",
            location="Mumbai",
            years_experience=5,
            skills=["Docker", "Kubernetes", "Terraform", "CI/CD"],
            job_id=devops_job.id,
            interview_status="shortlisted",
            notes="Cloud automation engineer (Synthetic).",
            is_synthetic=True,
        ),
        Candidate(
            full_name="Sanya Kapoor",
            email="sanya.kapoor@example.synthetic",
            phone="+91-98000-00012",
            location="Bengaluru",
            years_experience=4,
            skills=["React", "TypeScript", "Vite", "Accessibility"],
            job_id=frontend_job.id,
            interview_status="scheduled",
            notes="Scheduled for Frontend UI round (Synthetic).",
            is_synthetic=True,
        ),
    ]
    db.add_all(candidates)
    db.flush()

    rahul, _, _, karthik, _, divya, _, _, ishaan, _, _, sanya = candidates

    # 5. Six Interview Records (confirmed, pending_approval, completed)
    t_past1 = (now - timedelta(days=2)).replace(hour=10, minute=0)
    t_past2 = (now - timedelta(days=1)).replace(hour=11, minute=0)
    t_fut1 = (now + timedelta(days=1)).replace(hour=14, minute=0)
    t_fut2 = (now + timedelta(days=2)).replace(hour=11, minute=0)
    t_fut3 = (now + timedelta(days=3)).replace(hour=10, minute=0)

    iv_karthik = Interview(
        candidate_id=karthik.id,
        interviewer_id=interviewers[1].id,
        job_id=backend_job.id,
        round_name="First Round Technical",
        scheduled_start=t_past1,
        scheduled_end=t_past1 + timedelta(minutes=45),
        duration_minutes=45,
        status="completed",
        meeting_link="https://meet.interviewloop.local/synthetic/karthik",
        integrity_mode_enabled=False,
        copilot_notes="Solid FastAPI & AsyncIO debugging. Needs deeper PgBouncer pooling probe.",
        is_synthetic=True,
    )
    iv_divya = Interview(
        candidate_id=divya.id,
        interviewer_id=interviewers[2].id,
        job_id=frontend_job.id,
        round_name="First Round Technical",
        scheduled_start=t_past2,
        scheduled_end=t_past2 + timedelta(minutes=45),
        duration_minutes=45,
        status="completed",
        meeting_link="https://meet.interviewloop.local/synthetic/divya",
        integrity_mode_enabled=True,
        copilot_notes="Strong React reconciliation and ARIA modal patterns.",
        is_synthetic=True,
    )
    iv_ishaan = Interview(
        candidate_id=ishaan.id,
        interviewer_id=interviewers[3].id,
        job_id=ai_job.id,
        round_name="AI Architecture",
        scheduled_start=t_fut1,
        scheduled_end=t_fut1 + timedelta(minutes=45),
        duration_minutes=45,
        status="confirmed",
        meeting_link="https://meet.interviewloop.local/synthetic/ishaan",
        is_synthetic=True,
    )
    iv_sanya = Interview(
        candidate_id=sanya.id,
        interviewer_id=interviewers[2].id,
        job_id=frontend_job.id,
        round_name="First Round Technical",
        scheduled_start=t_fut2,
        scheduled_end=t_fut2 + timedelta(minutes=30),
        duration_minutes=30,
        status="confirmed",
        meeting_link="https://meet.interviewloop.local/synthetic/sanya",
        is_synthetic=True,
    )
    iv_rahul_past = Interview(
        candidate_id=rahul.id,
        interviewer_id=interviewers[0].id,
        job_id=backend_job.id,
        round_name="Screening Technical",
        scheduled_start=t_past1 + timedelta(hours=3),
        scheduled_end=t_past1 + timedelta(hours=3, minutes=30),
        duration_minutes=30,
        status="completed",
        meeting_link="https://meet.interviewloop.local/synthetic/rahul-screen",
        is_synthetic=True,
    )
    iv_aditya_pending = Interview(
        candidate_id=candidates[6].id,
        interviewer_id=interviewers[2].id,
        job_id=frontend_job.id,
        round_name="First Round Technical",
        scheduled_start=t_fut3,
        scheduled_end=t_fut3 + timedelta(minutes=30),
        duration_minutes=30,
        status="pending_approval",
        meeting_link="https://meet.interviewloop.local/synthetic/aditya",
        is_synthetic=True,
    )
    db.add_all([iv_karthik, iv_divya, iv_ishaan, iv_sanya, iv_rahul_past, iv_aditya_pending])
    db.flush()

    for iv in (iv_karthik, iv_divya, iv_ishaan, iv_sanya, iv_rahul_past, iv_aditya_pending):
        db.add(
            InterviewBooking(
                interview_id=iv.id,
                interviewer_id=iv.interviewer_id,
                candidate_id=iv.candidate_id,
                start_time=iv.scheduled_start,
                end_time=iv.scheduled_end,
                approval_status="pending" if iv.status == "pending_approval" else "approved",
                approved_by="" if iv.status == "pending_approval" else "Demo Seeder",
                approved_at=None if iv.status == "pending_approval" else now,
                idempotency_key=f"demo-seed-{iv.id}",
            )
        )

    # 6. Transcripts & Feedback
    rahul_transcript = (
        "Interviewer (Ananya): Hi Rahul, can you explain how you structure FastAPI dependencies for database sessions?\n"
        "Candidate (Rahul): Yes, I use a yield dependency with SQLAlchemy SessionLocal so the session is always closed in a finally block.\n"
        "Interviewer (Ananya): How do you prevent N+1 queries in SQLAlchemy?\n"
        "Candidate (Rahul): We use joinedload or selectinload on relationships and inspect generated SQL in pytest.\n"
        "Interviewer (Ananya): What about database migrations?\n"
        "Candidate (Rahul): We run Alembic migrations in CI before deploying containers."
    )
    karthik_transcript = (
        "Interviewer (Vikram): Explain how Python decorators work.\n"
        "Candidate (Karthik): A decorator wraps a callable and preserves metadata with functools.wraps.\n"
        "Interviewer (Vikram): How do you avoid blocking the AsyncIO event loop?\n"
        "Candidate (Karthik): Use async drivers like asyncpg or offload sync calls with asyncio.to_thread.\n"
        "Interviewer (Vikram): Have you tuned PgBouncer transaction pooling?\n"
        "Candidate (Karthik): I haven't tuned PgBouncer directly yet, mostly SQLAlchemy pool_size."
    )
    db.add_all([
        InterviewTranscript(interview_id=iv_rahul_past.id, source_type="text", consent_recorded=True, raw_text=rahul_transcript, is_synthetic=True),
        InterviewTranscript(interview_id=iv_karthik.id, source_type="text", consent_recorded=True, raw_text=karthik_transcript, is_synthetic=True),
    ])

    db.add(
        InterviewSummary(
            interview_id=iv_karthik.id,
            overview={"candidate": "Karthik Subramanian", "job_position": "Backend Developer", "interviewer": "Vikram Menon"},
            discussion_summary={"topics_covered": ["Python Decorators", "AsyncIO", "Connection Pooling"]},
            technical_observations={
                "concepts_explained_correctly": ["Decorator pattern & functools.wraps", "AsyncIO non-blocking I/O with asyncio.to_thread"],
                "incomplete_explanations": ["PgBouncer transaction pooling at scale"],
                "candidate_examples": ["Used SQLAlchemy pool_size configuration in FastAPI"],
            },
            areas_requiring_assessment=["PgBouncer transaction pooling under multi-worker load"],
            suggested_follow_up_questions=["How would you configure PgBouncer in transaction mode with SQLAlchemy prepared statements?"],
            concise_summary="Strong Python and AsyncIO fundamentals; PgBouncer pooling requires deeper assessment.",
            human_reviewed=True,
        )
    )
    db.add(
        InterviewFeedback(
            interview_id=iv_karthik.id,
            observed_strengths=["Clear AsyncIO and decorator fundamentals"],
            areas_of_concern=["Limited hands-on PgBouncer tuning"],
            technical_feedback="Strong backend Python candidate. Proceed to System Design.",
            additional_notes="Synthetic completed feedback record.",
            status="finalised",
            reviewed_by="Vikram Menon",
            finalised_at=now,
        )
    )

    # 7. Integrity Events for Divya
    db.add_all([
        IntegrityEvent(interview_id=iv_divya.id, event_type="consent_granted", severity="info", details={"message": "Candidate consented to transparent monitoring."}, consent_acknowledged=True, occurred_at=t_past2),
        IntegrityEvent(interview_id=iv_divya.id, event_type="fullscreen_entered", severity="info", details={"message": "Fullscreen activated."}, consent_acknowledged=True, occurred_at=t_past2 + timedelta(minutes=1)),
        IntegrityEvent(interview_id=iv_divya.id, event_type="tab_visibility_hidden", severity="warning", details={"note": "Tab hidden for 5s."}, consent_acknowledged=True, occurred_at=t_past2 + timedelta(minutes=12)),
    ])

    # 8. RAG Reference Documents
    ref_docs_raw = [
        (
            backend_job.id,
            "Backend Developer Technical Assessment Guide",
            "internal_reference",
            (
                "FastAPI & Dependency Injection: Evaluate how candidates manage request-scoped SQLAlchemy sessions using yield dependencies "
                "and handle transaction rollbacks cleanly.\n\n"
                "PostgreSQL & Query Performance: Candidates should understand indexing, N+1 query prevention via selectinload/joinedload, "
                "and connection pooling limits across worker processes.\n\n"
                "Testing & Reliability: Look for isolated pytest fixtures, idempotency keys for booking/payment operations, "
                "and clear error handling without leaking internal stack traces."
            ),
        ),
        (
            frontend_job.id,
            "Frontend Engineering & Accessibility Standards",
            "internal_reference",
            (
                "React & TypeScript: Assess component composition, strict TypeScript interfaces for API responses, and avoiding unnecessary re-renders.\n\n"
                "Accessibility (a11y): Candidates should demonstrate semantic HTML, keyboard navigation (Enter/Escape), and visible focus indicators."
            ),
        ),
        (
            ai_job.id,
            "Applied AI & RAG Engineering Playbook",
            "internal_reference",
            (
                "Structured Outputs & Guardrails: Validate all LLM outputs with Pydantic schemas. Never allow LLM-generated IDs to bypass DB checks.\n\n"
                "RAG Evaluation: Measure retrieval relevance, ground claims in retrieved chunks, and explicitly surface knowledge gaps."
            ),
        ),
    ]
    for j_id, title, src_type, content in ref_docs_raw:
        db.add(
            ReferenceDocument(
                job_id=j_id,
                title=title,
                source_type=src_type,
                content=content,
                chunks=chunk_text(content),
                doc_metadata={"job_id": j_id, "synthetic": True},
                is_synthetic=True,
            )
        )

    db.commit()
    return {
        "seeded": True,
        "message": "Synthetic mentor demonstration dataset seeded (5 jobs, 12 candidates, 6 interviewers, 24 availability windows, 6 interviews, transcripts, feedback, integrity events, and RAG reference documents).",
    }
