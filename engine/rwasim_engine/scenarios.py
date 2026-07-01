"""Scenario system. A scenario is a named set of simulation parameters plus
optional simulation-driven events (e.g. an accident closes a random major road).
Everything a scenario does flows through normal engine mechanics — nothing is
faked at the rendering layer.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    description: str
    spawn_multiplier: float = 1.0     # demand scaling
    weather_factor: float = 1.0       # global speed factor (rain, fog...)
    type_weights: dict = field(default_factory=dict)  # override vehicle mix
    accident: bool = False            # close a random major edge temporarily
    surge_trips: int = 0              # one-off burst of trips to a single venue


DEFAULT_TYPE_WEIGHTS = {
    "car": 0.48, "moto": 0.30, "bus": 0.10, "truck": 0.08,
    "emergency": 0.01, "police": 0.02, "government": 0.01,
}

SCENARIOS: dict[str, Scenario] = {
    s.key: s
    for s in [
        Scenario(
            key="normal", name="Normal Day",
            description="Baseline weekday traffic across Kigali.",
        ),
        Scenario(
            key="rush_hour", name="Morning Rush Hour",
            description="Peak commuter demand — heavy inbound flows.",
            spawn_multiplier=2.6,
        ),
        Scenario(
            key="heavy_rain", name="Heavy Rain",
            description="Rainy-season downpour: slower speeds, cautious driving.",
            spawn_multiplier=0.9, weather_factor=0.6,
        ),
        Scenario(
            key="accident", name="Accident",
            description="A collision closes a major road segment; traffic reroutes.",
            spawn_multiplier=1.2, accident=True,
        ),
        Scenario(
            key="football_match", name="Football Match",
            description="Crowd surge converging on Amahoro Stadium.",
            spawn_multiplier=1.4, surge_trips=250,
        ),
        Scenario(
            key="vip_convoy", name="VIP Convoy",
            description="Escorted convoy with police priority movement.",
            spawn_multiplier=1.1,
            type_weights={**DEFAULT_TYPE_WEIGHTS, "police": 0.10, "government": 0.06},
        ),
    ]
}


def pick_vehicle_type(rng: random.Random, scenario: Scenario) -> str:
    weights = scenario.type_weights or DEFAULT_TYPE_WEIGHTS
    types = list(weights)
    return rng.choices(types, weights=[weights[t] for t in types], k=1)[0]
