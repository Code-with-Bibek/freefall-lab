"""Example: how exit altitude changes freefall time (belly preset).

Run: PYTHONPATH=src python3 examples/compare_exit_altitudes.py
"""
from freefall_lab import Scenario, simulate

for exit_alt in (2000, 3000, 4000, 5000, 6000):
    s = simulate(Scenario.preset("belly", exit_altitude_m=exit_alt)).summary
    print(f"exit {exit_alt:5d} m  freefall {s['freefall_time_s']:6.1f} s  "
          f"max {s['max_speed_kmh']:6.1f} km/h  "
          f"opening shock {s['opening_shock_g']:.2f} g  "
          f"drift {s['wind_drift_m']:.0f} m")
