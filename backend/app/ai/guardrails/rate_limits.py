import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from app.ai.guardrails.schemas import GuardrailResult, GuardrailStatus

MAX_TOOL_CALLS_PER_REQUEST = 8
MAX_TRANSCRIPT_CHARS = 50000
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter for API & LLM requests."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> GuardrailResult:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._buckets[key]
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                return GuardrailResult(
                    status=GuardrailStatus.BLOCKED,
                    guardrail_id="rate_limit_guard",
                    reason_code="rate_limit_exceeded",
                    explanation="Too many requests in a short window. Please wait a moment and try again.",
                )
            dq.append(now)
        return GuardrailResult(status=GuardrailStatus.ALLOWED, guardrail_id="rate_limit_guard")


agent_rate_limiter = SlidingWindowRateLimiter(max_requests=60, window_seconds=60)
llm_rate_limiter = SlidingWindowRateLimiter(max_requests=40, window_seconds=60)
