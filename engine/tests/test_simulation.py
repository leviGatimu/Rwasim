"""Headless smoke tests against the real Kigali extract."""
from pathlib import Path

import pytest

from rwasim_engine import RoadNetwork, Simulation

DATA = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def network() -> RoadNetwork:
    return RoadNetwork.from_geojson(DATA / "kigali_roads.geojson")


@pytest.fixture()
def sim(network: RoadNetwork) -> Simulation:
    return Simulation(
        network, signals_path=DATA / "kigali_signals.geojson", seed=42
    )


def test_network_loads(network: RoadNetwork) -> None:
    assert len(network.edges) > 3000
    assert len(network.routable_nodes) > 500


def test_routing_works(network: RoadNetwork, sim: Simulation) -> None:
    rng_nodes = sim._routable
    found = 0
    for i in range(0, 40, 2):
        path = network.astar(rng_nodes[i], rng_nodes[-(i + 1)])
        if path:
            found += 1
            # path must be edge-connected
            for a, b in zip(path, path[1:]):
                assert network.edges[a].dst == network.edges[b].src
    assert found > 10


def test_vehicles_spawn_and_move(sim: Simulation) -> None:
    for _ in range(200):
        sim.tick(0.5)
    assert len(sim.vehicles) > 50
    moving = [v for v in sim.vehicles if v.speed_ms > 0]
    assert len(moving) > len(sim.vehicles) * 0.5
    snap = sim.snapshot()
    assert snap["metrics"]["avg_speed_kph"] > 5


def test_trips_complete(sim: Simulation) -> None:
    for _ in range(1200):
        sim.tick(0.5)
    assert sim.metrics.completed_trips > 20


def test_closure_causes_reroute(sim: Simulation) -> None:
    for _ in range(100):
        sim.tick(0.5)
    # close the busiest way currently in use
    busiest = max(
        (e for e in sim.network.edges.values() if e.occupancy > 0),
        key=lambda e: e.occupancy,
    )
    affected_before = [
        v.id for v in sim.vehicles
        if any(sim.network.edges[e].way_id == busiest.way_id
               for e in v.route[v.route_idx:])
    ]
    sim.close_way(busiest.way_id, "temporary")
    closed_edges = {
        e.id for e in sim.network.edges.values() if e.way_id == busiest.way_id
    }
    # nobody's remaining route (beyond their current edge) may use the closed way
    for v in sim.vehicles:
        assert not (set(v.route[v.route_idx + 1:]) & closed_edges)
    for _ in range(100):
        sim.tick(0.5)
    assert len(affected_before) > 0
    # reopen restores the edges
    sim.reopen_way(busiest.way_id)
    assert not any(
        e.closed for e in sim.network.edges.values() if e.way_id == busiest.way_id
    )


def test_scenarios_change_behaviour(sim: Simulation) -> None:
    sim.set_scenario("heavy_rain")
    assert sim.weather_factor < 1.0
    sim.set_scenario("accident")
    assert any(e.closed for e in sim.network.edges.values())
    sim.set_scenario("normal")
    assert not any(e.closed for e in sim.network.edges.values())


def test_traffic_lights_cycle(sim: Simulation) -> None:
    node = sim.add_light(30.06, -1.95)
    assert node is not None
    light = sim.lights[node]
    states = set()
    for _ in range(400):
        light.tick(0.5)
        states.add(light.snapshot()["state"])
    assert "green_a" in states and "green_b" in states


def test_reset(sim: Simulation) -> None:
    for _ in range(50):
        sim.tick(0.5)
    sim.close_way(next(iter(sim.network.edges.values())).way_id)
    sim.reset()
    assert not sim.vehicles
    assert sim.sim_time == 0.0
    assert not any(e.closed for e in sim.network.edges.values())
