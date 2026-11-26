"""NetArchitect: Algorithmic Network Planning & Self-Explaining Architecture Engine.

Course: CIC-307 Computer Networks Mini-Project (MAIT)
"""

from .engine import NetArchitectEngine
from .exceptions import (
    AddressSpaceExhaustionError,
    InvalidParameterError,
    NetArchitectError,
    PhysicalDistanceViolationError,
)
from .presets import get_preset, list_presets

__all__ = [
    "NetArchitectEngine",
    "NetArchitectError",
    "PhysicalDistanceViolationError",
    "AddressSpaceExhaustionError",
    "InvalidParameterError",
    "get_preset",
    "list_presets",
]

__version__ = "1.0.0"
