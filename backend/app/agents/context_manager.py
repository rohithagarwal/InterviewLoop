from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models.entities import ConversationSession


class ContextState(BaseModel):
    session_id: str
    last_intent: Optional[str] = None
    last_entities: Dict[str, Any] = Field(default_factory=dict)
    last_result_list: List[Dict[str, Any]] = Field(default_factory=list)
    pending_clarification: Optional[Dict[str, Any]] = None
    history: List[Dict[str, str]] = Field(default_factory=list)


class ConversationContextManager:
    """Persistent, session-isolated conversation context manager."""

    MAX_HISTORY_TURNS = 12

    def load(self, db: Session, session_id: str) -> ContextState:
        row = db.query(ConversationSession).filter(ConversationSession.session_id == session_id).first()
        if not row:
            row = ConversationSession(
                session_id=session_id,
                last_entities={},
                last_result_list=[],
                pending_clarification=None,
                history=[],
            )
            db.add(row)
            db.commit()
            db.refresh(row)
        return ContextState(
            session_id=row.session_id,
            last_intent=row.last_intent,
            last_entities=dict(row.last_entities or {}),
            last_result_list=list(row.last_result_list or []),
            pending_clarification=dict(row.pending_clarification) if row.pending_clarification else None,
            history=list(row.history or []),
        )

    def save(self, db: Session, state: ContextState) -> None:
        row = db.query(ConversationSession).filter(ConversationSession.session_id == state.session_id).first()
        if not row:
            row = ConversationSession(session_id=state.session_id)
            db.add(row)
        row.last_intent = state.last_intent
        row.last_entities = state.last_entities
        row.last_result_list = state.last_result_list
        row.pending_clarification = state.pending_clarification
        row.history = state.history[-self.MAX_HISTORY_TURNS :]
        row.updated_at = datetime.utcnow()
        db.commit()

    def append_turn(self, state: ContextState, role: str, content: str) -> None:
        state.history.append({"role": role, "content": content[:500]})
        if len(state.history) > self.MAX_HISTORY_TURNS:
            state.history = state.history[-self.MAX_HISTORY_TURNS :]

    def resolve_ordinal_reference(self, text: str, state: ContextState) -> Optional[Dict[str, Any]]:
        """Resolves references like 'the first one', 'second', 'this position', 'this candidate' from last_result_list."""
        lower = text.lower()
        ordinals = {
            "first": 0,
            "1st": 0,
            "second": 1,
            "2nd": 1,
            "third": 2,
            "3rd": 2,
            "last": -1,
        }
        for word, idx in ordinals.items():
            if word in lower and state.last_result_list:
                try:
                    return state.last_result_list[idx]
                except IndexError:
                    return None
        if any(p in lower for p in ["this position", "that position", "that job", "this job"]):
            for item in state.last_result_list:
                if item.get("type") == "job":
                    return item
        if any(p in lower for p in ["this candidate", "that candidate", "him", "her", "his", "their"]):
            for item in state.last_result_list:
                if item.get("type") == "candidate":
                    return item
        return None


context_manager = ConversationContextManager()
