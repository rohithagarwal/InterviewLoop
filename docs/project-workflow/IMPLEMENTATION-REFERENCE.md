# InterviewLoop — Implementation Reference

## 1. Core AI & Orchestration Modules

| Component | File Path | Key Classes / Functions |
|---|---|---|
| Agent Entrypoint | `backend/app/agents/agent.py` | `InterviewLoopAgent.handle_message()` |
| Intent & Validation | `backend/app/agents/intent.py` | `IntentType` (13), `ExtractedEntities`, `DetectedIntent`, `IntentDetector`, `IntentValidator` |
| Context Memory | `backend/app/agents/context_manager.py` | `ContextState`, `ConversationContextManager` (`load`, `save`, `append_turn`) |
| Workflow Orchestrator | `backend/app/workflows/orchestrator.py` | `WorkflowState` (7), `WorkflowStep`, `WorkflowOrchestrator` (`MAX_STEPS=8`, `TIMEOUT_SECONDS=15.0`, `record_trace`) |
| Recruiter Workflow | `backend/app/workflows/recruiter_assistant.py` | `WorkplaceRecruiterAssistantSkill`, `WorkplaceRecruiterAssistantWorkflow` |
| Skill Registry | `backend/app/skills/base.py`, `registry_init.py` | `BaseSkill`, `SkillRegistry`, `SkillSelector`, `SkillExecutor`, `register_all_skills()` (17 skills) |
| LLM Abstraction | `backend/app/services/llm_service.py` | `LLMProvider`, `GeminiLLMProvider` (`google-genai`), `LocalDemoLLMProvider` |
| Local RAG | `backend/app/services/rag_service.py` | `chunk_text(max_chars=450)`, `LocalRAGRetriever.ingest_document()`, `LocalRAGRetriever.search()` |
| Scheduling Engine | `backend/app/services/scheduling_engine.py` | `find_common_available_slots()`, `propose_interviews_for_candidates()` |

## 2. MCP Tools & Permissions

- **Official MCP SDK Server**: `backend/app/mcp/server.py` (`MCPServer("InterviewLoop-ReadOnly-MCP")`)
  - `ReadOnlyMCPToolbox` (8 tools): `list_jobs`, `get_job_details`, `list_candidates`, `get_candidate_details`, `list_interviewers`, `get_interviewer_availability`, `list_interviews`, `get_interview_details`.
  - `FullAccessMCPToolbox` (24 tools total): adds `find_available_slots`, `create_interview_booking` (`approval_gated`), `get_reference_materials`, `search_reference_materials`, `retrieve_job_requirements`, `get_transcript`, `get_integrity_report`, `create_meeting_session`, `get_meeting_status`, `request_bot_participation` (`approval_gated`), `end_bot_participation`, `get_meeting_transcript_segments`, `start_meeting_analysis`, `draft_candidate_email`, `send_candidate_email` (`approval_gated`), `list_candidate_emails`.
- **Registry (`MCPToolRegistry`, `backend/app/mcp/registry.py`)**: 23 typed tools used by domain/REST skills.
- **Permissions**: `backend/app/security/permissions.py` (`Role`, `TOOL_PERMISSIONS`, `check_tool_permission()`).

## 3. Guardrails & Safety

- `backend/app/guardrails/pipeline.py`: `GuardrailPipeline` (`check_agent_input`, `check_agent_output`)
- `backend/app/guardrails/prompt_injection.py`: `inspect_user_input()`, `detect_embedded_injection()`, `wrap_untrusted_content()`
- `backend/app/guardrails/hiring_fairness.py`: `check_hiring_fairness_request()`, `validate_fairness_output()`
- `backend/app/guardrails/approval.py`: `approval_service` (`ApprovalRequest` with TTL, single-use execution, replay prevention)
- `backend/app/guardrails/rate_limits.py`: `agent_rate_limiter`, `llm_rate_limiter` (`SlidingWindowRateLimiter`)
- `backend/app/guardrails/audit.py`: `record_guardrail_event()` -> `guardrail_audit_logs`

## 4. Database Models (29 Tables)

- `entities.py` (15): `jobs`, `candidates`, `interviewers`, `availability`, `interviews`, `interview_bookings`, `interview_guides`, `interview_transcripts`, `interview_summaries`, `interview_feedback`, `integrity_events`, `workflow_executions`, `conversation_sessions`, `agent_execution_traces`, `research_executions`, `reference_documents` (16 tables!).
- `meeting.py` (10): `meeting_sessions`, `meeting_participants`, `recording_consents`, `recording_assets`, `transcription_jobs`, `transcript_segments`, `transcript_corrections`, `speaker_mappings`, `meeting_provider_events`, `interview_analyses`.
- `guardrail.py` (2): `guardrail_audit_logs`, `approval_requests`.
- `email.py` (1): `email_messages`.
*(Total: 16 + 10 + 2 + 1 = 29 tables verified in Neon PostgreSQL.)*
