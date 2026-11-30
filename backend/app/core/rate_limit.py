"""Sliding-window rate limiting for AI endpoints – protects a free-plan Bedrock budget.

Two limits: per client per minute, and a global per-day cap for the whole process.
Process-local (one API container); use API Gateway / WAF limits for multi-instance setups.
"""

import math
import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    def __init__(
        self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> float | None:
        """Record a request. Returns None if allowed, else seconds until a slot frees up."""
        if self.limit <= 0:
            return None
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1.0, math.ceil(self.window - (now - hits[0])))
            hits.append(now)
            if len(self._hits) > 10_000:  # drop idle clients to bound memory
                self._hits = {
                    k: v for k, v in self._hits.items() if v and now - v[-1] < self.window
                }
            return None


class AIRateLimiter:
    def __init__(
        self, per_client_per_minute: int, per_day: int, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.per_client = SlidingWindowLimiter(per_client_per_minute, 60, clock)
        self.daily = SlidingWindowLimiter(per_day, 86_400, clock)

    def check(self, client_key: str) -> tuple[str, float] | None:
        """Returns (scope, retry_after) when limited, otherwise None."""
        retry = self.per_client.hit(client_key)
        if retry is not None:
            return "client", retry
        retry = self.daily.hit("global")
        if retry is not None:
            return "daily", retry
        return None
