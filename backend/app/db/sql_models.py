"""
SQLAlchemy 2.0 async models and session helpers.

SQL holds users/auth state and acts as the complaint fallback store when MongoDB
is not reachable. Timestamp columns are stored as ISO-8601 strings so that SQL
rows and MongoDB documents share exactly the same public JSON shape.
"""

from datetime import datetime, timezone
from typing import AsyncGenerator, Optional

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    delete,
)
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.migrations import run_migrations


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


_engine_options = {}
if settings.sql_database_url.startswith("sqlite"):
    _engine_options["connect_args"] = {"check_same_thread": False}
    if ":memory:" in settings.sql_database_url:
        _engine_options["poolclass"] = StaticPool
else:
    # Managed PostgreSQL (including Neon) may close idle connections. A cheap
    # pre-ping replaces dead pooled connections instead of failing the request.
    _engine_options["pool_pre_ping"] = True

engine = create_async_engine(settings.sql_database_url, echo=False, future=True, **_engine_options)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    """Common declarative base for all SQL tables."""


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default=settings.default_city)
    ward: Mapped[str] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="citizen", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_email: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_sms: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ai_assist: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=_utc_now_iso)


class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (
        Index("ix_complaints_created_at", "created_at"),
        Index("ix_complaints_category_status", "category", "status"),
        Index("ix_complaints_municipal_reference_id", "municipal_reference_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="submitted")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False, default=settings.default_city)
    images: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    owner_id: Mapped[str] = mapped_column(String(36), nullable=True, index=True)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    nlp: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    duplicate_of: Mapped[str] = mapped_column(String(64), nullable=True)
    municipal_reference_id: Mapped[str] = mapped_column(String(100), nullable=True)
    municipal_status: Mapped[str] = mapped_column(String(60), nullable=True)
    municipal_department: Mapped[str] = mapped_column(String(120), nullable=True)
    municipal_category: Mapped[str] = mapped_column(String(80), nullable=True)
    municipal_last_synced_at: Mapped[str] = mapped_column(String(32), nullable=True)
    municipal_last_error: Mapped[str] = mapped_column(String(255), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=_utc_now_iso)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=_utc_now_iso)
    timeline: Mapped[list] = mapped_column(JSON, nullable=False, default=list)


class StatusEvent(Base):
    """Optional relational audit trail mirroring complaint timeline entries."""

    __tablename__ = "status_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("complaints.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=True)
    actor: Mapped[str] = mapped_column(String(120), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=_utc_now_iso)


class AuditLog(Base):
    """Optional generic audit log for administrative actions."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=True)
    actor_email: Mapped[str] = mapped_column(String(255), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    target: Mapped[str] = mapped_column(String(120), nullable=True)
    detail: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=_utc_now_iso)


class RevokedToken(Base):
    """JWTs explicitly logged out by a client; checked on every authenticated request."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=True, index=True)
    expires_at: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    revoked_at: Mapped[str] = mapped_column(String(32), nullable=False, default=_utc_now_iso)


async def prune_expired_revocations(session: Optional[AsyncSession] = None) -> int:
    """Remove only revocation rows whose JWT has already expired.

    Expired rows cannot affect authentication, so pruning keeps the table small
    without touching users, complaints, audit logs or active revocations.
    """
    cutoff = _utc_now_iso()
    if session is not None:
        result = await session.execute(
            delete(RevokedToken).where(RevokedToken.expires_at < cutoff)
        )
        await session.commit()
        return int(result.rowcount or 0)
    async with AsyncSessionLocal() as owned_session:
        return await prune_expired_revocations(owned_session)


async def init_db() -> None:
    """Create missing SQL tables, then apply any pending schema migrations."""
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await run_migrations(engine)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a managed async SQL session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
