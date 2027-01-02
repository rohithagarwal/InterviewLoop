# InterviewLoop — End-to-End Workflows

All workflows below have been verified directly against the implemented backend and frontend source code. Examples use **synthetic demonstration data** only.

---

## A. Candidate Discovery

```mermaid
sequenceDiagram
    participant R as Recruiter
    participant AG as InterviewLoopAgent
    participant CS as CandidateSearchSkill
    participant MCP as ReadOnlyMCPToolbox
    participant DB as Postgres/SQLite

    R->>AG: "Find candidates suitable for the Backend Developer role."
    AG->>AG: IntentDetector -> candidate_management (job_id=1)
    AG->>CS: execute(entities={job_id: 1})
    CS->>MCP: get_job_details(job_id=1) + list_candidates()
    MCP->>DB: Query jobs & candidates
    CS->>CS: Rank by matched_skills / required_skills
    CS-->>AG: Ranked candidates + result_items
    AG-->>R: Ranked list + suggested_followups
```

- **Files**: `ai/skills/domain_skills.py` (`CandidateSearchSkill`), `mcp/server.py` (`get_job_details`, `list_candidates`)
- **API**: `POST /api/agent/chat` or `GET /api/candidates`
- **Tables**: `jobs`, `candidates`, `conversation_sessions`, `agent_execution_traces`
- **Error Handling**: Returns `"No matching candidates found"` if empty; never invents profiles.
- **Example**: Input `"Find candidates for the second one."` after `"Show all open jobs."` resolves `job_id=2` (`Frontend Engineer`) from `ctx.last_result_list` and returns `Divya Bansal` (5/5), `Sanya Kapoor` (4/5), `Aditya Joshi` (3/5).

---

## B. Interview Scheduling & Approval

```mermaid
sequenceDiagram
    participant R as Recruiter
    participant AG as InterviewLoopAgent
    participant MCP as FullAccessMCPToolbox
    participant ENG as scheduling_engine.py
    participant AP as ApprovalService
    participant DB as Postgres/SQLite

    R->>AG: "Schedule a technical interview for Rahul Sharma for Backend Developer."
    AG->>MCP: create_interview_booking(candidate_id=1, job_id=1)
    MCP->>ENG: propose_interviews_for_candidates()
    ENG->>DB: Check Availability vs existing Interviews
    ENG->>DB: Create Interview(status="pending_approval")
    MCP->>AP: Create ApprovalRequest (TTL-bound)
    AG-->>R: waiting_for_approval + "Approve Booking" button
    R->>DB: POST /api/scheduling/approve
    DB->>DB: Transition to confirmed + create InterviewBooking
```

- **Files**: `ai/orchestration/recruiter_assistant.py`, `mcp/server.py`, `services/scheduling_engine.py`, `ai/guardrails/approval.py`
- **APIs**: `POST /api/agent/chat`, `POST /api/scheduling/propose`, `POST /api/scheduling/approve`, `POST /api/scheduling/reschedule`, `POST /api/scheduling/cancel/{id}`
- **Tables**: `candidates`, `jobs`, `interviewers`, `availability`, `interviews`, `interview_bookings`, `approval_requests`
- **Error Handling**: Prevents double bookings via overlap checks; unapproved proposals never create `InterviewBooking` rows.

---

## C. Interview Preparation & D. Research Agent (`Planner -> Researcher -> Evaluator -> Report Generator`)

```mermaid
sequenceDiagram
    participant R as Recruiter
    participant WF as WorkplaceRecruiterAssistantWorkflow
    participant ORCH as WorkflowOrchestrator
    participant RAG as LocalRAGRetriever
    participant LLM as Gemini / Fallback
    participant DB as Postgres/SQLite

    R->>WF: "Prepare an interview guide for Rahul Sharma."
    WF->>ORCH: run("research_preparation", 4-step DAG)
    ORCH->>ORCH: 1. Planner (overlapping & gap skills)
    ORCH->>RAG: 2. Researcher (retrieve_job_requirements + search_reference_materials)
    ORCH->>ORCH: 3. Evaluator (verify source count & experience)
    ORCH->>LLM: 4. Report Generator (grounded guide JSON/Markdown)
    WF->>DB: Persist ResearchExecution & InterviewGuide
    WF-->>R: Grounded guide + sources
```

- **Files**: `ai/skills/preparation_skill.py` (`InterviewPreparationSkill`), `ai/orchestration/recruiter_assistant.py`, `ai/rag/rag_service.py`
- **APIs**: `POST /api/preparation/generate`, `GET /api/preparation/guides`, `PATCH /api/preparation/guides/{id}`, `GET /api/research/executions`
- **Tables**: `jobs`, `candidates`, `reference_documents`, `interview_guides`, `research_executions`, `workflow_executions`
- **Honest Scope**: Uses local keyword RAG over `reference_documents` (no external web search).

---

## E. Interview Copilot

- **Flow**: Interviewer opens an interview in `CopilotPage.tsx`, views the prepared guide, uses the live timer, toggles covered questions, saves notes (`PATCH /api/copilot/interviews/{id}`), and requests follow-up probes (`POST /api/copilot/follow-up` via `InterviewCopilotSkill` / `InterviewIntegritySkill`).
- **Tables**: `interviews`, `interview_guides`

---

## F. Interview Summary & Feedback

- **Flow**: User pastes or uploads a transcript (`POST /api/intelligence/transcripts` or `/upload`) with explicit `consent_recorded=True`, triggers `POST /api/intelligence/summarise/{id}` (or chatbot `"Summarize the interview transcript for ..."`). `InterviewSummarySkill` wraps the untrusted transcript (`wrap_untrusted_content`), checks for embedded injection, generates evidence-grounded observations via Gemini or deterministic fallback, and saves `InterviewSummary` + editable `InterviewFeedback` (`finalised=False`).
- **Human Review**: Interviewers edit and finalize feedback via `PATCH /api/intelligence/feedback/{id}`.

---

## G. Interview Integrity

- **Flow**: `IntegrityPage.tsx` and `POST /api/integrity/events` log disclosed browser-observable events (e.g., tab visibility changes) into `integrity_events`. `GET /api/integrity/report/{id}` and AI Coordinator `"Show recorded integrity events."` (`_run_integrity_workflow` calling `get_integrity_report`) return an advisory timeline for human review—explicitly not automated cheating adjudication.
