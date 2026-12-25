# InterviewLoop — System Architecture

InterviewLoop separates **LLM reasoning** (intent classification and grounded text generation) from **deterministic business logic** (database queries, slot matching, skill-gap scoring, and permission checks).

## End-to-End Request Lifecycle

```mermaid
flowchart TD
    U["User (AssistantDrawer / MentorDemoPage)"] -->|"POST /api/agent/chat"| A["InterviewLoopAgent (agent.py)"]
    A -->|"load(session_id)"| CM["ConversationContextManager (context_manager.py)"]
    CM -->|"ContextState"| ID["IntentDetector (intent.py)"]
    ID -->|"structured JSON"| LLM["GeminiLLMProvider / Local Fallback (llm_service.py)"]
    ID -->|"DetectedIntent"| IV["IntentValidator (intent.py)"]
    IV -->|"missing params"| CLAR["Clarification Response (waiting_for_input)"]
    IV -->|"validated"| SS["SkillSelector & SkillExecutor (skills/base.py)"]
    SS -->|"executes"| WO["WorkflowOrchestrator (orchestrator.py)"]
    WO -->|"calls"| MCP["FullMCPToolbox / MCPServer (mcp/server.py)"]
    MCP -->|"ORM queries"| DB[("SQLite / PostgreSQL")]
    MCP -->|"chunk search"| RAG["LocalRAGRetriever (rag_service.py)"]
    WO -->|"booking proposal"| HITL["Human Approval Gate (waiting_for_approval)"]
    WO -->|"records"| TR["AgentExecutionTrace & ResearchExecution"]
    A -->|"grounded JSON response"| U
```

## Layer Responsibilities

| Layer | Responsibility | Key Files |
| :--- | :--- | :--- |
| **Presentation** | 10 workspace pages + `AssistantDrawer` (`Ctrl+K`) | `frontend/src/App.tsx`, `frontend/src/components/AssistantDrawer.tsx` |
| **API Gateway** | FastAPI REST endpoints & request/response validation | `backend/app/api/routes.py`, `backend/app/schemas/domain.py` |
| **Agent Core** | Request orchestration, context load/save, trace logging | `backend/app/agents/agent.py`, `backend/app/agents/context_manager.py` |
| **Intent & Guardrails** | Structured intent/entity extraction + DB/permission validation | `backend/app/agents/intent.py`, `backend/app/security/permissions.py` |
| **Orchestration & Skills** | State-tracked steps, retries, loop guards, 9 registered skills | `backend/app/workflows/orchestrator.py`, `backend/app/skills/` |
| **MCP Tool Layer** | 15 typed, permission-checked tools via `mcp` SDK (`MCPServer`) | `backend/app/mcp/server.py`, `backend/app/mcp/registry.py` |
| **Retrieval & Persistence** | Local chunked keyword RAG + SQLAlchemy 2.0 models | `backend/app/services/rag_service.py`, `backend/app/models/entities.py` |
