"""Complaint business logic shared by the citizen, GIS and admin routers."""

from datetime import datetime, timezone
import secrets
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.enums import CATEGORIES
from app.db.repository import complaint_repo
from app.db.sql_models import User
from app.modules.ai.local_nlp import classify, find_duplicates


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


async def generate_tracking_id() -> str:
    """Generate a collision-checked ``BPL-YYYYMMDD-XXXXXX`` tracking id."""
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    candidate = ""
    for _ in range(5):
        candidate = "BPL-{}-{}".format(day, secrets.token_hex(3).upper())
        if await complaint_repo.get(candidate) is None:
            return candidate
    return candidate


async def create_complaint(
    payload: Dict[str, Any],
    owner: User,
    images: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Classify, de-duplicate and persist a newly reported complaint."""
    title = str(payload.get("title") or "").strip()
    description = str(payload.get("description") or "").strip()
    classification = classify("{} {}".format(title, description))

    suggested = str(classification["category"])
    requested = payload.get("category")
    category = requested if requested in CATEGORIES else (
        suggested if suggested in CATEGORIES else "potholes"
    )

    lat = float(payload.get("lat", settings.default_lat))
    lng = float(payload.get("lng", settings.default_lng))
    nearby = await complaint_repo.near(lat, lng, radius_m=200.0, limit=50)
    duplicates = find_duplicates(title, description, lat, lng, nearby, radius_m=200.0, top_k=1)

    record: Dict[str, Any] = {
        "id": await generate_tracking_id(),
        "title": title,
        "description": description,
        "category": category,
        "status": "submitted",
        "priority": payload.get("priority") or "medium",
        "lat": lat,
        "lng": lng,
        "address": payload.get("address"),
        "city": payload.get("city") or settings.default_city,
        "images": list(images if images is not None else (payload.get("images") or [])),
        "owner_id": owner.id,
        "owner_name": owner.full_name,
        "is_demo": False,
        "nlp": classification,
        "duplicate_of": duplicates[0]["id"] if duplicates else None,
        "timeline": [
            {
                "status": "submitted",
                "note": "Complaint submitted by citizen.",
                "at": _now_iso(),
                "by": owner.full_name,
            }
        ],
    }
    return await complaint_repo.create(record)


def build_filters(
    category: Optional[str] = None,
    status: Optional[str] = None,
    city: Optional[str] = None,
    q: Optional[str] = None,
    bbox: Optional[Dict[str, float]] = None,
    owner_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Translate public query parameters into repository filters."""
    filters: Dict[str, Any] = {}
    if category:
        filters["category"] = category
    if status:
        filters["status"] = status
    if city:
        filters["city"] = city
    if q:
        filters["q"] = q
    if bbox:
        filters["bbox"] = bbox
    if owner_id:
        filters["owner_id"] = owner_id
    return filters


async def list_complaints(
    category: Optional[str] = None,
    status: Optional[str] = None,
    city: Optional[str] = None,
    q: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> Dict[str, Any]:
    filters = build_filters(category=category, status=status, city=city, q=q)
    items = await complaint_repo.list(filters, skip=skip, limit=limit)
    total = await complaint_repo.count(filters)
    return {"items": items, "total": total}


async def get_complaint(complaint_id: str) -> Dict[str, Any]:
    complaint = await complaint_repo.get(complaint_id)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found."
        )
    return complaint


async def get_timeline(complaint_id: str) -> List[Dict[str, Any]]:
    complaint = await get_complaint(complaint_id)
    return list(complaint.get("timeline") or [])


async def mine(owner_id: str, skip: int = 0, limit: int = 50) -> Dict[str, Any]:
    items, total = await complaint_repo.mine(owner_id, skip=skip, limit=limit)
    return {"items": items, "total": total}


def _admin_identity(admin: User) -> str:
    return "{} ({})".format(admin.full_name, admin.email)


async def apply_admin_change(
    complaint_id: str,
    patch: Dict[str, Any],
    admin: User,
    note: Optional[str] = None,
) -> Dict[str, Any]:
    """Apply an admin patch and record an attributed timeline event."""
    existing = await get_complaint(complaint_id)
    updated = await complaint_repo.update(complaint_id, patch)
    if updated is None:  # pragma: no cover - get_complaint already checked
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")

    event = {
        "status": patch.get("status", existing.get("status", "submitted")),
        "note": note or "Administrative update: {}.".format(
            ", ".join("{}={}".format(key, value) for key, value in patch.items())
        ),
        "at": _now_iso(),
        "by": _admin_identity(admin),
    }
    result = await complaint_repo.append_timeline(complaint_id, event)
    return result or updated


async def verify_complaint(complaint_id: str, admin: User) -> Dict[str, Any]:
    """Mark a complaint as verified with an attributed timeline event."""
    await get_complaint(complaint_id)
    updated = await complaint_repo.update(complaint_id, {"status": "verified"})
    event = {
        "status": "verified",
        "note": "Complaint verified by administrator.",
        "at": _now_iso(),
        "by": _admin_identity(admin),
    }
    result = await complaint_repo.append_timeline(complaint_id, event)
    return result or updated  # type: ignore[return-value]
