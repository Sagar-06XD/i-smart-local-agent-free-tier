"""Pydantic v2 schemas for registration, login and profile updates."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings
from app.db.sql_models import User

# email-validator is not installed, so use a pragmatic RFC-like pattern instead.
EMAIL_PATTERN = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32, pattern=r"^[0-9+\-\s()]{7,20}$")
    city: str = Field(default=settings.default_city, min_length=1, max_length=120)
    ward: Optional[str] = Field(default=None, max_length=120)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        """Reject passwords bcrypt cannot distinguish beyond its 72-byte limit."""
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class UpdateProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32, pattern=r"^[0-9+\-\s()]{7,20}$")
    ward: Optional[str] = Field(default=None, max_length=120)
    notify_email: Optional[bool] = None
    notify_sms: Optional[bool] = None
    ai_assist: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    phone: Optional[str] = None
    city: str
    ward: Optional[str] = None
    role: str
    is_active: bool
    created_at: str
    prefs: Dict[str, bool] = Field(default_factory=dict)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def user_to_dict(user: User) -> Dict[str, Any]:
    """Serialize a User row, deliberately omitting ``password_hash``."""
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "city": user.city,
        "ward": user.ward,
        "role": user.role,
        "is_active": bool(user.is_active),
        "created_at": user.created_at,
        "prefs": {
            "notify_email": bool(user.notify_email),
            "notify_sms": bool(user.notify_sms),
            "ai_assist": bool(user.ai_assist),
        },
    }
