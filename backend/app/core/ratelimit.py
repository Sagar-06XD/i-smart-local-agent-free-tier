"""
Rate-limiting backends for AI SMART LOCAL AGENT.

Local development uses a dependency-free in-process sliding window. Production
uses a Redis sorted-set sliding window so the same limit is enforced across
workers and instances. Redis access is imported lazily so local installs remain
fully functional without the optional package.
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
    """Single-process limiter for local development only."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    async def allow(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and now - hits[0] >= WINDOW_SECONDS:
            hits.popleft()
        # Opportunistically prune idle client keys so long-running processes do
        # not grow their hit map without bound.
        if len(self._hits) > 2048:
            for idle_key in list(self._hits):
                if idle_key == key:
                    continue
                idle_hits = self._hits[idle_key]
                while idle_hits and now - idle_hits[0] >= WINDOW_SECONDS:
                    idle_hits.popleft()
                if not idle_hits:
                    self._hits.pop(idle_key, None)
        if len(hits) >= limit:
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
                # Fail closed in production rather than silently dropping limits.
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

    def _get(self) -> RateLimiter:
        if self._implementation is None:
            self._implementation = _build_rate_limiter()
        return self._implementation

    async def allow(self, key: str, limit: int) -> bool:
        return await self._get().allow(key, limit)

    async def close(self) -> None:
        if self._implementation is not None:
            await self._implementation.close()

    async def ping(self) -> bool:
        try:
            return await self._get().ping()
        except RateLimitBackendError as exc:
            logger.error("rate_limit_backend_ping_failed error=%s", type(exc).__name__)
            return False


rate_limiter: RateLimiter = LazyRateLimiter()


async def check_rate_limit_backend() -> bool:
    """Check limiter readiness without exposing connection details or URLs."""
    try:
        return bool(await rate_limiter.ping())
    except Exception as exc:
        logger.error("rate_limit_backend_check_failed error=%s", type(exc).__name__)
        return False
