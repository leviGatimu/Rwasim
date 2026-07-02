"""Synthetic population: citizens with homes, jobs, and daily schedules.

Nothing moves randomly. Every trip on the road exists because a citizen
decided to go somewhere: to work in the morning, home in the evening, out to
a market or restaurant after. Rush hour is not a parameter — it emerges from
thousands of departure times.

Homes are placed on minor roads weighted by the real 2022 census populations
of Kigali's districts. Workplaces and errand destinations are real places
from OpenStreetMap (schools, hospitals, markets, offices...).

Privacy: citizens are entirely synthetic — no real person is represented.
"""
from __future__ import annotations

import heapq
import json
import random
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from .geometry import haversine_m

DAY_S = 86_400
SIM_DAY_START_CLOCK_S = 6 * 3600  # sim t=0 is 06:00

WALK_SPEED_MS = 1.4
WALK_DETOUR = 1.35
BUS_WAIT_S = 480          # average wait + stops overhead until real routes exist (V2.2)
BUS_SLOWDOWN = 1.35

# occupation → (workplace categories, depart clock mean/sd, return clock mean/sd)
OCCUPATIONS: dict[str, tuple[list[str], float, float, float, float]] = {
    "student":       (["school", "university"],        6.6, 0.4, 16.5, 0.6),
    "teacher":       (["school", "university"],        6.3, 0.4, 17.0, 0.7),
    "health worker": (["hospital", "clinic"],          6.6, 1.0, 17.5, 1.0),
    "trader":        (["market"],                      6.1, 0.5, 18.5, 1.0),
    "shopkeeper":    (["shop"],                        7.5, 0.7, 19.0, 1.0),
    "civil servant": (["government", "police"],        6.8, 0.5, 17.3, 0.5),
    "office worker": (["office", "bank"],              7.0, 0.6, 17.8, 0.7),
    "service worker":(["restaurant", "fuel"],          8.0, 1.4, 20.0, 1.4),
    "driver":        (["bus_terminal", "fuel"],        6.0, 0.5, 19.5, 1.0),
}
ERRAND_CATEGORIES = ["market", "shop", "restaurant", "worship"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

INCOME_MODE_WEIGHTS = {
    "high":   {"car": 0.68, "moto": 0.12, "bus": 0.15, "walk": 0.05},
    "medium": {"car": 0.28, "moto": 0.32, "bus": 0.30, "walk": 0.10},
    "low":    {"car": 0.04, "moto": 0.28, "bus": 0.38, "walk": 0.30},
}


@dataclass
class Citizen:
    id: int
    age: int
    occupation: str          # one of OCCUPATIONS or "home"
    income: str              # low | medium | high
    mode: str                # car | moto | bus | walk
    home_node: int
    home_district: str
    work_node: int | None = None
    work_district: str | None = None
    work_name: str | None = None
    depart_work_s: float | None = None   # seconds from sim t=0 (06:00)
    depart_home_s: float | None = None
    errand: tuple[str, int, str | None] | None = None  # (category, node, name)
    shopping_day: str = "Saturday"
    nearest_hospital: str | None = None
    nearest_school: str | None = None
    status: str = "at home"  # at home | commuting | at work | out in the city
    in_transit_mode: str | None = None
    commute_started: float | None = None


def _clock(seconds_from_start: float) -> str:
    total = int(seconds_from_start + SIM_DAY_START_CLOCK_S) % DAY_S
    return f"{total // 3600:02d}:{(total % 3600) // 60:02d}"


class Population:
    """Generates citizens and drives their daily schedules through the sim."""

    def __init__(
        self,
        network,
        districts,                      # DistrictIndex
        places_path: str | Path,
        count: int = 20_000,
        seed: int = 11,
        max_spawns_per_tick: int = 30,
    ) -> None:
        self.rng = random.Random(seed)
        self.network = network
        self.max_spawns_per_tick = max_spawns_per_tick
        self.citizens: dict[int, Citizen] = {}
        self._events: list[tuple[float, int, int, str]] = []  # (t, seq, citizen, kind)
        self._seq = 0
        self._day_end = float(DAY_S - SIM_DAY_START_CLOCK_S)
        self._day = 0
        self.commute_times = deque(maxlen=800)  # (duration_s, mode)
        self.trips_started = 0
        self.trips_completed = 0

        places = self._load_places(places_path)
        home_pools = self._home_pools(districts)
        self._generate(count, places, home_pools, districts)
        self._schedule_day(day=0)

    # ------------------------------------------------------------ building
    def _load_places(self, path: str | Path) -> dict[str, list[tuple[int, str | None]]]:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        by_cat: dict[str, list[tuple[int, str | None]]] = {}
        for feat in data["features"]:
            lon, lat = feat["geometry"]["coordinates"]
            node = self.network.nearest_node(lon, lat)
            if node is None:
                continue
            props = feat["properties"]
            by_cat.setdefault(props["category"], []).append((node, props.get("name")))
        return by_cat

    def _home_pools(self, districts) -> dict[str, list[int]]:
        """Candidate home nodes per district: minor-road nodes only."""
        pools: dict[str, list[int]] = {}
        minor = ("unclassified", "tertiary", "tertiary_link", "residential")
        for edge in self.network.edges.values():
            if edge.highway not in minor:
                continue
            name = districts.edge_district.get(edge.id)
            if name is None or districts.districts[name].get("population") is None:
                continue
            pools.setdefault(name, []).append(edge.src)
        return pools

    def _generate(self, count, places, home_pools, districts) -> None:
        weighted = [
            (name, districts.districts[name]["population"])
            for name in home_pools
        ]
        names = [w[0] for w in weighted]
        weights = [w[1] for w in weighted]
        occupations = list(OCCUPATIONS)
        hospitals = places.get("hospital", []) + places.get("clinic", [])
        schools = places.get("school", [])

        cid = 100_000
        for _ in range(count):
            district = self.rng.choices(names, weights=weights, k=1)[0]
            home = self.rng.choice(home_pools[district])
            age = self._sample_age()

            if age <= 22:
                occupation = "student"
            elif age >= 63 or self.rng.random() < 0.18:
                occupation = "home"
            else:
                occupation = self.rng.choice(occupations[1:])  # skip student

            income = self._income_for(occupation)
            c = Citizen(
                id=cid, age=age, occupation=occupation, income=income,
                mode="walk", home_node=home, home_district=district,
                shopping_day=self.rng.choice(WEEKDAYS[4:] + ["Saturday"]),
            )
            cid += 1

            if occupation != "home":
                cats, dep_m, dep_sd, ret_m, ret_sd = OCCUPATIONS[occupation]
                pool = [p for cat in cats for p in places.get(cat, [])]
                if pool:
                    c.work_node, c.work_name = self.rng.choice(pool)
                    c.work_district = self._district_of(districts, c.work_node)
                    c.depart_work_s = self._clock_offset(self.rng.gauss(dep_m, dep_sd))
                    c.depart_home_s = self._clock_offset(self.rng.gauss(ret_m, ret_sd))
                    if c.depart_home_s <= c.depart_work_s + 3600:
                        c.depart_home_s = c.depart_work_s + 6 * 3600

            dist = (
                haversine_m(
                    self.network.node_coords[c.home_node],
                    self.network.node_coords[c.work_node],
                )
                if c.work_node is not None
                else 0.0
            )
            c.mode = self._pick_mode(income, dist)

            if c.work_node is not None and self.rng.random() < 0.35:
                cat = self.rng.choice(
                    [e for e in ERRAND_CATEGORIES if places.get(e)] or ["market"]
                )
                options = places.get(cat)
                if options:
                    node, name = self.rng.choice(options)
                    c.errand = (cat, node, name)

            home_xy = self.network.node_coords[c.home_node]
            if hospitals:
                c.nearest_hospital = min(
                    hospitals,
                    key=lambda p: haversine_m(self.network.node_coords[p[0]], home_xy),
                )[1]
            if schools and c.occupation == "student":
                c.nearest_school = c.work_name

            self.citizens[c.id] = c

    def _sample_age(self) -> int:
        # young population, roughly Rwandan shape (median ~20, we skip under-6)
        r = self.rng.random()
        if r < 0.34:
            return self.rng.randint(6, 22)
        if r < 0.85:
            return self.rng.randint(23, 55)
        return self.rng.randint(56, 80)

    def _income_for(self, occupation: str) -> str:
        table = {
            "student": ("low", 0.8, "medium"),
            "home": ("low", 0.7, "medium"),
            "trader": ("low", 0.5, "medium"),
            "service worker": ("low", 0.55, "medium"),
            "driver": ("low", 0.5, "medium"),
            "shopkeeper": ("medium", 0.7, "low"),
            "teacher": ("medium", 0.75, "low"),
            "health worker": ("medium", 0.6, "high"),
            "civil servant": ("medium", 0.65, "high"),
            "office worker": ("medium", 0.55, "high"),
        }
        first, p, second = table.get(occupation, ("medium", 0.6, "low"))
        return first if self.rng.random() < p else second

    def _pick_mode(self, income: str, commute_dist_m: float) -> str:
        if 0 < commute_dist_m < 1200:
            return "walk" if self.rng.random() < 0.7 else "moto"
        weights = INCOME_MODE_WEIGHTS[income]
        modes = list(weights)
        return self.rng.choices(modes, weights=[weights[m] for m in modes], k=1)[0]

    @staticmethod
    def _clock_offset(clock_hours: float) -> float:
        """Clock time (hours) → seconds from sim t=0, clamped into the sim day."""
        return max(30.0, clock_hours * 3600 - SIM_DAY_START_CLOCK_S)

    def _district_of(self, districts, node: int) -> str | None:
        for eid in self.network.out_edges.get(node, []):
            name = districts.edge_district.get(eid)
            if name:
                return name
        return None

    # ---------------------------------------------------------- scheduling
    def _push(self, t: float, citizen_id: int, kind: str) -> None:
        self._seq += 1
        heapq.heappush(self._events, (t, self._seq, citizen_id, kind))

    def _schedule_day(self, day: int) -> None:
        base = day * DAY_S
        for c in self.citizens.values():
            if c.depart_work_s is not None:
                self._push(base + c.depart_work_s, c.id, "depart_work")

    def tick(self, sim) -> None:
        now = sim.sim_time
        if now >= self._day_end:
            self._day += 1
            self._day_end += DAY_S
            for c in self.citizens.values():
                c.status = "at home"
                c.in_transit_mode = None
            self._events.clear()
            self._schedule_day(self._day)

        spawned = 0
        while self._events and self._events[0][0] <= now:
            t, _, cid, kind = heapq.heappop(self._events)
            c = self.citizens.get(cid)
            if c is None:
                continue
            if kind == "arrive":
                self._on_arrival(sim, c, now)
                continue
            if spawned >= self.max_spawns_per_tick or len(sim.vehicles) >= sim.max_vehicles:
                self._push(now + 45.0, cid, kind)  # brief delay, try again
                continue
            if self._depart(sim, c, kind, now):
                spawned += 1

    def _depart(self, sim, c: Citizen, kind: str, now: float) -> bool:
        if kind == "depart_work":
            origin, dest, purpose = c.home_node, c.work_node, "work"
        elif kind == "depart_home":
            origin = c.errand[1] if c.status == "out in the city" and c.errand else c.work_node
            dest, purpose = c.home_node, "home"
        elif kind == "depart_errand":
            if not c.errand:
                return False
            origin, dest, purpose = c.work_node, c.errand[1], "errand"
        else:
            return False
        if origin is None or dest is None or origin == dest:
            self._on_arrival(sim, c, now, purpose_override=purpose)
            return False

        c.status = "commuting"
        c.in_transit_mode = c.mode
        c.commute_started = now
        c._pending_purpose = purpose  # type: ignore[attr-defined]
        self.trips_started += 1

        if c.mode in ("car", "moto"):
            if sim.spawn_citizen_vehicle(c.id, origin, dest, c.mode, purpose):
                return True
            # fall through to a time estimate if no route / at capacity

        duration = self._estimated_duration(sim, origin, dest, c.mode)
        self._push(now + duration, c.id, "arrive")
        return False

    def _estimated_duration(self, sim, origin: int, dest: int, mode: str) -> float:
        if mode == "walk":
            direct = haversine_m(
                self.network.node_coords[origin], self.network.node_coords[dest]
            )
            return max(60.0, direct * WALK_DETOUR / WALK_SPEED_MS)
        t = self.network.route_time_s(origin, dest, sim.weather_factor)
        if t is None:
            return 900.0
        if mode == "bus":
            return t * BUS_SLOWDOWN + BUS_WAIT_S
        return t

    # ------------------------------------------------------------ arrivals
    def on_vehicle_arrival(self, sim, citizen_id: int) -> None:
        c = self.citizens.get(citizen_id)
        if c is not None:
            self._on_arrival(sim, c, sim.sim_time)

    def _on_arrival(self, sim, c: Citizen, now: float, purpose_override: str | None = None) -> None:
        purpose = purpose_override or getattr(c, "_pending_purpose", "home")
        if c.commute_started is not None:
            self.commute_times.append((now - c.commute_started, c.mode))
            c.commute_started = None
        self.trips_completed += 1
        c.in_transit_mode = None
        day_base = self._day * DAY_S

        if purpose == "work":
            c.status = "at work"
            if c.depart_home_s is not None:
                leave = max(day_base + c.depart_home_s, now + 1800)
                if c.errand and self.rng.random() < 0.8:
                    self._push(leave, c.id, "depart_errand")
                else:
                    self._push(leave, c.id, "depart_home")
        elif purpose == "errand":
            c.status = "out in the city"
            dwell = self.rng.uniform(1800, 5400)
            self._push(now + dwell, c.id, "depart_home")
        else:
            c.status = "at home"

    def reset(self) -> None:
        """Back to 06:00 day zero: everyone home, schedules rebuilt."""
        self._events.clear()
        self._day = 0
        self._day_end = float(DAY_S - SIM_DAY_START_CLOCK_S)
        self.commute_times.clear()
        self.trips_started = 0
        self.trips_completed = 0
        for c in self.citizens.values():
            c.status = "at home"
            c.in_transit_mode = None
            c.commute_started = None
        self._schedule_day(day=0)

    # ------------------------------------------------------------- queries
    def summary(self) -> dict:
        counts = {"at home": 0, "commuting": 0, "at work": 0, "out in the city": 0}
        modes = {"car": 0, "moto": 0, "bus": 0, "walk": 0}
        for c in self.citizens.values():
            counts[c.status] += 1
            if c.in_transit_mode:
                modes[c.in_transit_mode] += 1
        recent = list(self.commute_times)
        avg_commute = sum(d for d, _ in recent) / len(recent) if recent else 0.0
        return {
            "total": len(self.citizens),
            **{k.replace(" ", "_"): v for k, v in counts.items()},
            "in_transit_by_mode": modes,
            "avg_commute_s": round(avg_commute),
            "trips_started": self.trips_started,
            "trips_completed": self.trips_completed,
        }

    def profile(self, citizen_id: int) -> dict | None:
        c = self.citizens.get(citizen_id)
        if c is None:
            return None
        return {
            "id": c.id,
            "age": c.age,
            "occupation": c.occupation,
            "income": c.income,
            "mode": c.mode,
            "home_district": c.home_district,
            "work_district": c.work_district,
            "workplace": c.work_name,
            "leaves_home": _clock(c.depart_work_s) if c.depart_work_s is not None else None,
            "returns_home": _clock(c.depart_home_s) if c.depart_home_s is not None else None,
            "evening_stop": c.errand[2] or c.errand[0] if c.errand else None,
            "weekly_shopping": c.shopping_day,
            "nearest_hospital": c.nearest_hospital,
            "school": c.nearest_school,
            "status": c.status + (f" ({c.in_transit_mode})" if c.in_transit_mode else ""),
        }

    def sample_id(self, prefer_active: bool = True) -> int | None:
        if not self.citizens:
            return None
        ids = list(self.citizens)
        if prefer_active:
            active = [i for i in ids if self.citizens[i].status != "at home"]
            if active:
                return self.rng.choice(active)
        return self.rng.choice(ids)
