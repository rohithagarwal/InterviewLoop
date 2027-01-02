# InterviewLoop — AI Coordinator Internal Architecture

The AI Coordinator is the central natural-language runtime behind `Ctrl+K` (`POST /api/agent/chat`), implemented in [`backend/app/ai/coordinator/agent.py`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/backend/app/ai/coordinator/agent.py).

## 1. Verified Internal Request Pipeline

```mermaid
sequenceDiagram
    participant U as User (AssistantDrawer)
    participant API as FastAPI (/api/agent/chat)
    participant AG as InterviewLoopAgent
    participant GP as GuardrailPipeline
    participant CTX as ConversationContextManager
    participant ID as IntentDetector & Validator
    participant SK as SkillSelector & Executor
    participant MCP as FullAccessMCPToolbox / Registry
    participant DB as SQLAlchemy -> Postgres/SQLite

    U->>API: POST /api/agent/chat (message, session_id)
    API->>AG: handle_message(db, message, session_id, role)
    AG->>GP: check_agent_input(message, session_id)
    alt Blocked (Rate Limit / Injection / Fairness)
        GP-->>AG: GuardrailResult(BLOCKED)
        AG->>DB: record_guardrail_event + record_trace(blocked)
        AG-->>U: Safe refusal + suggested_followups
    else Allowed
        AG->>CTX: load(db, session_id) & append_turn("user")
        AG->>ID: IntentDetector.detect(message, db, ctx)
        ID->>DB: Ground entities (no LLM-invented IDs)
        AG->>ID: IntentValidator.validate(detected, db, role)
        alt Missing Required Parameter
            AG->>CTX: save pending_clarification
            AG-->>U: Clarification question (waiting_for_input)
        else Validated
            AG->>SK: skill_selector.select(intent) -> skill_executor.execute()
            SK->>MCP: Invoke authorized MCP tools
            MCP->>DB: Query or create pending_approval records
            AG->>GP: check_agent_output(final_msg)
            AG->>CTX: update last_entities & last_result_list, save()
            AG->>DB: orchestrator.record_trace(...)
            AG-->>U: Grounded reply + tool_calls + execution_trace + suggested_followups
        end
    end
```

## 2. Component-by-Component Breakdown

| Stage | Component & File | Input | Processing & Output | Failure Handling |
|---|---|---|---|---|
| **1. Input Guardrail** | `GuardrailPipeline.check_agent_input()` (`ai/guardrails/pipeline.py`) | `message`, `session_id` | Runs `agent_rate_limiter`, `inspect_user_input()`, `check_hiring_fairness_request()`. Returns `GuardrailResult`. | Logs `GuardrailAuditLog` + `AgentExecutionTrace(blocked)` and returns refusal immediately. |
| **2. Context Load** | `ConversationContextManager.load()` (`ai/context/context_manager.py`) | `db`, `session_id` | Loads `ConversationSession` JSON (`history`, `last_entities`, `last_result_list`, `pending_clarification`). | Creates fresh `ContextState` if session does not exist. |
| **3. Intent & Entities** | `IntentDetector.detect()` (`ai/intent/intent.py`) | `message`, `db`, `ctx` | Checks pending clarification & active email draft; calls Gemini `generate_structured(DetectedIntent)` or deterministic fallback; grounds IDs in DB. | Falls back to `deterministic_fallback (<error_code>)` if Gemini fails/unavailable. |
| **4. Validation** | `IntentValidator.validate()` (`ai/intent/intent.py`) | `DetectedIntent`, `db`, `role` | Verifies entity existence in DB and required fields for scheduling/prep/details/email. | Returns `needs_clarification=True` with focused question. |
| **5. Skill Selection** | `SkillSelector.select()` (`ai/skills/base.py`) | `intent` string | Matches intent against `supported_intents` of 17 registered skills. | Raises `ValueError`, caught by `agent.py` to log `failed` trace. |
| **6. Skill Execution** | `SkillExecutor.execute()` (`ai/skills/base.py`) | `skill`, `db`, `params`, `role` | Validates `required_permissions`, `SkillInput`, runs `skill.execute()`, validates `SkillOutput`. | `PermissionError` / exceptions recorded in trace; safe message returned. |
| **7. Orchestration** | `WorkflowOrchestrator.run()` (`ai/orchestration/orchestrator.py`) | `WorkflowStep` list | Executes DAG (`MAX_STEPS=8`, `TIMEOUT_SECONDS=15.0`, loop & deadlock guards), persists `WorkflowExecution`. | Marks `WorkflowExecution.status = "failed"` and re-raises. |
| **8. MCP & DB** | `full_mcp` / `mcp_registry` (`mcp/server.py`, `mcp/registry.py`) | Typed args, `role` | Checks `TOOL_PERMISSIONS`, validates Pydantic args, executes SQLAlchemy queries/proposals. | Returns structured `{ok: False, error: ...}` without crashing. |
| **9. Output & Trace** | `GuardrailPipeline.check_agent_output()`, `record_trace()`, `get_contextual_followups()` | `final_msg`, trace metadata | Blocks prohibited hiring phrases, logs `llm_fallback` if degraded, saves `AgentExecutionTrace`, attaches 2–3 `suggested_followups`. | Replaces blocked output with policy explanation. |

## 3. Reasoning vs. Deterministic Logic vs. Human Approval

- **LLM-Based Reasoning (`GeminiLLMProvider`)**: Natural-language intent classification, entity extraction, interview question wording, transcript summarization, and email phrasing.
- **Deterministic Business Logic**: Database ID resolution, skill-overlap candidate ranking, `scheduling_engine.find_common_available_slots()`, conflict detection, and `TOOL_PERMISSIONS` checks.
- **Workflow Orchestration (`WorkflowOrchestrator`)**: Explicit 7-state machine (`pending`, `running`, `waiting_for_input`, `waiting_for_approval`, `completed`, `failed`, `cancelled`) with bounded retries and timeouts.
- **Human-in-the-Loop Approval (`ApprovalService`)**: Required before confirming interview bookings (`create_interview_booking`) or sending candidate emails (`send_candidate_email`).

## 4. Gemini Provider & Offline Fallback (`ai/providers/llm_service.py`)

- **`GeminiLLMProvider`**: Uses official `google-genai` SDK (`gemini-3.5-flash-lite` via `GEMINI_API_KEY`). Enforces `llm_rate_limiter`, Pydantic schema validation (`response_schema`), and catches timeouts/provider errors.
- **`LocalDemoLLMProvider`**: Selected explicitly when `LLM_PROVIDER=local_demo` or automatically as `deterministic_fallback` when Gemini is unavailable/errors—never fabricates database entities.
