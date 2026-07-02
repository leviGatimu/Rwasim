"""RWASIM engine — headless agent-based traffic simulation for the Rwanda
Digital Twin. No rendering or web dependencies; drive it with tick()/snapshot().
"""
from .districts import DistrictIndex
from .network import RoadNetwork
from .population import Population
from .scenarios import SCENARIOS
from .simulation import Simulation
from .vehicles import VEHICLE_TYPES

__all__ = [
    "RoadNetwork", "Simulation", "DistrictIndex", "Population",
    "SCENARIOS", "VEHICLE_TYPES",
]
__version__ = "0.1.0"
