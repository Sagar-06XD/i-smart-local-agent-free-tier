"""Schemas for the optional municipal integration layer.

No government endpoint, credential or status vocabulary is hard-coded here.
Adapters translate an official BMC specification into these neutral shapes.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

MunicipalStatusValue = Literal["local_only", "awaiting_municipal_authorization", "connected"]


class MunicipalStatusOut(BaseModel):
    status: MunicipalStatusValue
    label: str
    description: str
    enabled: bool
    authorization_confirmed: bool
    adapter: str
    official_adapter_available: bool


class MunicipalCategoryOut(BaseModel):
    key: str
    label: str
    internal_category: str
    department_code: str
    department_label: str
    external_category_code: Optional[str] = None


class MunicipalCategoryListOut(BaseModel):
    items: List[MunicipalCategoryOut]
    total: int


class MunicipalSubmission(BaseModel):
    """Minimum data passed to an adapter; owner identity and images are excluded."""

    tracking_id: str
    title: str
    description: str
    category: str
    department_code: str
    department_label: str
    lat: float
    lng: float
    address: Optional[str] = None
    city: str
    status: str
    created_at: str


class MunicipalSubmissionResult(BaseModel):
    external_reference_id: str = Field(..., min_length=1, max_length=100)
    status: str
    raw_status: str


class MunicipalStatusResult(BaseModel):
    external_reference_id: str
    status: str
    raw_status: str


class AdapterHealth(BaseModel):
    ready: bool
    detail: str


class MunicipalSubmitOut(BaseModel):
    tracking_id: str
    external_reference_id: Optional[str] = None
    municipal_status: Optional[str] = None
    department_code: Optional[str] = None
    already_submitted: bool = False


class MunicipalSyncOut(BaseModel):
    tracking_id: str
    external_reference_id: str
    municipal_status: str
    local_status: str
    local_status_updated: bool
    synced_at: str
