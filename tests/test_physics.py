import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from freefall_lab import (Scenario, air_density, gravity, simulate,
                          terminal_velocity)
from freefall_lab.physics import G0, PRESETS


class TestAtmosphere(unittest.TestCase):
    def test_sea_level_density(self):
        self.assertAlmostEqual(air_density(0), 1.225, places=6)

    def test_density_decreases_with_altitude(self):
        alts = [0, 1000, 4000, 8000, 11000, 15000, 20000]
        densities = [air_density(a) for a in alts]
        self.assertTrue(all(b < a for a, b in zip(densities, densities[1:])))

    def test_density_at_4000m_isa(self):
        # ISA table value ~0.819 kg/m^3 at 4000 m.
        self.assertAlmostEqual(air_density(4000), 0.819, delta=0.01)

    def test_gravity_decreases_with_altitude(self):
        self.assertAlmostEqual(gravity(0), G0, places=9)
        self.assertLess(gravity(10000), gravity(0))
        self.assertGreater(gravity(10000), 9.7)


class TestAnalytic(unittest.TestCase):
    def test_no_drag_freefall_matches_half_g_t_squared(self):
        # Deployment at 0 with drag disabled = pure projectile fall.
        sc = Scenario(exit_altitude_m=1000, deployment_altitude_m=0,
                      drag_enabled=False, wind_mps=0)
        result = simulate(sc)
        for s in result.samples[::10]:
            if s.altitude_m > 0:
                fallen = 1000 - s.altitude_m
                # g varies <0.03% over 1 km, so 0.5 g t^2 holds to ~0.1%.
                self.assertAlmostEqual(fallen, 0.5 * G0 * s.t_s ** 2,
                                       delta=max(0.5, 0.002 * fallen))
                self.assertAlmostEqual(s.speed_mps, G0 * s.t_s,
                                       delta=0.01 * max(1.0, s.speed_mps))

    def test_no_drag_impact_speed_energy(self):
        sc = Scenario(exit_altitude_m=500, deployment_altitude_m=0,
                      drag_enabled=False, wind_mps=0)
        result = simulate(sc)
        self.assertAlmostEqual(result.summary["landing_speed_mps"],
                               math.sqrt(2 * G0 * 500), delta=0.5)

    def test_terminal_velocity_formula(self):
        vt = terminal_velocity(80, 0.55, 0)
        self.assertAlmostEqual(vt, math.sqrt(2 * 80 * G0 / (1.225 * 0.55)), places=9)

    def test_terminal_velocity_convergence(self):
        # Long fall from 4000 m, deploy low: speed just before deployment
        # should be close to analytic terminal velocity at that altitude.
        sc = Scenario.preset("belly", exit_altitude_m=4000,
                             deployment_altitude_m=300, wind_mps=0)
        result = simulate(sc)
        pre = [s for s in result.samples if s.phase == "freefall"][-1]
        vt = terminal_velocity(80, PRESETS["belly"], pre.altitude_m)
        self.assertAlmostEqual(pre.speed_mps, vt, delta=0.03 * vt)

    def test_higher_altitude_higher_terminal_velocity(self):
        self.assertGreater(terminal_velocity(80, 0.55, 4000),
                           terminal_velocity(80, 0.55, 0))

    def test_heavier_jumper_falls_faster(self):
        self.assertGreater(terminal_velocity(100, 0.55, 0),
                           terminal_velocity(60, 0.55, 0))


