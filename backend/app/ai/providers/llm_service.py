from abc import ABC, abstractmethod
from typing import Any, Dict, Generic, Optional, Type, TypeVar
from pydantic import BaseModel, ValidationError

from app.core.config import settings

T = TypeVar("T", bound=BaseModel)


class LLMResult(BaseModel, Generic[T]):
    ok: bool
    data: Optional[Any] = None
    raw_text: str = ""
    error_code: str = ""
    error_message: str = ""
    provider: str = "none"


class LLMProvider(ABC):
    """Provider-agnostic abstraction for structured and text LLM generation."""

    name: str = "base"

    @property
    @abstractmethod
    def is_available(self) -> bool:
        pass

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: str = "",
        timeout_seconds: float = 15.0,
    ) -> LLMResult[T]:
        pass

    @abstractmethod
    def generate_text(
        self,
        prompt: str,
        system_instruction: str = "",
        timeout_seconds: float = 15.0,
    ) -> LLMResult[BaseModel]:
        pass


class GeminiLLMProvider(LLMProvider):
    """Gemini provider backed by the official `google-genai` SDK."""

    name = "gemini"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None) -> None:
        self._api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self._model = model or settings.gemini_model

    @property
    def is_available(self) -> bool:
        return settings.llm_provider.lower() == "gemini" and bool(self._api_key)

    def _get_client(self):
        from google import genai
        return genai.Client(api_key=self._api_key)

    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: str = "",
        timeout_seconds: float = 15.0,
    ) -> LLMResult[T]:
        if not self.is_available:
            return LLMResult(
                ok=False,
                error_code="llm_unavailable",
                error_message="Gemini provider is not configured.",
                provider=self.name,
            )

        try:
            from app.ai.guardrails.rate_limits import llm_rate_limiter
            if not llm_rate_limiter.check("global_llm").is_allowed:
                return LLMResult(
                    ok=False,
                    error_code="rate_limit",
                    error_message="LLM rate limit reached. Please try again shortly.",
                    provider=self.name,
                )
            from google.genai import types
            client = self._get_client()
            config = types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=response_schema,
                system_instruction=system_instruction or None,
                http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
            )
            response = client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=config,
            )
            raw = getattr(response, "text", "") or ""
            if not raw.strip():
                return LLMResult(
                    ok=False,
                    error_code="empty_response",
                    error_message="LLM returned an empty response.",
                    provider=self.name,
                )
            parsed = response_schema.model_validate_json(raw)
            return LLMResult(ok=True, data=parsed, raw_text=raw, provider=self.name)
        except ValidationError:
            return LLMResult(
                ok=False,
                error_code="malformed_response",
                error_message="LLM returned data that failed schema validation.",
                provider=self.name,
            )
        except TimeoutError:
            return LLMResult(
                ok=False,
                error_code="timeout",
                error_message="LLM request timed out.",
                provider=self.name,
            )
        except Exception as exc:
            msg = str(exc).lower()
            if "429" in msg or "rate" in msg or "quota" in msg:
                code, safe_msg = "rate_limit", "LLM rate limit reached. Please try again shortly."
            elif "timeout" in msg:
                code, safe_msg = "timeout", "LLM request timed out."
            elif "json" in msg:
                code, safe_msg = "malformed_response", "LLM returned malformed JSON."
            else:
                code, safe_msg = "provider_error", "LLM provider request failed."
            return LLMResult(ok=False, error_code=code, error_message=safe_msg, provider=self.name)

    def generate_text(
        self,
        prompt: str,
        system_instruction: str = "",
        timeout_seconds: float = 15.0,
    ) -> LLMResult[BaseModel]:
        if not self.is_available:
            return LLMResult(
                ok=False,
                error_code="llm_unavailable",
                error_message="Gemini provider is not configured.",
                provider=self.name,
            )
        try:
            from app.ai.guardrails.rate_limits import llm_rate_limiter
            if not llm_rate_limiter.check("global_llm").is_allowed:
                return LLMResult(
                    ok=False,
                    error_code="rate_limit",
                    error_message="LLM rate limit reached. Please try again shortly.",
                    provider=self.name,
                )
            from google.genai import types
            client = self._get_client()
            config = types.GenerateContentConfig(
                temperature=0.2,
                system_instruction=system_instruction or None,
                http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
            )
            response = client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=config,
            )
            raw = getattr(response, "text", "") or ""
            if not raw.strip():
                return LLMResult(
                    ok=False,
                    error_code="empty_response",
                    error_message="LLM returned an empty response.",
                    provider=self.name,
                )
            return LLMResult(ok=True, raw_text=raw.strip(), provider=self.name)
        except Exception as exc:
            msg = str(exc).lower()
            code = "rate_limit" if ("429" in msg or "rate" in msg) else "provider_error"
            return LLMResult(
                ok=False,
                error_code=code,
                error_message="LLM provider request failed.",
                provider=self.name,
            )


class LLMService:
    """Facade managing the active LLMProvider while keeping existing callers compatible."""

    def __init__(self, provider: Optional[LLMProvider] = None) -> None:
        self._provider: LLMProvider = provider or GeminiLLMProvider()

    @property
    def provider(self) -> LLMProvider:
        return self._provider

    def set_provider(self, provider: LLMProvider) -> None:
        self._provider = provider

    @property
    def is_gemini_enabled(self) -> bool:
        return self._provider.is_available

    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: str = "",
        timeout_seconds: float = 15.0,
    ) -> LLMResult[T]:
        return self._provider.generate_structured(
            prompt=prompt,
            response_schema=response_schema,
            system_instruction=system_instruction,
            timeout_seconds=timeout_seconds,
        )

    def generate_json(self, prompt: str, system_instruction: str = "") -> Optional[Dict[str, Any]]:
        if not self.is_gemini_enabled:
            return None
        res = self._provider.generate_text(prompt=prompt, system_instruction=system_instruction)
        if not res.ok:
            return None
        import json
        try:
            return json.loads(res.raw_text)
        except Exception:
            return None


llm_service = LLMService()
