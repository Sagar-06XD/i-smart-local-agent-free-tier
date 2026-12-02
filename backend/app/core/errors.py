"""Consistent, non-leaking JSON error responses for the whole API."""

import logging
import re
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

_INTERNAL_MESSAGE = "Internal server error."

_URL_CREDENTIALS = re.compile(r"(?i)(https?://)([^/@\s]+):([^/@\s]+)@")
_BEARER = re.compile(r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]+")
_JWT = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)(?P<key>password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|"
    r"authorization|cookie|session|jwt)"
    r"(?P<sep>[\"']?\s*[:=]\s*)(?P<quote>[\"']?)(?P<value>[^\s,\"'}&]+)"
)
_HIGH_ENTROPY_KEY = re.compile(
    r"\b(?:sk|pk|ghp|gho|github_pat|xox[baprs]|AKIA)[A-Za-z0-9_-]{8,}\b"
)
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")


def redact_sensitive(value: Any) -> str:
    """Remove common secret and PII shapes before writing an exception to logs."""
    text = str(value)
    text = _URL_CREDENTIALS.sub(r"\1[REDACTED]@", text)
    text = _BEARER.sub("Bearer [REDACTED]", text)
    text = _JWT.sub("[REDACTED_JWT]", text)
    text = _SECRET_ASSIGNMENT.sub(
        lambda match: "{}{}{}[REDACTED]{}".format(
            match.group("key"), match.group("sep"), match.group("quote"), match.group("quote")
        ),
        text,
    )
    text = _HIGH_ENTROPY_KEY.sub("[REDACTED_KEY]", text)
    text = _EMAIL.sub("[REDACTED_EMAIL]", text)
    text = _PHONE.sub("[REDACTED_PHONE]", text)
    return text


def _request_id(request: Request) -> Optional[str]:
    return getattr(request.state, "request_id", None)


def _response(request: Request, status_code: int, payload: Dict[str, Any]) -> JSONResponse:
    headers = {}
    request_id = _request_id(request)
    if request_id:
        headers["X-Request-ID"] = request_id
    return JSONResponse(status_code=status_code, content=payload, headers=headers)


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Preserve FastAPI's ``{"detail": ...}`` contract for known HTTP errors."""
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return _response(request, exc.status_code, {"detail": detail})


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Return field-level validation errors without echoing submitted values."""
    errors: List[Dict[str, Any]] = []
    for item in exc.errors():
        location = item.get("loc", ())
        parts = [str(part) for part in location[1:]]
        field = ".".join(parts) if parts else str(location[0]) if location else None
        message = str(item.get("msg", "Invalid value."))
        errors.append({"field": field, "message": message[:300]})
    return _response(
        request,
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        {"detail": "Validation failed.", "errors": errors},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log details server-side; expose only a generic message to clients."""
    request_id = _request_id(request) or "unknown"
    # Never log a raw traceback: frames can contain credentials, tokens or PII.
    logger.error(
        "unhandled_exception request_id=%s type=%s path=%s message=%s",
        request_id,
        type(exc).__name__,
        request.url.path,
        redact_sensitive(exc)[:500],
    )
    return _response(
        request,
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        {
            "detail": _INTERNAL_MESSAGE,
            "errors": [{"field": None, "message": "internal_error"}],
            "request_id": request_id,
        },
    )


def register_error_handlers(app: FastAPI) -> None:
    """Install all error handlers on the application."""
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)  # type: ignore[arg-type]
