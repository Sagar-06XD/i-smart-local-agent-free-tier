"""Additive municipal integration routes.

Read-only status/category routes are public and contain no secrets. Submission
and synchronisation routes require an admin and remain blocked until an
official adapter is configured and municipal authorization is confirmed.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_admin
from app.db.sql_models import User, get_session
from app.modules.municipal.catalog import municipal_categories
from app.modules.municipal.schemas import (
    MunicipalCategoryListOut,
    MunicipalStatusOut,
    MunicipalSubmitOut,
    MunicipalSyncOut,
)
from app.modules.municipal.service import (
    get_municipal_status,
    submit_to_municipality,
    sync_municipal_status,
)

router = APIRouter(prefix="/api/municipal", tags=["Municipal Integration"])


def _admin_identity(admin: User) -> str:
    return "{} ({})".format(admin.full_name, admin.email)


@router.get("/status", response_model=MunicipalStatusOut)
async def municipal_status() -> MunicipalStatusOut:
    """Return the integration indicator (local only / awaiting / connected)."""
    return get_municipal_status()


@router.get("/categories", response_model=MunicipalCategoryListOut)
async def municipal_category_catalogue() -> MunicipalCategoryListOut:
    """Return the six supported categories and internal department routes."""
    items = municipal_categories()
    return MunicipalCategoryListOut(items=items, total=len(items))  # type: ignore[arg-type]


@router.post(
    "/complaints/{complaint_id}/submit",
    response_model=MunicipalSubmitOut,
)
async def submit_complaint_to_municipality(
    complaint_id: str,
    admin: User = Depends(get_current_admin),
    _session: AsyncSession = Depends(get_session),
) -> MunicipalSubmitOut:
    """Submit one complaint through the configured official adapter."""
    return await submit_to_municipality(complaint_id, _admin_identity(admin))


@router.post(
    "/complaints/{complaint_id}/sync",
    response_model=MunicipalSyncOut,
)
async def synchronise_municipal_status(
    complaint_id: str,
    admin: User = Depends(get_current_admin),
    _session: AsyncSession = Depends(get_session),
) -> MunicipalSyncOut:
    """Synchronise a known municipal reference status into local tracking."""
    return await sync_municipal_status(complaint_id, _admin_identity(admin))
