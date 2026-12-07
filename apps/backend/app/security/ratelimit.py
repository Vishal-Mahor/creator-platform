"""Login throttling. In-memory, so it resets when the API restarts (fine for one local process)."""

import threading
from collections import defaultdict, deque
from datetime import datetime

from app import clock
from app.errors import TooManyRequests


class LoginLimiter:
    def __init__(self, max_failures: int, window_seconds: int) -> None:
        self.max_failures = max_failures
        self.window = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self._failures[key]
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def check(self, keys: list[str], now: datetime | None = None) -> None:
        ts = (now or clock.utcnow()).timestamp()
        with self._lock:
            for key in keys:
                q = self._prune(key, ts)
                if len(q) >= self.max_failures:
                    retry = max(1, int(self.window - (ts - q[0])))
                    raise TooManyRequests(
                        "Too many failed sign-in attempts. Try again later.", headers={"Retry-After": str(retry)}
                    )

    def failure(self, keys: list[str], now: datetime | None = None) -> None:
        ts = (now or clock.utcnow()).timestamp()
        with self._lock:
            for key in keys:
                self._prune(key, ts).append(ts)

    def success(self, keys: list[str]) -> None:
        with self._lock:
            for key in keys:
                self._failures.pop(key, None)
