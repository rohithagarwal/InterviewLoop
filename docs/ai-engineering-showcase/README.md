# InterviewLoop — AI Engineering Showcase

Welcome to the **InterviewLoop AI Engineering Showcase**. This guide is the entry point for inspecting how InterviewLoop implements core AI and GenAI engineering concepts in real, runnable code—without hiding behind frameworks or mock-only prototypes.

> **Honest Scope Note:** InterviewLoop runs **Gemini** (`google-genai`) when `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` are configured in `.env`, and falls back to an explicit **Local Demo Provider** offline. RAG uses local chunked keyword retrieval (not vector embeddings), MCP tools are registered via the official `mcp` SDK (`MCPServer`) and invoked in-process, and external email/calendar integrations are not connected.

---

## Navigation

- [System Architecture & Request Lifecycle](./ARCHITECTURE.md)
- [AI Engineering Concepts Deep Dive](./AI-CONCEPTS.md)
- [Mentor Presentation Code Walkthrough](./CODE-WALKTHROUGH.md)

---

## Concept-to-Code Index (12 Core Areas)

### 1. LLM Integration
- **What it means:** Calling a foundation model through a clean provider interface with structured outputs and safe failure handling.
- **Why needed in InterviewLoop:** Powers natural-language intent detection and grounded interview guide generation while keeping the app functional offline.
- **Source files:** [`backend/app/services/llm_service.py`](../../backend/app/services/llm_service.py), [`backend/app/core/config.py`](../../backend/app/core/config.py)
- **Key classes/functions:** `LLMProvider`, `GeminiLLMProvider.generate_structured()`, `GeminiLLMProvider.generate_text()`, `LLMService`, `LLMResult`
- **How it works:** `GeminiLLMProvider` uses `google.genai.Client` with `response_mime_type="application/json"` and `response_schema=DetectedIntent`. Timeouts, rate limits (429), empty responses, and Pydantic validation errors are caught and returned in `LLMResult(ok=False, error_code=...)` without leaking API keys.
- **Interacts with:** `IntentDetector`, `WorkplaceRecruiterAssistantWorkflow`, `PreparationSkill`
- **How to test:** `pytest tests/test_phase2_agent_runtime.py -k test_07` (mocked malformed/unavailable) or run any prompt in the AI Coordinator with `LLM_PROVIDER=gemini`.
- **Current limitations:** No streaming token output to the UI yet; single-provider active configuration at runtime.

### 2. Intent Detection & Entity Extraction
- **What it means:** Converting unstructured user text into a typed intent enum and structured entity fields.
- **Why needed in InterviewLoop:** Determines which workflow to run and extracts candidate names, job titles, dates, durations, and actions without trusting raw LLM text.
- **Source file:** [`backend/app/agents/intent.py`](../../backend/app/agents/intent.py)
- **Key classes/functions:** `IntentType`, `ExtractedEntities`, `DetectedIntent`, `IntentDetector.detect()`, `IntentDetector._ground_entities_in_db_and_context()`
- **How it works:** When Gemini is enabled, `IntentDetector` requests a `DetectedIntent` JSON object; it then grounds all extracted names/titles against SQLite and conversation context. If Gemini fails or is offline, it falls back explicitly (`detection_source = "deterministic_fallback (...)"`) using deterministic keyword and regex rules.
- **Interacts with:** `LLMService`, `ConversationContextManager`, `IntentValidator`, `InterviewLoopAgent`
- **How to test:** `pytest tests/test_phase2_agent_runtime.py -k test_01`
- **Current limitations:** Deterministic fallback relies on keyword matching for unusual phrasing when Gemini is offline.

