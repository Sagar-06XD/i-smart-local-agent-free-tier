"""GeoJSON map endpoints backed by the active complaint repository."""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, status

from app.core.config import settings
from app.core.enums import CATEGORIES, STATUSES
from app.db.repository import complaint_repo
from app.modules.complaints.service import build_filters

router = APIRouter(prefix="/api/gis", tags=["GIS"])


def _validate(value: Optional[str], allowed: List[str], label: str) -> None:
    if value is not None and value not in allowed and not (label == "status" and value == "reported"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid {}. Allowed values: {}.".format(label, ", ".join(allowed)),
        )


@router.get("/complaints")
async def geojson_complaints(
    category: Optional[str] = Query(default=None),
    status_value: Optional[str] = Query(default=None, alias="status"),
    city: Optional[str] = Query(default=None),
    minLng: Optional[float] = Query(default=None),
    minLat: Optional[float] = Query(default=None),
    maxLng: Optional[float] = Query(default=None),
    maxLat: Optional[float] = Query(default=None),
) -> Dict[str, Any]:
    """Return filtered complaints as a GeoJSON FeatureCollection."""
    _validate(category, CATEGORIES, "category")
    _validate(status_value, STATUSES, "status")

    bbox = None
    coordinates = (minLng, minLat, maxLng, maxLat)
    if any(value is not None for value in coordinates):
        if any(value is None for value in coordinates):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="All four bbox parameters (minLng, minLat, maxLng, maxLat) are required.",
            )
        bbox = {
            "minLng": float(minLng),
            "minLat": float(minLat),
            "maxLng": float(maxLng),
            "maxLat": float(maxLat),
        }

    filters = build_filters(
        category=category,
        status=status_value,
        city=city,
        bbox=bbox,
    )
    records = await complaint_repo.list(filters, 0, None)

    features = []
    for record in records:
        try:
            lng, lat = float(record["lng"]), float(record["lat"])
        except (KeyError, TypeError, ValueError):
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lng, lat]},
                "properties": {
                    "id": record.get("id"),
                    "category": record.get("category"),
                    "status": record.get("status"),
                    "priority": record.get("priority"),
                    "title": record.get("title"),
                    "description": record.get("description"),
                    "address": record.get("address"),
                    "is_demo": bool(record.get("is_demo", False)),
                    "city": record.get("city"),
                    "date": str(record.get("created_at") or "")[:10],
                    "images": list(record.get("images") or []),
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


@router.get("/stats")
async def gis_stats() -> Dict[str, Any]:
    """Aggregate map counts by category, status and city."""
    records = await complaint_repo.all()
    by_category = {key: 0 for key in CATEGORIES}
    by_status = {key: 0 for key in STATUSES}
    by_city: Dict[str, int] = {}

    for record in records:
        category = record.get("category")
        status = record.get("status")
        city = record.get("city") or settings.default_city
        if category in by_category:
            by_category[category] += 1
        if status in by_status:
            by_status[status] += 1
        by_city[city] = by_city.get(city, 0) + 1

    return {
        "total": len(records),
        "by_category": by_category,
        "by_status": by_status,
        "city": settings.default_city,
        "by_city": by_city,
        "demo_count": sum(1 for record in records if record.get("is_demo")),
    }
