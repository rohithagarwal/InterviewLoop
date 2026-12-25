# Human-in-the-Loop (HITL) Approvals

- **Concept:** Requiring explicit human verification bound to exact operation parameters before consequential writes.
- **Implementation:** [`backend/app/guardrails/approval.py`](../../backend/app/guardrails/approval.py) (`ApprovalService`, `compute_operation_hash`) and [`backend/app/models/guardrail.py`](../../backend/app/models/guardrail.py) (`ApprovalRequest`).
- **Enforcement Points:** `POST /api/scheduling/approve`, `POST /api/guardrails/approvals/{id}/reject`, `PATCH /api/intelligence/feedback/{id}`, `PATCH /api/meetings/sessions/{id}/analyze/review`.
- **Safeguards:** Parameter hash prevents post-approval tampering; executed/rejected/expired approvals cannot be replayed.
- **Tests:** `test_approval_bypass_and_replay_blocked`.
