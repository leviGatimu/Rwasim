"""Directed road graph built from an OSM GeoJSON extract.

Ways are split at shared nodes so every intersection is a graph node. Each
drivable direction becomes one Edge. The graph is pure data + routing; it has
no knowledge of rendering or the web layer.
"""
from __future__ import annotations

import heapq
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .geometry import haversine_m, polyline_lengths

# free-flow speed (kph) and default lanes per direction by highway class
CLASS_SPEED = {
    "motorway": 100, "trunk": 80, "primary": 60, "secondary": 50,
    "tertiary": 40, "unclassified": 30,
    "motorway_link": 50, "trunk_link": 50, "primary_link": 40,
    "secondary_link": 40, "tertiary_link": 30,
}
CLASS_LANES = {
    "motorway": 2, "trunk": 2, "primary": 2, "secondary": 1,
    "tertiary": 1, "unclassified": 1,
}
JAM_SPACING_M = 7.5  # average space one queued vehicle occupies
MIN_SPEED_FACTOR = 0.08  # traffic never fully freezes (crawling jam)


@dataclass
class Edge:
    id: int
    way_id: int
    src: int
    dst: int
    name: str | None
    highway: str
    coords: list[list[float]]          # polyline, src -> dst
    cum: list[float] = field(repr=False, default_factory=list)
    length_m: float = 0.0
    lanes: int = 1
    speed_kph: float = 40.0
    base_lanes: int = 1
    base_speed_kph: float = 40.0
    closed: bool = False
    closure: str | None = None         # 'temporary' | 'permanent' | 'construction' | 'emergency'
    occupancy: int = 0                 # vehicles currently on the edge

    @property
    def jam_capacity(self) -> float:
        return max(1.0, self.lanes * self.length_m / JAM_SPACING_M)

    @property
    def congestion(self) -> float:
        """0 = empty, 1 = jammed."""
        return min(1.0, self.occupancy / self.jam_capacity)

    def current_speed_ms(self, weather_factor: float = 1.0) -> float:
        """Greenshields-style speed under current density."""
        factor = max(MIN_SPEED_FACTOR, 1.0 - self.congestion)
        return (self.speed_kph / 3.6) * factor * weather_factor

    def free_flow_time_s(self) -> float:
        return self.length_m / (self.base_speed_kph / 3.6)


