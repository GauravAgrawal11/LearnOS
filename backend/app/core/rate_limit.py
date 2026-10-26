import math
import threading
import time
from collections import defaultdict, deque

from app.core.config import settings
from app.core.errors import RateLimitExceededError


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def check(
        self,
        key: str = "model_calls",
        max_requests: int | None = None,
        window_seconds: float = 60.0,
    ) -> None:
        limit = max_requests if max_requests is not None else settings.RATE_LIMIT_MODEL_CALLS_PER_MINUTE
        now = time.time()
        cutoff = now - window_seconds

        with self._lock:
            q = self._requests[key]
            # Evict timestamps outside the window
            while q and q[0] <= cutoff:
                q.popleft()

            if len(q) >= limit:
                oldest = q[0]
                retry_after = max(1, math.ceil(oldest + window_seconds - now))
                raise RateLimitExceededError(
                    message=f"Rate limit of {limit} requests per {int(window_seconds)}s exceeded. Try again in {retry_after}s.",
                    retry_after=retry_after,
                    details={"limit": limit, "window_seconds": window_seconds, "current": len(q)},
                )

            q.append(now)

    def reset(self) -> None:
        """Clear all rate limit windows (for testing)."""
        with self._lock:
            self._requests.clear()


rate_limiter = SlidingWindowRateLimiter()


def rate_limit_model_calls() -> None:
    """FastAPI dependency to rate-limit model calls."""
    rate_limiter.check("model_calls")
