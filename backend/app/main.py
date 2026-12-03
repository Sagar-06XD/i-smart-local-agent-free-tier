"""
AI SMART LOCAL AGENT — FastAPI Application Entrypoint.

Startup selects exactly one complaint store (MongoDB when reachable, SQL
otherwise), prepares SQL tables, seeds clearly-labelled demo complaints and
serves validated local uploads at ``/uploads``.

Production concerns (request IDs, access logging, security headers, rate limits,
consistent errors and strict CORS) are installed here without changing any
existing API path or response contract.
"""

from contextlib import asynccontextmanager
import logging
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.core.config import settings, validate_production_settings
from app.core.errors import register_error_handlers
from app.core.middleware import (
    RateLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.ratelimit import check_rate_limit_backend, rate_limiter
from app.db import (
    close_repository,
    complaint_store_name,
    engine,
    init_complaint_repository,
    init_db,
    is_mongo_connected,
    prune_expired_revocations,
)
from app.modules.admin.router import router as admin_router
from app.modules.ai.router import router as ai_router
from app.modules.auth.router import router as auth_router
from app.modules.complaints.router import router as complaints_router
from app.modules.gis.router import router as gis_router
from app.modules.municipal.router import router as municipal_router
from app.modules.municipal.service import (
    close_municipal_adapter,
    get_municipal_status,
    reset_municipal_adapter,
)
from app.modules.storage.router import router as storage_router

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

APP_VERSION = "0.4.0"

# StaticFiles requires the directory to exist at import time.
settings.upload_dir.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Prepare stores on startup and release optional connections on shutdown."""
    problems = validate_production_settings(settings)
    for problem in problems:
        logger.error("production_configuration: %s", problem)
    if settings.is_production and problems:
        raise RuntimeError("Invalid production configuration; review startup logs.")

    reset_municipal_adapter()
    if getattr(settings, "run_migrations_on_startup", False):
        await init_db()
    elif settings.is_production:
        logger.info(
            "Production startup migrations are disabled; "
            "run app.scripts.migrate_db before starting workers."
        )
    try:
        removed = await prune_expired_revocations()
        if removed:
            logger.info("Pruned %s expired token revocations.", removed)
    except Exception as exc:  # pragma: no cover - cleanup must not block startup
        logger.warning("Revocation cleanup skipped (%s).", type(exc).__name__)
    repository = await init_complaint_repository()
    if settings.seed_demo_data:
        try:
            await repository.seed_demo()
        except Exception as exc:
            # Log only the exception class; connection strings may contain secrets.
            logger.warning("Demo data seeding skipped (%s).", type(exc).__name__)
    logger.info(
        "startup complete env=%s store=%s demo_seed=%s",
        settings.app_env,
        complaint_store_name(),
        settings.seed_demo_data,
    )
    try:
        yield
    finally:
        await close_municipal_adapter()
        await rate_limiter.close()
        await close_repository()
        await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=APP_VERSION,
    description=(
        "Backend API for AI SMART LOCAL AGENT (Bhopal Civic Assistance). "
        "All endpoints are JSON except multipart image uploads and `/uploads`."
    ),
    lifespan=lifespan,
    # Never let Starlette render tracebacks to clients; errors use our handlers.
    debug=False,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

# Middleware is applied inner → outer. CORS is registered last so that even
# rate-limit and error responses carry the required cross-origin headers.
if settings.allowed_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_origin_regex=(
        r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$" if settings.allow_localhost_cors else None
    ),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    expose_headers=["X-Request-ID"],
)

register_error_handlers(app)

app.include_router(ai_router)
app.include_router(auth_router)
app.include_router(complaints_router)
app.include_router(gis_router)
app.include_router(municipal_router)
app.include_router(storage_router)
app.include_router(admin_router)

app.mount("/uploads", StaticFiles(directory=str(settings.upload_dir)), name="uploads")


@app.get("/api/health", tags=["Health"])
async def health_check() -> Dict[str, Any]:
    """Safe liveness/status check (never exposes keys, secrets or credentials)."""
    return {
        "status": "ok",
        "version": APP_VERSION,
        "environment": settings.app_env,
        "gemini_configured": settings.has_valid_gemini_key,
        "model": settings.gemini_model,
        "mongo_connected": is_mongo_connected(),
        "complaint_store": complaint_store_name(),
        "default_city": settings.default_city,
        "municipal_integration": get_municipal_status().status,
    }


@app.get("/health", tags=["Health"], include_in_schema=False)
async def health_alias() -> Dict[str, Any]:
    """Unprefixed alias for platform health probes."""
    return await health_check()


@app.get("/health/ready", tags=["Health"], include_in_schema=False)
async def readiness_alias() -> JSONResponse:
    """Unprefixed readiness alias."""
    return await readiness()


@app.get("/api/health/live", tags=["Health"], include_in_schema=False)
async def liveness() -> Dict[str, str]:
    """Kubernetes-style liveness probe; no dependency checks."""
    return {"status": "ok"}


@app.get("/api/health/ready", tags=["Health"])
async def readiness() -> JSONResponse:
    """Readiness probe: verifies SQL and the shared rate-limit backend."""
    database_ready = True
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - only fails on real outages
        database_ready = False
        logger.warning("readiness database check failed (%s).", type(exc).__name__)

    rate_limit_ready = True
    try:
        rate_limit_ready = await check_rate_limit_backend()
    except Exception as exc:  # pragma: no cover - defensive; helper already guards
        rate_limit_ready = False
        logger.warning("readiness rate-limit check failed (%s).", type(exc).__name__)

    ready = database_ready and rate_limit_ready
    rate_limit_mode = rate_limiter.backend_mode
    status = (
        "unavailable"
        if not ready
        else "degraded" if rate_limiter.fallback_active else "ok"
    )
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": status,
            "database": database_ready,
            "rate_limit": rate_limit_ready,
            "rate_limit_mode": rate_limit_mode,
        },
    )
