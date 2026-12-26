from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models.entities import Candidate, IntegrityEvent, Interview, InterviewTranscript, Job


WELCOME_MESSAGE = (
    "Hi! I'm your InterviewLoop AI Coordinator. I can help you manage candidates, "
    "schedule interviews, prepare interview guides, and analyze interviews. What would you like to do?"
)


def get_initial_prompt_categories(db: Session) -> Dict[str, Any]:
    """Return categorized initial prompt suggestions grounded in actual database records."""
    open_jobs = db.query(Job).filter(Job.status == "open").order_by(Job.id.asc()).limit(3).all()
    candidates = db.query(Candidate).order_by(Candidate.id.asc()).limit(3).all()
    interviews = db.query(Interview).order_by(Interview.id.asc()).limit(3).all()
    has_transcript = db.query(InterviewTranscript).count() > 0
    has_integrity = db.query(IntegrityEvent).count() > 0

    job1 = open_jobs[0].title if len(open_jobs) >= 1 else None
    job2 = open_jobs[1].title if len(open_jobs) >= 2 else job1
    cand1 = candidates[0].full_name if len(candidates) >= 1 else None
    iv_with_transcript = (
        db.query(InterviewTranscript).order_by(InterviewTranscript.id.asc()).first()
    )

    candidate_prompts = [
        "Show me all available candidates.",
        f"Find candidates suitable for the {job1} role." if job1 else "Find candidates matching an open role.",
        "Compare candidates based on their skills and experience.",
    ]
    if job2 and job2 != job1:
        candidate_prompts.append(f"Show candidates for {job2}.")

    job_prompts = ["Show all open jobs."]
    if job2:
        job_prompts.append(f"Give me details about the {job2} role.")
    if job1:
        job_prompts.append(f"Show candidates for {job1}.")

    scheduling_prompts = [
        "Show upcoming interviews.",
        "Find available interviewers this week.",
        "Show pending interview approvals.",
    ]
    if cand1 and job1:
        scheduling_prompts.insert(2, f"Schedule a technical interview for {cand1} for the {job1} position.")

    prep_prompts: List[str] = []
    if cand1:
        prep_prompts.append(f"Prepare an interview guide for {cand1}.")
    if job1:
        prep_prompts.append(f"Generate technical questions for {job1}.")
        prep_prompts.append(f"Research the skills required for {job1}.")
    elif not prep_prompts:
        prep_prompts.append("Prepare an interview guide for a candidate.")

    copilot_prompts: List[str] = []
    if has_transcript and iv_with_transcript:
        iv_obj = db.query(Interview).filter(Interview.id == iv_with_transcript.interview_id).first()
        cand_obj = db.query(Candidate).filter(Candidate.id == iv_obj.candidate_id).first() if iv_obj else None
        if cand_obj:
            copilot_prompts.append(f"Summarize the interview transcript for {cand_obj.full_name}.")
            copilot_prompts.append(f"Generate structured interview feedback for {cand_obj.full_name}.")
        else:
            copilot_prompts.append("Summarize this interview transcript.")
    else:
        copilot_prompts.append("Summarize this interview transcript.")
        copilot_prompts.append("Generate structured interview feedback.")

    integrity_prompts = ["Show recorded integrity events."]
    if has_integrity and interviews:
        integrity_prompts.append(f"Summarize integrity observations for interview #{interviews[0].id}.")

    categories = [
        {"id": "candidate_management", "label": "Candidate Management", "icon": "users", "prompts": candidate_prompts},
        {"id": "job_management", "label": "Job Management", "icon": "briefcase", "prompts": job_prompts},
        {"id": "interview_scheduling", "label": "Interview Scheduling", "icon": "calendar", "prompts": scheduling_prompts},
        {"id": "interview_preparation", "label": "Interview Preparation", "icon": "book-open", "prompts": prep_prompts},
        {"id": "interview_copilot", "label": "Interview Copilot", "icon": "headphones", "prompts": copilot_prompts},
        {"id": "interview_integrity", "label": "Interview Integrity", "icon": "shield-check", "prompts": integrity_prompts},
    ]

    return {
        "welcome_message": WELCOME_MESSAGE,
        "categories": categories,
        "context_summary": {
            "open_jobs_count": len(open_jobs),
            "candidates_count": len(candidates),
            "interviews_count": len(interviews),
        },
    }


def get_contextual_followups(
    db: Session,
    intent: str,
    status: str,
    entities: Dict[str, Any],
    data: Dict[str, Any],
) -> List[str]:
    """Return 2-3 context-aware, supported follow-up prompts grounded in the current result."""
    cand_name = entities.get("candidate_name") or (data.get("candidate") or {}).get("full_name")
    job_title = entities.get("job_title") or (data.get("job") or {}).get("title")

    if status in {"blocked", "error", "failed"}:
        return [
            "Show all open jobs.",
            "Show me all available candidates.",
            "Show upcoming interviews.",
        ]

    if intent == "job_management":
        jobs = data.get("jobs") or []
        first_title = jobs[0]["title"] if jobs else job_title
        suggestions = ["Find candidates for the first one."]
        if first_title:
            suggestions.append(f"Give me details about the {first_title} role.")
            suggestions.append(f"Prepare an interview guide for {first_title}.")
        return suggestions[:3]

    if intent == "candidate_management":
        cands = data.get("candidates") or []
        target_cand = cand_name or (cands[0]["full_name"] if cands else None)
        suggestions = ["Compare these candidates."]
        if target_cand:
            suggestions.append(f"Prepare an interview guide for {target_cand}.")
        suggestions.append("Find available interviewers this week.")
        return suggestions[:3]

    if intent == "interview_scheduling":
        suggestions = ["Show upcoming interviews.", "Show pending interview approvals."]
        if cand_name:
            suggestions.append(f"Prepare an interview guide for {cand_name}.")
        else:
            suggestions.append("Find available interviewers this week.")
        return suggestions[:3]

    if intent == "interview_preparation":
        suggestions: List[str] = []
        if job_title:
            suggestions.append(f"Generate technical questions for {job_title}.")
            suggestions.append(f"Find available interviewers for {job_title}.")
        if cand_name:
            suggestions.append(f"Schedule a technical interview for {cand_name}" + (f" for the {job_title} position." if job_title else "."))
        return (suggestions or ["Show all open jobs.", "Show upcoming interviews."])[:3]

    if intent == "candidate_email":
        if data.get("kind") == "email_draft":
            return ["Include the meeting link.", "Make it more professional.", "Yes, send it."]
        return ["Show what we sent him.", "Show upcoming interviews."]

    if intent in {"interview_summarization", "interview_copilot"}:
        suggestions = ["Show recorded integrity events."]
        if cand_name:
            suggestions.append(f"Send {cand_name} a follow-up email.")
        suggestions.append("Show upcoming interviews.")
        return suggestions[:3]

    if intent == "interview_integrity":
        return ["Show upcoming interviews.", "Show all open jobs."]

    return [
        "Show all open jobs.",
        "Show me all available candidates.",
        "Show upcoming interviews.",
    ]
