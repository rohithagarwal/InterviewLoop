# InterviewLoop — Project Structure Guide

This guide explains every top-level directory and where a developer should go to extend or debug specific features.

## Repository Layout

```text
InterviewLoop/
├── backend/
│   ├── app/
│   │   ├── ai/                     # ALL AI, agentic, RAG, and guardrail logic
│   │   │   ├── context/            # Multi-turn session memory (context_manager.py)
│   │   │   ├── coordinator/        # AI Coordinator entrypoint (agent.py)
│   │   │   ├── guardrails/         # Input/output/fairness/approval/rate-limit/audit
│   │   │   ├── intent/             # IntentDetector, IntentValidator, Pydantic schemas
│   │   │   ├── orchestration/      # WorkflowOrchestrator & WorkplaceRecruiterAssistantWorkflow
│   │   │   ├── providers/          # GeminiLLMProvider (google-genai) & LocalDemoLLMProvider
│   │   │   ├── rag/                # LocalRAGRetriever & paragraph chunking
│   │   │   └── skills/             # 17 registered AI skills + SkillSelector/SkillExecutor
│   │   ├── api/                    # FastAPI HTTP & WebSocket endpoints (routes.py, meeting_routes.py)
│   │   ├── core/                   # Settings (.env), SQLAlchemy engine/session, demo_seed, seed
│   │   ├── mcp/                    # Official mcp SDK server (server.py) & tool registry (registry.py)
│   │   ├── models/                 # 29 SQLAlchemy ORM tables (entities, meeting, guardrail, email)
│   │   ├── schemas/                # Pydantic API request/response models (domain.py)
│   │   ├── security/               # Role & TOOL_PERMISSIONS access control (permissions.py)
│   │   ├── services/               # Deterministic business logic (scheduling, storage, email, meeting)
│   │   └── main.py                 # FastAPI app bootstrap, CORS, /health, router mounting
│   ├── tests/                      # 40 automated pytest tests (isolated SQLite test DBs)
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── api/                    # Typed REST client (client.ts) using VITE_API_BASE_URL
│       ├── components/             # Shared UI primitives & Ctrl+K AssistantDrawer
│       ├── pages/                  # 11 workspace views (Overview, Jobs, Candidates, Schedule, etc.)
│       ├── styles/                 # Tailwind & design tokens
│       └── types/                  # TypeScript domain interfaces
├── docs/
│   ├── AI_ARCHITECTURE.md          # Complete AI system architecture & Mermaid diagram
│   ├── AI_WORKFLOWS.md             # Step-by-step AI vs deterministic workflow breakdown
│   ├── PROJECT_STRUCTURE.md        # This directory & extension guide
│   ├── ai-engineering-showcase/    # Mentor learning walkthroughs
│   ├── deployment/                 # GitHub, Render, Cloudflare Pages, Neon, R2, Resend guides
│   ├── guardrails/                 # Security audit & independent verification reports
│   ├── meeting-intelligence/       # Meeting capture & transcription architecture docs
│   └── project-workflow/           # 13-page technical architecture PDF & diagrams
├── scripts/                        # Local dev startup & demo seed scripts
├── .github/workflows/ci.yml        # GitHub Actions CI (pytest, pip check, vite build)
├── render.yaml                     # Render Free Web Service Blueprint
└── .env.example                    # Safe environment variable template
```

## Where to Go to Modify Features

- **Add or tune an LLM provider / model**: `backend/app/ai/providers/llm_service.py` and `backend/app/core/config.py`.
- **Add a new intent or entity**: `backend/app/ai/intent/intent.py` (`IntentType`, `ExtractedEntities`, `IntentValidator`).
- **Add a new AI skill**: Create a `BaseSkill` subclass in `backend/app/ai/skills/` and register it in `backend/app/ai/skills/registry_init.py`.
- **Add a new MCP tool**: Register schema + handler in `backend/app/mcp/server.py` (and/or `registry.py`) and add role permissions in `backend/app/security/permissions.py`.
- **Modify scheduling conflict rules**: `backend/app/services/scheduling_engine.py`.
- **Modify guardrails or approval rules**: `backend/app/ai/guardrails/`.
- **Modify UI pages or AI Coordinator drawer**: `frontend/src/pages/` and `frontend/src/components/AssistantDrawer.tsx`.
