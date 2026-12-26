import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.entities import AgentExecutionTrace, WorkflowExecution


class WorkflowState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_FOR_INPUT = "waiting_for_input"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class WorkflowStep:
    name: str
    fn: Callable[[Dict[str, Any]], Any]
    depends_on: List[str] = field(default_factory=list)
    max_retries: int = 1
    condition: Optional[Callable[[Dict[str, Any]], bool]] = None


class WorkflowOrchestrator:
    """Controlled workflow orchestrator with explicit states, loop/timeout guards, and execution traces."""

    MAX_STEPS = 8
    TIMEOUT_SECONDS = 15.0

    def run(
        self,
        db: Session,
        workflow_name: str,
        intent_name: str,
        steps: List[WorkflowStep],
        initial_context: Optional[Dict[str, Any]] = None,
        requires_approval: bool = False,
        session_id: str = "default",
        selected_skill: Optional[str] = None,
    ) -> Dict[str, Any]:
        if len(steps) > self.MAX_STEPS:
            raise RuntimeError(f"Workflow exceeded maximum step limit ({self.MAX_STEPS}).")

        request_id = uuid.uuid4().hex[:16]
        t0 = time.perf_counter()
        context: Dict[str, Any] = dict(initial_context or {})
        results: Dict[str, Any] = {}
        steps_log: List[Dict[str, Any]] = []
        completed = set()
        remaining = list(steps)

        execution = WorkflowExecution(
            workflow_name=workflow_name,
            intent_name=intent_name,
            status=WorkflowState.RUNNING.value,
            requires_approval=requires_approval,
            approved=not requires_approval,
            input_payload={k: str(v) for k, v in context.items() if k != "db"},
            steps_log=[],
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)

        loop_guard = 0
        try:
            while remaining:
                loop_guard += 1
                if loop_guard > self.MAX_STEPS + 2:
                    raise RuntimeError("Infinite workflow loop prevented.")
                if (time.perf_counter() - t0) > self.TIMEOUT_SECONDS:
                    raise TimeoutError("Workflow execution timed out.")

                ready = [s for s in remaining if all(dep in completed for dep in s.depends_on)]
                if not ready:
                    raise RuntimeError("Workflow dependency deadlock detected.")

                if len(ready) == 1:
                    step = ready[0]
                    out, log_entry = self._execute_step(step, context)
                    results[step.name] = out
                    context[step.name] = out
                    steps_log.append(log_entry)
                    completed.add(step.name)
                else:
                    with ThreadPoolExecutor(max_workers=min(4, len(ready))) as pool:
                        futures = [(step, pool.submit(self._execute_step, step, dict(context))) for step in ready]
                        for step, fut in futures:
                            out, log_entry = fut.result()
                            results[step.name] = out
                            context[step.name] = out
                            steps_log.append(log_entry)
                            completed.add(step.name)

                remaining = [s for s in remaining if s.name not in completed]

            final_state = WorkflowState.WAITING_FOR_APPROVAL if requires_approval else WorkflowState.COMPLETED
            execution.status = final_state.value
            execution.steps_log = steps_log
            execution.output_payload = {"completed_steps": list(completed)}
            db.commit()

            duration_ms = int((time.perf_counter() - t0) * 1000)
            return {
                "request_id": request_id,
                "execution_id": execution.id,
                "status": execution.status,
                "requires_approval": requires_approval,
                "steps_log": steps_log,
                "results": results,
                "duration_ms": duration_ms,
            }
        except Exception as exc:
            execution.status = WorkflowState.FAILED.value
            execution.steps_log = steps_log
            execution.error_message = str(exc)
            db.commit()
            raise

    def record_trace(
        self,
        db: Session,
        request_id: str,
        session_id: str,
        detected_intent: str,
        selected_workflow: Optional[str],
        selected_skill: Optional[str],
        mcp_tool_calls: List[Dict[str, Any]],
        execution_status: str,
        duration_ms: int,
        failure_reason: str = "",
        execution_trace: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        trace = AgentExecutionTrace(
            request_id=request_id,
            session_id=session_id,
            detected_intent=detected_intent,
            selected_workflow=selected_workflow,
            selected_skill=selected_skill,
            mcp_tool_calls=mcp_tool_calls,
            execution_trace=execution_trace or [],
            execution_status=execution_status,
            duration_ms=duration_ms,
            failure_reason=failure_reason[:500],
        )
        db.add(trace)
        db.commit()

    def _execute_step(self, step: WorkflowStep, context: Dict[str, Any]) -> tuple[Any, Dict[str, Any]]:
        if step.condition and not step.condition(context):
            return None, {"step": step.name, "status": "skipped"}

        last_err: Optional[Exception] = None
        for attempt in range(1, step.max_retries + 2):
            try:
                out = step.fn(context)
                return out, {"step": step.name, "status": WorkflowState.COMPLETED.value, "attempts": attempt}
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Step '{step.name}' failed: {last_err}")


orchestrator = WorkflowOrchestrator()
