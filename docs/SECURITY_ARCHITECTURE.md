# InterviewLoop — Security & Responsible AI Architecture

InterviewLoop enforces defense-in-depth across user inputs, untrusted transcripts/documents, MCP tools, outputs, and human approvals.

## 1. Security & Guardrail Components

| Control | Implementation | What It Prevents |
|---|---|---|
| **Input & Prompt Injection** | `ai/guardrails/prompt_injection.py` (`inspect_user_input`, `detect_embedded_injection`, `wrap_untrusted_content`) | Direct system-override commands, secret exfiltration (`API key`), bulk-delete commands, and indirect instructions hidden inside transcripts/RAG docs. |
| **Hiring Fairness** | `ai/guardrails/hiring_fairness.py` (`check_hiring_fairness_request`, `validate_fairness_output`) | Autonomous candidate rejection/selection (`autonomous_hiring_decision`), protected-attribute filtering/scoring, and prohibited decision phrasing. |
| **Rate Limiting** | `ai/guardrails/rate_limits.py` (`SlidingWindowRateLimiter`: `agent_rate_limiter`, `llm_rate_limiter`) | Burst abuse on `/api/agent/chat` and excessive Gemini API calls. |
| **Tool Authorization** | `security/permissions.py` (`Role`, `TOOL_PERMISSIONS`, `check_tool_permission`) | Unauthorized role access to read/write/approval-gated MCP tools. |
| **Human Approval & Replay** | `ai/guardrails/approval.py` (`ApprovalService`) | Unapproved interview confirmations, unapproved email sending, and approval-token replay (`ApprovalRequest` single-use + TTL expiry). |
| **Upload & Path Validation** | `services/storage_service.py` + `api/meeting_routes.py` | Oversized uploads, invalid audio signatures, and path traversal. |
| **Audit Logging** | `ai/guardrails/audit.py` (`record_guardrail_event` -> `guardrail_audit_logs`) | Silent security blocks or silent LLM fallbacks; records events without logging secrets or full private transcripts. |

## 2. What AI Can Decide vs. What Remains Human

- **AI Can Propose / Draft**: Intent classification, candidate skill-overlap ranking, conflict-free time-slot proposals, interview guide questions, transcript summaries, and candidate email drafts.
- **Human Must Decide**: Confirming or rejecting proposed interview bookings, approving and sending candidate emails, editing and finalizing interview feedback (`finalised=True`), reviewing advisory integrity events, and making all hiring/rejection decisions.

## 3. Prototype Security Limitations (Honest Scope)

- **Authentication Deferred**: The live prototype uses a single-workspace role model without user login, JWT, or SSO on REST endpoints.
- **CORS Is Not Authentication**: `CORS_ORIGINS=https://interviewloop.pages.dev` restricts browser cross-origin requests but does not stop direct HTTP calls (`curl`, Postman). Only synthetic demo data should be used in the prototype.
