"""Administrator endpoints for oversight, complaint moderation and user roles."""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.core.config import settings
from app.core.enums import CATEGORIES, PRIORITIES, STATUSES
from app.core.security import get_current_admin
from app.db.repository import complaint_repo
from app.db.sql_models import AsyncSessionLocal, AuditLog, User
from app.modules.auth.schemas import UserOut, user_to_dict
from app.modules.complaints.schemas import (
    ComplaintListOut,
    ComplaintOut,
    PriorityUpdate,
    StatusUpdate,
)
from app.modules.complaints.service import (
    apply_admin_change,
    list_complaints,
    verify_complaint as service_verify_complaint,
)

router = APIRouter(prefix="/api/admin", tags=["Admin"])
logger = logging.getLogger(__name__)


class RoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["citizen", "admin"]


class ActiveUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool


class UserListOut(BaseModel):
    items: List[UserOut]
    total: int


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _validate(value: Optional[str], allowed: List[str], label: str) -> None:
    if value is not None and value not in allowed and not (label == "status" and value == "reported"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid {}. Allowed values: {}.".format(label, ", ".join(allowed)),
        )


async def _audit(admin: User, action: str, target: str, detail: Dict[str, Any]) -> None:
    """Append an administrative audit entry; never records credentials or tokens."""
    try:
        async with AsyncSessionLocal() as session:
            session.add(
                AuditLog(
                    actor_id=admin.id,
                    actor_email=admin.email,
                    action=action,
                    target=str(target),
                    detail=detail,
                    created_at=_now_iso(),
                )
            )
            await session.commit()
    except Exception:  # pragma: no cover - auditing must not break the main operation
        logger.warning("Audit log write failed for action %s", action, exc_info=False)


@router.get("/stats")
async def admin_stats(admin: User = Depends(get_current_admin)) -> Dict[str, Any]:
    """Platform-wide counts across the active complaint store."""
    records = await complaint_repo.all()
    by_category = {key: 0 for key in CATEGORIES}
    by_status = {key: 0 for key in STATUSES}
    by_priority = {key: 0 for key in PRIORITIES}
    by_city: Dict[str, int] = {}
    for record in records:
        if record.get("category") in by_category:
            by_category[record["category"]] += 1
        if record.get("status") in by_status:
            by_status[record["status"]] += 1
        if record.get("priority") in by_priority:
            by_priority[record["priority"]] += 1
        city = record.get("city") or settings.default_city
        by_city[city] = by_city.get(city, 0) + 1

    resolved = by_status.get("resolved", 0)
    rejected = by_status.get("rejected", 0)
    recent = records[:10]

    return {
        "total": len(records),
        "by_category": by_category,
        "by_status": by_status,
        "by_priority": by_priority,
        "by_city": by_city,
        "pending": max(0, len(records) - resolved - rejected),
        "resolved": resolved,
        "rejected": rejected,
        "recent_complaints": [
            {
                "id": item.get("id"),
                "title": item.get("title"),
                "category": item.get("category"),
                "status": item.get("status"),
                "priority": item.get("priority"),
                "city": item.get("city"),
                "created_at": item.get("created_at"),
                "is_demo": bool(item.get("is_demo")),
            }
            for item in recent
        ],
        "demo_count": sum(1 for record in records if record.get("is_demo")),
        "real_count": sum(1 for record in records if not record.get("is_demo")),
        "store": complaint_repo.store_name,
    }


@router.get("/recent", response_model=ComplaintListOut)
async def recent_complaints(
    admin: User = Depends(get_current_admin),
    limit: int = Query(default=10, ge=1, le=50),
) -> dict:
    """Return the most recent complaints for an operations feed."""
    records = await complaint_repo.list({}, 0, limit)
    return {"items": records, "total": await complaint_repo.count({})}


