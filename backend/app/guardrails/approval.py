import hashlib
import json
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.guardrail import ApprovalRequest


def compute_operation_hash(action_type: str, entity_type: str, entity_id: int, parameters: Dict[str, Any]) -> str:
    canonical = json.dumps(
        {"action_type": action_type, "entity_type": entity_type, "entity_id": entity_id, "parameters": parameters},
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ApprovalService:
    """Bound, replay-protected Human-in-the-Loop approval manager."""

    def create_request(
        self,
        db: Session,
        action_type: str,
        requested_operation: str,
        entity_type: str,
        entity_id: int,
        parameters: Dict[str, Any],
        requesting_user: str = "recruiter",
        audit_ref: str = "",
        ttl_hours: int = 48,
    ) -> ApprovalRequest:
        op_hash = compute_operation_hash(action_type, entity_type, entity_id, parameters)
        req = ApprovalRequest(
            action_type=action_type,
            requested_operation=requested_operation,
            requesting_user=requesting_user,
            entity_type=entity_type,
            entity_id=entity_id,
            operation_hash=op_hash,
            parameters=parameters,
            status="pending",
            audit_ref=audit_ref,
            expires_at=datetime.utcnow() + timedelta(hours=ttl_hours),
        )
        db.add(req)
        db.commit()
        db.refresh(req)
        return req

    def approve_and_verify(
        self,
        db: Session,
        approval_id: int,
        approver: str,
        expected_parameters: Optional[Dict[str, Any]] = None,
    ) -> ApprovalRequest:
        req = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not req:
            raise ValueError("Approval request not found.")
        if req.status in ("executed", "rejected", "cancelled"):
            raise PermissionError(f"Approval #{approval_id} cannot be replayed (status: {req.status}).")
        if req.expires_at and datetime.utcnow() > req.expires_at:
            req.status = "expired"
            db.commit()
            raise PermissionError(f"Approval #{approval_id} has expired.")
        if expected_parameters is not None:
            expected_hash = compute_operation_hash(req.action_type, req.entity_type, req.entity_id, expected_parameters)
            if expected_hash != req.operation_hash:
                raise PermissionError("Operation parameters changed after approval was requested; new approval required.")
        req.status = "approved"
        req.approver = approver
        db.commit()
        db.refresh(req)
        return req

    def mark_executed(self, db: Session, approval_id: int, result: Dict[str, Any]) -> None:
        req = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if req:
            req.status = "executed"
            req.execution_result = result
            db.commit()

    def reject(self, db: Session, approval_id: int, approver: str) -> ApprovalRequest:
        req = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not req:
            raise ValueError("Approval request not found.")
        if req.status == "executed":
            raise PermissionError("Cannot reject an already executed approval.")
        req.status = "rejected"
        req.approver = approver
        db.commit()
        db.refresh(req)
        return req


approval_service = ApprovalService()
