"""
Complaint repository abstraction.

Exactly one store is active at a time: MongoDB when it is configured and
reachable, otherwise SQL. The module-level ``complaint_repo`` proxy is stable so
that modules importing it always delegate to whichever implementation was
selected during application startup.
"""

from abc import ABC, abstractmethod
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import func, or_, select

from app.core.config import settings
from app.core.enums import expand_status
from app.db.sql_models import AsyncSessionLocal, Complaint, _utc_now_iso
from app.utils.geo import bbox_around, haversine_meters

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Synthetic Bhopal demo data — every item is clearly flagged as demo data.
# Names/locations are invented; no real citizen information is used.
# ---------------------------------------------------------------------------

_DEMO_ROWS = [
    ("DEMO-BPL-101", "potholes", "submitted", "high", "2026-11-24T09:15:00Z", 23.2332, 77.4343,
     "MP Nagar Zone-I", "Deep pothole cluster near MP Nagar Zone-I crossing slowing traffic.", "गड्ढे"),
    ("DEMO-BPL-102", "broken_streetlights", "in_progress", "medium", "2026-11-23T18:40:00Z", 23.2512, 77.4021,
     "VIP Road", "Four LED streetlights flickering along the VIP Road lakeside stretch.", "स्ट्रीटलाइट"),
    ("DEMO-BPL-103", "water_leakage", "submitted", "high", "2026-11-25T07:30:00Z", 23.2167, 77.4348,
     "Arera Colony E-4", "Continuous clean-water pipeline seepage near Arera Colony E-4 corner.", "पानी रिसाव"),
    ("DEMO-BPL-104", "garbage", "resolved", "low", "2026-11-20T11:05:00Z", 23.2468, 77.4195,
     "New Market gate", "Overflowing roadside collection bin cleared near New Market gate.", "कचरा"),
    ("DEMO-BPL-105", "drainage", "in_progress", "urgent", "2026-11-22T16:20:00Z", 23.2689, 77.4074,
     "Hamidia Road", "Blocked stormwater drain causing waterlogging near Hamidia Road.", "जल निकासी"),
    ("DEMO-BPL-106", "potholes", "verified", "medium", "2026-11-21T08:10:00Z", 23.2075, 77.4175,
     "Shahpura Lake avenue", "Uneven road patch and surface wear near Shahpura Lake avenue.", "गड्ढे"),
    ("DEMO-BPL-107", "garbage", "submitted", "medium", "2026-11-26T13:45:00Z", 23.2741, 77.4312,
     "Ashoka Garden", "Uncollected solid waste pile beside Ashoka Garden transit stop.", "कचरा"),
    ("DEMO-BPL-108", "broken_streetlights", "resolved", "low", "2026-11-19T19:00:00Z", 23.2295, 77.3988,
     "TT Nagar Stadium", "Streetlight pole relay repaired near TT Nagar Stadium approach.", "स्ट्रीटलाइट"),
    ("DEMO-BPL-109", "water_leakage", "in_progress", "high", "2026-11-24T10:25:00Z", 23.2574, 77.4562,
     "Govindpura", "Valve joint leakage reported near Govindpura industrial sector road.", "पानी रिसाव"),
    ("DEMO-BPL-110", "drainage", "submitted", "high", "2026-11-27T06:55:00Z", 23.1846, 77.4564,
     "Bagsewania", "Open culvert silt buildup requiring desilting near Bagsewania.", "जल निकासी"),
]


def _demo_complaints() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for index, (cid, category, status, priority, created, lat, lng, area, text, hindi) in enumerate(
        _DEMO_ROWS, start=1
    ):
        records.append(
            {
                "id": cid,
                "title": "Demo: {} near {}".format(category.replace("_", " ").title(), area),
                "description": "Demo sample only - {} ({})".format(text, hindi),
                "category": category,
                "status": status,
                "priority": priority,
                "lat": lat,
                "lng": lng,
                "address": "{} (synthetic demo location), Bhopal".format(area),
                "city": settings.default_city,
                "images": [],
                "owner_id": "demo-reporter-{:02d}".format(index),
                "owner_name": "Demo Reporter {:02d}".format(index),
                "is_demo": True,
                "nlp": {"category": category, "confidence": 0.9, "source": "local_nlp"},
                "duplicate_of": None,
                "created_at": created,
                "updated_at": created,
                "timeline": [
                    {
                        "status": status,
                        "note": "Synthetic demo record seeded for interface demonstration.",
                        "at": created,
                        "by": "System (demo seed)",
                    }
                ],
            }
        )
    return records


