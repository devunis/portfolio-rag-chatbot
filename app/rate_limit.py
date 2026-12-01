import asyncio
import time
from collections import OrderedDict, deque
from collections.abc import Callable

DEFAULT_WINDOW_SECONDS = 60.0
DEFAULT_MAX_TRACKED_KEYS = 10_000


class FixedWindowRateLimiter:
    """Fixed-window limiter whose key storage stays bounded.

    Every client key keeps only the timestamps inside the current window. Keys are
    ordered by their last accepted request, so idle keys collect at the front of the
    dictionary and are dropped with ``popitem(last=False)``: maintenance never scans
    the whole dictionary and never rebuilds an active client's counters.

    Memory is bounded in two independent ways:

    * keys that have had no accepted request for a whole window are evicted, at most
      once per ``cleanup_interval_seconds`` rather than on every request;
    * the dictionary never holds more than ``max_keys`` keys. Under high-cardinality
      traffic (more distinct clients than ``max_keys`` inside one window) the least
      recently active keys are forgotten, so those clients start a fresh window. Size
      ``max_keys`` well above the realistic number of clients per window, and keep
      edge rate limiting in front of a public deployment.

    ``clock`` is injectable so tests can advance time without sleeping.
    """

    def __init__(
        self,
        requests_per_minute: int,
        *,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        max_keys: int = DEFAULT_MAX_TRACKED_KEYS,
        cleanup_interval_seconds: float | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if requests_per_minute < 1:
            raise ValueError("requests_per_minute must be at least 1")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        if max_keys < 1:
            raise ValueError("max_keys must be at least 1")
        if cleanup_interval_seconds is not None and cleanup_interval_seconds <= 0:
            raise ValueError("cleanup_interval_seconds must be positive")
        self.requests_per_minute = requests_per_minute
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self.cleanup_interval_seconds = (
            window_seconds if cleanup_interval_seconds is None else cleanup_interval_seconds
        )
        self._clock = clock
        self._requests: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = asyncio.Lock()
        self._last_cleanup = clock()

    @property
    def tracked_keys(self) -> int:
        """Number of client keys currently held in memory."""
        return len(self._requests)

    async def allow(self, key: str) -> bool:
        now = self._clock()
        cutoff = now - self.window_seconds
        async with self._lock:
            timestamps = self._requests.get(key)
            if timestamps is None:
                timestamps = deque()
                self._requests[key] = timestamps
            while timestamps and timestamps[0] < cutoff:
                timestamps.popleft()
            allowed = len(timestamps) < self.requests_per_minute
            if allowed:
                timestamps.append(now)
                # Order keys by their last accepted request so the oldest entry is first.
                self._requests.move_to_end(key)
            self._maintain(now, cutoff)
            return allowed

    def _maintain(self, now: float, cutoff: float) -> None:
        """Evict idle keys and enforce ``max_keys`` without scanning active keys."""
        if now - self._last_cleanup >= self.cleanup_interval_seconds:
            self._last_cleanup = now
            while self._requests:
                _, timestamps = next(iter(self._requests.items()))
                if timestamps and timestamps[-1] >= cutoff:
                    break
                self._requests.popitem(last=False)
        overflow = len(self._requests) - self.max_keys
        for _ in range(max(overflow, 0)):
            self._requests.popitem(last=False)
