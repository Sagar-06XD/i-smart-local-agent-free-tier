"""
Production middleware: request IDs, safe access logs, security headers and
shared rate limits.

Rate limits use the Redis-backed strategy from ``app.core.ratelimit`` when
configured, so limits are enforced across workers and instances. Local
development keeps the dependency-free in-process fallback.
"""

import logging
import time
import uuid
from typing import Optional, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.ratelimit import RateLimitBackendError, rate_limiter

logger = logging.getLogger("smartagent.access")


def _client_ip(request: Request) -> str:
    """Return the rate-limit client key.

    Proxy headers are used only when explicitly enabled by TRUST_PROXY_HEADERS;
    otherwise the direct peer address is used so headers cannot be spoofed.
    """
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            candidate = forwarded.split(",")[0].strip()
            if candidate:
                return candidate
        real_ip = request.headers.get("x-real-ip", "").strip()
        if real_ip:
            return real_ip
    return request.client.host if request.client else "unknown"


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach a request ID, log access lines without query strings or headers."""

    async def dispatch(self, request: Request, call_next):
        request_id = uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        elapsed_ms = int((time.monotonic() - started) * 1000)
        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%s client=%s",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            _client_ip(request),
        )
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Set conservative response headers without breaking local static uploads."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
        if settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window limits for auth, chat and upload endpoints."""

    @staticmethod
    def _bucket(request: Request) -> Optional[Tuple[str, int]]:
        path = request.url.path
        method = request.method.upper()
        content_type = request.headers.get("content-type", "").lower()

        if path.startswith("/api/auth/") and method in ("POST", "PATCH"):
            return ("auth", settings.auth_rate_limit)
        if path in ("/api/chat", "/api/ai/chat", "/api/ai/classify", "/api/ai/duplicates") and method == "POST":
            return ("chat", settings.chat_rate_limit)
        if method == "POST" and (
            "multipart/form-data" in content_type or path.startswith("/api/storage/")
        ):
            return ("upload", settings.upload_rate_limit)
        return None

    async def dispatch(self, request: Request, call_next):
        bucket = self._bucket(request)
        if settings.rate_limit_enabled and bucket is not None:
            name, limit = bucket
            key = "rl:{}:{}".format(name, _client_ip(request))
            try:
                allowed = await rate_limiter.allow(key, limit)
            except RateLimitBackendError:
                logger.error("rate_limit_backend_unavailable bucket=%s", name)
                return JSONResponse(
                    status_code=503,
                    content={
                        "detail": "Rate limit service is temporarily unavailable.",
                        "errors": [{"field": None, "message": "rate_limit_unavailable"}],
                    },
                    headers={"Retry-After": "60", "X-RateLimit-Limit": str(limit)},
                )
            if not allowed:
                logger.warning("rate_limit_exceeded bucket=%s path=%s", name, request.url.path)
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Too many requests. Please try again shortly.",
                        "errors": [{"field": None, "message": "rate_limited"}],
                    },
                    headers={"Retry-After": "60", "X-RateLimit-Limit": str(limit)},
                )
        return await call_next(request)
