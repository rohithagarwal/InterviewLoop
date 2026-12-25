# Guardrail Implementation Map

| Guardrail | Source File | Function / Class | Automated Test |
| :--- | :--- | :--- | :--- |
| **Direct Prompt Injection** | `backend/app/guardrails/prompt_injection.py` | `inspect_user_input()` | `test_prompt_injection_direct_and_secret_exfiltration` |
| **Indirect Injection Boundary** | `backend/app/guardrails/prompt_injection.py` | `wrap_untrusted_content()` | `test_indirect_prompt_injection_in_transcript_and_rag` |
| **Hiring Fairness (In & Out)** | `backend/app/guardrails/hiring_fairness.py` | `check_hiring_fairness_request()`, `validate_fairness_output()` | `test_hiring_fairness_autonomous_rejection_blocked` |
| **Entity & Intent Validation** | `backend/app/agents/intent.py` | `IntentValidator.validate()` | `test_nonexistent_entity_rejected` |
| **MCP Tool Authorization** | `backend/app/security/permissions.py`, `backend/app/mcp/server.py` | `check_tool_permission()`, `ReadOnlyMCPToolbox` | `test_authorization_and_readonly_mcp_boundaries` |
| **Bound HITL Approvals** | `backend/app/guardrails/approval.py` | `ApprovalService.approve_and_verify()` | `test_approval_bypass_and_replay_blocked` |
| **Upload & Signature Checks** | `backend/app/services/storage_service.py`, `backend/app/api/routes.py` | `StorageService.save_audio()`, `upload_transcript_file()` | `test_upload_signature_and_transcript_size_limits` |
| **Rate Limiting** | `backend/app/guardrails/rate_limits.py` | `SlidingWindowRateLimiter.check()` | `test_rate_limiter_enforced` |
| **Guardrail Audit Trail** | `backend/app/guardrails/audit.py`, `backend/app/models/guardrail.py` | `record_guardrail_event()`, `GuardrailAuditLog` | `test_prompt_injection_direct_and_secret_exfiltration` |
