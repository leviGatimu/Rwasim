"""Geospatial helpers. Coordinates are (lon, lat) in WGS84 throughout."""
from __future__ import annotations

import math

EARTH_RADIUS_M = 6_371_000.0


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def bearing_deg(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def polyline_lengths(coords: list[list[float]]) -> list[float]:
    """Cumulative distance (metres) at each vertex of a polyline."""
    cum = [0.0]
    for i in range(1, len(coords)):
        cum.append(cum[-1] + haversine_m(tuple(coords[i - 1]), tuple(coords[i])))
    return cum


def point_along(
    coords: list[list[float]], cum: list[float], dist_m: float
) -> tuple[float, float, float]:
    """Interpolated (lon, lat, bearing) at dist_m along a polyline."""
    total = cum[-1]
    if total <= 0:
        lon, lat = coords[0]
        return lon, lat, 0.0
    d = min(max(dist_m, 0.0), total)
    # binary search would be marginal for short polylines; linear scan is fine
    for i in range(1, len(cum)):
        if d <= cum[i]:
            seg = cum[i] - cum[i - 1]
            t = 0.0 if seg <= 0 else (d - cum[i - 1]) / seg
            x0, y0 = coords[i - 1]
            x1, y1 = coords[i]
            return (
                x0 + (x1 - x0) * t,
                y0 + (y1 - y0) * t,
                bearing_deg((x0, y0), (x1, y1)),
            )
    lon, lat = coords[-1]
    return lon, lat, bearing_deg(tuple(coords[-2]), tuple(coords[-1]))


def point_in_ring(pt: tuple[float, float], ring: list[list[float]]) -> bool:
    """Ray-casting point-in-polygon test on a single ring."""
    x, y = pt
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def point_in_multipolygon(pt: tuple[float, float], multi: list) -> bool:
    return any(point_in_ring(pt, polygon[0]) for polygon in multi if polygon)
