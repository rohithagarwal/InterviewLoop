from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.entities import (
    Availability,
    Candidate,
    Interview,
    InterviewBooking,
    Interviewer,
    Job,
)


def _overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start < b_end and b_start < a_end


def _interviewer_match_score(interviewer: Interviewer, job: Optional[Job], round_name: str) -> int:
    score = 0
    if round_name in (interviewer.eligible_rounds or []):
        score += 5
    if job and job.required_skills:
        req = {s.lower() for s in job.required_skills}
        spec = {s.lower() for s in (interviewer.specialisations or [])}
        score += len(req.intersection(spec)) * 2
    return score


def find_common_available_slots(
    db: Session,
    interviewer_id: int,
    duration_minutes: int = 30,
    days_ahead: int = 10,
    preferred_day: Optional[str] = None,
    candidate_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    now = datetime.utcnow()
    horizon = now + timedelta(days=days_ahead)

    windows = (
        db.query(Availability)
        .filter(
            Availability.interviewer_id == interviewer_id,
            Availability.is_available.is_(True),
            Availability.end_time > now,
            Availability.start_time <= horizon,
        )
        .order_by(Availability.start_time.asc())
        .all()
    )

    existing_interviewer_bookings = (
        db.query(Interview)
        .filter(
            Interview.interviewer_id == interviewer_id,
            Interview.status.in_(["pending_approval", "confirmed", "rescheduled"]),
            Interview.scheduled_start.isnot(None),
            Interview.scheduled_end.isnot(None),
        )
        .all()
    )

    existing_candidate_bookings: List[Interview] = []
    if candidate_id is not None:
        existing_candidate_bookings = (
            db.query(Interview)
            .filter(
                Interview.candidate_id == candidate_id,
                Interview.status.in_(["pending_approval", "confirmed", "rescheduled"]),
                Interview.scheduled_start.isnot(None),
                Interview.scheduled_end.isnot(None),
            )
            .all()
        )

    day_filter_weekday: Optional[int] = None
    if preferred_day:
        weekdays = {
            "monday": 0,
            "tuesday": 1,
            "wednesday": 2,
            "thursday": 3,
            "friday": 4,
            "saturday": 5,
            "sunday": 6,
        }
        day_filter_weekday = weekdays.get(preferred_day.strip().lower())

    slots: List[Dict[str, Any]] = []
    delta = timedelta(minutes=duration_minutes)

    for w in windows:
        cursor = max(w.start_time, now + timedelta(hours=1))
        # align cursor to 30-min boundary if needed
        if cursor.minute not in (0, 30):
            add_mins = 30 - (cursor.minute % 30)
            cursor = (cursor + timedelta(minutes=add_mins)).replace(second=0, microsecond=0)

        while cursor + delta <= w.end_time:
            slot_end = cursor + delta
            if day_filter_weekday is not None and cursor.weekday() != day_filter_weekday:
                cursor += timedelta(minutes=30)
                continue

            conflict = any(
                _overlaps(cursor, slot_end, b.scheduled_start, b.scheduled_end)
                for b in existing_interviewer_bookings
            ) or any(
                _overlaps(cursor, slot_end, b.scheduled_start, b.scheduled_end)
                for b in existing_candidate_bookings
            )

            if not conflict:
                slots.append(
                    {
                        "interviewer_id": interviewer_id,
                        "start_time": cursor.isoformat(),
                        "end_time": slot_end.isoformat(),
                        "duration_minutes": duration_minutes,
                    }
                )
            cursor += timedelta(minutes=30)

    return slots


def propose_interviews_for_candidates(
    db: Session,
    candidates: List[Candidate],
    duration_minutes: int = 30,
    round_name: str = "First Round Technical",
    days_ahead: int = 10,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Deterministically matches shortlisted candidates with suitable interviewers and creates pending_approval proposals."""
    interviewers = db.query(Interviewer).filter(Interviewer.is_active.is_(True)).all()
    proposed: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, Any]] = []

    for candidate in candidates:
        # Prevent duplicate active first-round bookings for the same candidate
        existing = (
            db.query(Interview)
            .filter(
                Interview.candidate_id == candidate.id,
                Interview.round_name == round_name,
                Interview.status.in_(["pending_approval", "confirmed", "rescheduled"]),
            )
            .first()
        )
        if existing:
            conflicts.append(
                {
                    "candidate_id": candidate.id,
                    "candidate_name": candidate.full_name,
                    "reason": f"Already has an active '{round_name}' interview (ID #{existing.id}, status: {existing.status}).",
                }
            )
            continue

        job = db.query(Job).filter(Job.id == candidate.job_id).first() if candidate.job_id else None
        ranked_interviewers = sorted(
            interviewers,
            key=lambda iv: _interviewer_match_score(iv, job, round_name),
            reverse=True,
        )

        matched_slot = None
        matched_interviewer = None
        for iv in ranked_interviewers:
            if _interviewer_match_score(iv, job, round_name) <= 0:
                continue
            slots = find_common_available_slots(
                db,
                interviewer_id=iv.id,
                duration_minutes=duration_minutes,
                days_ahead=days_ahead,
                candidate_id=candidate.id,
            )
            if slots:
                matched_slot = slots[0]
                matched_interviewer = iv
                break

        if not matched_slot or not matched_interviewer:
            conflicts.append(
                {
                    "candidate_id": candidate.id,
                    "candidate_name": candidate.full_name,
                    "reason": "No conflict-free slot found with a qualified interviewer in the requested window.",
                }
            )
            continue

        start_dt = datetime.fromisoformat(matched_slot["start_time"])
        end_dt = datetime.fromisoformat(matched_slot["end_time"])

        interview = Interview(
            candidate_id=candidate.id,
            interviewer_id=matched_interviewer.id,
            job_id=candidate.job_id,
            round_name=round_name,
            scheduled_start=start_dt,
            scheduled_end=end_dt,
            duration_minutes=duration_minutes,
            status="pending_approval",
            meeting_link=f"https://meet.interviewloop.local/room/c{candidate.id}-r1",
            is_synthetic=False,
        )
        db.add(interview)
        db.flush()

        booking = InterviewBooking(
            interview_id=interview.id,
            interviewer_id=matched_interviewer.id,
            candidate_id=candidate.id,
            start_time=start_dt,
            end_time=end_dt,
            approval_status="pending",
            idempotency_key=f"proposal-{candidate.id}-{round_name}-{start_dt.isoformat()}",
        )
        db.add(booking)
        db.flush()

        proposed.append(
            {
                "interview_id": interview.id,
                "candidate_id": candidate.id,
                "candidate_name": candidate.full_name,
                "interviewer_id": matched_interviewer.id,
                "interviewer_name": matched_interviewer.full_name,
                "job_title": job.title if job else "General",
                "round_name": round_name,
                "scheduled_start": start_dt.isoformat(),
                "scheduled_end": end_dt.isoformat(),
                "duration_minutes": duration_minutes,
                "status": "pending_approval",
            }
        )

    db.commit()
    return proposed, conflicts
