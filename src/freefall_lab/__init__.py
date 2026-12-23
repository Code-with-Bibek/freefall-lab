"""freefall-lab: educational skydiving / parachute descent physics."""
from .physics import (CANOPY_DRAG_AREA, PRESETS, Result, Sample, Scenario,
                      air_density, gravity, simulate, terminal_velocity)

__version__ = "0.1.0"
__all__ = ["CANOPY_DRAG_AREA", "PRESETS", "Result", "Sample", "Scenario",
           "air_density", "gravity", "simulate", "terminal_velocity",
           "__version__"]
