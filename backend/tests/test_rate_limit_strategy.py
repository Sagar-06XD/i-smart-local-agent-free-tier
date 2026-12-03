"""
Focused checks for shared-rate-limit configuration and the local fallback.

Run from backend/: .venv/bin/python tests/test_rate_limit_strategy.py
No Redis server is required; the Redis path is validated through config guards.
"""

import asyncio
from pathlib import Path
import sys
from types import SimpleNamespace

from starlette.requests import Request
from starlette.responses import Response

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.core.middleware as middleware_module  # noqa: E402
from app.core.config import settings, validate_production_settings  # noqa: E402
from app.core.middleware import RateLimitMiddleware, _client_ip  # noqa: E402
import app.core.ratelimit as ratelimit_module  # noqa: E402
from app.core.ratelimit import (  # noqa: E402
    InMemoryRateLimiter,
    LazyRateLimiter,
    RateLimitBackendError,
    _build_rate_limiter,
)

checks = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append(bool(condition))
    print("[PASS] " + name if condition else "[FAIL] " + name + ("" if condition else " — " + detail))


def production_settings(**overrides):
    strong = "test-only-" + ("a" * 32)
    values = {
        "is_production": True,
        "jwt_secret_key": strong,
        "allowed_origins": ["https://app.example.invalid"],
        "debug": False,
        "access_token_expire_minutes": 1440,
        "sql_database_url": "postgresql+asyncpg://app:secret@db.example.invalid/appdb",
        "storage_provider": "s3",
        "cloud_storage_enabled": True,
        "supabase_storage_enabled": True,
        "supabase_url": "https://project-ref.supabase.co",
        "supabase_service_role_key": "service-role-" + ("b" * 24),
        "supabase_storage_bucket": "complaint-images",
        "allowed_hosts": ["app.example.invalid"],
        "rate_limit_enabled": True,
        "rate_limit_backend": "redis",
        "redis_url": "redis://127.0.0.1:6379/0",
        "trust_proxy_headers": True,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_memory_limiter() -> None:
    async def run() -> tuple:
        limiter = InMemoryRateLimiter()
        first = await limiter.allow("rl:auth:test", 2)
        second = await limiter.allow("rl:auth:test", 2)
        third = await limiter.allow("rl:auth:test", 2)
        await limiter.close()
        return first, second, third

    results = asyncio.run(run())
    check("in-memory limiter enforces configured limit", results == (True, True, False), results)

    original_capacity = ratelimit_module.MAX_TRACKED_KEYS
    try:
        ratelimit_module.MAX_TRACKED_KEYS = 2

        async def bounded() -> tuple:
            limiter = InMemoryRateLimiter()
            first = await limiter.allow("client-1", 1)
            second = await limiter.allow("client-2", 1)
            overflow = await limiter.allow("client-3", 1)
            return first, second, overflow, len(limiter._hits)

        results = asyncio.run(bounded())
        check(
            "in-memory fallback has a hard key cap and rejects overflow",
            results == (True, True, False, 2),
            results,
        )
    finally:
        ratelimit_module.MAX_TRACKED_KEYS = original_capacity

def test_config_guards() -> None:
    safe = production_settings()
    check("safe production config passes guards", validate_production_settings(safe) == [])

    unsafe = production_settings(
        jwt_secret_key="short",
        allowed_origins=["https://app.example.invalid", "http://insecure.example"],
        debug=True,
        access_token_expire_minutes=9999,
        allowed_hosts=[],
        rate_limit_backend="memory",
        redis_url="",
        trust_proxy_headers=False,
        storage_provider="s3",
        cloud_storage_enabled=False,
        supabase_storage_enabled=False,
    )
    problems = validate_production_settings(unsafe)
    joined = " | ".join(problems)
    expected = (
        "JWT_SECRET_KEY",
        "ALLOWED_ORIGINS",
        "DEBUG",
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "ALLOWED_HOSTS",
        "RATE_LIMIT_BACKEND=memory",
        "REDIS_URL",
        "Supabase Storage is required",
    )
    check(
        "unsafe production config is rejected with all reasons",
        all(label in joined for label in expected),
        joined,
    )

    shared_dev = production_settings(rate_limit_backend="auto", redis_url="")
    problems = validate_production_settings(shared_dev)
    check(
        "production auto backend without REDIS_URL is rejected",
        any("REDIS_URL" in item for item in problems),
        " | ".join(problems),
    )

    backend = production_settings()
    backend.rate_limit_backend = "auto"
    check("production auto backend with REDIS_URL passes", validate_production_settings(backend) == [])

    disabled = production_settings(rate_limit_enabled=False)
    problems = validate_production_settings(disabled)
    check(
        "production rejects disabled rate limiting",
        any("RATE_LIMIT_ENABLED" in item for item in problems),
        " | ".join(problems),
    )


def test_backend_selection() -> None:
    original_backend = settings.rate_limit_backend
    original_url = settings.redis_url
    original_env = settings.app_env
    try:
        settings.rate_limit_backend = "auto"
        settings.redis_url = ""
        settings.app_env = "development"
        selected = _build_rate_limiter()
        check(
            "local auto mode selects in-process limiter",
            isinstance(selected, InMemoryRateLimiter),
            type(selected).__name__,
        )
    finally:
        settings.rate_limit_backend = original_backend
        settings.redis_url = original_url
        settings.app_env = original_env


def test_fallback_on_backend_error() -> None:
    class FailingLimiter:
        async def allow(self, key: str, limit: int) -> bool:
            raise RateLimitBackendError("backend unavailable")

        async def close(self) -> None:
            return None

        async def ping(self) -> bool:
            return False

    async def run() -> tuple:
        original = middleware_module.rate_limiter
        limiter = LazyRateLimiter()
        limiter._implementation = FailingLimiter()
        middleware_module.rate_limiter = limiter
        try:
            middleware = RateLimitMiddleware(app=lambda scope, receive, send: None)
            scope = {
                "type": "http",
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": "/api/auth/login",
                "raw_path": b"/api/auth/login",
                "query_string": b"",
                "headers": [(b"content-type", b"application/json")],
                "client": ("127.0.0.1", 51235),
                "server": ("testserver", 80),
            }
            calls = {"count": 0}

            async def call_next(_request):
                calls["count"] += 1
                return Response("ok")

            response = await middleware.dispatch(Request(scope), call_next)
            return (
                response.status_code,
                calls["count"],
                limiter.backend_mode,
                limiter.fallback_active,
            )
        finally:
            middleware_module.rate_limiter = original

    status, calls, mode, degraded = asyncio.run(run())
    check(
        "Redis failure switches to bounded memory limiting without a service error",
        status == 200 and calls == 1 and mode == "memory_fallback" and degraded,
        "status={} calls={} mode={}".format(status, calls, mode),
    )

    async def ping_fallback() -> tuple:
        limiter = LazyRateLimiter()
        limiter._implementation = FailingLimiter()
        return await limiter.ping(), limiter.backend_mode, limiter.fallback_active

    ping_ready, ping_mode, ping_degraded = asyncio.run(ping_fallback())
    check(
        "readiness remains available and marks Redis fallback as degraded",
        ping_ready and ping_mode == "memory_fallback" and ping_degraded,
        "ready={} mode={}".format(ping_ready, ping_mode),
    )


def test_proxy_ip_handling() -> None:
    scope = {
        "type": "http",
        "client": ("10.0.0.5", 51234),
        "headers": [(b"x-forwarded-for", b"203.0.113.9, 10.0.0.5")],
    }
    request = Request(scope)
    original = settings.trust_proxy_headers
    try:
        settings.trust_proxy_headers = False
        direct = _client_ip(request)
        settings.trust_proxy_headers = True
        proxied = _client_ip(request)
    finally:
        settings.trust_proxy_headers = original
    check(
        "proxy headers ignored unless explicitly trusted",
        direct == "10.0.0.5" and proxied == "203.0.113.9",
        "direct={} proxied={}".format(direct, proxied),
    )


def test_ai_endpoint_buckets() -> None:
    def bucket_for(path: str):
        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "client": ("127.0.0.1", 51236),
            "server": ("testserver", 80),
        }
        return RateLimitMiddleware._bucket(Request(scope))

    expected = ("chat", settings.chat_rate_limit)
    check("classify endpoint uses the chat bucket", bucket_for("/api/ai/classify") == expected)
    check("duplicates endpoint uses the chat bucket", bucket_for("/api/ai/duplicates") == expected)


def main() -> int:
    test_memory_limiter()
    test_config_guards()
    test_backend_selection()
    test_fallback_on_backend_error()
    test_proxy_ip_handling()
    test_ai_endpoint_buckets()
    passed = sum(checks)
    print("{}/{} rate-limit strategy checks passed".format(passed, len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
