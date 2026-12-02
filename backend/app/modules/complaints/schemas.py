"""Request/response schemas for citizen complaint reporting."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings

CategoryLiteral = Literal[
    "potholes", "garbage", "water_leakage", "drainage", "broken_streetlights", "other_civic"
]
StatusLiteral = Literal[
    "submitted", "under_review", "verified", "in_progress", "resolved", "rejected"
]
PriorityLiteral = Literal["low", "medium", "high", "urgent"]


class ComplaintCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=5, max_length=255)
    description: str = Field(..., min_length=10, max_length=5000)
    category: Optional[CategoryLiteral] = None
    priority: PriorityLiteral = "medium"
    lat: float = Field(default=settings.default_lat, ge=-90, le=90)
    lng: float = Field(default=settings.default_lng, ge=-180, le=180)
    address: Optional[str] = Field(default=None, max_length=255)
    city: str = Field(default=settings.default_city, max_length=120)
    images: List[str] = Field(default_factory=list, max_length=4)


class ComplaintOut(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    description: str
    category: str
    status: str
    priority: str
    lat: float
    lng: float
    address: Optional[str] = None
    city: str
    images: List[str] = Field(default_factory=list)
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    is_demo: bool = False
    nlp: Dict[str, Any] = Field(default_factory=dict)
    duplicate_of: Optional[str] = None
    municipal_reference_id: Optional[str] = None
    municipal_status: Optional[str] = None
    municipal_department: Optional[str] = None
    municipal_category: Optional[str] = None
    municipal_last_synced_at: Optional[str] = None
    municipal_last_error: Optional[str] = None
    created_at: str
    updated_at: str
    timeline: List[Dict[str, Any]] = Field(default_factory=list)


class ComplaintListOut(BaseModel):
    items: List[ComplaintOut]
    total: int


class TimelineEvent(BaseModel):
    status: str
    note: Optional[str] = None
    at: str
    by: Optional[str] = None


class TimelineOut(BaseModel):
    items: List[TimelineEvent]


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: StatusLiteral
    note: Optional[str] = Field(default=None, max_length=1000)


class PriorityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    priority: PriorityLiteral