### 3. Agent Architecture
- **What it means:** A structured pipeline that turns a user message into validated actions, tool calls, and a grounded response.
- **Why needed in InterviewLoop:** Prevents the LLM from directly mutating the database or looping infinitely.
- **Source files:** [`backend/app/agents/agent.py`](../../backend/app/agents/agent.py), [`backend/app/workflows/orchestrator.py`](../../backend/app/workflows/orchestrator.py)
- **Key classes/functions:** `InterviewLoopAgent.handle_message()`, `WorkflowOrchestrator.run()`, `WorkflowState`, `WorkflowStep`
- **How it works:** `handle_message()` loads session context → detects intent → validates against DB/permissions → selects & executes a skill → runs bounded workflow steps (`MAX_STEPS = 8`, `TIMEOUT_SECONDS = 15.0`) → saves context & execution trace.
- **Interacts with:** `ContextManager`, `IntentDetector`, `IntentValidator`, `SkillSelector`, `SkillExecutor`, `WorkflowOrchestrator`
- **How to test:** `pytest tests/test_mentor_demo_workflows.py`
- **Current limitations:** Single-turn plan execution per user message rather than autonomous multi-turn background planning.

### 4. Agent Skills
- **What it means:** Modular, typed capability units with declared intents, schemas, and permissions.
- **Why needed in InterviewLoop:** Keeps domain logic (candidate search, scheduling, preparation, summarization, integrity) cleanly separated and extensible.
- **Source files:** [`backend/app/skills/base.py`](../../backend/app/skills/base.py), [`backend/app/skills/registry_init.py`](../../backend/app/skills/registry_init.py), [`backend/app/skills/domain_skills.py`](../../backend/app/skills/domain_skills.py), [`backend/app/skills/scheduling_skill.py`](../../backend/app/skills/scheduling_skill.py), [`backend/app/skills/preparation_skill.py`](../../backend/app/skills/preparation_skill.py), [`backend/app/skills/summary_skill.py`](../../backend/app/skills/summary_skill.py), [`backend/app/skills/copilot_skill.py`](../../backend/app/skills/copilot_skill.py), [`backend/app/skills/integrity_skill.py`](../../backend/app/skills/integrity_skill.py)
- **Key classes/functions:** `BaseSkill`, `SkillRegistry`, `SkillSelector.select()`, `SkillExecutor.execute()`
- **How it works:** All skills register at startup via `register_all_skills()`. `SkillSelector` resolves an intent to a registered skill, and `SkillExecutor` checks `required_permissions` and validates `SkillInput`/`SkillOutput` Pydantic models.
- **Interacts with:** `InterviewLoopAgent`, `FullMCPToolbox`, `WorkflowOrchestrator`
- **How to test:** `pytest tests/test_phase2_agent_runtime.py -k test_06`
- **Current limitations:** Skill selection is 1-to-1 per intent rather than dynamic multi-skill composition.

### 5. MCP & Tool Calling
- **What it means:** Exposing database and domain operations through Model Context Protocol (MCP) schemas rather than direct SQL/ORM access by the LLM.
- **Why needed in InterviewLoop:** Enforces typed inputs, role permissions, and clear auditability for every data lookup or proposal.
- **Source files:** [`backend/app/mcp/server.py`](../../backend/app/mcp/server.py), [`backend/app/mcp/registry.py`](../../backend/app/mcp/registry.py)
- **Key classes/functions:** `mcp_server` (`MCPServer` from `mcp`), `ReadOnlyMCPToolbox`, `FullMCPToolbox`
- **How it works:** 15 tools are registered on `MCPServer` via `@mcp_server.tool()` and backed by Pydantic input/output models (`ListJobsInput`, `GetCandidateDetailsInput`, etc.). Workflows call `read_only_mcp.invoke()` or `full_mcp.invoke()`.
- **Interacts with:** `domain_skills.py`, `recruiter_assistant.py`, `routes.py`
- **How to test:** `pytest tests/test_phase2_agent_runtime.py -k test_08` or inspect the **MCP Tools** tab in **AI Execution History**.
- **Current limitations:** Tool handlers execute in-process; a separate stdio/SSE MCP transport server process is not spawned.

