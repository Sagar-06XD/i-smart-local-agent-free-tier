"""Small, dependency-free geospatial helpers shared by repositories and NLP."""

import math
from typing import Dict


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS84 coordinates, in metres."""
    radius = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    return 2.0 * radius * math.asin(min(1.0, math.sqrt(a)))


def bbox_around(lat: float, lng: float, radius_m: float) -> Dict[str, float]:
    """Approximate latitude/longitude bounding box around a point."""
    lat_delta = radius_m / 111320.0
    lng_delta = radius_m / (111320.0 * max(math.cos(math.radians(lat)), 0.01))
    return {
        "minLat": lat - lat_delta,
        "maxLat": lat + lat_delta,
        "minLng": lng - lng_delta,
        "maxLng": lng + lng_delta,
    }
