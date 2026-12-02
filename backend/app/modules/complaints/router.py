"""Citizen-facing complaint endpoints (JSON and multipart)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.core.config import settings
from app.core.enums import CATEGORIES, PRIORITIES, STATUSES
from app.core.security import get_current_user
from app.db.sql_models import User
from app.modules.complaints import service
from app.modules.complaints.schemas import (
    ComplaintCreate,
    ComplaintListOut,
    ComplaintOut,
    TimelineOut,
)
from app.modules.storage.service import save_uploads

router = APIRouter(prefix="/api/complaints", tags=["Complaints"])

_MAX_IMAGES = 4


def _check_choice(value: Optional[str], allowed: List[str], label: str) -> None:
    if value is not None and value not in allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid {}. Allowed values: {}.".format(label, ", ".join(allowed)),
        )


@router.post("", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def create_complaint(
    payload: ComplaintCreate,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Report a civic issue using a JSON body."""
    return await service.create_complaint(payload.model_dump(), current_user)


@router.post("/upload", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def create_complaint_with_images(
    title: str = Form(...),
    description: str = Form(...),
    category: Optional[str] = Form(default=None),
    priority: str = Form(default="medium"),
    lat: float = Form(default=settings.default_lat),
    lng: float = Form(default=settings.default_lng),
    address: Optional[str] = Form(default=None),
    city: str = Form(default=settings.default_city),
    images: List[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Report a civic issue with up to four attached images."""
    _check_choice(category, CATEGORIES, "category")
    _check_choice(priority, PRIORITIES, "priority")
    if not -90 <= lat <= 90 or not -180 <= lng <= 180:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Latitude or longitude is out of range.",
        )
    urls = await save_uploads(images, max_files=_MAX_IMAGES)
    payload = {
        "title": title,
        "description": description,
        "category": category,
        "priority": priority,
        "lat": lat,
        "lng": lng,
        "address": address,
        "city": city or settings.default_city,
        "images": urls,
    }
    return await service.create_complaint(payload, current_user)


@router.get("", response_model=ComplaintListOut)
async def list_complaints(
    category: Optional[str] = Query(default=None),
    status_value: Optional[str] = Query(default=None, alias="status"),
    city: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    """List complaints with optional filters and pagination."""
    _check_choice(category, CATEGORIES, "category")
    if status_value is not None and status_value not in STATUSES + ["reported"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid status. Allowed values: {}.".format(", ".join(STATUSES + ["reported"])),
        )
    return await service.list_complaints(
        category=category, status=status_value, city=city, q=q, skip=skip, limit=limit
    )


# NOTE: /mine must be declared before /{id} so "mine" is never treated as an id.
@router.get("/mine", response_model=ComplaintListOut)
async def list_my_complaints(
    current_user: User = Depends(get_current_user),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    """Return complaints belonging to the authenticated citizen."""
    return await service.mine(current_user.id, skip=skip, limit=limit)


@router.get("/{complaint_id}/timeline", response_model=TimelineOut)
async def complaint_timeline(complaint_id: str) -> dict:
    """Return the chronological status history of one complaint."""
    return {"items": await service.get_timeline(complaint_id)}


@router.get("/{complaint_id}", response_model=ComplaintOut)
async def complaint_detail(complaint_id: str) -> dict:
    """Return full details for one complaint."""
    return await service.get_complaint(complaint_id)