### 6. RAG (Retrieval-Augmented Generation)
- **What it means:** Retrieving relevant chunks from stored reference documents and injecting them into generation so answers are grounded in real sources.
- **Why needed in InterviewLoop:** Ensures interview guides cite actual job descriptions and internal engineering playbooks instead of inventing references.
- **Source file:** [`backend/app/services/rag_service.py`](../../backend/app/services/rag_service.py)
- **Key classes/functions:** `chunk_text()`, `LocalRAGRetriever.ingest_document()`, `LocalRAGRetriever.search()`
- **How it works:** Reference documents in `reference_documents` are split into paragraph-aware chunks (`<= 450` chars). `search()` tokenizes the query, scores chunks by term overlap + job-scope boost, and returns top-k chunks with `matched_terms` and `relevance_score`.
- **Interacts with:** `FullMCPToolbox` (`search_reference_materials`), `WorkplaceRecruiterAssistantWorkflow`
- **How to test:** `pytest tests/test_mentor_demo_workflows.py -k test_workflow_3`
- **Current limitations:** Uses local keyword-overlap retrieval rather than dense vector embeddings.

### 7. Multi-Agent Research Workflow
- **What it means:** Breaking research into specialized sequential/dependent stages: **Planner → Researcher → Evaluator → Report Generator**.
- **Why needed in InterviewLoop:** Checks whether retrieved evidence actually covers all job competencies before generating the final interview guide.
- **Source file:** [`backend/app/workflows/recruiter_assistant.py`](../../backend/app/workflows/recruiter_assistant.py) (`_run_research_preparation_workflow`)
- **Key classes/functions:** `stage_planner`, `stage_researcher`, `stage_evaluator`, `stage_generator`, `ResearchExecution`
- **How it works:** `Planner` extracts target competencies → `Researcher` calls `search_reference_materials` → `Evaluator` checks covered terms vs. gaps → `Report Generator` produces the grounded guide. Intermediate outputs are saved to `research_executions`.
- **Interacts with:** `WorkflowOrchestrator`, `LocalRAGRetriever`, `ExecutionHistoryPage.tsx`
- **How to test:** Run `"Prepare a technical interview guide for Backend Developer."` in **Mentor Demo Mode** and inspect **Research Runs**.
- **Current limitations:** Uses local reference documents; no live external web search.

### 8. Human-in-the-Loop
- **What it means:** Requiring explicit human approval before consequential actions or final candidate evaluations take effect.
- **Why needed in InterviewLoop:** Prevents unapproved calendar bookings and ensures AI never automatically rejects or selects candidates.
- **Source files:** [`backend/app/workflows/recruiter_assistant.py`](../../backend/app/workflows/recruiter_assistant.py), [`backend/app/api/routes.py`](../../backend/app/api/routes.py), [`frontend/src/components/AssistantDrawer.tsx`](../../frontend/src/components/AssistantDrawer.tsx), [`frontend/src/pages/IntelligencePage.tsx`](../../frontend/src/pages/IntelligencePage.tsx)
- **Key functions:** `create_interview_booking` (`status="pending_approval"`), `approve_schedule` (`POST /api/scheduling/approve`), `update_feedback` (`human_reviewed=True`, `status="finalised"`)
- **How it works:** Scheduling via AI Coordinator returns `status="waiting_for_approval"` and renders an **Approve Booking** button; only clicking approve persists `confirmed` status to SQLite.
- **Interacts with:** `SchedulingPage.tsx`, `AssistantDrawer.tsx`, `InterviewBooking`
- **How to test:** `pytest tests/test_mentor_demo_workflows.py -k test_workflow_2`
- **Current limitations:** Single-approver model (`Recruiter`) without multi-approver chains.

### 9. Conversation Memory & Context
- **What it means:** Persisting session-scoped state so follow-up questions like *"the second one"* or *"his interview"* resolve accurately.
- **Why needed in InterviewLoop:** Enables natural multi-turn recruiter workflows without repeating candidate or job names.
- **Source files:** [`backend/app/agents/context_manager.py`](../../backend/app/agents/context_manager.py), [`backend/app/models/entities.py`](../../backend/app/models/entities.py) (`ConversationSession`)
- **Key classes/functions:** `ConversationContextManager.load()`, `save()`, `resolve_ordinal_reference()`, `ContextState`
- **How it works:** Stores `last_entities`, `last_result_list`, `pending_clarification`, and capped `history` keyed by `session_id` in SQLite. Different `session_id` values are strictly isolated.
- **Interacts with:** `IntentDetector`, `InterviewLoopAgent`, `AssistantDrawer.tsx` (`sessionStorage`)
- **How to test:** `pytest tests/test_phase2_agent_runtime.py -k "test_04 or test_05"`
- **Current limitations:** History is capped at 12 turns without long-term semantic summarization.