_COMPLAINT_DEFAULTS: Dict[str, Any] = {
    "title": "Untitled civic issue",
    "description": "",
    "category": "potholes",
    "status": "submitted",
    "priority": "medium",
    "lat": settings.default_lat,
    "lng": settings.default_lng,
    "address": None,
    "city": settings.default_city,
    "images": [],
    "owner_id": None,
    "owner_name": None,
    "is_demo": False,
    "nlp": {},
    "duplicate_of": None,
    "municipal_reference_id": None,
    "municipal_status": None,
    "municipal_department": None,
    "municipal_category": None,
    "municipal_last_synced_at": None,
    "municipal_last_error": None,
    "timeline": [],
}


def _prepare_complaint(data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a complaint payload for either store, preserving the API shape."""
    record: Dict[str, Any] = {}
    for key, default in _COMPLAINT_DEFAULTS.items():
        value = data.get(key, default)
        if value is None and key in ("images", "nlp", "timeline"):
            value = default
        record[key] = value

    record["id"] = str(data.get("id") or "BPL-" + uuid.uuid4().hex[:16].upper())
    record["images"] = list(record["images"] or [])
    record["timeline"] = list(record["timeline"] or [])
    record["nlp"] = dict(record["nlp"] or {})
    record["is_demo"] = bool(record["is_demo"])
    record["lat"] = float(record["lat"])
    record["lng"] = float(record["lng"])
    now = _utc_now_iso()
    record["created_at"] = data.get("created_at") or now
    record["updated_at"] = data.get("updated_at") or now
    return record


def _normalize_document(document: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a stored row/document into the canonical public JSON shape."""
    result = dict(document)
    result.pop("_id", None)
    result.pop("location", None)
    result["id"] = str(result.get("id") or result.get("_id", ""))
    result["images"] = list(result.get("images") or [])
    result["timeline"] = list(result.get("timeline") or [])
    result["nlp"] = dict(result.get("nlp") or {})
    result["is_demo"] = bool(result.get("is_demo", False))
    result.setdefault("duplicate_of", None)
    result.setdefault("address", None)
    for field in (
        "municipal_reference_id",
        "municipal_status",
        "municipal_department",
        "municipal_category",
        "municipal_last_synced_at",
        "municipal_last_error",
    ):
        result.setdefault(field, None)
    return result


def _is_empty(value: Any) -> bool:
    return value is None or value == "" or value == []


def _apply_filters(rows: List[Dict[str, Any]], filters: Dict[str, Any]) -> List[Dict[str, Any]]:
    """In-memory filter helper used by the generic nearby-complaints search."""
    result = rows
    if filters.get("category"):
        result = [row for row in result if row.get("category") == filters["category"]]
    statuses = expand_status(filters.get("status"))
    if statuses:
        result = [row for row in result if row.get("status") in statuses]
    if filters.get("city"):
        result = [row for row in result if row.get("city") == filters["city"]]
    if filters.get("owner_id"):
        result = [row for row in result if row.get("owner_id") == filters["owner_id"]]
    if filters.get("q"):
        needle = str(filters["q"]).lower()
        result = [
            row
            for row in result
            if any(needle in str(row.get(field) or "").lower() for field in ("title", "description", "address"))
        ]
    if filters.get("bbox"):
        box = filters["bbox"]
        result = [
            row
            for row in result
            if float(box["minLat"]) <= row["lat"] <= float(box["maxLat"])
            and float(box["minLng"]) <= row["lng"] <= float(box["maxLng"])
        ]
    return result


class ComplaintRepository(ABC):
    """Interface implemented by both the SQL and MongoDB stores."""

    store_name = "abstract"

    @abstractmethod
    async def list(
        self, filters: Optional[Dict[str, Any]] = None, skip: int = 0, limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Return complaints matching ``filters``, newest first."""

    @abstractmethod
    async def count(self, filters: Optional[Dict[str, Any]] = None) -> int:
        """Count complaints matching ``filters``."""

    @abstractmethod
    async def get(self, complaint_id: str) -> Optional[Dict[str, Any]]:
        """Fetch one complaint by id, or None."""

    @abstractmethod
    async def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Insert a new complaint document/row."""

    @abstractmethod
    async def update(self, complaint_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Apply a partial patch and return the updated complaint."""

    @abstractmethod
    async def append_timeline(self, complaint_id: str, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Append one status/timeline event."""

    @abstractmethod
    async def seed_demo(self) -> int:
        """Seed synthetic, clearly-labelled demo complaints when the store is empty."""

    async def all(self) -> List[Dict[str, Any]]:
        return await self.list({}, 0, None)

    async def mine(
        self, owner_id: str, skip: int = 0, limit: Optional[int] = None
    ) -> Tuple[List[Dict[str, Any]], int]:
        filters = {"owner_id": owner_id}
        return await self.list(filters, skip, limit), await self.count(filters)

    async def near(
        self, lat: float, lng: float, radius_m: float = 200.0, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Complaints within ``radius_m``, closest first (store-independent)."""
        box = bbox_around(lat, lng, radius_m)
        candidates = await self.list({"bbox": box}, 0, None)
        scored = [
            (haversine_meters(lat, lng, row["lat"], row["lng"]), row)
            for row in candidates
            if row.get("lat") is not None and row.get("lng") is not None
        ]
        scored = [pair for pair in scored if pair[0] <= radius_m]
        scored.sort(key=lambda pair: pair[0])
        return [row for _, row in scored[:limit]]


class SQLComplaintRepository(ComplaintRepository):
    """Complaint store backed by the configured SQL database."""

    store_name = "sql"

    @staticmethod
    def _query(filters: Dict[str, Any]):
        statement = select(Complaint)
        for key, value in (filters or {}).items():
            if _is_empty(value) or key not in ("category", "status", "city", "q", "owner_id", "bbox", "is_demo", "id"):
                continue
            if key == "status":
                statuses = expand_status(value)
                if statuses:
                    statement = statement.where(Complaint.status.in_(statuses))
            elif key == "q":
                needle = "%{}%".format(str(value))
                statement = statement.where(
                    or_(
                        Complaint.title.like(needle),
                        Complaint.description.like(needle),
                        Complaint.address.like(needle),
                    )
                )
            elif key == "bbox":
                box = value
                statement = statement.where(
                    Complaint.lat >= float(box["minLat"]),
                    Complaint.lat <= float(box["maxLat"]),
                    Complaint.lng >= float(box["minLng"]),
                    Complaint.lng <= float(box["maxLng"]),
                )
            else:
                statement = statement.where(getattr(Complaint, key) == value)
        return statement

    @staticmethod
    def _to_dict(row: Complaint) -> Dict[str, Any]:
        return _normalize_document(
            {column.name: getattr(row, column.name) for column in Complaint.__table__.columns}
        )

    async def list(
        self, filters: Optional[Dict[str, Any]] = None, skip: int = 0, limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        statement = self._query(filters or {}).order_by(
            Complaint.created_at.desc(), Complaint.id.desc()
        )
        if skip:
            statement = statement.offset(skip)
        if limit is not None:
            statement = statement.limit(limit)
        async with AsyncSessionLocal() as session:
            result = await session.execute(statement)
            return [self._to_dict(row) for row in result.scalars().all()]

    async def count(self, filters: Optional[Dict[str, Any]] = None) -> int:
        statement = self._query(filters or {}).with_only_columns(func.count(Complaint.id))
        async with AsyncSessionLocal() as session:
            result = await session.execute(statement)
            return int(result.scalar_one())

    async def get(self, complaint_id: str) -> Optional[Dict[str, Any]]:
        async with AsyncSessionLocal() as session:
            row = await session.get(Complaint, str(complaint_id))
            return self._to_dict(row) if row is not None else None

    async def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        record = _prepare_complaint(data)
        async with AsyncSessionLocal() as session:
            row = Complaint(**record)
            session.add(row)
            await session.commit()
            await session.refresh(row)
            return self._to_dict(row)

    async def update(self, complaint_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        async with AsyncSessionLocal() as session:
            row = await session.get(Complaint, str(complaint_id))
            if row is None:
                return None
            for key, value in (patch or {}).items():
                if key in ("id", "created_at", "_id", "location"):
                    continue
                if not hasattr(Complaint, key):
                    continue
                if key in ("images", "timeline"):
                    value = list(value or [])
                elif key == "nlp":
                    value = dict(value or {})
                setattr(row, key, value)
            row.updated_at = _utc_now_iso()
            await session.commit()
            await session.refresh(row)
            return self._to_dict(row)

    async def append_timeline(self, complaint_id: str, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        async with AsyncSessionLocal() as session:
            row = await session.get(Complaint, str(complaint_id))
            if row is None:
                return None
            timeline = list(row.timeline or [])
            timeline.append(dict(event))
            row.timeline = timeline
            row.updated_at = _utc_now_iso()
            await session.commit()
            await session.refresh(row)
            return self._to_dict(row)

    async def seed_demo(self) -> int:
        async with AsyncSessionLocal() as session:
            existing = await session.execute(select(func.count(Complaint.id)))
            if int(existing.scalar_one()) > 0:
                return 0
            for record in _demo_complaints():
                session.add(Complaint(**record))
            await session.commit()
        return len(_DEMO_ROWS)


class MongoComplaintRepository(ComplaintRepository):
    """Complaint store backed by MongoDB (motor) with a 2dsphere index."""

    store_name = "mongodb"

    def __init__(self) -> None:
        from motor.motor_asyncio import AsyncIOMotorClient

        self._client = AsyncIOMotorClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=2000,
            maxPoolSize=10,
        )
        self._collection = self._client[settings.mongodb_db_name]["complaints"]

    async def connect(self) -> None:
        """Verify connectivity and create the geospatial index."""
        await self._client.admin.command("ping")
        await self._collection.create_index([("location", "2dsphere")])

    def close(self) -> None:
        self._client.close()

    @staticmethod
    def _query(filters: Dict[str, Any]) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        for key, value in (filters or {}).items():
            if _is_empty(value):
                continue
            if key == "status":
                statuses = expand_status(value)
                if not statuses:
                    continue
                query["status"] = statuses[0] if len(statuses) == 1 else {"$in": statuses}
            elif key == "q":
                expression = re.compile(re.escape(str(value)), re.IGNORECASE)
                query["$or"] = [
                    {"title": expression},
                    {"description": expression},
                    {"address": expression},
                ]
            elif key == "bbox":
                box = value
                query["lat"] = {"$gte": float(box["minLat"]), "$lte": float(box["maxLat"])}
                query["lng"] = {"$gte": float(box["minLng"]), "$lte": float(box["maxLng"])}
            else:
                query[key] = value
        return query

    @staticmethod
    def _to_dict(document: Dict[str, Any]) -> Dict[str, Any]:
        result = _normalize_document(document)
        result["id"] = str(document.get("_id", result.get("id")))
        return result

    async def list(
        self, filters: Optional[Dict[str, Any]] = None, skip: int = 0, limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        cursor = self._collection.find(self._query(filters or {})).sort("created_at", -1)
        if skip:
            cursor = cursor.skip(skip)
        if limit is not None:
            cursor = cursor.limit(limit)
        documents = await cursor.to_list(length=None)
        return [self._to_dict(document) for document in documents]

    async def count(self, filters: Optional[Dict[str, Any]] = None) -> int:
        return int(await self._collection.count_documents(self._query(filters or {})))

    async def get(self, complaint_id: str) -> Optional[Dict[str, Any]]:
        document = await self._collection.find_one({"_id": str(complaint_id)})
        return self._to_dict(document) if document is not None else None

    async def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        record = _prepare_complaint(data)
        record["_id"] = record["id"]
        record["location"] = {
            "type": "Point",
            "coordinates": [record["lng"], record["lat"]],
        }
        await self._collection.insert_one(record)
        return _normalize_document(record)

    async def update(self, complaint_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        changes = {
            key: value
            for key, value in (patch or {}).items()
            if key not in ("id", "_id", "created_at", "location")
        }
        changes["updated_at"] = _utc_now_iso()
        result = await self._collection.update_one(
            {"_id": str(complaint_id)}, {"$set": changes}
        )
        if result.matched_count == 0:
            return None
        return await self.get(complaint_id)

    async def append_timeline(self, complaint_id: str, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        result = await self._collection.update_one(
            {"_id": str(complaint_id)},
            {"$push": {"timeline": dict(event)}, "$set": {"updated_at": _utc_now_iso()}},
        )
        if result.matched_count == 0:
            return None
        return await self.get(complaint_id)

    async def seed_demo(self) -> int:
        if await self.count({}) > 0:
            return 0
        records = []
        for record in _demo_complaints():
            record["_id"] = record["id"]
            record["location"] = {"type": "Point", "coordinates": [record["lng"], record["lat"]]}
            records.append(record)
        if records:
            await self._collection.insert_many(records)
        return len(records)

    async def near(
        self, lat: float, lng: float, radius_m: float = 200.0, limit: int = 50
    ) -> List[Dict[str, Any]]:
        try:
            cursor = self._collection.find(
                {
                    "location": {
                        "$near": {
                            "$geometry": {"type": "Point", "coordinates": [lng, lat]},
                            "$maxDistance": float(radius_m),
                        }
                    }
                }
            ).limit(limit)
            documents = await cursor.to_list(length=limit)
            return [self._to_dict(document) for document in documents]
        except Exception as exc:  # pragma: no cover - depends on server/index state
            logger.warning("Mongo geospatial query unavailable (%s); using bbox fallback.", type(exc).__name__)
            return await super().near(lat, lng, radius_m, limit)


# ---------------------------------------------------------------------------
# Startup selection. The proxy below is never rebound, so imported references
# keep working when the active implementation changes.
# ---------------------------------------------------------------------------

_active_repo: ComplaintRepository = SQLComplaintRepository()
_mongo_connected = False


class _RepositoryProxy:
    def __getattr__(self, name: str) -> Any:
        return getattr(_active_repo, name)

    def __repr__(self) -> str:
        return "<ComplaintRepositoryProxy store={}>".format(_active_repo.store_name)


complaint_repo = _RepositoryProxy()


async def init_complaint_repository() -> ComplaintRepository:
    """Select the complaint store: MongoDB when reachable, SQL otherwise."""
    global _active_repo, _mongo_connected

    if settings.mongodb_enabled:
        candidate = None
        try:
            candidate = MongoComplaintRepository()
            await candidate.connect()
        except Exception as exc:
            # Only the exception class is logged: connection strings may hold secrets.
            logger.warning(
                "MongoDB unavailable (%s); using SQL complaint store.", type(exc).__name__
            )
            if candidate is not None:
                try:
                    candidate.close()
                except Exception:
                    pass
        else:
            _active_repo = candidate
            _mongo_connected = True
            return _active_repo

    _active_repo = SQLComplaintRepository()
    _mongo_connected = False
    return _active_repo


async def close_repository() -> None:
    """Release the optional MongoDB connection on shutdown."""
    global _mongo_connected
    if _mongo_connected:
        try:
            _active_repo.close()  # type: ignore[attr-defined]
        except Exception as exc:
            logger.warning("MongoDB close failed (%s).", type(exc).__name__)
        _mongo_connected = False


def is_mongo_connected() -> bool:
    return _mongo_connected


def complaint_store_name() -> str:
    return _active_repo.store_name
