# InterviewLoop — MCP Architecture

InterviewLoop uses the **Model Context Protocol (MCP)** so the AI Coordinator never executes raw SQL or accesses database models arbitrarily. Instead, every domain read or mutation passes through typed, permission-checked MCP tools.

## 1. MCP Server Initialization & Invocation Mechanism

- **Official SDK Registration**: [`backend/app/mcp/server.py`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/backend/app/mcp/server.py) initializes `mcp_server = MCPServer("InterviewLoop-ReadOnly-MCP")` using `mcp>=1.0.0` (`from mcp.server.mcpserver import MCPServer`).
- **Two-Tier Toolboxes**:
  - `ReadOnlyMCPToolbox` (`read_only_mcp`): Exposes **8** read-only tools with strict Pydantic input/output schemas.
  - `FullAccessMCPToolbox` (`full_mcp`): Extends `ReadOnlyMCPToolbox` to **24** tools across `read_only`, `write`, and `approval_gated` modes.
- **Domain Skill Registry**: [`backend/app/mcp/registry.py`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/backend/app/mcp/registry.py) provides `MCPToolRegistry` (**23** typed tools) used by REST endpoints and domain skills.
- **In-Process Execution (Important Distinction)**: While tools are registered with the official `mcp` SDK and follow strict MCP schema/permission contracts, **the FastAPI agent invokes tool handlers in-process** (`full_mcp.call_tool(...)` / `mcp_registry.execute(...)`) rather than spawning a separate stdio or SSE MCP server process.

## 2. Permission Enforcement & Error Handling

1. Every invocation calls `check_tool_permission(tool_name, role)` from [`backend/app/security/permissions.py`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/backend/app/security/permissions.py) against `TOOL_PERMISSIONS`.
2. `ReadOnlyMCPToolbox` and `FullAccessMCPToolbox` validate arguments against Pydantic schemas before querying SQLAlchemy.
3. Missing records or invalid arguments return structured `{ "ok": False, "error": "..." }` payloads instead of leaking stack traces.
4. Approval-gated tools (`create_interview_booking`, `request_bot_participation`, `send_candidate_email`) require explicit human approval before committing final state.

## 3. Complete Registered MCP Tools (`FullAccessMCPToolbox` — 24 Tools)

| Tool | Purpose | Input | Output | Mode |
|---|---|---|---|---|
| `list_jobs` | List jobs by status | `status` (optional) | `List[JobSummaryOut]` | `read_only` |
| `get_job_details` | Full job description & skills | `job_id` or `title_query` | `JobDetailsOut` + references | `read_only` |
| `list_candidates` | Filter candidates | `job_id`, `status`, `name_query` | `List[CandidateSummaryOut]` | `read_only` |
| `get_candidate_details` | Candidate profile & interviews | `candidate_id` or `name_query` | `CandidateDetailsOut` | `read_only` |
| `list_interviewers` | List active interviewers | `skill_query`, `job_id` | `List[InterviewerSummaryOut]` | `read_only` |
| `get_interviewer_availability` | Interviewer availability windows | `interviewer_id`, `job_id`, `date_reference` | `List[AvailabilitySlotOut]` | `read_only` |
| `list_interviews` | List interviews | `status`, `candidate_id`, `date_reference` | `List[InterviewSummaryOut]` | `read_only` |
| `get_interview_details` | Single interview details | `interview_id` | Structured interview dict | `read_only` |
| `find_available_slots` | Conflict-free slot calculation | `interviewer_id`, `duration_minutes` | Available ISO slot pairs | `read_only` |
| `create_interview_booking` | Propose interview booking | `candidate_id`, `job_id`, `duration_minutes`, `round_name` | Proposed booking (`pending_approval`) | `approval_gated` |
| `get_reference_materials` | List job reference docs | `job_id` | List of reference metadata | `read_only` |
| `search_reference_materials` | Search chunked RAG docs | `query`, `job_id`, `top_k` | Scored chunk snippets | `read_only` |
| `retrieve_job_requirements` | Retrieve job skills & competencies | `job_id` | Skills & description dict | `read_only` |
| `get_transcript` | Retrieve interview transcript | `interview_id` | Transcript text & metadata | `read_only` |
| `get_integrity_report` | Browser integrity timeline | `interview_id` | Event list & advisory note | `read_only` |
| `create_meeting_session` | Create meeting capture session | `interview_id`, `capture_mode`, `meeting_url` | Created `MeetingSession` | `write` |
| `get_meeting_status` | Meeting lifecycle & consent status | `meeting_session_id` | Status & consent summary | `read_only` |
| `request_bot_participation` | Request external bot join | `meeting_session_id`, `bot_name` | Provider status / consent check | `approval_gated` |
| `end_bot_participation` | Stop external bot | `meeting_session_id` | Updated session status | `write` |
| `get_meeting_transcript_segments` | Timestamped transcript segments | `meeting_session_id` | Segment list | `read_only` |
| `start_meeting_analysis` | Grounded meeting transcript analysis | `meeting_session_id` | `InterviewAnalysis` summary | `write` |
| `draft_candidate_email` | Create/update candidate email draft | `candidate_id`, `subject`, `body` | Persisted `EmailMessage` draft | `write` |
| `send_candidate_email` | Submit approved email | `draft_id`, `subject`, `body` | Provider result / `unconfigured` | `approval_gated` |
| `list_candidate_emails` | List candidate email drafts/sent | `candidate_id` | List of `EmailMessage` records | `read_only` |
