"""Fetch real Kigali places (POIs) from the Overpass API — the anchors that
give buildings a purpose: workplaces, schools, hospitals, markets, and the
destinations of daily life.

Standard library only.  Usage:  python fetch_places.py
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
DATA_DIR = Path(__file__).resolve().parent.parent
BBOX = "(-2.10,29.95,-1.85,30.25)"
USER_AGENT = "rwasim-digital-twin/1.0 (Rwanda traffic simulation; data pipeline)"

# tag → category the simulation understands
AMENITY_CATEGORY = {
    "school": "school", "kindergarten": "school", "college": "university",
    "university": "university",
    "hospital": "hospital", "clinic": "clinic", "doctors": "clinic",
    "pharmacy": "clinic",
    "marketplace": "market",
    "bank": "bank",
    "restaurant": "restaurant", "fast_food": "restaurant", "cafe": "restaurant",
    "bar": "restaurant",
    "place_of_worship": "worship",
    "fuel": "fuel",
    "police": "police", "fire_station": "fire_station",
    "bus_station": "bus_terminal",
    "townhall": "government", "courthouse": "government",
}
LEISURE_CATEGORY = {"stadium": "stadium", "sports_centre": "sports", "park": "park"}


def overpass(query: str) -> dict:
    body = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(
        OVERPASS_URL, data=body, headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.load(resp)


def categorize(tags: dict) -> str | None:
    if "amenity" in tags:
        return AMENITY_CATEGORY.get(tags["amenity"])
    if "leisure" in tags:
        return LEISURE_CATEGORY.get(tags["leisure"])
    if "office" in tags:
        return "government" if tags["office"] == "government" else "office"
    if "shop" in tags:
        return "market" if tags["shop"] in ("mall", "department_store") else "shop"
    if "industrial" in tags or tags.get("landuse") == "industrial":
        return "industry"
    return None


def main() -> None:
    print("Fetching Kigali places...")
    q = f"""
    [out:json][timeout:180];
    (
      nwr["amenity"~"^({'|'.join(AMENITY_CATEGORY)})$"]{BBOX};
      nwr["leisure"~"^({'|'.join(LEISURE_CATEGORY)})$"]{BBOX};
      nwr["office"]{BBOX};
      nwr["shop"]{BBOX};
    );
    out center tags;
    """
    raw = overpass(q)
    features = []
    seen: set[tuple] = set()
    for el in raw["elements"]:
        tags = el.get("tags", {})
        category = categorize(tags)
        if category is None:
            continue
        if el["type"] == "node":
            lon, lat = el["lon"], el["lat"]
        elif "center" in el:
            lon, lat = el["center"]["lon"], el["center"]["lat"]
        else:
            continue
        key = (round(lon, 5), round(lat, 5), category)
        if key in seen:
            continue
        seen.add(key)
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                "properties": {
                    "id": el["id"],
                    "category": category,
                    "name": tags.get("name"),
                },
            }
        )
    out = {"type": "FeatureCollection", "features": features}
    (DATA_DIR / "kigali_places.geojson").write_text(
        json.dumps(out, separators=(",", ":")), encoding="utf-8"
    )
    by_cat: dict[str, int] = {}
    for f in features:
        by_cat[f["properties"]["category"]] = by_cat.get(f["properties"]["category"], 0) + 1
    print(f"  {len(features)} places: {dict(sorted(by_cat.items(), key=lambda x: -x[1]))}")


if __name__ == "__main__":
    main()
