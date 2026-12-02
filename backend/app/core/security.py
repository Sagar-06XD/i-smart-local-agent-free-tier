"""
Password hashing, JWT handling and FastAPI auth dependencies.

Secrets are read exclusively from ``app.core.config.settings``. This module
never logs or prints token payloads, keys, or passwords.
"""

from datetime import datetime, timedelta, timezone
import secrets
from typing import Any, Dict, Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.sql_models import RevokedToken, User, get_session

bearer_scheme = HTTPBearer(auto_error=False)

_UNAUTHORIZED = status.HTTP_401_UNAUTHORIZED
_AUTH_HEADER = {"WWW-Authenticate": "Bearer"}

# bcrypt only consumes the first 72 bytes of a password.
_MAX_BCRYPT_BYTES = 72


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_MAX_BCRYPT_BYTES]


def hash_password(password: str) -> str:
    """Return a bcrypt hash suitable for storing in the ``password_hash`` column."""
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Constant-time bcrypt comparison; returns False for malformed hashes."""
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(_password_bytes(plain_password), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: str, extra_claims: Optional[Dict[str, Any]] = None) -> str:
    """Create a short-lived JWT whose subject is the user's UUID string."""
    issued_at = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access",
        # Unique token ID allows explicit revocation on logout.
        "jti": secrets.token_urlsafe(18),
    }
    if extra_claims:
        for key, value in extra_claims.items():
            if key not in payload:
                payload[key] = value
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a bearer token, raising 401 on any problem."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "jti"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=_UNAUTHORIZED,
            detail="Token has expired.",
            headers=_AUTH_HEADER,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers=_AUTH_HEADER,
        ) from exc

    if not payload.get("sub"):
        raise HTTPException(
            status_code=_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers=_AUTH_HEADER,
        )
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers=_AUTH_HEADER,
        )
    return payload


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    """FastAPI dependency resolving ``Authorization: Bearer <jwt>`` to a User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=_UNAUTHORIZED,
            detail="Not authenticated.",
            headers=_AUTH_HEADER,
        )

    payload = decode_access_token(credentials.credentials)
    jti = payload.get("jti")
    if jti and await session.get(RevokedToken, str(jti)) is not None:
        raise HTTPException(
            status_code=_UNAUTHORIZED,
            detail="Token has been revoked.",
            headers=_AUTH_HEADER,
        )
    user = await session.get(User, str(payload["sub"]))
    if user is None:
        raise HTTPException(
            status_code=_UNAUTHORIZED,
            detail="User account no longer exists.",
            headers=_AUTH_HEADER,
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )
    return user


async def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    """FastAPI dependency that additionally requires the ``admin`` role."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )
    return current_user
