"""Configurable traffic lights.

A light lives on a graph node. Incoming edges are grouped into two phases by
approach bearing (roughly N-S vs E-W). Modes: 'fixed' cycles by timer,
'adaptive' extends green while its queue dominates. 'ai' currently resolves to
adaptive — it is the slot where an in-house trained control model plugs in.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .geometry import bearing_deg


@dataclass
class TrafficLight:
    node: int
    green_s: float = 25.0
    yellow_s: float = 3.0
    red_clearance_s: float = 1.0
    mode: str = "fixed"                    # 'fixed' | 'adaptive' | 'ai'
    phase_a: list[int] = field(default_factory=list)   # edge ids with green in phase A
    phase_b: list[int] = field(default_factory=list)
    _t: float = 0.0
    _state: int = 0     # 0 green-A, 1 yellow-A, 2 green-B, 3 yellow-B
    _extended: float = 0.0

    @classmethod
    def at_node(cls, node: int, network, **kw) -> "TrafficLight":
        light = cls(node=node, **kw)
        for eid in network.in_edges.get(node, []):
            edge = network.edges[eid]
            coords = edge.coords
            brg = bearing_deg(tuple(coords[-2]), tuple(coords[-1])) if len(coords) >= 2 else 0.0
            (light.phase_a if (brg % 180.0) < 90.0 else light.phase_b).append(eid)
        # a light with all approaches in one phase never blocks anyone
        if not light.phase_a or not light.phase_b:
            half = (light.phase_a or light.phase_b)
            light.phase_a = half[: max(1, len(half) // 2)]
            light.phase_b = half[max(1, len(half) // 2):]
        return light

    def allows(self, edge_id: int) -> bool:
        if self._state in (0, 1):
            return edge_id in self.phase_a and self._state == 0
        return edge_id in self.phase_b and self._state == 2

    def tick(self, dt: float, network=None) -> None:
        self._t += dt
        limit = self.green_s if self._state in (0, 2) else self.yellow_s + self.red_clearance_s

        if self._state in (0, 2) and self.mode in ("adaptive", "ai") and network is not None:
            green_edges = self.phase_a if self._state == 0 else self.phase_b
            red_edges = self.phase_b if self._state == 0 else self.phase_a
            green_q = sum(network.edges[e].occupancy for e in green_edges)
            red_q = sum(network.edges[e].occupancy for e in red_edges)
            if green_q > red_q and self._extended < self.green_s:
                extension = dt  # keep green while demand dominates, up to 2x
                self._extended += extension
                limit += self._extended

        if self._t >= limit:
            self._t = 0.0
            self._extended = 0.0
            self._state = (self._state + 1) % 4

    def snapshot(self) -> dict:
        return {
            "node": self.node,
            "mode": self.mode,
            "green_s": self.green_s,
            "yellow_s": self.yellow_s,
            "state": ["green_a", "yellow_a", "green_b", "yellow_b"][self._state],
            "phase_a": self.phase_a,
            "phase_b": self.phase_b,
        }
