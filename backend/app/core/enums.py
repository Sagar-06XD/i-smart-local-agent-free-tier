"""
Canonical enum values shared by every backend module.

The values here mirror ``docs/IMPLEMENTATION_PLAN.md`` exactly; keep them in one
place so the API, repository, GIS layer and admin tools cannot drift apart.
"""

from typing import List

CATEGORIES: List[str] = [
    "potholes",
    "garbage",
    "water_leakage",
    "drainage",
    "broken_streetlights",
    "other_civic",
]

# ``verified`` is retained for backwards compatibility with the existing
# frontend and historical records. ``under_review`` and ``rejected`` complete
# the civic workflow requested for production use.
STATUSES: List[str] = [
    "submitted",
    "under_review",
    "verified",
    "in_progress",
    "resolved",
    "rejected",
]

PRIORITIES: List[str] = ["low", "medium", "high", "urgent"]

ROLES: List[str] = ["citizen", "admin"]

# The map's "reported" filter represents items not yet actively being worked on.
STATUS_ALIASES = {
    "reported": ["submitted", "under_review", "verified"],
}

CATEGORY_LABELS = {
    "potholes": {"en": "Potholes", "hi": "गड्ढे"},
    "garbage": {"en": "Garbage", "hi": "कचरा"},
    "water_leakage": {"en": "Water leakage", "hi": "पानी रिसाव"},
    "drainage": {"en": "Drainage", "hi": "जल निकासी"},
    "broken_streetlights": {"en": "Broken streetlights", "hi": "खराब स्ट्रीटलाइट"},
    "other_civic": {"en": "Other civic issues", "hi": "अन्य नागरिक समस्याएँ"},
}

STATUS_LABELS = {
    "submitted": {"en": "Submitted", "hi": "दर्ज"},
    "under_review": {"en": "Under Review", "hi": "समीक्षाधीन"},
    "verified": {"en": "Verified", "hi": "सत्यापित"},
    "in_progress": {"en": "In progress", "hi": "प्रगति में"},
    "resolved": {"en": "Resolved", "hi": "समाधान पूर्ण"},
    "rejected": {"en": "Rejected", "hi": "अस्वीकृत"},
}


def expand_status(value):
    """Return a list of concrete statuses for a status filter value."""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        result = []
        for item in value:
            for status in expand_status(item):
                if status not in result:
                    result.append(status)
        return result
    return list(STATUS_ALIASES.get(str(value), [str(value)]))