class RoadNetwork:
    def __init__(self) -> None:
        self.edges: dict[int, Edge] = {}
        self.node_coords: dict[int, tuple[float, float]] = {}
        self.out_edges: dict[int, list[int]] = defaultdict(list)
        self.in_edges: dict[int, list[int]] = defaultdict(list)
        self.routable_nodes: list[int] = []  # largest strongly connected component

    # ---------------------------------------------------------------- build
    @classmethod
    def from_geojson(cls, path: str | Path) -> "RoadNetwork":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        net = cls()
        node_use: dict[int, int] = defaultdict(int)
        ways = []
        for feat in data["features"]:
            props = feat["properties"]
            nodes = props["nodes"]
            coords = feat["geometry"]["coordinates"]
            if len(nodes) != len(coords) or len(nodes) < 2:
                continue
            ways.append((props, nodes, coords))
            for n in nodes:
                node_use[n] += 1

        eid = 0
        for props, nodes, coords in ways:
            hw = props.get("highway") or "unclassified"
            speed = props.get("maxspeed") or CLASS_SPEED.get(hw, 40)
            lanes_total = props.get("lanes")
            oneway = props.get("oneway", False)
            if props.get("reversed"):
                nodes = list(reversed(nodes))
                coords = list(reversed(coords))
            if lanes_total:
                lanes_dir = max(1, lanes_total if oneway else lanes_total // 2)
            else:
                lanes_dir = CLASS_LANES.get(hw.replace("_link", ""), 1)

            # split at interior nodes shared with other ways
            cut = [0]
            for i in range(1, len(nodes) - 1):
                if node_use[nodes[i]] > 1:
                    cut.append(i)
            cut.append(len(nodes) - 1)

            for a, b in zip(cut, cut[1:]):
                seg_nodes = nodes[a : b + 1]
                seg_coords = coords[a : b + 1]
                for n, c in zip(seg_nodes, seg_coords):
                    net.node_coords.setdefault(n, (c[0], c[1]))
                directions = [(seg_nodes, seg_coords)]
                if not oneway:
                    directions.append(
                        (list(reversed(seg_nodes)), list(reversed(seg_coords)))
                    )
                for d_nodes, d_coords in directions:
                    cum = polyline_lengths(d_coords)
                    if cum[-1] < 1.0:
                        continue
                    edge = Edge(
                        id=eid, way_id=props["id"], src=d_nodes[0], dst=d_nodes[-1],
                        name=props.get("name"), highway=hw,
                        coords=d_coords, cum=cum, length_m=cum[-1],
                        lanes=lanes_dir, speed_kph=float(speed),
                        base_lanes=lanes_dir, base_speed_kph=float(speed),
                    )
                    net.edges[eid] = edge
                    net.out_edges[edge.src].append(eid)
                    net.in_edges[edge.dst].append(eid)
                    eid += 1

        net.routable_nodes = net._largest_scc()
        return net

    def _largest_scc(self) -> list[int]:
        """Kosaraju's algorithm (iterative) — largest strongly connected component."""
        order: list[int] = []
        seen: set[int] = set()
        for start in self.out_edges:
            if start in seen:
                continue
            stack = [(start, iter(self.out_edges.get(start, [])))]
            seen.add(start)
            while stack:
                node, it = stack[-1]
                advanced = False
                for e in it:
                    nxt = self.edges[e].dst
                    if nxt not in seen:
                        seen.add(nxt)
                        stack.append((nxt, iter(self.out_edges.get(nxt, []))))
                        advanced = True
                        break
                if not advanced:
                    order.append(node)
                    stack.pop()

        best: list[int] = []
        assigned: set[int] = set()
        for start in reversed(order):
            if start in assigned:
                continue
            comp = [start]
            assigned.add(start)
            stack2 = [start]
            while stack2:
                node = stack2.pop()
                for e in self.in_edges.get(node, []):
                    prv = self.edges[e].src
                    if prv not in assigned:
                        assigned.add(prv)
                        comp.append(prv)
                        stack2.append(prv)
            if len(comp) > len(best):
                best = comp
        return best

    # ------------------------------------------------------- spatial lookup
    _grid: dict[tuple[int, int], list[int]] | None = None
    _GRID_DEG = 0.003  # ~330 m cells

    def nearest_node(self, lon: float, lat: float) -> int | None:
        """Nearest node that has outgoing edges, via a lazy spatial grid."""
        if self._grid is None:
            grid: dict[tuple[int, int], list[int]] = {}
            for n in self.out_edges:
                x, y = self.node_coords[n]
                grid.setdefault((int(x / self._GRID_DEG), int(y / self._GRID_DEG)), []).append(n)
            self._grid = grid
        cx, cy = int(lon / self._GRID_DEG), int(lat / self._GRID_DEG)
        for ring in range(0, 8):
            best, best_d = None, float("inf")
            for dx in range(-ring, ring + 1):
                for dy in range(-ring, ring + 1):
                    if max(abs(dx), abs(dy)) != ring:
                        continue
                    for n in self._grid.get((cx + dx, cy + dy), []):
                        d = haversine_m(self.node_coords[n], (lon, lat))
                        if d < best_d:
                            best, best_d = n, d
            if best is not None:
                return best
        return None

    def route_time_s(self, src: int, dst: int, weather_factor: float = 1.0) -> float | None:
        """Congestion-aware travel time estimate along the best current route."""
        path = self.astar(src, dst, weather_factor)
        if path is None:
            return None
        return sum(
            self.edges[e].length_m / max(self.edges[e].current_speed_ms(weather_factor), 0.5)
            for e in path
        )

    # -------------------------------------------------------------- routing
    def astar(self, src: int, dst: int, weather_factor: float = 1.0) -> list[int] | None:
        """Congestion-aware A*. Returns a list of edge ids, or None."""
        if src == dst:
            return []
        dst_coord = self.node_coords[dst]
        max_ms = 100 / 3.6
        open_q: list[tuple[float, int]] = [(0.0, src)]
        g: dict[int, float] = {src: 0.0}
        came: dict[int, int] = {}  # node -> edge id used to reach it
        closed: set[int] = set()
        while open_q:
            _, node = heapq.heappop(open_q)
            if node == dst:
                path: list[int] = []
                while node != src:
                    e = came[node]
                    path.append(e)
                    node = self.edges[e].src
                path.reverse()
                return path
            if node in closed:
                continue
            closed.add(node)
            for eid in self.out_edges.get(node, []):
                edge = self.edges[eid]
                if edge.closed:
                    continue
                speed = edge.current_speed_ms(weather_factor)
                cost = g[node] + edge.length_m / max(speed, 0.5)
                nxt = edge.dst
                if cost < g.get(nxt, float("inf")):
                    g[nxt] = cost
                    came[nxt] = eid
                    h = haversine_m(self.node_coords[nxt], dst_coord) / max_ms
                    heapq.heappush(open_q, (cost + h, nxt))
        return None

    # ---------------------------------------------------------- edit ops
    def close_edges_of_way(self, way_id: int, closure: str) -> list[int]:
        touched = []
        for e in self.edges.values():
            if e.way_id == way_id:
                e.closed = True
                e.closure = closure
                touched.append(e.id)
        return touched

    def reopen_way(self, way_id: int) -> list[int]:
        touched = []
        for e in self.edges.values():
            if e.way_id == way_id and e.closed:
                e.closed = False
                e.closure = None
                touched.append(e.id)
        return touched

    def set_way_lanes(self, way_id: int, lanes: int) -> None:
        for e in self.edges.values():
            if e.way_id == way_id:
                e.lanes = max(1, lanes)

    def set_way_speed(self, way_id: int, speed_kph: float) -> None:
        for e in self.edges.values():
            if e.way_id == way_id:
                e.speed_kph = max(5.0, float(speed_kph))