class TestSimulation(unittest.TestCase):
    def test_belly_from_4000m_sane_numbers(self):
        r = simulate(Scenario.preset("belly"))
        s = r.summary
        self.assertTrue(45 < s["freefall_time_s"] < 70, s)
        self.assertTrue(170 < s["max_speed_kmh"] < 230, s)
        self.assertTrue(3.5 < s["landing_speed_mps"] < 6.5, s)

    def test_head_down_faster_than_belly_faster_than_wingsuit(self):
        speeds = {name: simulate(Scenario.preset(name)).summary["max_speed_mps"]
                  for name in PRESETS}
        self.assertGreater(speeds["head-down"], speeds["belly"])
        self.assertGreater(speeds["belly"], speeds["wingsuit"])

    def test_deployment_reduces_speed(self):
        r = simulate(Scenario.preset("belly"))
        pre = [s for s in r.samples if s.phase == "freefall"][-1]
        canopy = [s for s in r.samples if s.phase == "canopy"]
        self.assertTrue(canopy)
        self.assertLess(canopy[-1].speed_mps, 0.25 * pre.speed_mps)

    def test_opening_shock_positive_and_bounded(self):
        for name in PRESETS:
            shock = simulate(Scenario.preset(name)).summary["opening_shock_g"]
            self.assertGreater(shock, 1.0, name)
            # Deploying head-down at full speed really is brutal (~13 g in
            # this model); real jumpers slow to belly speed first.
            self.assertLess(shock, 20.0, name)

    def test_faster_deployment_harder_opening_shock(self):
        slow = simulate(Scenario.preset("belly", deployment_duration_s=4.0))
        fast = simulate(Scenario.preset("belly", deployment_duration_s=1.0))
        self.assertGreater(fast.summary["opening_shock_g"],
                           slow.summary["opening_shock_g"])

    def test_altitude_monotonic_and_ends_at_ground(self):
        r = simulate(Scenario.preset("head-down"))
        alts = [s.altitude_m for s in r.samples]
        self.assertTrue(all(b <= a + 1e-9 for a, b in zip(alts, alts[1:])))
        self.assertEqual(alts[-1], 0.0)

    def test_energy_never_exceeds_no_drag_bound(self):
        # With drag, speed at any altitude <= sqrt(2 g distance fallen).
        r = simulate(Scenario.preset("belly"))
        for s in r.samples:
            bound = math.sqrt(2 * G0 * (4000 - s.altitude_m)) + 1e-6
            self.assertLessEqual(s.speed_mps, bound)

    def test_drag_dissipates_mechanical_energy(self):
        # Specific energy g*h + v^2/2 must not increase once falling.
        r = simulate(Scenario.preset("belly", wind_mps=0))
        energies = [G0 * s.altitude_m + 0.5 * s.speed_mps ** 2
                    for s in r.samples]
        self.assertTrue(all(b <= a + 1.0 for a, b in zip(energies, energies[1:])))

    def test_wind_drift_direction_and_magnitude(self):
        calm = simulate(Scenario.preset("belly", wind_mps=0))
        windy = simulate(Scenario.preset("belly", wind_mps=10))
        self.assertAlmostEqual(calm.summary["wind_drift_m"], 0.0, delta=1.0)
        self.assertGreater(windy.summary["wind_drift_m"], 100)

    def test_higher_exit_longer_freefall(self):
        low = simulate(Scenario.preset("belly", exit_altitude_m=2000))
        high = simulate(Scenario.preset("belly", exit_altitude_m=6000))
        self.assertGreater(high.summary["freefall_time_s"],
                           low.summary["freefall_time_s"])

    def test_g_force_near_one_at_terminal(self):
        sc = Scenario.preset("belly", deployment_altitude_m=300, wind_mps=0)
        pre = [s for s in simulate(sc).samples if s.phase == "freefall"][-1]
        self.assertAlmostEqual(pre.g_force, 1.0, delta=0.1)


class TestInvalidInputsFailClosed(unittest.TestCase):
    def test_invalid_scenarios_raise(self):
        bad = [
            dict(mass_kg=0), dict(mass_kg=-80), dict(mass_kg=float("nan")),
            dict(exit_altitude_m=0), dict(exit_altitude_m=-100),
            dict(deployment_altitude_m=4000),  # not below exit
            dict(deployment_altitude_m=-1),
            dict(body_drag_area_m2=0), dict(canopy_drag_area_m2=0),
            dict(canopy_drag_area_m2=0.1),  # smaller than body
            dict(deployment_duration_s=0), dict(wind_mps=float("inf")),
            dict(dt_s=1.0), dict(dt_s=0), dict(initial_speed_mps=-5),
            dict(name=""), dict(mass_kg="80"),
        ]
        for kwargs in bad:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    simulate(Scenario(**kwargs))

    def test_unknown_preset_raises(self):
        with self.assertRaises(ValueError):
            Scenario.preset("rocket")

    def test_invalid_density_altitude_raises(self):
        with self.assertRaises(ValueError):
            air_density(1e9)
        with self.assertRaises(ValueError):
            terminal_velocity(0, 0.5)


if __name__ == "__main__":
    unittest.main()
