# InterviewLoop — Security & Guardrail Audit (Phase 0)

This audit evaluates the actual codebase in `C:\Users\rohit\OneDrive\Desktop\InterviewLoop` before implementing the centralized Guardrails & Governance Framework.

## Classification Matrix

| Area | Current State | Classification | Gap / Priority |
| :--- | :--- | :--- | :--- |
| **LLM Provider & Secret Handling** | `GeminiLLMProvider` reads key from env (`settings.gemini_api_key`), handles 429/timeout/JSON errors without echoing key. | Implemented and tested | **Medium**: Add explicit rate-limit counter, token/length caps, and fallback audit event. |
| **Direct & Indirect Prompt Injection** | No centralized prompt-injection detector or explicit untrusted-data boundary wrapper around transcripts/RAG chunks. | Missing | **High**: Add `prompt_injection.py` layered detector + untrusted-content boundary delimiters. |
| **Intent & Entity Validation** | `IntentValidator` checks DB existence for `job_id`/`candidate_id`/`interviewer_id`, unknown `job_title`, and missing params. | Implemented and tested | **Medium**: Add centralized `GuardrailPipeline` decision objects + unknown `candidate_name` check. |
| **Conversation Context Isolation** | `ConversationSession` keyed by `session_id` in SQLite. | Implemented and tested | **Low**: Add stale-context / max-history guardrails. |
| **Workflow Orchestrator Limits** | `MAX_STEPS = 8`, `TIMEOUT_SECONDS = 15.0`, bounded retries. | Implemented and tested | **Medium**: Enforce tool-call count limit per request and record guardrail trace events. |
| **MCP Tool Authorization** | `check_tool_permission` enforces `Role` on `ReadOnlyMCPToolbox` and `FullMCPToolbox`. | Implemented and tested | **High**: Add per-tool argument/resource validation, tool invocation cap, and guardrail audit logging. |
| **Human-in-the-Loop Approvals** | `pending_approval` status on `InterviewBooking` and `human_reviewed` on `InterviewAnalysis`/`Summary`. | Partially implemented | **High**: Add dedicated `ApprovalRecord` with operation parameter hash, replay prevention, expiry, and server-side re-verification. |
| **Hiring Fairness & Non-Discrimination** | Prompt instructions prohibit auto-reject/select and protected characteristics, but no runtime output/request guardrail enforces it. | Partially implemented | **High**: Add `hiring_fairness.py` to block autonomous rejection/selection requests and prohibited protected-attribute ranking. |
| **Grounded Generation** | `InterviewAnalysisService` and `LocalRAGRetriever` use real chunks/segments. | Implemented and tested | **Medium**: Add `grounding_guardrails` check rejecting empty/insufficient evidence from producing fabricated observations. |
| **Meeting Bot & Recording Consent** | `RecordingConsent` required before `bot/join` and `recordings` upload; HMAC-SHA256 + `idempotency_key` on webhooks. | Implemented and tested | **Low**: Wire into centralized `GuardrailAuditLog`. |
| **File Upload & Storage** | `StorageService` checks extension, MIME, 25 MB limit, and path traversal. | Partially implemented | **Medium**: Add magic-byte file signature verification (WebM/WAV/OGG/MP3/PDF) so extension spoofing is blocked. |
| **API Rate Limiting & Auth** | CORS restricted; no per-session/IP rate limiter or server-side role header/token check. | Missing | **High**: Add sliding-window rate limiter and server-side role context validation (never trusting arbitrary frontend claims). |
| **Audit Logging** | `AgentExecutionTrace` logs agent requests; no unified `GuardrailAuditLog` for blocked/rejected/consent events. | Partially implemented | **High**: Add append-only `GuardrailAuditLog` model + `/api/guardrails/audit` endpoint. |
