from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class GuardrailStatus(str, Enum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"
    REQUIRES_APPROVAL = "requires_approval"
    REQUIRES_CLARIFICATION = "requires_clarification"
    DEGRADED = "degraded"


class GuardrailResult(BaseModel):
    status: GuardrailStatus
    guardrail_id: str
    reason_code: str = "ok"
    explanation: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @property
    def is_allowed(self) -> bool:
        return self.status in (GuardrailStatus.ALLOWED, GuardrailStatus.DEGRADED)
