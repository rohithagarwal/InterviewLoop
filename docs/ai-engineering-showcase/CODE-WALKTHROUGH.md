# Mentor Demonstration — File-by-File Code Walkthrough

Open these files in VS Code in the order below when walking your mentor through InterviewLoop.

## Step 1: Entry Point & Configuration
1. [`backend/app/main.py`](../../backend/app/main.py) — FastAPI lifespan startup, skill registration (`register_all_skills()`), and table initialization.
2. [`backend/app/core/config.py`](../../backend/app/core/config.py) — Environment-based configuration (`DATABASE_URL`, `LLM_PROVIDER`, `GEMINI_MODEL`).
3. [`backend/app/models/entities.py`](../../backend/app/models/entities.py) — All 14 SQLAlchemy models (`Job`, `Candidate`, `Interviewer`, `Availability`, `Interview`, `InterviewBooking`, `InterviewGuide`, `InterviewTranscript`, `InterviewSummary`, `InterviewFeedback`, `IntegrityEvent`, `WorkflowExecution`, `ConversationSession`, `AgentExecutionTrace`, `ResearchExecution`, `ReferenceDocument`).

## Step 2: LLM Provider & Intent Pipeline
4. [`backend/app/services/llm_service.py`](../../backend/app/services/llm_service.py) — `LLMProvider` abstraction, `GeminiLLMProvider` (`google-genai` SDK), and structured error handling.
5. [`backend/app/agents/context_manager.py`](../../backend/app/agents/context_manager.py) — Persistent `ConversationSession` memory and ordinal/pronoun resolution (`"the second one"`).
6. [`backend/app/agents/intent.py`](../../backend/app/agents/intent.py) — `IntentDetector` (Gemini + deterministic fallback) and `IntentValidator` (DB existence & permission guardrails).

## Step 3: Agent Orchestrator, Skills & MCP
7. [`backend/app/agents/agent.py`](../../backend/app/agents/agent.py) — `InterviewLoopAgent.handle_message()` tying together context, intent, validation, skill execution, and 10-stage trace recording.
8. [`backend/app/skills/base.py`](../../backend/app/skills/base.py) — `SkillRegistry`, `SkillSelector`, and `SkillExecutor`.
9. [`backend/app/workflows/orchestrator.py`](../../backend/app/workflows/orchestrator.py) — `WorkflowOrchestrator` with `WorkflowState`, dependency resolution, retries, and loop/timeout guards.
10. [`backend/app/mcp/server.py`](../../backend/app/mcp/server.py) — Official `MCPServer` registration of 15 tools + `ReadOnlyMCPToolbox` / `FullMCPToolbox`.

## Step 4: Core AI Workflows & RAG
11. [`backend/app/skills/domain_skills.py`](../../backend/app/skills/domain_skills.py) — `CandidateSearchSkill` (deterministic skill-gap matching), `JobManagementSkill`, and `InterviewerAvailabilitySkill`.
12. [`backend/app/services/rag_service.py`](../../backend/app/services/rag_service.py) — `chunk_text()` and `LocalRAGRetriever.search()`.
13. [`backend/app/workflows/recruiter_assistant.py`](../../backend/app/workflows/recruiter_assistant.py) — Approval-gated scheduling workflow and 4-stage Research Agent (`Planner -> Researcher -> Evaluator -> Report Generator`).

## Step 5: Frontend Showcase & Observability
14. [`frontend/src/components/AssistantDrawer.tsx`](../../frontend/src/components/AssistantDrawer.tsx) — AI Coordinator drawer (`Ctrl+K`) with session isolation and inline `Approve Booking`.
15. [`frontend/src/pages/MentorDemoPage.tsx`](../../frontend/src/pages/MentorDemoPage.tsx) — Interactive architecture diagram, demo scenario launcher, and seed/reset controls.
16. [`frontend/src/pages/ExecutionHistoryPage.tsx`](../../frontend/src/pages/ExecutionHistoryPage.tsx) — Live trace, research run, and MCP tool inspector.
