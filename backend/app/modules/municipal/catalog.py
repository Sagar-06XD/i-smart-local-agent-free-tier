"""
Municipal complaint categories and internal department routing.

These are internal routing buckets for Bhopal Municipal Corporation (BMC)
readiness work. They are NOT claimed to be BMC's official department names or
category codes. Those must be supplied in writing by BMC and mapped by an
officially provided adapter before any integration is enabled.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class MunicipalCategory:
    """One citizen-facing category and its internal routing destination."""

    key: str
    label: str
    internal_category: str
    department_code: str
    department_label: str
    external_category_code: Optional[str] = None

    def as_dict(self) -> Dict[str, Optional[str]]:
        return {
            "key": self.key,
            "label": self.label,
            "internal_category": self.internal_category,
            "department_code": self.department_code,
            "department_label": self.department_label,
            "external_category_code": self.external_category_code,
        }


# ``external_category_code`` stays None until BMC supplies the official code.
MUNICIPAL_CATEGORIES: tuple[MunicipalCategory, ...] = (
    MunicipalCategory(
        key="garbage_and_sanitation",
        label="Garbage and sanitation",
        internal_category="garbage",
        department_code="sanitation",
        department_label="Sanitation / solid waste",
    ),
    MunicipalCategory(
        key="road_damage_and_potholes",
        label="Road damage and potholes",
        internal_category="potholes",
        department_code="roads",
        department_label="Roads and repairs",
    ),
    MunicipalCategory(
        key="water_supply",
        label="Water supply",
        internal_category="water_leakage",
        department_code="water",
        department_label="Water supply",
    ),
    MunicipalCategory(
        key="drainage",
        label="Drainage",
        internal_category="drainage",
        department_code="drainage",
        department_label="Drainage and stormwater",
    ),
    MunicipalCategory(
        key="streetlights",
        label="Streetlights",
        internal_category="broken_streetlights",
        department_code="streetlights",
        department_label="Streetlight maintenance",
    ),
    MunicipalCategory(
        key="other_civic_issues",
        label="Other civic issues",
        internal_category="other_civic",
        department_code="general_civic",
        department_label="General civic desk",
    ),
)

_BY_INTERNAL: Dict[str, MunicipalCategory] = {
    item.internal_category: item for item in MUNICIPAL_CATEGORIES
}


def municipal_categories() -> List[Dict[str, Optional[str]]]:
    """Return the public category catalogue without any invented codes."""
    return [item.as_dict() for item in MUNICIPAL_CATEGORIES]


def municipal_category_for_internal(internal_category: str) -> MunicipalCategory:
    """Route an existing local category to a municipal bucket.

    Unknown or legacy values are routed to the general civic desk; local data is
    never rejected or rewritten by the integration layer.
    """
    return _BY_INTERNAL.get(str(internal_category or ""), _BY_INTERNAL["other_civic"])
