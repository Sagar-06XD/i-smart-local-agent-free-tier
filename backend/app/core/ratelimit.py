"""
Rate-limiting backends for AI SMART LOCAL AGENT.

Production uses a Redis sorted-set sliding window so the same limit is enforced
across workers and instances. If Redis becomes unavailable, a bounded in-process
sliding window preserves request limits for the lifetime of that process.
Redis access is imported lazily so local installs remain functional without
the optional package.
"""

from __future__ import annotations

from collections import defaultdict, deque
import logging
import time
import uuid
from typing import Deque, Dict, Optional, Protocol

from app.core.config import settings

logger = logging.getLogger("smartagent.ratelimit")

WINDOW_SECONDS = 60.0
MAX_TRACKED_KEYS = 4096
MAX_REQUESTS_PER_KEY = 100


class RateLimitBackendError(RuntimeError):
    """Raised when a required shared rate-limit backend is unavailable."""


class RateLimiter(Protocol):
    """Minimal async interface used by the rate-limit middleware."""

    async def allow(self, key: str, limit: int) -> bool:
        ...

    async def close(self) -> None:
        ...

    async def ping(self) -> bool:
        """Return True when this backend can serve rate-limit checks."""
        ...


class InMemoryRateLimiter:
    """Single-process limiter with bounded keys and request history."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def _prune_expired(self, now: float) -> None:
        for key, hits in list(self._hits.items()):
            while hits and now - hits[0] >= WINDOW_SECONDS:
                hits.popleft()
            if not hits:
                self._hits.pop(key, None)

    async def allow(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        hits = self._hits.get(key)
        if hits is None:
            if len(self._hits) >= MAX_TRACKED_KEYS:
                self._prune_expired(now)
            if len(self._hits) >= MAX_TRACKED_KEYS:
                return False
            hits = self._hits[key]
        while hits and now - hits[0] >= WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= min(limit, MAX_REQUESTS_PER_KEY):
            return False
        hits.append(now)
        return True

    async def close(self) -> None:
        self._hits.clear()

    async def ping(self) -> bool:
        return True


_REDIS_SLIDING_WINDOW = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
if redis.call('ZCARD', key) >= limit then
  redis.call('EXPIRE', key, window)
  return 0
end
redis.call('ZADD', key, now, member)
redis.call('EXPIRE', key, window)
return 1
"""


class RedisRateLimiter:
    """Atomic shared limiter; safe for multiple uvicorn workers/instances."""

    def __init__(self, url: str) -> None:
        try:
            import redis.asyncio as aioredis
        except ImportError as exc:  # pragma: no cover - depends on deployment deps
            raise RateLimitBackendError(
                "The redis package is required for shared rate limiting"
            ) from exc
        # Credentials stay inside the client configuration; never logged.
        self._client = aioredis.from_url(url, decode_responses=True)
        self._script = self._client.register_script(_REDIS_SLIDING_WINDOW)

    async def allow(self, key: str, limit: int) -> bool:
        now = time.time()
        member = "{:.6f}:{}".format(now, uuid.uuid4().hex[:12])
        try:
            result = await self._script(
                keys=[key], args=[now, WINDOW_SECONDS, limit, member]
            )
        except Exception as exc:
            # Log only the exception type: connection errors may include DSNs.
            logger.error("rate_limit_backend_error backend=redis error=%s", type(exc).__name__)
            if settings.is_production:
                raise RateLimitBackendError("Shared rate-limit backend unavailable") from exc
            return True
        return int(result) == 1

    async def ping(self) -> bool:
        try:
            await self._client.ping()
            return True
        except Exception as exc:
            # Log only the exception type: connection errors may include DSNs.
            logger.error("rate_limit_backend_ping_failed backend=redis error=%s", type(exc).__name__)
            return False

    async def close(self) -> None:
        try:
            await self._client.aclose()
        except Exception as exc:  # pragma: no cover - best-effort shutdown
            logger.warning("rate_limit_close_failed error=%s", type(exc).__name__)


def _build_rate_limiter() -> RateLimiter:
    """Select the configured backend without exposing connection details."""
    backend = settings.rate_limit_backend
    if backend == "memory":
        return InMemoryRateLimiter()

    use_redis = backend == "redis" or (backend == "auto" and bool(settings.redis_url))
    if not use_redis:
        return InMemoryRateLimiter()

    if not settings.redis_url:
        if settings.is_production or backend == "redis":
            raise RateLimitBackendError("REDIS_URL is required for the redis rate limiter")
        logger.warning("rate_limit_backend=redis without REDIS_URL; using memory limiter")
        return InMemoryRateLimiter()

    try:
        return RedisRateLimiter(settings.redis_url)
    except Exception as exc:
        if settings.is_production or backend == "redis":
            if isinstance(exc, RateLimitBackendError):
                raise
            raise RateLimitBackendError("Could not initialise the redis rate limiter") from exc
        logger.warning("Redis rate limiter unavailable; using memory limiter")
        return InMemoryRateLimiter()


class LazyRateLimiter:
    """Defer backend selection until first use so startup guards can log first."""

    def __init__(self) -> None:
        self._implementation: Optional[RateLimiter] = None
        self._fallback_active = False

    def _get(self) -> RateLimiter:
        if self._implementation is None:
            self._implementation = _build_rate_limiter()
        return self._implementation

    @property
    def backend_mode(self) -> str:
        if self._fallback_active:
            return "memory_fallback"
        if isinstance(self._implementation, RedisRateLimiter):
            return "redis"
        if isinstance(self._implementation, InMemoryRateLimiter):
            return "memory"
        return "uninitialized"

    @property
    def fallback_active(self) -> bool:
        return self._fallback_active

    async def _activate_memory_fallback(self, reason: str) -> None:
        if self._fallback_active:
            return
        previous = self._implementation
        self._implementation = InMemoryRateLimiter()
        self._fallback_active = True
        logger.warning("rate_limit_degraded backend=memory reason=%s", reason)
        if previous is not None:
            await previous.close()

    async def allow(self, key: str, limit: int) -> bool:
        try:
            return await self._get().allow(key, limit)
        except RateLimitBackendError as exc:
            await self._activate_memory_fallback(type(exc).__name__)
            return await self._get().allow(key, limit)

    async def close(self) -> None:
        if self._implementation is not None:
            await self._implementation.close()

    async def ping(self) -> bool:
        try:
            implementation = self._get()
            if await implementation.ping():
                return True
            await self._activate_memory_fallback("BackendUnavailable")
            return True
        except RateLimitBackendError as exc:
            await self._activate_memory_fallback(type(exc).__name__)
            return True


rate_limiter = LazyRateLimiter()


async def check_rate_limit_backend() -> bool:
    """Check limiter readiness without exposing connection details or URLs."""
    try:
        return bool(await rate_limiter.ping())
    except Exception as exc:
        logger.error("rate_limit_backend_check_failed error=%s", type(exc).__name__)
        return False
