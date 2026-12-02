"""Optional municipal integration layer.

This package is intentionally local-only by default. It defines a category and
department routing catalogue plus an adapter interface for a future municipal
API. No government endpoint, credential or partnership is assumed here.
"""

from app.modules.municipal.adapters import (
    DisabledMunicipalAdapter,
    MockMunicipalAdapter,
    MunicipalAdapter,
    UnknownMunicipalAdapter,
    build_adapter,
    register_official_adapter,
)
from app.modules.municipal.catalog import (
    MUNICIPAL_CATEGORIES,
    MunicipalCategory,
    municipal_categories,
    municipal_category_for_internal,
)
from app.modules.municipal.service import (
    close_municipal_adapter,
    get_municipal_status,
    submit_to_municipality,
    sync_municipal_status,
)

__all__ = [
    "DisabledMunicipalAdapter",
    "MockMunicipalAdapter",
    "MunicipalAdapter",
    "MUNICIPAL_CATEGORIES",
    "MunicipalCategory",
    "UnknownMunicipalAdapter",
    "build_adapter",
    "close_municipal_adapter",
    "get_municipal_status",
    "municipal_categories",
    "municipal_category_for_internal",
    "register_official_adapter",
    "submit_to_municipality",
    "sync_municipal_status",
]
