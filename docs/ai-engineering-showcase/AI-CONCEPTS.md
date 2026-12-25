# AI Engineering Concepts in InterviewLoop

This document explains each AI engineering concept demonstrated in InterviewLoop, why it matters in production systems, and whether it is **Implemented**, **Local/Simulated**, or a **Future Extension**.

| Concept | Why It Matters | Status in InterviewLoop | Primary Source Files |
| :--- | :--- | :--- | :--- |
| **Provider Abstraction** | Avoids vendor lock-in and enables offline testing | **Implemented** (`GeminiLLMProvider` + local offline mode) | `backend/app/services/llm_service.py` |
| **Structured Outputs** | Guarantees valid JSON matching Pydantic schemas | **Implemented** (`response_schema=DetectedIntent`) | `backend/app/agents/intent.py` |
| **Intent & Entity Grounding** | Prevents LLM-hallucinated IDs from reaching the DB | **Implemented** (`_ground_entities_in_db_and_context`) | `backend/app/agents/intent.py` |
| **Session Memory** | Resolves *"the second one"* or *"his"* safely per session | **Implemented** (`ConversationSession` table) | `backend/app/agents/context_manager.py` |
| **Workflow Orchestration** | Enforces state transitions, retries, and loop/timeout limits | **Implemented** (`WorkflowState`, `MAX_STEPS=8`) | `backend/app/workflows/orchestrator.py` |
| **Skill Architecture** | Isolates domain capabilities with typed I/O and permissions | **Implemented** (`SkillRegistry`, `SkillSelector`, `SkillExecutor`) | `backend/app/skills/base.py` |
| **MCP Tool Layer** | Separates LLM reasoning from database access | **Implemented (In-Process)** (`MCPServer` + 15 tools) | `backend/app/mcp/server.py` |
| **RAG Retrieval** | Grounds interview guides in real internal documents | **Implemented (Local Keyword)** (`chunk_text` + term overlap) | `backend/app/services/rag_service.py` |
| **Multi-Stage Research** | Checks evidence coverage before generating reports | **Implemented** (`Planner -> Researcher -> Evaluator -> Generator`) | `backend/app/workflows/recruiter_assistant.py` |
| **Human-in-the-Loop** | Keeps humans in control of bookings & hiring decisions | **Implemented** (`waiting_for_approval`, `human_reviewed`) | `backend/app/api/routes.py` |
| **Observability** | Makes every agent decision auditable end-to-end | **Implemented** (`AgentExecutionTrace`, `ResearchExecution`) | `frontend/src/pages/ExecutionHistoryPage.tsx` |
| **Vector Embeddings** | Semantic similarity search beyond exact keywords | **Future Extension** (not required for local MVP) | `backend/app/services/rag_service.py` |
| **External MCP Transport** | Running MCP tools in a separate stdio/SSE process | **Future Extension** (`MCPServer` already supports it) | `backend/app/mcp/server.py` |
| **External Web Research** | Live web search for interview preparation | **Not Implemented** (uses local reference docs only) | `backend/app/workflows/recruiter_assistant.py` |
