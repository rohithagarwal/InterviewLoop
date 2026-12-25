from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Set, Type
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.security.permissions import Role


class SkillInput(BaseModel):
    intent: str
    entities: Dict[str, Any] = {}
    message: str = ""
    session_id: str = "default"


class SkillOutput(BaseModel):
    status: str = "completed"
    message: str
    data: Dict[str, Any] = {}
    tool_calls: List[Dict[str, Any]] = []
    result_items: List[Dict[str, Any]] = []


class BaseSkill(ABC):
    name: str = ""
    description: str = ""
    supported_intents: Set[str] = set()
    input_schema: Type[BaseModel] = SkillInput
    output_schema: Type[BaseModel] = SkillOutput
    required_permissions: Set[Role] = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    @abstractmethod
    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        pass


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: Dict[str, BaseSkill] = {}

    def register(self, skill: BaseSkill) -> None:
        self._skills[skill.name] = skill

    def get(self, name: str) -> BaseSkill:
        if name not in self._skills:
            raise ValueError(f"Skill '{name}' is not registered.")
        return self._skills[name]

    def find_for_intent(self, intent: str) -> Optional[BaseSkill]:
        for skill in self._skills.values():
            if intent in skill.supported_intents:
                return skill
        return None

    def list_skills(self) -> list[Dict[str, Any]]:
        return [
            {
                "name": s.name,
                "description": s.description,
                "supported_intents": sorted(s.supported_intents),
            }
            for s in self._skills.values()
        ]


class SkillSelector:
    def __init__(self, registry: SkillRegistry) -> None:
        self.registry = registry

    def select(self, intent: str, preferred_skill_name: Optional[str] = None) -> BaseSkill:
        if preferred_skill_name:
            return self.registry.get(preferred_skill_name)
        skill = self.registry.find_for_intent(intent)
        if not skill:
            raise ValueError(f"No registered skill supports intent '{intent}'.")
        return skill


class SkillExecutor:
    def execute(
        self,
        skill: BaseSkill,
        db: Session,
        params: Dict[str, Any],
        role: Role = Role.RECRUITER,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if role not in skill.required_permissions:
            raise PermissionError(f"Role '{role.value}' is not authorized to execute skill '{skill.name}'.")

        validated_in = skill.input_schema.model_validate(params) if isinstance(params, dict) else params
        raw_out = skill.execute(db=db, params=validated_in.model_dump(), context=context)
        validated_out = skill.output_schema.model_validate(raw_out)
        return validated_out.model_dump()


skill_registry = SkillRegistry()
skill_selector = SkillSelector(skill_registry)
skill_executor = SkillExecutor()
