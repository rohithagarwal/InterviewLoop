# Prompt Injection Protection

- **Concept:** Separating trusted system instructions from user inputs and untrusted transcripts/documents.
- **Implementation:** [`backend/app/guardrails/prompt_injection.py`](../../backend/app/guardrails/prompt_injection.py)
  - `inspect_user_input()` blocks instruction overrides, secret exfiltration, bulk deletions, and approval bypasses.
  - `wrap_untrusted_content()` wraps transcripts and RAG chunks in `<untrusted_data source="..." privilege="data_only">` boundaries and neutralizes embedded closing tags.
- **Enforcement Points:** `InterviewLoopAgent.handle_message()`, `InterviewAnalysisService.analyze()`, `WorkplaceRecruiterAssistantWorkflow` (`stage_generator`).
- **Tests:** `test_prompt_injection_direct_and_secret_exfiltration`, `test_indirect_prompt_injection_in_transcript_and_rag`.
