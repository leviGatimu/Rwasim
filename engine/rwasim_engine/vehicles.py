"""Vehicle agents.

Each vehicle owns its route (edge ids), its position along the current edge,
and reacts every tick to congestion (Greenshields speed-density), traffic
lights, and closures. Movement is mesoscopic: congestion emerges from density
rather than per-vehicle collision physics, which keeps thousands of agents
cheap while producing realistic queues and spillback.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import count

from .geometry import point_along

VEHICLE_TYPES = ("car", "bus", "moto", "truck", "emergency", "police", "government")
TYPE_CODE = {t: i for i, t in enumerate(VEHICLE_TYPES)}
# relative speed multiplier per type (motos filter through traffic, trucks slow)
TYPE_SPEED = {
    "car": 1.0, "bus": 0.85, "moto": 1.1, "truck": 0.75,
    "emergency": 1.25, "police": 1.15, "government": 1.0,
}

_ids = count(1)


@dataclass
class Vehicle:
    vtype: str
    route: list[int]                  # edge ids, consumed front to back
    id: int = field(default_factory=lambda: next(_ids))
    route_idx: int = 0
    pos_m: float = 0.0                # distance along current edge
    speed_ms: float = 0.0
    spawned_at: float = 0.0           # sim time
    free_flow_s: float = 0.0          # ideal trip time, for congestion metrics
    waiting: bool = False
    citizen_id: int | None = None     # set when a synthetic citizen is aboard
    purpose: str | None = None        # work | home | errand | None (background)

    @property
    def edge_id(self) -> int | None:
        if self.route_idx < len(self.route):
            return self.route[self.route_idx]
        return None

    def remaining_edges(self) -> list[int]:
        return self.route[self.route_idx + 1 :]

    def position(self, network) -> tuple[float, float, float]:
        edge = network.edges[self.route[self.route_idx]]
        return point_along(edge.coords, edge.cum, self.pos_m)

    def step(self, sim, dt: float) -> str:
        """Advance one tick. Returns 'moving' | 'done' | 'stranded'."""
        network = sim.network
        hops = 0
        budget = dt
        while budget > 0 and hops < 4:  # allow crossing a few short edges per tick
            eid = self.edge_id
            if eid is None:
                return "done"
            edge = network.edges[eid]
            speed = edge.current_speed_ms(sim.weather_factor) * TYPE_SPEED[self.vtype]
            if self.vtype in ("emergency", "police") and sim.emergency_priority:
                speed = max(speed, edge.base_speed_kph / 3.6 * 0.6)
            self.speed_ms = speed
            dist = speed * budget
            to_end = edge.length_m - self.pos_m
            if dist < to_end:
                self.pos_m += dist
                self.waiting = False
                return "moving"

            # reached the end of the edge: check the light, then hop
            light = sim.lights.get(edge.dst)
            is_priority = self.vtype in ("emergency", "police") and sim.emergency_priority
            if light is not None and not light.allows(eid) and not is_priority:
                self.pos_m = edge.length_m
                self.speed_ms = 0.0
                self.waiting = True
                return "moving"

            budget -= to_end / max(speed, 0.1)
            hops += 1
            edge.occupancy = max(0, edge.occupancy - 1)
            self.route_idx += 1
            self.pos_m = 0.0
            nxt = self.edge_id
            if nxt is None:
                return "done"
            nxt_edge = network.edges[nxt]
            if nxt_edge.closed:
                fixed = sim.reroute_vehicle(self)
                if not fixed:
                    return "stranded"
                nxt_edge = network.edges[self.edge_id]
            nxt_edge.occupancy += 1
        return "moving"
