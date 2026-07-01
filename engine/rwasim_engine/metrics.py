"""Live metrics computed from simulation state — never estimated or faked."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field


@dataclass
class MetricsCollector:
    completed_trips: int = 0
    stranded_trips: int = 0
    _travel_times: deque = field(default_factory=lambda: deque(maxlen=500))
    _delay_ratios: deque = field(default_factory=lambda: deque(maxlen=500))

    def record_trip(self, travel_s: float, free_flow_s: float) -> None:
        self.completed_trips += 1
        self._travel_times.append(travel_s)
        if free_flow_s > 1.0:
            self._delay_ratios.append(travel_s / free_flow_s)

    def record_stranded(self) -> None:
        self.stranded_trips += 1

    def snapshot(self, sim) -> dict:
        vehicles = sim.vehicles
        speeds = [v.speed_ms for v in vehicles]
        avg_speed_kph = (sum(speeds) / len(speeds) * 3.6) if speeds else 0.0

        occupied = [e for e in sim.network.edges.values() if e.occupancy > 0]
        total_edges = len(sim.network.edges)
        congestion = (
            sum(e.congestion for e in occupied) / len(occupied) if occupied else 0.0
        )
        top = sorted(occupied, key=lambda e: e.congestion, reverse=True)[:8]

        avg_tt = (
            sum(self._travel_times) / len(self._travel_times) if self._travel_times else 0.0
        )
        delay = (
            sum(self._delay_ratios) / len(self._delay_ratios) if self._delay_ratios else 1.0
        )

        return {
            "sim_time_s": round(sim.sim_time, 1),
            "vehicle_count": len(vehicles),
            "waiting_count": sum(1 for v in vehicles if v.waiting),
            "avg_speed_kph": round(avg_speed_kph, 1),
            "avg_travel_time_s": round(avg_tt, 1),
            "delay_index": round(delay, 2),          # 1.0 = free flow
            "congestion": round(congestion, 3),      # mean density on occupied roads
            "completed_trips": self.completed_trips,
            "stranded_trips": self.stranded_trips,
            "road_utilization": round(len(occupied) / total_edges, 3) if total_edges else 0.0,
            "closed_roads": sum(1 for e in sim.network.edges.values() if e.closed),
            "most_congested": [
                {
                    "edge": e.id,
                    "way": e.way_id,
                    "name": e.name or e.highway,
                    "congestion": round(e.congestion, 2),
                    "occupancy": e.occupancy,
                }
                for e in top
            ],
        }
