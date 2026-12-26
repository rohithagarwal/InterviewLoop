import time
import uuid
from typing import Any, Dict
from sqlalchemy.orm import Session

from app.ai.context.context_manager import context_manager
from app.ai.coordinator.prompt_suggestions import get_contextual_followups
from app.ai.intent.intent import IntentDetector, IntentValidator
from app.ai.guardrails import guardrail_pipeline, record_guardrail_event
from app.security.permissions import Role
from app.ai.skills.base import skill_executor, skill_selector
from app.ai.orchestration.orchestrator import WorkflowState, orchestrator


class InterviewLoopAgent:
    """Phase 2 Agent Runtime: IntentDetector -> ContextManager -> IntentValidator -> SkillSelector -> SkillExecutor -> MCP -> Trace."""

    def __init__(self) -> None:
        self.detector = IntentDetector()
        self.validator = IntentValidator()

    def handle_message(
        self,
        db: Session,
        message: str,
        session_id: str = "default",
        role: Role = Role.RECRUITER,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        request_id = uuid.uuid4().hex[:16]

        # 0. Pre-execution security & fairness guardrails
        guard_in = guardrail_pipeline.check_agent_input(message, session_id=session_id)
        if not guard_in.is_allowed:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            record_guardrail_event(
                db=db,
                correlation_id=request_id,
                event_type="request_blocked",
                guardrail_id=guard_in.guardrail_id,
                outcome=guard_in.status.value,
                reason_code=guard_in.reason_code,
                session_id=session_id,
                actor=role.value,
            )
            orchestrator.record_trace(
                db=db,
                request_id=request_id,
                session_id=session_id,
                detected_intent="blocked_by_guardrail",
                selected_workflow=None,
                selected_skill=None,
                mcp_tool_calls=[],
                execution_status="blocked",
                duration_ms=duration_ms,
                failure_reason=guard_in.reason_code,
                execution_trace=[
                    {"stage": "1. Request received", "detail": f"session={session_id}"},
                    {"stage": "2. Guardrail check", "detail": f"BLOCKED by {guard_in.guardrail_id} ({guard_in.reason_code})"},
                ],
            )
            return {
                "request_id": request_id,
                "session_id": session_id,
                "intent": "blocked_by_guardrail",
                "skill_used": None,
                "workflow_used": None,
                "status": "blocked",
                "guardrail": guard_in.model_dump(),
                "message": guard_in.explanation,
                "data": {},
                "tool_calls": [],
                "execution_trace": [
                    {"stage": "1. Request received", "detail": f"session={session_id}"},
                    {"stage": "2. Guardrail check", "detail": f"BLOCKED by {guard_in.guardrail_id} ({guard_in.reason_code})"},
                ],
                "context": {},
                "suggested_followups": get_contextual_followups(db, "blocked_by_guardrail", "blocked", {}, {}),
            }

        ctx = context_manager.load(db, session_id=session_id)
        context_manager.append_turn(ctx, "user", message)

        detected = self.detector.detect(message, db, ctx)
        validation = self.validator.validate(detected, db, role=role)

        # 1. Handle validation failure or clarification needed
        if not validation.valid or validation.needs_clarification:
            if validation.needs_clarification and validation.missing_field:
                ctx.pending_clarification = {
                    "intent": detected.intent.value,
                    "missing_field": validation.missing_field,
                    "partial_entities": validation.resolved_entities.model_dump(exclude_none=True),
                }
            reply = validation.clarification_question or validation.error_message or "Could you clarify your request?"
            context_manager.append_turn(ctx, "assistant", reply)
            context_manager.save(db, ctx)

            duration_ms = int((time.perf_counter() - t0) * 1000)
            status = WorkflowState.WAITING_FOR_INPUT.value if validation.needs_clarification else WorkflowState.FAILED.value
            orchestrator.record_trace(
                db=db,
                request_id=request_id,
                session_id=session_id,
                detected_intent=detected.intent.value,
                selected_workflow=None,
                selected_skill=None,
                mcp_tool_calls=[],
                execution_status=status,
                duration_ms=duration_ms,
                failure_reason=validation.error_message or "",
            )
            return {
                "request_id": request_id,
                "session_id": session_id,
                "intent": detected.intent.value,
                "skill_used": None,
                "workflow_used": None,
                "status": "clarification_needed" if validation.needs_clarification else "error",
                "message": reply,
                "data": {},
                "tool_calls": [],
                "context": ctx.last_entities,
                "suggested_followups": get_contextual_followups(db, detected.intent.value, status, {}, {}),
            }
        if validation.read_only_notice:
            context_manager.append_turn(ctx, "assistant", validation.read_only_notice)
            context_manager.save(db, ctx)
            duration_ms = int((time.perf_counter() - t0) * 1000)
            orchestrator.record_trace(
                db=db,
                request_id=request_id,
                session_id=session_id,
                detected_intent=detected.intent.value,
                selected_workflow="ReadOnlyGuard",
                selected_skill=None,
                mcp_tool_calls=[],
                execution_status=WorkflowState.COMPLETED.value,
                duration_ms=duration_ms,
            )
            return {
                "request_id": request_id,
                "session_id": session_id,
                "intent": detected.intent.value,
                "skill_used": None,
                "workflow_used": "ReadOnlyGuard",
                "status": "completed",
                "message": validation.read_only_notice,
                "data": {},
                "tool_calls": [],
                "context": ctx.last_entities,
                "suggested_followups": get_contextual_followups(db, detected.intent.value, "completed", {}, {}),
            }

        # 3. Select and execute skill through SkillSelector & SkillExecutor
        try:
            skill = skill_selector.select(detected.intent.value)
            entities_dict = validation.resolved_entities.model_dump(exclude_none=True)
            result = skill_executor.execute(
                skill=skill,
                db=db,
                params={
                    "intent": detected.intent.value,
                    "entities": entities_dict,
                    "message": message,
                    "session_id": session_id,
                },
                role=role,
                context={"last_entities": ctx.last_entities},
            )

            # Persist updated context for follow-ups
            ctx.last_intent = detected.intent.value
            for key in ("candidate_id", "candidate_name", "job_id", "job_title", "interviewer_id", "interviewer_name"):
                if entities_dict.get(key) is not None:
                    ctx.last_entities[key] = entities_dict[key]
            if result.get("data", {}).get("kind") == "email_draft" and result["data"].get("draft", {}).get("draft_id"):
                ctx.last_entities["active_email_draft_id"] = result["data"]["draft"]["draft_id"]
            elif result.get("data", {}).get("kind") == "email_sent":
                ctx.last_entities.pop("active_email_draft_id", None)
            if result.get("result_items"):
                ctx.last_result_list = result["result_items"]

            # Post-execution fairness output validation
            final_msg = result.get("message", "")
            guard_out = guardrail_pipeline.check_agent_output(final_msg)
            if not guard_out.is_allowed:
                record_guardrail_event(
                    db=db,
                    correlation_id=request_id,
                    event_type="output_blocked",
                    guardrail_id=guard_out.guardrail_id,
                    outcome=guard_out.status.value,
                    reason_code=guard_out.reason_code,
                    session_id=session_id,
                    actor=role.value,
                )
                final_msg = guard_out.explanation

            if detected.detection_source.startswith("deterministic_fallback"):
                record_guardrail_event(
                    db=db,
                    correlation_id=request_id,
                    event_type="llm_fallback",
                    guardrail_id="llm_fallback_guard",
                    outcome="degraded",
                    reason_code=detected.detection_source,
                    session_id=session_id,
                    actor=role.value,
                )

            context_manager.append_turn(ctx, "assistant", final_msg)
            context_manager.save(db, ctx)

            duration_ms = int((time.perf_counter() - t0) * 1000)
            execution_trace = [
                {"stage": "1. Request received", "detail": f"session={session_id}"},
                {"stage": "2. Intent detected", "detail": f"{detected.intent.value} (source={detected.detection_source})"},
                {"stage": "3. Entities extracted", "detail": str(entities_dict)},
                {"stage": "4. Context resolution", "detail": f"last_entities={ctx.last_entities}"},
                {"stage": "5. Validation", "detail": "Passed DB & permission guardrails"},
                {"stage": "6. Workflow selection", "detail": "WorkplaceRecruiterAssistantWorkflow"},
                {"stage": "7. Skill selection", "detail": skill.name},
                {"stage": "8. MCP tool calls", "detail": str(result.get("tool_calls", []))},
                {"stage": "9. Evaluation & approval", "detail": f"status={result.get('status', 'completed')}"},
                {"stage": "10. Response generated", "detail": f"duration={duration_ms}ms"},
            ]
            orchestrator.record_trace(
                db=db,
                request_id=request_id,
                session_id=session_id,
                detected_intent=detected.intent.value,
                selected_workflow="WorkplaceRecruiterAssistantWorkflow",
                selected_skill=skill.name,
                mcp_tool_calls=result.get("tool_calls", []),
                execution_status=result.get("status", WorkflowState.COMPLETED.value),
                duration_ms=duration_ms,
                execution_trace=execution_trace,
            )

            return {
                "request_id": request_id,
                "session_id": session_id,
                "intent": detected.intent.value,
                "skill_used": skill.name,
                "workflow_used": "WorkplaceRecruiterAssistantWorkflow",
                "status": result.get("status", "completed"),
                "message": result.get("message", ""),
                "data": result.get("data", {}),
                "tool_calls": result.get("tool_calls", []),
                "execution_trace": execution_trace,
                "context": ctx.last_entities,
                "suggested_followups": get_contextual_followups(
                    db=db,
                    intent=detected.intent.value,
                    status=result.get("status", "completed"),
                    entities=entities_dict,
                    data=result.get("data", {}),
                ),
            }
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            orchestrator.record_trace(
                db=db,
                request_id=request_id,
                session_id=session_id,
                detected_intent=detected.intent.value,
                selected_workflow="WorkplaceRecruiterAssistantWorkflow",
                selected_skill=None,
                mcp_tool_calls=[],
                execution_status=WorkflowState.FAILED.value,
                duration_ms=duration_ms,
                failure_reason=str(exc),
            )
            return {
                "request_id": request_id,
                "session_id": session_id,
                "intent": detected.intent.value,
                "skill_used": None,
                "workflow_used": None,
                "status": "failed",
                "message": "Unable to complete that request right now. Please try again.",
                "data": {},
                "tool_calls": [],
                "context": ctx.last_entities,
                "suggested_followups": get_contextual_followups(db, detected.intent.value, "failed", {}, {}),
            }


agent = InterviewLoopAgent()
