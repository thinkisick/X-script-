import asyncio
import time
from collections import deque


class RateLimiter:
    """Token-bucket rate limiter for async code."""

    def __init__(self, calls_per_window: int, window_seconds: float = 60.0):
        self.calls_per_window = calls_per_window
        self.window_seconds = window_seconds
        self._timestamps: deque = deque()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            cutoff = now - self.window_seconds
            while self._timestamps and self._timestamps[0] < cutoff:
                self._timestamps.popleft()
            if len(self._timestamps) >= self.calls_per_window:
                wait = self.window_seconds - (now - self._timestamps[0])
                if wait > 0:
                    await asyncio.sleep(wait)
                cutoff = time.monotonic() - self.window_seconds
                while self._timestamps and self._timestamps[0] < cutoff:
                    self._timestamps.popleft()
            self._timestamps.append(time.monotonic())


class SyncRateLimiter:
    """Synchronous rate limiter used by Playwright scraper."""

    def __init__(self, calls_per_window: int, window_seconds: float = 60.0):
        self.calls_per_window = calls_per_window
        self.window_seconds = window_seconds
        self._timestamps: deque = deque()

    def acquire(self) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()
        if len(self._timestamps) >= self.calls_per_window:
            wait = self.window_seconds - (now - self._timestamps[0])
            if wait > 0:
                time.sleep(wait)
            cutoff = time.monotonic() - self.window_seconds
            while self._timestamps and self._timestamps[0] < cutoff:
                self._timestamps.popleft()
        self._timestamps.append(time.monotonic())
