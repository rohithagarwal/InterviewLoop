# Guardrail Architecture & Pipeline

```mermaid
flowchart TD
    REQ["User / API Request"] --> RL["Rate Limiter (rate_limits.py)"]
    RL -->|"exceeded"| BLK["Block + GuardrailAuditLog"]
    RL --> PI["Prompt Injection & Input Guard (prompt_injection.py)"]
    PI -->|"override / secret / bypass"| BLK
    PI --> HF["Hiring Fairness Request Guard (hiring_fairness.py)"]
    HF -->|"auto-reject / protected attrs"| BLK
    HF --> ID["IntentDetector + ContextManager"]
    ID --> IV["IntentValidator (DB IDs & Permissions)"]
    IV -->|"invalid / missing"| CLAR["Clarification / Error"]
    IV --> SK["SkillSelector + SkillExecutor"]
    SK --> MCP["MCPServer / FullMCPToolbox (Role Check)"]
    MCP -->|"untrusted data"| WRAP["wrap_untrusted_content()"]
    WRAP --> OUT["Output & Fairness Validator"]
    OUT --> HITL["ApprovalService (Operation Hash + Replay Guard)"]
    HITL --> RES["Grounded Response + Audit Trail"]
```
