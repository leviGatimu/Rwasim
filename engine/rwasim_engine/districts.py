"""District statistics: maps road edges to administrative districts and
aggregates live simulation state per district.
"""
from __future__ import annotations

import json
from pathlib import Path

from .geometry import point_along, point_in_multipolygon

MAX_RING_POINTS = 400  # rings are downsampled for point-in-polygon speed


def _simplify(multi: list) -> list:
    out = []
    for polygon in multi:
        rings = []
        for ring in polygon:
            step = max(1, len(ring) // MAX_RING_POINTS)
            slim = ring[::step]
            if slim[0] != slim[-1]:
                slim.append(slim[0])
            rings.append(slim)
        out.append(rings)
    return out


class DistrictIndex:
    def __init__(self, path: str | Path, network) -> None:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.districts: dict[str, dict] = {}
        shapes: dict[str, tuple[list, tuple[float, float, float, float]]] = {}
        for feat in data["features"]:
            name = feat["properties"]["name"]
            multi = _simplify(feat["geometry"]["coordinates"])
            xs = [p[0] for poly in multi for ring in poly for p in ring]
            ys = [p[1] for poly in multi for ring in poly for p in ring]
            bbox = (min(xs), min(ys), max(xs), max(ys))
            shapes[name] = (multi, bbox)
            self.districts[name] = {
                "id": feat["properties"]["id"],
                "name": name,
                "population": feat["properties"].get("population"),
            }

        # assign each edge to a district by its midpoint (one-time cost)
        self.edge_district: dict[int, str] = {}
        for e in network.edges.values():
            lon, lat, _ = point_along(e.coords, e.cum, e.length_m / 2)
            for name, (multi, (x0, y0, x1, y1)) in shapes.items():
                if x0 <= lon <= x1 and y0 <= lat <= y1 and point_in_multipolygon(
                    (lon, lat), multi
                ):
                    self.edge_district[e.id] = name
                    break

        # static road length per district (dedupe the two directions of a way)
        self.road_km: dict[str, float] = {}
        seen: set[tuple] = set()
        for e in network.edges.values():
            name = self.edge_district.get(e.id)
            if name is None:
                continue
            key = (e.way_id, min(e.src, e.dst), max(e.src, e.dst))
            if key in seen:
                continue
            seen.add(key)
            self.road_km[name] = self.road_km.get(name, 0.0) + e.length_m / 1000.0

    def stats(self, name: str, sim) -> dict | None:
        base = self.districts.get(name)
        if base is None:
            return None
        speeds: list[float] = []
        vehicle_count = 0
        congested = 0
        for v in sim.vehicles:
            eid = v.edge_id
            if eid is not None and self.edge_district.get(eid) == name:
                vehicle_count += 1
                speeds.append(v.speed_ms)
        for e in sim.network.edges.values():
            if self.edge_district.get(e.id) == name and e.congestion > 0.5:
                congested += 1
        lights = sum(
            1
            for n in sim.lights
            if any(
                self.edge_district.get(eid) == name
                for eid in sim.network.in_edges.get(n, [])
            )
        )
        return {
            **base,
            "road_km": round(self.road_km.get(name, 0.0), 1),
            "vehicle_count": vehicle_count,
            "avg_speed_kph": round(sum(speeds) / len(speeds) * 3.6, 1) if speeds else 0.0,
            "congested_segments": congested,
            "traffic_lights": lights,
        }
