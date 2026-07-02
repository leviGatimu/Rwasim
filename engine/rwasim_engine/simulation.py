"""The simulation orchestrator: owns the network, vehicle agents, traffic
lights, scenario state, and the tick loop. Headless by design — callers (CLI,
API server, tests) drive `tick()` and read `snapshot()`.
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

from .geometry import haversine_m
from .lights import TrafficLight
from .metrics import MetricsCollector
from .network import RoadNetwork
from .scenarios import SCENARIOS, Scenario, pick_vehicle_type
from .vehicles import TYPE_CODE, Vehicle

# trips shorter than this straight-line distance are not worth simulating
MIN_TRIP_M = 1500.0
SURGE_VENUE = (30.1127, -1.9536)  # Amahoro Stadium, Kigali


class Simulation:
    def __init__(
        self,
        network: RoadNetwork,
        signals_path: str | Path | None = None,
        seed: int = 7,
        base_spawn_per_s: float = 6.0,
        max_vehicles: int = 1200,
    ) -> None:
        self.network = network
        self.rng = random.Random(seed)
        self.base_spawn_per_s = base_spawn_per_s
        self.max_vehicles = max_vehicles

        self.vehicles: list[Vehicle] = []
        self.lights: dict[int, TrafficLight] = {}
        self.metrics = MetricsCollector()
        self.population = None  # attached via attach_population()
        self.scenario: Scenario = SCENARIOS["normal"]
        self.sim_time = 0.0
        self.running = False
        self.emergency_priority = True
        self._spawn_accum = 0.0
        self._surge_remaining = 0
        self._surge_node: int | None = None
        self._scenario_closures: list[int] = []  # way ids closed by the scenario

        self._way_edges: dict[int, list[int]] = defaultdict(list)
        for e in network.edges.values():
            self._way_edges[e.way_id].append(e.id)

        self._routable = [
            n for n in network.routable_nodes if network.out_edges.get(n)
        ]
        if signals_path:
            self._install_signals(Path(signals_path))

    # ------------------------------------------------------------- weather
    @property
    def weather_factor(self) -> float:
        return self.scenario.weather_factor

    # -------------------------------------------------------------- lights
    def _install_signals(self, path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        candidates = [
            n for n in self._routable if len(self.network.in_edges.get(n, [])) >= 2
        ]
        for feat in data["features"]:
            lon, lat = feat["geometry"]["coordinates"]
            node = min(
                candidates,
                key=lambda n: haversine_m(self.network.node_coords[n], (lon, lat)),
                default=None,
            )
            if node is not None and node not in self.lights:
                if haversine_m(self.network.node_coords[node], (lon, lat)) < 150:
                    self.lights[node] = TrafficLight.at_node(node, self.network)

    def add_light(self, lon: float, lat: float) -> int | None:
        """Add a light at the intersection nearest to (lon, lat)."""
        candidates = [
            n
            for n in self._routable
            if len(self.network.in_edges.get(n, [])) >= 3 and n not in self.lights
        ]
        node = min(
            candidates,
            key=lambda n: haversine_m(self.network.node_coords[n], (lon, lat)),
            default=None,
        )
        if node is None:
            return None
        self.lights[node] = TrafficLight.at_node(node, self.network)
        return node

    def remove_light(self, node: int) -> bool:
        return self.lights.pop(node, None) is not None

    def configure_light(
        self, node: int, green_s: float | None = None,
        yellow_s: float | None = None, mode: str | None = None,
    ) -> bool:
        light = self.lights.get(node)
        if light is None:
            return False
        if green_s is not None:
            light.green_s = max(3.0, float(green_s))
        if yellow_s is not None:
            light.yellow_s = max(1.0, float(yellow_s))
        if mode in ("fixed", "adaptive", "ai"):
            light.mode = mode
        return True

    # ------------------------------------------------------------ scenario
    def set_scenario(self, key: str) -> Scenario:
        if key not in SCENARIOS:
            raise KeyError(key)
        # undo closures the previous scenario created
        for way in self._scenario_closures:
            self.reopen_way(way)
        self._scenario_closures.clear()

        self.scenario = SCENARIOS[key]

        if self.scenario.accident:
            major = [
                e for e in self.network.edges.values()
                if e.highway in ("trunk", "primary", "secondary")
                and not e.closed and e.length_m > 150 and e.occupancy > 0
            ] or [
                e for e in self.network.edges.values()
                if e.highway in ("trunk", "primary") and not e.closed and e.length_m > 150
            ]
            if major:
                edge = self.rng.choice(major)
                self.close_way(edge.way_id, "emergency")
                self._scenario_closures.append(edge.way_id)

        if self.scenario.surge_trips:
            self._surge_node = min(
                self._routable,
                key=lambda n: haversine_m(self.network.node_coords[n], SURGE_VENUE),
            )
            self._surge_remaining = self.scenario.surge_trips
        else:
            self._surge_remaining = 0
        return self.scenario

    # ------------------------------------------------------------ editing
    def close_way(self, way_id: int, closure: str = "temporary") -> int:
        touched = self.network.close_edges_of_way(way_id, closure)
        closed = set(touched)
        for v in self.vehicles:
            if any(e in closed for e in v.route[v.route_idx + 1 :]):
                self._splice_reroute(v)
        return len(touched)

    def reopen_way(self, way_id: int) -> int:
        return len(self.network.reopen_way(way_id))

    def set_lanes(self, way_id: int, lanes: int) -> None:
        self.network.set_way_lanes(way_id, lanes)

    def set_speed(self, way_id: int, speed_kph: float) -> None:
        self.network.set_way_speed(way_id, speed_kph)

    def _splice_reroute(self, v: Vehicle) -> None:
        """Recompute a vehicle's remaining route from the end of its current edge."""
        cur = v.edge_id
        if cur is None:
            return
        cur_edge = self.network.edges[cur]
        dest = self.network.edges[v.route[-1]].dst
        new_tail = self.network.astar(cur_edge.dst, dest, self.weather_factor)
        if new_tail is not None:
            v.route = v.route[: v.route_idx + 1] + new_tail
        # if no alternative exists the vehicle strands when it reaches the closure

    def reroute_vehicle(self, v: Vehicle) -> bool:
        """Called mid-hop when the next edge turns out closed."""
        blocked = v.edge_id
        if blocked is None:
            return False
        start = self.network.edges[blocked].src
        dest = self.network.edges[v.route[-1]].dst
        path = self.network.astar(start, dest, self.weather_factor)
        if not path:
            return False
        v.route = path
        v.route_idx = 0
        v.pos_m = 0.0
        return True

    # ---------------------------------------------------------- population
    def attach_population(self, population) -> None:
        self.population = population

    def spawn_citizen_vehicle(
        self, citizen_id: int, origin: int, dest: int, vtype: str, purpose: str
    ) -> bool:
        """Spawn a vehicle carrying a citizen. Returns False if no route or full."""
        if len(self.vehicles) >= self.max_vehicles:
            return False
        route = self.network.astar(origin, dest, self.weather_factor)
        if not route:
            return False
        v = Vehicle(
            vtype=vtype, route=route, spawned_at=self.sim_time,
            citizen_id=citizen_id, purpose=purpose,
        )
        v.free_flow_s = sum(self.network.edges[e].free_flow_time_s() for e in route)
        self.network.edges[route[0]].occupancy += 1
        self.vehicles.append(v)
        return True

    # ------------------------------------------------------------ spawning
    def _spawn_one(self, dst_node: int | None = None) -> bool:
        for _ in range(6):
            src = self.rng.choice(self._routable)
            dst = dst_node or self.rng.choice(self._routable)
            if src == dst:
                continue
            if (
                haversine_m(self.network.node_coords[src], self.network.node_coords[dst])
                < MIN_TRIP_M
            ):
                continue
            route = self.network.astar(src, dst, self.weather_factor)
            if not route:
                continue
            vtype = pick_vehicle_type(self.rng, self.scenario)
            v = Vehicle(vtype=vtype, route=route, spawned_at=self.sim_time)
            v.free_flow_s = sum(
                self.network.edges[e].free_flow_time_s() for e in route
            )
            self.network.edges[route[0]].occupancy += 1
            self.vehicles.append(v)
            return True
        return False

    # ---------------------------------------------------------------- tick
    def tick(self, dt: float = 0.5) -> None:
        for light in self.lights.values():
            light.tick(dt, self.network)

        if self.population is not None:
            self.population.tick(self)

        if len(self.vehicles) < self.max_vehicles:
            self._spawn_accum += self.base_spawn_per_s * self.scenario.spawn_multiplier * dt
            while self._spawn_accum >= 1.0 and len(self.vehicles) < self.max_vehicles:
                self._spawn_accum -= 1.0
                if self._surge_remaining > 0 and self._surge_node is not None:
                    if self._spawn_one(dst_node=self._surge_node):
                        self._surge_remaining -= 1
                else:
                    self._spawn_one()

        survivors: list[Vehicle] = []
        for v in self.vehicles:
            outcome = v.step(self, dt)
            if outcome == "done":
                self.metrics.record_trip(self.sim_time - v.spawned_at, v.free_flow_s)
                if v.citizen_id is not None and self.population is not None:
                    self.population.on_vehicle_arrival(self, v.citizen_id)
            elif outcome == "stranded":
                self.metrics.record_stranded()
                if v.citizen_id is not None and self.population is not None:
                    self.population.on_vehicle_arrival(self, v.citizen_id)
            else:
                survivors.append(v)
        self.vehicles = survivors
        self.sim_time += dt

    # ------------------------------------------------------------ snapshot
    def snapshot(self) -> dict:
        vehicles = []
        for v in self.vehicles:
            lon, lat, brg = v.position(self.network)
            vehicles.append(
                [
                    v.id,
                    round(lon, 5),
                    round(lat, 5),
                    round(brg),
                    TYPE_CODE[v.vtype],
                    round(v.speed_ms * 3.6),
                ]
            )

        congestion: dict[int, float] = {}
        for e in self.network.edges.values():
            if e.occupancy > 0:
                c = e.congestion
                if c > congestion.get(e.way_id, 0.0):
                    congestion[e.way_id] = round(c, 2)

        return {
            "sim_time_s": round(self.sim_time, 1),
            "running": self.running,
            "scenario": self.scenario.key,
            "vehicles": vehicles,
            "congestion": [[w, c] for w, c in congestion.items()],
            "closed_ways": sorted(
                {e.way_id for e in self.network.edges.values() if e.closed}
            ),
            "lights": [
                {
                    "node": n,
                    "lon": round(self.network.node_coords[n][0], 6),
                    "lat": round(self.network.node_coords[n][1], 6),
                    "state": light.snapshot()["state"],
                    "mode": light.mode,
                    "green_s": light.green_s,
                    "yellow_s": light.yellow_s,
                }
                for n, light in self.lights.items()
            ],
            "metrics": self.metrics.snapshot(self),
            "people": self.population.summary() if self.population is not None else None,
        }

    def reset(self) -> None:
        for e in self.network.edges.values():
            e.occupancy = 0
            e.closed = False
            e.closure = None
            e.lanes = e.base_lanes
            e.speed_kph = e.base_speed_kph
        self.vehicles.clear()
        self.metrics = MetricsCollector()
        self.sim_time = 0.0
        self._spawn_accum = 0.0
        self._surge_remaining = 0
        self._scenario_closures.clear()
        self.scenario = SCENARIOS["normal"]
        if self.population is not None:
            self.population.reset()
