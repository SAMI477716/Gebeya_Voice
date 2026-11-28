"""Small in-memory sliding-window rate limiter (per process; enough for a single-server pilot)."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable, Hashable


class RateLimiter:
    def __init__(self, max_events: int, per_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.max_events = max_events
        self.per_seconds = per_seconds
        self._clock = clock
        self._events: dict[Hashable, deque[float]] = defaultdict(deque)

    def allow(self, key: Hashable) -> bool:
        """Record an event for ``key`` and say whether it is within the limit."""
        now = self._clock()
        events = self._events[key]
        while events and now - events[0] >= self.per_seconds:
            events.popleft()
        if len(events) >= self.max_events:
            return False
        events.append(now)
        return True
