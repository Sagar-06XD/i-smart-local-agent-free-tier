"""Authentication routes: register, login, profile, logout."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    bearer_scheme,
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.sql_models import RevokedToken, User, get_session
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserOut,
    user_to_dict,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])

_INVALID_CREDENTIALS = "Incorrect email or password."


def role_for_registration(email: str, runtime_settings=settings) -> str:
    """Return the role granted by public registration.

    ADMIN_EMAILS is a local bootstrap convenience only. In production, public
    registration always creates a citizen; administrators are provisioned with
    the create_admin CLI so email ownership is not assumed.
    """
    if not runtime_settings.is_production and email in runtime_settings.admin_emails:
        return "admin"
    return "citizen"


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_session),
) -> AuthResponse:
    """Register a citizen; local bootstrap admins are allowed only outside production."""
    email = payload.email.strip().lower()
    existing = await session.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists.",
        )

    role = role_for_registration(email)
    user = User(
        id=str(uuid.uuid4()),
        email=email,
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        city=(payload.city or settings.default_city).strip() or settings.default_city,
        ward=payload.ward,
        password_hash=hash_password(payload.password),
        role=role,
        is_active=True,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    return AuthResponse(
        access_token=create_access_token(user.id),
        token_type="bearer",
        user=UserOut(**user_to_dict(user)),
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_session),
) -> AuthResponse:
    """Exchange email/password for a bearer token."""
    email = payload.email.strip().lower()
    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=_INVALID_CREDENTIALS,
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    return AuthResponse(
        access_token=create_access_token(user.id),
        token_type="bearer",
        user=UserOut(**user_to_dict(user)),
    )


@router.get("/me", response_model=UserOut)
async def read_profile(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's public profile."""
    return UserOut(**user_to_dict(current_user))


@router.patch("/me", response_model=UserOut)
async def update_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    """Update profile fields and notification preferences."""
    # Re-load the row in this request's session; it belongs to the auth session.
    user = await session.get(User, current_user.id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists.",
        )

    updates = payload.model_dump(exclude_unset=True)
    column_map = {
        "full_name": "full_name",
        "phone": "phone",
        "ward": "ward",
        "notify_email": "notify_email",
        "notify_sms": "notify_sms",
        "ai_assist": "ai_assist",
    }
    for key, value in updates.items():
        column = column_map.get(key)
        if column is None:
            continue
        if key in ("phone", "ward") and (value is None or str(value).strip() == ""):
            value = None
        if key == "full_name" and value is not None:
            value = str(value).strip()
        setattr(user, column, value)

    await session.commit()
    await session.refresh(user)
    return UserOut(**user_to_dict(user))


@router.post("/logout")
async def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Revoke the presented JWT server-side; clients also discard their copy."""
    if credentials is not None and credentials.scheme.lower() == "bearer":
        try:
            payload = decode_access_token(credentials.credentials)
            jti = payload.get("jti")
            if jti and await session.get(RevokedToken, str(jti)) is None:
                expires = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
                session.add(
                    RevokedToken(
                        jti=str(jti),
                        user_id=str(payload.get("sub")) if payload.get("sub") else None,
                        expires_at=expires.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                        revoked_at=datetime.now(timezone.utc)
                        .replace(microsecond=0)
                        .isoformat()
                        .replace("+00:00", "Z"),
                    )
                )
                await session.commit()
        except HTTPException:
            # An invalid/expired token is already unusable; still acknowledge logout.
            pass
    return {"message": "Logged out. Please discard the token on this device."}
