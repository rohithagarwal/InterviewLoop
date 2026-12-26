# InterviewLoop — Workflow Diagrams

## 1. Complete System Architecture

```mermaid
flowchart LR
    U["Recruiter / Mentor"] --> FE["React + Vite Frontend\n(Cloudflare Pages)"]
    FE --> API["FastAPI Backend\n(Render Web Service)"]
    API --> AG["InterviewLoopAgent"]
    AG --> GP["GuardrailPipeline\n(Input / Fairness / Rate Limit)"]
    AG --> CM["ConversationContextManager"]
    AG --> ID["IntentDetector\n(Gemini + Deterministic Fallback)"]
    ID --> IV["IntentValidator\n(DB Grounding)"]
    IV --> SK["SkillSelector & SkillExecutor\n(17 Registered Skills)"]
    SK --> WF["WorkflowOrchestrator\n(MAX_STEPS=8, 15s Timeout)"]
    WF --> MCP["MCP Tool Layer\n(In-Process Official MCP SDK)"]
    MCP --> DB[("SQLAlchemy -> Neon PostgreSQL\n29 Tables")]
    SK --> RAG["LocalRAGRetriever\n(Keyword Paragraph Chunks)"]
    SK --> LLM["LLMService\n(Gemini / LocalDemo)"]
    WF --> AP["ApprovalService\n(Human-in-the-Loop)"]
    AG --> TR["AgentExecutionTrace &\nGuardrailAuditLog"]
```

## 2. AI Coordinator Request Sequence

```mermaid
sequenceDiagram
    participant R as Recruiter
    participant FE as React Frontend
    participant AG as InterviewLoopAgent
    participant GP as GuardrailPipeline
    participant CM as ContextManager
    participant ID as IntentDetector + Validator
    participant SK as Skill + Orchestrator
    participant MCP as MCP Toolbox
    participant DB as PostgreSQL

    R->>FE: Natural-language message
    FE->>AG: POST /api/agent/chat
    AG->>GP: check_agent_input(message, session_id)
    alt Blocked by Guardrail
        GP-->>AG: BLOCKED + GuardrailAuditLog
        AG-->>FE: blocked_by_guardrail response
    else Allowed
        AG->>CM: load(session_id)
        AG->>ID: detect(message) & validate(db)
        ID->>DB: Ground candidate/job/interviewer IDs
        AG->>SK: SkillExecutor -> WorkflowOrchestrator
        SK->>MCP: Execute authorized MCP tool(s)
        MCP->>DB: Query / Propose (pending_approval)
        AG->>GP: check_agent_output(reply)
        AG->>DB: Persist AgentExecutionTrace & Context
        AG-->>FE: Grounded response (+ approval gate if needed)
    end
```

## 3. 4-Stage Research Agent Pipeline

```mermaid
flowchart LR
    P["1. Planner\nExtract overlapping & gap skills"] --> R["2. Researcher\nMCP: search_job_knowledge +\nretrieve_interview_reference"]
    R --> E["3. Evaluator\nVerify source count & experience fit"]
    E --> G["4. Report Generator\nGemini / Deterministic Template\n-> InterviewGuide"]
```

## 4. Guardrails & AI Safety Pipeline

```mermaid
flowchart LR
    IN["Input Guardrails\n(Rate Limit, Prompt Injection, Fairness)"] --> AG["Agent Guardrails\n(DB Entity Grounding, Allowlisted Intents)"]
    AG --> TL["Tool Guardrails\n(TOOL_PERMISSIONS, Read-Only vs Write)"]
    TL --> OUT["Output Guardrails\n(validate_fairness_output)"]
    OUT --> HITL["Human Approval\n(ApprovalService + Replay Protection)"]
    HITL --> AUD["Audited Result\n(GuardrailAuditLog + ExecutionTrace)"]
```
