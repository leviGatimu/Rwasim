"""Fetch Kigali road network, traffic signals, and Rwanda district boundaries
from the Overpass API and cache them as GeoJSON in data/.

Standard library only — no third-party dependencies.

Usage:  python fetch_kigali.py
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
DATA_DIR = Path(__file__).resolve().parent.parent

# Kigali bounding box: (south, west, north, east)
BBOX = "(-2.10,29.95,-1.85,30.25)"
USER_AGENT = "rwasim-digital-twin/1.0 (Rwanda traffic simulation; data pipeline)"

ROAD_TYPES = (
    "motorway|trunk|primary|secondary|tertiary|unclassified"
    "|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link"
)

# 2022 census figures for Kigali districts (National Institute of Statistics
# of Rwanda). Used as fallback when OSM has no population tag.
DISTRICT_POPULATION = {
    "Gasabo": 879505,
    "Kicukiro": 491731,
    "Nyarugenge": 374319,
}


def overpass(query: str, retries: int = 3) -> dict:
    body = urllib.parse.urlencode({"data": query}).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                OVERPASS_URL, data=body, headers={"User-Agent": USER_AGENT}
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.load(resp)
        except Exception as exc:  # noqa: BLE001 - retry any transient failure
            if attempt == retries - 1:
                raise
            wait = 10 * (attempt + 1)
            print(f"  retry in {wait}s ({exc})")
            time.sleep(wait)
    raise RuntimeError("unreachable")


def parse_maxspeed(value: str | None) -> int | None:
    if not value:
        return None
    value = value.strip().lower()
    try:
        if value.endswith("mph"):
            return round(float(value[:-3].strip()) * 1.609)
        return int(float(value.split()[0]))
    except ValueError:
        return None


def parse_lanes(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return max(1, int(float(value.split(";")[0])))
    except ValueError:
        return None


def fetch_roads() -> dict:
    print("Fetching Kigali road network...")
    q = f"""
    [out:json][timeout:180];
    way["highway"~"^({ROAD_TYPES})$"]{BBOX};
    out geom;
    """
    raw = overpass(q)
    features = []
    for el in raw["elements"]:
        if el["type"] != "way" or "geometry" not in el:
            continue
        tags = el.get("tags", {})
        oneway = tags.get("oneway", "no")
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[p["lon"], p["lat"]] for p in el["geometry"]],
                },
                "properties": {
                    "id": el["id"],
                    "nodes": el["nodes"],
                    "highway": tags.get("highway"),
                    "name": tags.get("name"),
                    "oneway": oneway in ("yes", "true", "1", "-1"),
                    "reversed": oneway == "-1",
                    "lanes": parse_lanes(tags.get("lanes")),
                    "maxspeed": parse_maxspeed(tags.get("maxspeed")),
                },
            }
        )
    print(f"  {len(features)} road segments")
    return {"type": "FeatureCollection", "features": features}


def fetch_signals() -> dict:
    print("Fetching traffic signals...")
    q = f"""
    [out:json][timeout:60];
    node["highway"="traffic_signals"]{BBOX};
    out;
    """
    raw = overpass(q)
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [el["lon"], el["lat"]]},
            "properties": {"id": el["id"]},
        }
        for el in raw["elements"]
        if el["type"] == "node"
    ]
    print(f"  {len(features)} traffic signals")
    return {"type": "FeatureCollection", "features": features}


def stitch_rings(segments: list[list[list[float]]]) -> list[list[list[float]]]:
    """Join way segments end-to-end into closed rings."""
    segs = [list(s) for s in segments if len(s) >= 2]
    rings: list[list[list[float]]] = []
    while segs:
        ring = segs.pop(0)
        changed = True
        while changed and ring[0] != ring[-1]:
            changed = False
            for i, seg in enumerate(segs):
                if seg[0] == ring[-1]:
                    ring.extend(seg[1:])
                elif seg[-1] == ring[-1]:
                    ring.extend(reversed(seg[:-1]))
                elif seg[-1] == ring[0]:
                    ring[0:0] = seg[:-1]
                elif seg[0] == ring[0]:
                    ring[0:0] = list(reversed(seg[1:]))
                else:
                    continue
                segs.pop(i)
                changed = True
                break
        if ring[0] == ring[-1] and len(ring) >= 4:
            rings.append(ring)
    return rings


def fetch_districts() -> dict:
    print("Fetching Rwanda district boundaries...")
    q = """
    [out:json][timeout:180];
    area["ISO3166-1"="RW"][admin_level=2]->.rw;
    relation(area.rw)["boundary"="administrative"]["admin_level"="6"];
    out geom;
    """
    raw = overpass(q)
    features = []
    for el in raw["elements"]:
        if el["type"] != "relation":
            continue
        tags = el.get("tags", {})
        name = tags.get("name:en") or tags.get("name") or "?"
        # the query area is fuzzy at the border: keep only "... District"
        # relations (drops DRC territories) and strip the suffix
        if not name.lower().endswith(" district"):
            continue
        name = name[: -len(" district")].strip()
        segments = [
            [[p["lon"], p["lat"]] for p in m["geometry"]]
            for m in el.get("members", [])
            if m.get("role") == "outer" and "geometry" in m
        ]
        rings = stitch_rings(segments)
        if not rings:
            continue
        pop = tags.get("population")
        population = int(pop) if pop and pop.isdigit() else DISTRICT_POPULATION.get(name)
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "MultiPolygon", "coordinates": [[r] for r in rings]},
                "properties": {
                    "id": el["id"],
                    "name": name,
                    "population": population,
                },
            }
        )
    print(f"  {len(features)} districts")
    return {"type": "FeatureCollection", "features": features}


def main() -> None:
    roads = fetch_roads()
    (DATA_DIR / "kigali_roads.geojson").write_text(
        json.dumps(roads, separators=(",", ":")), encoding="utf-8"
    )
    time.sleep(2)  # be polite to Overpass
    signals = fetch_signals()
    (DATA_DIR / "kigali_signals.geojson").write_text(
        json.dumps(signals, separators=(",", ":")), encoding="utf-8"
    )
    time.sleep(2)
    districts = fetch_districts()
    (DATA_DIR / "rwanda_districts.geojson").write_text(
        json.dumps(districts, separators=(",", ":")), encoding="utf-8"
    )
    print("Done. Extracts written to data/.")


if __name__ == "__main__":
    main()
