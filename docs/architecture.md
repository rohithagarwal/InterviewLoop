# InterviewLoop Architecture

## Overview

InterviewLoop separates deterministic operational logic from agentic natural-language orchestration:

```text
User Request
  -> IntentDetector (with ConversationContext)
  -> IntentValidator
  -> SkillSelector (central SkillRegistry)
  -> SkillExecutor (WorkflowOrchestrator)
  -> MCP Tools (permission-checked, typed)
  -> SQLite / PostgreSQL (SQLAlchemy 2.0)
  -> Structured Response
```

## Layers

- **API Layer (`backend/app/api/routes.py`)**: FastAPI REST endpoints for Dashboard, Candidates, Scheduling, Preparation, Copilot, Intelligence, Integrity, and Agent Chat.
- **Agent Layer (`backend/app/agents/agent.py`)**: Detects intent, resolves pronouns across conversation turns, validates parameters, and dispatches to registered skills.
- **Skill Registry (`backend/app/skills/`)**:
  - `InterviewSchedulingSkill`
  - `InterviewPreparationSkill`
  - `InterviewCopilotSkill`
  - `InterviewSummarySkill`
  - `InterviewIntegritySkill`
- **Workflow Orchestrator (`backend/app/workflows/orchestrator.py`)**: Executes dependent sequential and parallel steps with retries and persists `WorkflowExecution` audit logs.
- **MCP Tool Registry (`backend/app/mcp/registry.py`)**: Exposes typed candidate, job, interview, preparation, intelligence, and integrity tools guarded by `check_tool_permission`.
- **Persistence (`backend/app/models/entities.py`)**: SQLite for local MVP, configurable to PostgreSQL via `DATABASE_URL`.
