# InterviewLoop — System Architecture

## 1. Three Product Layers

1. **Recruitment Operations Workspace**: Jobs, Candidates, Interview Schedule, Interviewer Availability, and CSV import/export (`JobsPage.tsx`, `CandidatesPage.tsx`, `SchedulingPage.tsx`).
2. **AI Interview Preparation, Copilot & Intelligence**: Grounded interview guides (`PreparationPage.tsx`), live copilot workspace (`CopilotPage.tsx`), transcript ingestion & evidence-grounded summaries (`IntelligencePage.tsx`), Meeting Intelligence (`MeetingIntelligencePage.tsx`), and advisory browser integrity timeline (`IntegrityPage.tsx`).
3. **Agentic AI Coordinator & Mentor Demonstration Tools**: `Ctrl + K` conversational assistant (`AssistantDrawer.tsx`), `AI Execution History` (`ExecutionHistoryPage.tsx`), and `Mentor Demo Mode` (`MentorDemoPage.tsx`).

## 2. Core Request Execution Path

```text
Recruiter (Browser: https://interviewloop.pages.dev)
  -> React/Vite Frontend (AssistantDrawer / Pages)
  -> FastAPI Backend (https://interviewloop-api.onrender.com)
  -> InterviewLoopAgent.handle_message()
     -> GuardrailPipeline.check_agent_input() [rate limit, prompt injection, fairness]
     -> ConversationContextManager.load() [SQLite/PostgreSQL conversation_sessions]
     -> IntentDetector.detect() [GeminiLLMProvider (google-genai) or deterministic fallback]
     -> IntentValidator.validate() [DB entity grounding, no invented IDs]
     -> SkillSelector / SkillExecutor [17 registered skills]
     -> WorkflowOrchestrator.run() [WorkflowState, MAX_STEPS=8, TIMEOUT=15s]
     -> MCP Tool Layer (FullAccessMCPToolbox / ReadOnlyMCPToolbox / MCPToolRegistry)
     -> SQLAlchemy Repositories (29 tables) -> Neon PostgreSQL / SQLite
     -> GuardrailPipeline.check_agent_output() + ApprovalService (human-in-the-loop)
     -> AgentExecutionTrace + GuardrailAuditLog persistence
  -> Structured JSON Response -> Frontend UI
```

## 3. MCP Architecture: In-Process vs Separate Transport

- **Implemented**: Official `mcp` SDK (`MCPServer("InterviewLoop-ReadOnly-MCP")` in `backend/app/mcp/server.py`) with strict Pydantic input/output schemas, 24 tools in `FullAccessMCPToolbox` (extending 8 `ReadOnlyMCPToolbox` tools), and `TOOL_PERMISSIONS` role checks in `backend/app/security/permissions.py`.
- **Current Invocation**: Tool handlers are invoked **in-process** within the FastAPI process rather than over a separate stdio or SSE MCP transport server.

## 4. Cloud Prototype Deployment Topology

- **Source**: GitHub (`rohithagarwal/InterviewLoop`, `main` branch) + GitHub Actions CI (`.github/workflows/ci.yml`).
- **Frontend**: Cloudflare Pages (`https://interviewloop.pages.dev`), built from `frontend/` (`npm run build` -> `dist/`) with `VITE_API_BASE_URL=https://interviewloop-api.onrender.com`.
- **Backend**: Render Web Service (`render.yaml`, `plan: free`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, `GET /health`).
- **Database**: Neon PostgreSQL 18 (`patient-sound-98895700`, `neondb`, 29 tables).
- **Storage & Email**: `STORAGE_BACKEND=local` (R2 `boto3` client ready once R2 is enabled in Cloudflare Dashboard); `EMAIL_PROVIDER=""` (draft-only mode in chatbot; `ResendEmailProvider` implemented for future activation).
