from __future__ import annotations

import time
from collections import defaultdict, deque

from app.errors import ApiError


class LoginRateLimiter:
    """Sliding-window limiter keyed by (ip, email).

    Phase 1 keeps it in process memory (single worker, demo scale). The same interface will be
    backed by Redis when the API scales horizontally; the security property is unchanged.
    """

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def _key(ip: str | None, email: str) -> str:
        return f"{ip or 'unknown'}|{email.lower()}"

    def _trim(self, bucket: deque[float], now: float) -> None:
        while bucket and bucket[0] <= now - self.window_seconds:
            bucket.popleft()

    def check(self, ip: str | None, email: str) -> None:
        now = time.monotonic()
        bucket = self._failures[self._key(ip, email)]
        self._trim(bucket, now)
        if len(bucket) >= self.max_attempts:
            raise ApiError(
                429,
                "too_many_attempts",
                "Too many failed login attempts. Try again later.",
            )

    def record_failure(self, ip: str | None, email: str) -> None:
        self._failures[self._key(ip, email)].append(time.monotonic())

    def reset(self, ip: str | None, email: str) -> None:
        self._failures.pop(self._key(ip, email), None)
