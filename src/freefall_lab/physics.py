"""Freefall / parachute descent physics core (stdlib only).

Model
-----
Vertical motion with downward speed ``v`` positive and altitude ``h``:

    dh/dt = -v
    dv/dt = g(h) - rho(h) * CdA(t) * v*|v| / (2 m)

* ``rho(h)``: International Standard Atmosphere (ISA) troposphere formula,
  with an exponential continuation above 11 km.
* ``g(h)``: inverse-square gravity from the 9.80665 m/s^2 surface value.
* ``CdA(t)``: effective drag area. It equals the body value in freefall,
  smoothly interpolates (smoothstep) to the canopy value over the
  deployment duration starting at the deployment altitude, then stays at
  the canopy value. The peak deceleration during that window is reported
  as the opening shock.
* Horizontal drift: horizontal velocity relaxes toward the wind speed
  with a rate set by the same quadratic-drag coefficient, so a canopy
  (large CdA) quickly moves with the wind while a fast freefaller does not.

Integration is classical RK4. This is an educational 1-DOF-vertical model:
it does not model lift (wingsuit glide), body attitude, canopy flight,
turbulence, or malfunctions. See README "Honest limits".
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

G0 = 9.80665            # m/s^2, standard gravity
RHO0 = 1.225            # kg/m^3, ISA sea-level density
T0 = 288.15             # K, ISA sea-level temperature
LAPSE = 0.0065          # K/m, ISA troposphere lapse rate
R_AIR = 287.05287       # J/(kg K), specific gas constant of dry air
EARTH_R = 6_371_000.0   # m
TROPOPAUSE = 11_000.0   # m


def _finite(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {type(value).__name__}")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value}")
    return value


def air_density(altitude_m: float) -> float:
    """ISA air density (kg/m^3) at geometric altitude in metres."""
    h = _finite("altitude_m", altitude_m)
    if h < -500.0 or h > 60_000.0:
        raise ValueError(f"altitude_m out of supported range [-500, 60000]: {h}")
    if h <= TROPOPAUSE:
        return RHO0 * (1.0 - LAPSE * h / T0) ** (G0 / (R_AIR * LAPSE) - 1.0)
    rho_trop = RHO0 * (1.0 - LAPSE * TROPOPAUSE / T0) ** (G0 / (R_AIR * LAPSE) - 1.0)
    # Isothermal stratosphere continuation (scale height ~6341.6 m).
    return rho_trop * math.exp(-(h - TROPOPAUSE) / 6341.6)


def gravity(altitude_m: float) -> float:
    """Gravitational acceleration (m/s^2) at altitude, inverse-square law."""
    h = _finite("altitude_m", altitude_m)
    if h < -500.0 or h > 60_000.0:
        raise ValueError(f"altitude_m out of supported range [-500, 60000]: {h}")
    return G0 * (EARTH_R / (EARTH_R + h)) ** 2


def terminal_velocity(mass_kg: float, drag_area_m2: float,
                      altitude_m: float = 0.0) -> float:
    """Analytic terminal velocity sqrt(2 m g / (rho CdA)) in m/s."""
    m = _finite("mass_kg", mass_kg)
    cda = _finite("drag_area_m2", drag_area_m2)
    if m <= 0:
        raise ValueError("mass_kg must be > 0")
    if cda <= 0:
        raise ValueError("drag_area_m2 must be > 0")
    return math.sqrt(2.0 * m * gravity(altitude_m) / (air_density(altitude_m) * cda))


# Preset effective drag areas (Cd*A, m^2) for an ~80 kg jumper.
# Belly: ~55 m/s terminal. Head-down: ~90 m/s. Wingsuit-ish: effective
# *vertical* drag only (no lift/glide modelled), ~25 m/s vertical.
PRESETS = {
    "belly": 0.55,
    "head-down": 0.18,
    "wingsuit": 2.2,
}
CANOPY_DRAG_AREA = 50.0  # ~5 m/s descent for 80 kg at sea level


@dataclass
class Scenario:
    name: str = "belly"
    mass_kg: float = 80.0
    exit_altitude_m: float = 4000.0
    deployment_altitude_m: float = 900.0
    body_drag_area_m2: float = PRESETS["belly"]
    canopy_drag_area_m2: float = CANOPY_DRAG_AREA
    deployment_duration_s: float = 2.5
    wind_mps: float = 5.0
    initial_speed_mps: float = 0.0
    dt_s: float = 0.01
    record_every_s: float = 0.1
    max_time_s: float = 3600.0
    drag_enabled: bool = True

    def validate(self) -> "Scenario":
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        self.mass_kg = _finite("mass_kg", self.mass_kg)
        self.exit_altitude_m = _finite("exit_altitude_m", self.exit_altitude_m)
        self.deployment_altitude_m = _finite("deployment_altitude_m",
                                              self.deployment_altitude_m)
        self.body_drag_area_m2 = _finite("body_drag_area_m2", self.body_drag_area_m2)
        self.canopy_drag_area_m2 = _finite("canopy_drag_area_m2",
                                            self.canopy_drag_area_m2)
        self.deployment_duration_s = _finite("deployment_duration_s",
                                              self.deployment_duration_s)
        self.wind_mps = _finite("wind_mps", self.wind_mps)
        self.initial_speed_mps = _finite("initial_speed_mps", self.initial_speed_mps)
        self.dt_s = _finite("dt_s", self.dt_s)
        self.record_every_s = _finite("record_every_s", self.record_every_s)
        self.max_time_s = _finite("max_time_s", self.max_time_s)
        if self.mass_kg <= 0:
            raise ValueError("mass_kg must be > 0")
        if not (0 < self.exit_altitude_m <= 60_000):
            raise ValueError("exit_altitude_m must be in (0, 60000]")
        if not (0 <= self.deployment_altitude_m < self.exit_altitude_m):
            raise ValueError("deployment_altitude_m must be in [0, exit_altitude_m)")
        if self.body_drag_area_m2 <= 0:
            raise ValueError("body_drag_area_m2 must be > 0")
        if self.canopy_drag_area_m2 <= 0:
            raise ValueError("canopy_drag_area_m2 must be > 0")
        if self.canopy_drag_area_m2 < self.body_drag_area_m2:
            raise ValueError("canopy_drag_area_m2 must be >= body_drag_area_m2 "
                             "(a parachute that adds no drag is not a parachute)")
        if not (0 < self.deployment_duration_s <= 30):
            raise ValueError("deployment_duration_s must be in (0, 30]")
        if abs(self.wind_mps) > 60:
            raise ValueError("wind_mps must be in [-60, 60]")
        if not (0 <= self.initial_speed_mps <= 400):
            raise ValueError("initial_speed_mps must be in [0, 400]")
        if not (0.0001 <= self.dt_s <= 0.1):
            raise ValueError("dt_s must be in [0.0001, 0.1]")
        if self.record_every_s < self.dt_s:
            raise ValueError("record_every_s must be >= dt_s")
        if not (0 < self.max_time_s <= 86_400):
            raise ValueError("max_time_s must be in (0, 86400]")
        if not isinstance(self.drag_enabled, bool):
            raise ValueError("drag_enabled must be a bool")
        return self

    @classmethod
    def preset(cls, name: str, **overrides) -> "Scenario":
        if name not in PRESETS:
            raise ValueError(f"unknown preset {name!r}; choose from {sorted(PRESETS)}")
        overrides.setdefault("body_drag_area_m2", PRESETS[name])
        return cls(name=name, **overrides).validate()


@dataclass
class Sample:
    t_s: float
    altitude_m: float
    speed_mps: float
    accel_mps2: float       # dv/dt, downward positive
    g_force: float          # proper acceleration felt, in g (drag accel / g0)
    drag_area_m2: float
    density_kg_m3: float
    drift_m: float
    phase: str              # freefall | deployment | canopy


@dataclass
class Result:
    scenario: dict
    samples: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"scenario": self.scenario, "summary": self.summary,
                "samples": [asdict(s) for s in self.samples]}


def _smoothstep(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def simulate(scenario: Scenario) -> Result:
    """Run one descent. Raises ValueError on invalid input (fail closed)."""
    if not isinstance(scenario, Scenario):
        raise ValueError("scenario must be a Scenario")
    sc = scenario.validate()

    # State: altitude h, downward speed v, horizontal position x, horiz vel u.
    h, v, x, u = sc.exit_altitude_m, sc.initial_speed_mps, 0.0, 0.0
    t = 0.0
    deploy_start_t = None
    samples: list[Sample] = []
    max_speed = v
    opening_shock_g = 0.0
    freefall_time = None
    record_steps = max(1, round(sc.record_every_s / sc.dt_s))
    step = 0

    def drag_area(t_now: float, h_now: float) -> tuple[float, str]:
        nonlocal deploy_start_t
        if deploy_start_t is None and h_now <= sc.deployment_altitude_m:
            deploy_start_t = t_now
        if deploy_start_t is None:
            return sc.body_drag_area_m2, "freefall"
        frac = (t_now - deploy_start_t) / sc.deployment_duration_s
        if frac >= 1.0:
            return sc.canopy_drag_area_m2, "canopy"
        cda = sc.body_drag_area_m2 + _smoothstep(frac) * (
            sc.canopy_drag_area_m2 - sc.body_drag_area_m2)
        return cda, "deployment"

    def deriv(t_now, h_now, v_now, u_now):
        cda, _ = drag_area(t_now, h_now)
        rho = air_density(max(h_now, 0.0))
        k = rho * cda / (2.0 * sc.mass_kg) if sc.drag_enabled else 0.0
        dv = gravity(max(h_now, 0.0)) - k * v_now * abs(v_now)
        # Horizontal: quadratic drag toward wind, linearised rate k*|v_rel|.
        du = k * abs(v_now) * (sc.wind_mps - u_now) if sc.drag_enabled else 0.0
        return -v_now, dv, u_now, du, cda, rho, k

    def record(t_now, h_now, v_now, x_now):
        _, dv, _, _, cda, rho, k = deriv(t_now, h_now, v_now, u)
        _, phase = drag_area(t_now, h_now)
        samples.append(Sample(
            t_s=round(t_now, 4), altitude_m=round(h_now, 3),
            speed_mps=round(v_now, 4), accel_mps2=round(dv, 4),
            g_force=round((k * v_now * abs(v_now)) / G0, 4),
            drag_area_m2=round(cda, 4), density_kg_m3=round(rho, 5),
            drift_m=round(x_now, 3), phase=phase))

    record(t, h, v, x)
    while h > 0.0:
        if t >= sc.max_time_s:
            raise ValueError(f"descent did not reach ground within max_time_s={sc.max_time_s}")
        dt = sc.dt_s
        # Classical RK4 on (h, v, x, u); deploy_start_t is set as a side
        # effect of the first stage that crosses the deployment altitude,
        # which is within one dt of the true crossing.
        k1 = deriv(t, h, v, u)
        k2 = deriv(t + dt / 2, h + k1[0] * dt / 2, v + k1[1] * dt / 2, u + k1[3] * dt / 2)
        k3 = deriv(t + dt / 2, h + k2[0] * dt / 2, v + k2[1] * dt / 2, u + k2[3] * dt / 2)
        k4 = deriv(t + dt, h + k3[0] * dt, v + k3[1] * dt, u + k3[3] * dt)
        h_new = h + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        v_new = v + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        x_new = x + dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])
        u_new = u + dt / 6 * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3])
        if not all(math.isfinite(z) for z in (h_new, v_new, x_new, u_new)):
            raise ValueError("integration produced a non-finite state; refusing result")
        if h_new <= 0.0:  # linear interpolation to ground contact
            frac = h / (h - h_new) if h != h_new else 1.0
            t, h, v, x, u = t + dt * frac, 0.0, v + (v_new - v) * frac, \
                x + (x_new - x) * frac, u_new
            record(t, h, v, x)
            break
        t, h, v, x, u = t + dt, h_new, v_new, x_new, u_new
        step += 1
        max_speed = max(max_speed, v)
        _, phase = drag_area(t, h)
        if phase == "deployment":
            if freefall_time is None:
                freefall_time = deploy_start_t
            _, dv, _, _, _, _, k = deriv(t, h, v, u)
            opening_shock_g = max(opening_shock_g, (k * v * abs(v)) / G0)
        if step % record_steps == 0:
            record(t, h, v, x)

    if freefall_time is None:
        freefall_time = deploy_start_t if deploy_start_t is not None else t
    summary = {
        "name": sc.name,
        "total_time_s": round(t, 3),
        "freefall_time_s": round(freefall_time, 3),
        "canopy_time_s": round(max(0.0, t - freefall_time), 3),
        "max_speed_mps": round(max_speed, 3),
        "max_speed_kmh": round(max_speed * 3.6, 1),
        "terminal_velocity_exit_mps": round(
            terminal_velocity(sc.mass_kg, sc.body_drag_area_m2, sc.exit_altitude_m), 3),
        "terminal_velocity_sea_level_mps": round(
            terminal_velocity(sc.mass_kg, sc.body_drag_area_m2, 0.0), 3),
        "canopy_descent_mps": round(
            terminal_velocity(sc.mass_kg, sc.canopy_drag_area_m2, 0.0), 3),
        "opening_shock_g": round(opening_shock_g, 3),
        "landing_speed_mps": round(v, 3),
        "wind_drift_m": round(x, 1),
        "deployment_altitude_m": sc.deployment_altitude_m,
        "exit_altitude_m": sc.exit_altitude_m,
    }
    return Result(scenario=asdict(sc), samples=samples, summary=summary)
