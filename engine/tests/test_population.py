"""Population + schedule engine tests against the real Kigali data."""
from pathlib import Path

import pytest

from rwasim_engine import DistrictIndex, Population, RoadNetwork, Simulation

DATA = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def network() -> RoadNetwork:
    return RoadNetwork.from_geojson(DATA / "kigali_roads.geojson")


@pytest.fixture(scope="module")
def districts(network) -> DistrictIndex:
    return DistrictIndex(DATA / "rwanda_districts.geojson", network)


@pytest.fixture()
def sim(network, districts) -> Simulation:
    s = Simulation(
        network,
        signals_path=DATA / "kigali_signals.geojson",
        seed=5,
        base_spawn_per_s=0.5,   # citizens are the demand now
        max_vehicles=2500,
    )
    pop = Population(
        network, districts, DATA / "kigali_places.geojson", count=1200, seed=5
    )
    s.attach_population(pop)
    return s


def test_generation_is_grounded(sim: Simulation) -> None:
    pop = sim.population
    assert len(pop.citizens) == 1200
    districts = {c.home_district for c in pop.citizens.values()}
    assert districts <= {"Gasabo", "Kicukiro", "Nyarugenge"}
    # census weighting: Gasabo is the most populous district
    per = {d: 0 for d in districts}
    for c in pop.citizens.values():
        per[c.home_district] += 1
    assert per["Gasabo"] == max(per.values())
    workers = [c for c in pop.citizens.values() if c.work_node is not None]
    assert len(workers) > 500
    assert any(c.work_name for c in workers)  # real OSM places as workplaces
    students = [c for c in pop.citizens.values() if c.occupation == "student"]
    assert students and all(c.age <= 22 for c in students)


def test_rush_hour_emerges(sim: Simulation) -> None:
    # simulate 06:00 → 09:00 with 1s ticks
    for _ in range(3 * 3600):
        sim.tick(1.0)
    summary = sim.population.summary()
    # by 09:00 most workers should have reached work or be en route
    assert summary["at_work"] > 300
    assert summary["trips_started"] > 500
    citizen_vehicles = [v for v in sim.vehicles if v.citizen_id is not None]
    total = summary["commuting"]
    assert total >= len(citizen_vehicles)  # walkers/bus riders commute unrendered
    assert summary["avg_commute_s"] > 0


def test_full_day_cycle(sim: Simulation) -> None:
    for _ in range(int(19.5 * 3600 / 4)):  # 06:00 → ~01:30 next day, dt=4
        sim.tick(4.0)
    summary = sim.population.summary()
    # late night: the city sleeps
    assert summary["at_home"] > 1000
    assert summary["trips_completed"] > 1000


def test_profile_and_sample(sim: Simulation) -> None:
    cid = sim.population.sample_id(prefer_active=False)
    profile = sim.population.profile(cid)
    assert profile is not None
    assert profile["home_district"] in ("Gasabo", "Kicukiro", "Nyarugenge")
    assert profile["mode"] in ("car", "moto", "bus", "walk")
    if profile["occupation"] not in ("home",):
        assert profile["leaves_home"] is not None
    assert sim.population.profile(1) is None
