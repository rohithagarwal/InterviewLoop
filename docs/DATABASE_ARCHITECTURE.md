# InterviewLoop — Database Architecture (29 Tables)

InterviewLoop uses **SQLAlchemy 2.0** (`backend/app/core/database.py`) supporting **SQLite** for local development (`database/interviewloop.db`, `PRAGMA foreign_keys=ON`) and **Neon PostgreSQL 18** (`postgresql+psycopg://`, `pool_pre_ping=True`) for the live prototype.

## 1. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    jobs ||--o{ candidates : "job_id (SET NULL)"
    jobs ||--o{ interviews : "job_id (SET NULL)"
    jobs ||--o{ interview_guides : "job_id (CASCADE)"
    jobs ||--o{ reference_documents : "job_id (SET NULL)"
    jobs ||--o{ research_executions : "job_id (CASCADE)"

    candidates ||--o{ interviews : "candidate_id (CASCADE)"
    candidates ||--o{ interview_bookings : "candidate_id (CASCADE)"
    candidates ||--o{ interview_guides : "candidate_id (CASCADE)"
    candidates ||--o{ email_messages : "candidate_id (CASCADE)"

    interviewers ||--o{ availability : "interviewer_id (CASCADE)"
    interviewers ||--o{ interviews : "interviewer_id (SET NULL)"
    interviewers ||--o{ interview_bookings : "interviewer_id (CASCADE)"

    interviews ||--o| interview_bookings : "interview_id (UNIQUE, CASCADE)"
    interviews ||--o| interview_transcripts : "interview_id (UNIQUE, CASCADE)"
    interviews ||--o| interview_summaries : "interview_id (UNIQUE, CASCADE)"
    interviews ||--o| interview_feedback : "interview_id (UNIQUE, CASCADE)"
    interviews ||--o{ integrity_events : "interview_id (CASCADE)"
    interviews ||--o{ meeting_sessions : "interview_id (CASCADE)"

    meeting_sessions ||--o{ meeting_participants : "meeting_session_id"
    meeting_sessions ||--o{ recording_consents : "meeting_session_id"
    meeting_sessions ||--o{ recording_assets : "meeting_session_id"
    meeting_sessions ||--o{ transcription_jobs : "meeting_session_id"
    meeting_sessions ||--o{ transcript_segments : "meeting_session_id"
    transcript_segments ||--o{ transcript_corrections : "segment_id"
    meeting_sessions ||--o{ speaker_mappings : "meeting_session_id"
    meeting_sessions ||--o{ meeting_provider_events : "meeting_session_id"
    meeting_sessions ||--o| interview_analyses : "meeting_session_id (UNIQUE)"
```

## 2. Complete Table Inventory (29 Tables Verified in Neon PostgreSQL)

### Core Recruitment & Interview Entities (`backend/app/models/entities.py` — 16 Tables)
1. `jobs`: Job openings (`title`, `department`, `location`, `experience_level`, `required_skills` JSON, `description`, `reference_material` JSON, `status`).
2. `candidates`: Candidate profiles (`full_name`, `email`, `phone`, `location`, `years_experience`, `skills` JSON, `job_id` FK, `interview_status`).
3. `interviewers`: Interviewer profiles (`full_name`, `email`, `role_title`, `specialisations` JSON, `eligible_rounds` JSON, `working_hours` JSON, `is_active`).
4. `availability`: Interviewer time windows (`interviewer_id` FK, `start_time`, `end_time`, `note`).
5. `interviews`: Central interview records (`candidate_id` FK, `interviewer_id` FK, `job_id` FK, `round_name`, `scheduled_start`, `scheduled_end`, `duration_minutes`, `status`, `copilot_notes`, `covered_questions`).
6. `interview_bookings`: Confirmed 1:1 booking lock (`interview_id` unique FK, `interviewer_id` FK, `candidate_id` FK).
7. `interview_guides`: Generated/editable prep guides (`interview_id` FK, `candidate_id` FK, `job_id` FK, `guide_data` JSON).
8. `interview_transcripts`: 1:1 uploaded/pasted transcripts (`interview_id` unique FK, `raw_text`, `source_type`, `consent_recorded`).
9. `interview_summaries`: 1:1 AI summaries (`interview_id` unique FK, `summary_data` JSON).
10. `interview_feedback`: 1:1 human-reviewable feedback (`interview_id` unique FK, `feedback_data` JSON, `finalised`, `finalised_at`).
11. `integrity_events`: Advisory browser events (`interview_id` indexed FK, `event_type`, `details`).
12. `workflow_executions`: Orchestrator run state (`workflow_name`, `intent_name`, `status`, `requires_approval`, `approved`, `steps_log`).
13. `conversation_sessions`: Multi-turn agent memory (`session_id` unique, `history` JSON, `last_entities` JSON, `last_result_list` JSON).
14. `agent_execution_traces`: Per-request observability (`request_id`, `session_id`, `detected_intent`, `selected_skill`, `mcp_tool_calls`, `duration_ms`).
15. `research_executions`: 4-stage research runs (`session_id`, `job_id` FK, `research_plan`, `retrieved_evidence`, `evaluation`, `final_report`).
16. `reference_documents`: Grounded RAG docs (`job_id` FK, `title`, `source_type`, `content`, `chunks` JSON).

### Meeting Intelligence (`backend/app/models/meeting.py` — 10 Tables)
`meeting_sessions`, `meeting_participants`, `recording_consents`, `recording_assets`, `transcription_jobs`, `transcript_segments`, `transcript_corrections`, `speaker_mappings`, `meeting_provider_events`, `interview_analyses`.

### Guardrails & Candidate Email (`guardrail.py` — 2 Tables, `email.py` — 1 Table)
- `guardrail_audit_logs`: Security/fairness/fallback audit events.
- `approval_requests`: Single-use TTL-bound human approval tokens.
- `email_messages`: Candidate email drafts and delivery history (`candidate_id` indexed FK, `interview_id` FK).
