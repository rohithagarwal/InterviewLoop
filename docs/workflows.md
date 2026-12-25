# InterviewLoop Workflows

## 1. Batch Interview Scheduling

1. Retrieve shortlisted candidates (`get_shortlisted_candidates`) and active interviewers (`get_interviewers`) in parallel.
2. Match candidates to interviewers based on overlapping `required_skills` and `eligible_rounds`.
3. Compute conflict-free slots (`find_available_slots`) checking both interviewer and candidate existing bookings.
4. Create `pending_approval` interview proposals (`create_interview_booking`).
5. Require explicit recruiter approval (`POST /api/scheduling/approve`) before confirming bookings.

## 2. Targeted Rescheduling

1. Identify the candidate's existing active interview.
2. Search for alternative conflict-free slots matching optional weekday constraints.
3. Update only that interview record without recreating other bookings.

## 3. Interview Preparation (Research Agent)

1. **Planner**: Identifies target technical topics from job requirements and candidate skills.
2. **Researcher**: Retrieves job description and verified internal reference materials.
3. **Evaluator**: Validates relevance and prevents fabricated citations.
4. **Report Generator**: Produces an editable, Markdown-exportable interview guide.

## 4. Interview Summarisation & Feedback

1. Store consent-verified transcript.
2. Extract questions, candidate responses, and technical observations grounded in transcript text.
3. Draft structured feedback (`status="draft"`) requiring human review before finalisation.
