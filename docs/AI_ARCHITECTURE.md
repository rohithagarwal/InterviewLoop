# InterviewLoop — AI Architecture

All AI and agentic engineering logic in InterviewLoop lives under [`backend/app/ai/`](../backend/app/ai/), cleanly separated from MCP tools ([`backend/app/mcp/`](../backend/app/mcp/)), deterministic business services ([`backend/app/services/`](../backend/app/services/)), API routes ([`backend/app/api/`](../backend/app/api/)), and SQLAlchemy models ([`backend/app/models/`](../backend/app/models/)).

## 1. End-to-End AI Architecture Diagram

```mermaid
flowchart LR
    U["Recruiter / Interviewer"] --> FE["React + Vite Frontend\n(AssistantDrawer Ctrl+K)"]
    FE -->|POST /api/agent/chat| API["FastAPI Routes\n(backend/app/api/routes.py)"]
    API --> AG["AI Coordinator\n(ai/coordinator/agent.py)"]

    AG --> GP["GuardrailPipeline\n(ai/guardrails/pipeline.py)"]
    AG --> CTX["ConversationContextManager\n(ai/context/context_manager.py)"]
    AG --> INT["IntentDetector & IntentValidator\n(ai/intent/intent.py)"]
    INT --> LLM["LLMProvider Layer\n(ai/providers/llm_service.py)"]

    AG --> SK["SkillSelector & SkillExecutor\n(ai/skills/base.py, 17 skills)"]
    SK --> ORCH["WorkflowOrchestrator\n(ai/orchestration/orchestrator.py)"]
    SK --> RAG["LocalRAGRetriever\n(ai/rag/rag_service.py)"]

    ORCH --> MCP["In-Process MCP Tool Layer\n(mcp/server.py & mcp/registry.py)"]
    MCP --> PERM["TOOL_PERMISSIONS\n(security/permissions.py)"]
    MCP --> DB[("SQLAlchemy -> Neon PostgreSQL / SQLite\n(29 Tables)")]

    AG --> HITL["ApprovalService\n(ai/guardrails/approval.py)"]
    AG --> OBS["AgentExecutionTrace &\nGuardrailAuditLog"]
```

## 2. AI Subsystems & Responsibilities

| Module (`backend/app/ai/`) | Responsibility | Key Classes / Functions |
|---|---|---|
| `coordinator/agent.py` | Entrypoint for natural-language requests (`handle_message`) | `InterviewLoopAgent`, `agent` |
| `intent/intent.py` | 13 allowlisted intents, Pydantic entity extraction, DB entity grounding | `IntentType`, `ExtractedEntities`, `DetectedIntent`, `IntentDetector`, `IntentValidator` |
| `context/context_manager.py` | Session-scoped multi-turn memory & follow-up resolution | `ContextState`, `ConversationContextManager`, `context_manager` |
| `providers/llm_service.py` | Provider abstraction for Gemini (`google-genai`) & offline demo fallback | `LLMProvider`, `GeminiLLMProvider`, `LocalDemoLLMProvider`, `llm_service` |
| `orchestration/orchestrator.py` | DAG workflow state machine (`MAX_STEPS=8`, `TIMEOUT_SECONDS=15.0`) | `WorkflowState`, `WorkflowStep`, `WorkflowOrchestrator`, `orchestrator` |
| `orchestration/recruiter_assistant.py` | Routes recruiter intents to domain skills and 4-stage research | `WorkplaceRecruiterAssistantSkill`, `WorkplaceRecruiterAssistantWorkflow` |
| `skills/` | 17 modular domain skills registered via `register_all_skills()` | `BaseSkill`, `SkillRegistry`, `SkillSelector`, `SkillExecutor` |
| `rag/rag_service.py` | Paragraph-aware chunking (`max_chars=450`) & keyword-overlap retrieval | `chunk_text()`, `LocalRAGRetriever`, `rag_retriever` |
| `guardrails/` | Prompt injection, hiring fairness, rate limits, TTL approvals, audit logs | `GuardrailPipeline`, `approval_service`, `record_guardrail_event()` |

## 3. Gemini Integration & Offline Demo Fallback

- **Live Provider (`GeminiLLMProvider`)**: Uses the official `google-genai` SDK (`GEMINI_MODEL=gemini-3.5-flash-lite` by default) for structured Pydantic intent detection (`generate_structured`) and JSON/text generation (`generate_json`, `generate_text`). API keys are read strictly from `GEMINI_API_KEY` via `app/core/config.py`.
- **Fallback Mechanism (`LocalDemoLLMProvider`)**: If `LLM_PROVIDER` is not `gemini`, `GEMINI_API_KEY` is missing, or Gemini hits a timeout/rate-limit/malformed response, `IntentDetector` falls back deterministically (`detection_source="deterministic_fallback (...)"`) without fabricating candidates, jobs, or interview records.

## 4. MCP Tool Registration & Invocation

- **Official MCP SDK (`backend/app/mcp/server.py`)**: Instantiates `MCPServer("InterviewLoop-ReadOnly-MCP")` with typed Pydantic schemas (`ReadOnlyMCPToolbox` with 8 read-only tools, `FullAccessMCPToolbox` with 24 tools across read-only, write, and approval-gated modes).
- **Skill Registry (`backend/app/mcp/registry.py`)**: Exposes `MCPToolRegistry` (23 typed tools) used by domain skills and REST endpoints.
- **In-Process Execution**: Both toolboxes enforce `check_tool_permission(tool_name, role)` from `backend/app/security/permissions.py` and invoke handlers **in-process** inside FastAPI (a separate stdio/SSE MCP transport server is a future extension).

## 5. RAG, Research Agent & Guardrails

- **Local Keyword RAG**: `LocalRAGRetriever` splits `ReferenceDocument` content into 450-character paragraph chunks and scores keyword overlap (not vector embeddings).
- **4-Stage Research Agent**: `Planner -> Researcher -> Evaluator -> Report Generator` runs inside `WorkflowOrchestrator` and persists intermediate stages to `ResearchExecution`.
- **Guardrails**: `GuardrailPipeline.check_agent_input()` runs before intent/skill execution; `wrap_untrusted_content()` isolates transcripts/RAG docs; `approval_service` enforces single-use, TTL-bound human approvals for bookings and candidate emails.