### 10. Guardrails & Reliability
- **What it means:** Deterministic checks that block invalid IDs, unauthorized tools, missing parameters, and infinite loops.
- **Why needed in InterviewLoop:** Ensures an LLM cannot hallucinate database IDs, bypass permissions, or hang the server.
- **Source files:** [`backend/app/agents/intent.py`](../../backend/app/agents/intent.py) (`IntentValidator`), [`backend/app/security/permissions.py`](../../backend/app/security/permissions.py), [`backend/app/workflows/orchestrator.py`](../../backend/app/workflows/orchestrator.py)
- **Key classes/functions:** `IntentValidator.validate()`, `check_tool_permission()`, `WorkflowOrchestrator.MAX_STEPS`, `TIMEOUT_SECONDS`
- **How it works:** Verifies every `job_id`, `candidate_id`, and `interviewer_id` against SQLite; rejects unknown job titles; asks clarification when required parameters are missing; and enforces role permissions on every MCP tool.
- **Interacts with:** `InterviewLoopAgent`, `ReadOnlyMCPToolbox`, `FullMCPToolbox`
- **How to test:** `pytest tests/test_phase2_agent_runtime.py -k "test_03 or test_06"`
- **Current limitations:** Prompt-injection defense relies on strict schema separation and non-execution of untrusted text rather than a separate classifier model.

### 11. Execution Tracing & Observability
- **What it means:** Recording every stage of an AI request—intent, entities, skill, MCP tool calls, status, and duration—in the database.
- **Why needed in InterviewLoop:** Lets engineers and mentors debug why an agent chose a path and inspect intermediate data.
- **Source files:** [`backend/app/workflows/orchestrator.py`](../../backend/app/workflows/orchestrator.py), [`backend/app/models/entities.py`](../../backend/app/models/entities.py) (`AgentExecutionTrace`), [`frontend/src/pages/ExecutionHistoryPage.tsx`](../../frontend/src/pages/ExecutionHistoryPage.tsx)
- **Key classes/functions:** `WorkflowOrchestrator.record_trace()`, `list_agent_traces()` (`GET /api/agent/traces`)
- **How it works:** Every `handle_message()` call writes a 10-stage `execution_trace` and `mcp_tool_calls` summary to `agent_execution_traces`, viewable in **AI Execution History** and **Mentor Demo Mode**.
- **Interacts with:** `InterviewLoopAgent`, `ExecutionHistoryPage.tsx`, `MentorDemoPage.tsx`
- **How to test:** `pytest tests/test_phase2_agent_runtime.py -k test_08`
- **Current limitations:** Traces are stored in SQLite without external OpenTelemetry export.

### 12. Testing AI Systems
- **What it means:** Verifying deterministic logic, schemas, isolation, and error paths using isolated test databases alongside optional live LLM checks.
- **Why needed in InterviewLoop:** Ensures regressions in intent validation, scheduling conflicts, or RAG retrieval are caught without burning API quota.
- **Source files:** [`backend/tests/test_phase2_agent_runtime.py`](../../backend/tests/test_phase2_agent_runtime.py), [`backend/tests/test_mentor_demo_workflows.py`](../../backend/tests/test_mentor_demo_workflows.py), [`backend/tests/test_empty_workspace_journeys.py`](../../backend/tests/test_empty_workspace_journeys.py), [`backend/tests/test_interviewloop.py`](../../backend/tests/test_interviewloop.py)
- **How to run:** `cd backend && .\.venv\Scripts\pytest.exe -v`
- **Current limitations:** Tests share no state with `database/interviewloop.db`, but when `.env` sets `LLM_PROVIDER=gemini`, `IntentDetector` exercises the live Gemini endpoint unless mocked.
