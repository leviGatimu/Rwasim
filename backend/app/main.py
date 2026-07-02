"""RWASIM API — wraps the headless engine with REST controls and a WebSocket
that streams live simulation state. The engine itself stays web-agnostic.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from rwasim_engine import (
    SCENARIOS, DistrictIndex, Population, RoadNetwork, Simulation,
)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
TICK_DT = 0.5          # simulation seconds per engine tick
LOOP_HZ = 20           # real-time loop frequency
BROADCAST_HZ = 5       # snapshot stream frequency

SPEED_STEPS = (1, 2, 5, 10, 30)


class Hub:
    """Owns the simulation, the real-time loop, and connected websockets."""

    def __init__(self) -> None:
        self.network = RoadNetwork.from_geojson(DATA_DIR / "kigali_roads.geojson")
        self.sim = Simulation(
            self.network,
            signals_path=DATA_DIR / "kigali_signals.geojson",
            # citizens are the demand now; this is just background through-traffic
            base_spawn_per_s=1.0,
            max_vehicles=3000,
        )
        self.districts = DistrictIndex(DATA_DIR / "rwanda_districts.geojson", self.network)
        self.population = Population(
            self.network,
            self.districts,
            DATA_DIR / "kigali_places.geojson",
            count=int(os.environ.get("RWASIM_CITIZENS", "20000")),
        )
        self.sim.attach_population(self.population)
        self.speed = 1
        self.clients: set[WebSocket] = set()
        self._accum = 0.0
        self.tps = 0.0  # measured ticks per second

    async def loop(self) -> None:
        last = time.perf_counter()
        last_broadcast = 0.0
        tick_counter = 0
        tps_window = time.perf_counter()
        while True:
            await asyncio.sleep(1 / LOOP_HZ)
            now = time.perf_counter()
            elapsed = now - last
            last = now

            if self.sim.running:
                self._accum += elapsed * self.speed
                # cap the debt so a stall doesn't trigger a tick storm
                self._accum = min(self._accum, TICK_DT * 120)
                while self._accum >= TICK_DT:
                    self.sim.tick(TICK_DT)
                    self._accum -= TICK_DT
                    tick_counter += 1

            if now - tps_window >= 1.0:
                self.tps = tick_counter / (now - tps_window)
                tick_counter = 0
                tps_window = now

            if self.clients and now - last_broadcast >= 1 / BROADCAST_HZ:
                last_broadcast = now
                await self.broadcast()

    async def broadcast(self) -> None:
        snap = self.sim.snapshot()
        snap["speed"] = self.speed
        snap["tps"] = round(self.tps, 1)
        payload = json.dumps(snap, separators=(",", ":"))
        dead = []
        for ws in self.clients:
            try:
                await ws.send_text(payload)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


hub: Hub | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global hub
    hub = Hub()
    task = asyncio.create_task(hub.loop())
    yield
    task.cancel()


app = FastAPI(title="RWASIM API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_hub() -> Hub:
    assert hub is not None
    return hub


# ------------------------------------------------------------------ static data
@app.get("/api/network")
def network_geojson() -> FileResponse:
    return FileResponse(DATA_DIR / "kigali_roads.geojson", media_type="application/geo+json")


@app.get("/api/districts")
def districts_geojson() -> FileResponse:
    return FileResponse(DATA_DIR / "rwanda_districts.geojson", media_type="application/geo+json")


@app.get("/api/districts/{name}/stats")
def district_stats(name: str) -> dict:
    stats = get_hub().districts.stats(name, get_hub().sim)
    if stats is None:
        raise HTTPException(404, f"unknown district: {name}")
    return stats


# ------------------------------------------------------------------ live state
@app.get("/api/state")
def state() -> dict:
    h = get_hub()
    snap = h.sim.snapshot()
    snap["speed"] = h.speed
    snap["tps"] = round(h.tps, 1)
    return snap


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    h = get_hub()
    h.clients.add(ws)
    try:
        while True:
            await ws.receive_text()  # keepalive / ignore client messages
    except WebSocketDisconnect:
        h.clients.discard(ws)


# ------------------------------------------------------------ simulation control
class SpeedBody(BaseModel):
    speed: int


@app.post("/api/sim/run")
def sim_run() -> dict:
    get_hub().sim.running = True
    return {"running": True}


@app.post("/api/sim/pause")
def sim_pause() -> dict:
    get_hub().sim.running = False
    return {"running": False}


@app.post("/api/sim/reset")
def sim_reset() -> dict:
    h = get_hub()
    h.sim.reset()
    h.speed = 1
    return {"ok": True}


@app.post("/api/sim/speed")
def sim_speed(body: SpeedBody) -> dict:
    if body.speed not in SPEED_STEPS:
        raise HTTPException(400, f"speed must be one of {SPEED_STEPS}")
    get_hub().speed = body.speed
    return {"speed": body.speed}


# ------------------------------------------------------------------ scenarios
@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [
        {
            "key": s.key,
            "name": s.name,
            "description": s.description,
            "spawn_multiplier": s.spawn_multiplier,
            "weather_factor": s.weather_factor,
        }
        for s in SCENARIOS.values()
    ]


class ScenarioBody(BaseModel):
    key: str


@app.post("/api/scenario")
def set_scenario(body: ScenarioBody) -> dict:
    try:
        s = get_hub().sim.set_scenario(body.key)
    except KeyError:
        raise HTTPException(404, f"unknown scenario: {body.key}") from None
    return {"scenario": s.key, "name": s.name}


# ----------------------------------------------------------------- population
@app.get("/api/population/summary")
def population_summary() -> dict:
    return get_hub().population.summary()


@app.get("/api/population/sample")
def population_sample() -> dict:
    h = get_hub()
    cid = h.population.sample_id(prefer_active=True)
    profile = h.population.profile(cid) if cid is not None else None
    if profile is None:
        raise HTTPException(404, "no citizens generated")
    return profile


@app.get("/api/citizens/{citizen_id}")
def citizen_profile(citizen_id: int) -> dict:
    profile = get_hub().population.profile(citizen_id)
    if profile is None:
        raise HTTPException(404, f"unknown citizen: {citizen_id}")
    return profile


# ---------------------------------------------------------------- road editing
class CloseBody(BaseModel):
    closure: str = "temporary"  # temporary | permanent | construction | emergency


class LanesBody(BaseModel):
    lanes: int


class RoadSpeedBody(BaseModel):
    speed_kph: float


@app.post("/api/roads/{way_id}/close")
def close_road(way_id: int, body: CloseBody) -> dict:
    if body.closure not in ("temporary", "permanent", "construction", "emergency"):
        raise HTTPException(400, "invalid closure type")
    n = get_hub().sim.close_way(way_id, body.closure)
    if n == 0:
        raise HTTPException(404, f"unknown way: {way_id}")
    return {"closed_edges": n, "closure": body.closure}


@app.post("/api/roads/{way_id}/open")
def open_road(way_id: int) -> dict:
    return {"reopened_edges": get_hub().sim.reopen_way(way_id)}


@app.post("/api/roads/{way_id}/lanes")
def set_lanes(way_id: int, body: LanesBody) -> dict:
    get_hub().sim.set_lanes(way_id, body.lanes)
    return {"way": way_id, "lanes": max(1, body.lanes)}


@app.post("/api/roads/{way_id}/speed")
def set_road_speed(way_id: int, body: RoadSpeedBody) -> dict:
    get_hub().sim.set_speed(way_id, body.speed_kph)
    return {"way": way_id, "speed_kph": body.speed_kph}


# ---------------------------------------------------------------- traffic lights
class LightAddBody(BaseModel):
    lon: float
    lat: float


class LightConfigBody(BaseModel):
    green_s: float | None = None
    yellow_s: float | None = None
    mode: str | None = None  # fixed | adaptive | ai


@app.post("/api/lights")
def add_light(body: LightAddBody) -> dict:
    node = get_hub().sim.add_light(body.lon, body.lat)
    if node is None:
        raise HTTPException(409, "no free intersection found near that point")
    return {"node": node}


@app.delete("/api/lights/{node}")
def remove_light(node: int) -> dict:
    if not get_hub().sim.remove_light(node):
        raise HTTPException(404, "no light at that node")
    return {"removed": node}


@app.patch("/api/lights/{node}")
def configure_light(node: int, body: LightConfigBody) -> dict:
    ok = get_hub().sim.configure_light(
        node, green_s=body.green_s, yellow_s=body.yellow_s, mode=body.mode
    )
    if not ok:
        raise HTTPException(404, "no light at that node")
    return {"node": node}