@router.get("/complaints", response_model=ComplaintListOut)
async def admin_complaints(
    admin: User = Depends(get_current_admin),
    category: Optional[str] = Query(default=None),
    status_value: Optional[str] = Query(default=None, alias="status"),
    city: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    """List every complaint, including synthetic demo records."""
    _validate(category, CATEGORIES, "category")
    _validate(status_value, STATUSES, "status")
    return await list_complaints(
        category=category, status=status_value, city=city, q=q, skip=skip, limit=limit
    )


@router.post("/complaints/{complaint_id}/verify", response_model=ComplaintOut)
async def verify_complaint(
    complaint_id: str,
    admin: User = Depends(get_current_admin),
) -> dict:
    """Verify a complaint and append an attributed timeline event."""
    result = await service_verify_complaint(complaint_id, admin)
    await _audit(admin, "complaint.verify", complaint_id, {"status": "verified"})
    return result


@router.patch("/complaints/{complaint_id}/status", response_model=ComplaintOut)
async def update_status(
    complaint_id: str,
    payload: StatusUpdate,
    admin: User = Depends(get_current_admin),
) -> dict:
    """Change a complaint's status and record the reason."""
    result = await apply_admin_change(
        complaint_id,
        {"status": payload.status},
        admin,
        note=payload.note,
    )
    await _audit(admin, "complaint.status", complaint_id, {"status": payload.status})
    return result


@router.patch("/complaints/{complaint_id}/priority", response_model=ComplaintOut)
async def update_priority(
    complaint_id: str,
    payload: PriorityUpdate,
    admin: User = Depends(get_current_admin),
) -> dict:
    """Change a complaint's priority and record an attributed timeline event."""
    if payload.priority not in PRIORITIES:  # pragma: no cover - Pydantic validates
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid priority."
        )
    result = await apply_admin_change(
        complaint_id,
        {"priority": payload.priority},
        admin,
        note="Priority changed to {}.".format(payload.priority),
    )
    await _audit(admin, "complaint.priority", complaint_id, {"priority": payload.priority})
    return result


@router.get("/users", response_model=UserListOut)
async def list_users(
    admin: User = Depends(get_current_admin),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    q: Optional[str] = Query(default=None, max_length=120),
) -> dict:
    """List registered users. Password hashes are never selected or returned."""
    # Treat LIKE wildcards in user input as literal characters, not patterns.
    needle = (q or "").replace("\\", "").replace("%", "").replace("_", "").strip()
    pattern = "%{}%".format(needle) if needle else None
    async with AsyncSessionLocal() as session:
        statement = select(User)
        if pattern:
            statement = statement.where(User.email.like(pattern))
        total = int(
            (
                await session.execute(
                    select(func.count(User.id)).where(
                        User.email.like(pattern) if pattern else True
                    )
                )
            ).scalar_one()
        )
        rows = (
            await session.execute(statement.order_by(User.created_at.desc()).offset(skip).limit(limit))
        ).scalars().all()
        return {
            "items": [UserOut(**user_to_dict(row)) for row in rows],
            "total": total,
        }


@router.patch("/users/{user_id}/role", response_model=UserOut)
async def update_user_role(
    user_id: str,
    payload: RoleUpdate,
    admin: User = Depends(get_current_admin),
) -> UserOut:
    """Promote or demote a user. Self-demotion is refused to protect access."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot change their own role.",
        )
    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
            )
        user.role = payload.role
        await session.commit()
        await session.refresh(user)
        result = UserOut(**user_to_dict(user))
    await _audit(admin, "user.role", user_id, {"role": payload.role})
    return result


@router.patch("/users/{user_id}/active", response_model=UserOut)
async def update_user_active(
    user_id: str,
    payload: ActiveUpdate,
    admin: User = Depends(get_current_admin),
) -> UserOut:
    """Enable or disable an account. Self-deactivation is refused."""
    if user_id == admin.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )
    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
            )
        user.is_active = payload.is_active
        await session.commit()
        await session.refresh(user)
        result = UserOut(**user_to_dict(user))
    await _audit(admin, "user.active", user_id, {"is_active": payload.is_active})
    return result
