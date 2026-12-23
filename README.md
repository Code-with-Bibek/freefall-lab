# Freefall Lab

**Skydiving physics you can run: how fast, how hard the opening shock, how far the wind takes you.**

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)

An educational skydiving / parachute-descent physics simulation in pure
Python (standard library only, no dependencies). It models gravity,
quadratic air drag with altitude-varying air density, terminal velocity,
parachute deployment (including opening shock), canopy descent, and wind
drift — and generates a self-contained HTML demo (canvas animation +
charts, no CDN) from the real simulation output.

> **Not for jump planning.** This is a teaching model. Real skydiving
> decisions belong to trained instructors, certified equipment, and local
> regulations. Numbers here are illustrative, not safety data.

## See it in 10 seconds

```console
$ PYTHONPATH=src python3 -m freefall_lab compare
name      | freefall s | max speed km/h | opening shock g | drift m
belly     | 60.72      | 204.7          | 6.344           | 1092.1
head-down | 39.18      | 342.0          | 13.021          | 933.3
wingsuit  | 115.815    | 104.8          | 2.863           | 1406.8
```

Then generate the animated demo (canvas + charts, one offline HTML file,
no CDN) and open it in a browser:

```bash
PYTHONPATH=src python3 -m freefall_lab demo-html --output freefall-demo.html
```

A pre-generated `freefall-demo.html` is included in this repo — download
and open it; no server needed.

## Quick start

Requires Python 3.10+. No installation needed:

```bash
cd freefall-lab
PYTHONPATH=src python3 -m freefall_lab compare
PYTHONPATH=src python3 -m freefall_lab simulate --preset belly --csv belly.csv --json belly.json
PYTHONPATH=src python3 -m freefall_lab demo-html --output freefall-demo.html
# then open freefall-demo.html in a browser (works offline)
```

Or install it (`pip install .`) and use the `freefall-lab` command.

## Example output (simulated, 80 kg, exit 4000 m, deploy 900 m, wind 5 m/s)

| scenario | freefall | max speed | terminal (sea level) | opening shock | landing | drift |
|---|---|---|---|---|---|---|
| belly | 60.7 s | 204.7 km/h | 48.3 m/s | 6.3 g | 5.1 m/s | 1092 m |
| head-down | 39.2 s | 342.0 km/h | 84.4 m/s | 13.0 g | 5.1 m/s | 933 m |
| wingsuit (vertical drag only) | 115.8 s | 104.8 km/h | 24.1 m/s | 2.9 g | 5.1 m/s | 1407 m |

Note the head-down opening shock: deploying at full head-down speed really
would be violent — real jumpers slow to belly speed before deploying. The
model does not do that for you; try `--deploy-duration` and presets to see
how deployment speed and inflation time drive the shock.

## Physics

Vertical motion, downward speed `v` positive, altitude `h`:

```
dh/dt = -v
dv/dt = g(h) - rho(h) * CdA(t) * v*|v| / (2 m)
```

- **Air density** `rho(h)`: International Standard Atmosphere troposphere,
  `rho = 1.225 * (1 - 0.0065 h / 288.15)^(g/(R*0.0065) - 1)` kg/m^3, with an
  exponential continuation above 11 km. Thinner air up high is why terminal
  velocity is higher at exit altitude than at sea level.
- **Gravity** `g(h) = 9.80665 * (R_earth / (R_earth + h))^2`.
- **Drag area** `CdA(t)`: effective drag coefficient × area. Presets for an
  ~80 kg jumper: belly 0.55 m^2, head-down 0.18 m^2, wingsuit-ish 2.2 m^2
  (effective *vertical* drag only — see limits), canopy 50 m^2
  (~5 m/s descent). During deployment, `CdA` interpolates from body to
  canopy with a smoothstep over the deployment duration; the peak
  deceleration in that window is reported as **opening shock** (in g,
  where 1 g is the steady drag at terminal velocity).
- **Terminal velocity** (analytic): `v_t = sqrt(2 m g / (rho CdA))`.
- **Wind drift**: horizontal velocity relaxes toward wind speed at a rate
  set by the same drag coefficient, so under canopy you move with the wind,
  in fast freefall you mostly do not.
- **Integration**: classical RK4, `dt = 0.01 s` by default, linear
  interpolation to ground contact.

## CLI

```
freefall-lab simulate [--preset belly|head-down|wingsuit] [--drag-area M2]
                      [--mass KG] [--exit-altitude M] [--deploy-altitude M]
                      [--wind MPS] [--deploy-duration S]
                      [--csv PATH] [--json PATH]
freefall-lab compare  [common options] [--json PATH] [--html PATH]
freefall-lab demo-html [--output PATH] [common options]
```

Invalid inputs (non-positive mass, deployment at/above exit altitude,
non-finite values, a canopy with less drag than the body, …) fail closed
with an error and exit code 2 — no partial results.

## Library use

```python
from freefall_lab import Scenario, simulate, terminal_velocity

result = simulate(Scenario.preset("belly", exit_altitude_m=4000))
print(result.summary)          # times, speeds, opening shock, drift
print(result.samples[100])     # t, altitude, speed, g-force, phase, ...
print(terminal_velocity(80, 0.55, altitude_m=4000))
```

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The suite checks the physics against analytic results, not just snapshots:
no-drag freefall vs `0.5 g t^2`, impact speed vs `sqrt(2 g h)`, terminal
velocity convergence, density/gravity decreasing with altitude, deployment
reducing speed, energy dissipation under drag, wind drift direction, and
invalid inputs failing closed.

## How it compares

| | Freefall Lab | Textbook `v = gt` / constant-density formulas | Online terminal-velocity calculators | Full 6-DOF flight simulators |
|---|---|---|---|---|
| Altitude-varying air density | ✅ ISA model | ❌ | ⚠️ rarely | ✅ |
| Deployment transient + opening shock | ✅ | ❌ | ❌ | ✅ |
| Wind drift | ✅ | ❌ | ❌ | ✅ |
| Runs offline, zero dependencies | ✅ | ✅ | ❌ web form | ❌ heavy install |
| Inspectable equations + analytic tests | ✅ | ✅ | ❌ black box | ⚠️ |
| Lift / glide / steering | ❌ 1-DOF vertical only | ❌ | ❌ | ✅ |

It sits deliberately in the teaching gap: more honest than a formula,
far simpler than a flight simulator.

## Honest limits

- **1-DOF vertical model.** No lift: a real wingsuit glides forward and its
  vertical speed is only part of the story; the wingsuit preset is an
  effective vertical drag area, not a flight model. Canopy forward flight,
  flaring, and steering are not modelled.
- **Constant CdA per phase.** Real drag area changes with body attitude,
  clothing, and canopy inflation shape; deployment is a smoothstep, not a
  measured inflation curve.
- **ISA atmosphere.** Real density varies with weather, temperature, and
  humidity; wind is a single constant, not a profile with gusts/turbulence.
- **No aircraft exit transient** (forward throw), no malfunctions, no
  reserve, no AAD, no ground-effect or landing flare.
- Preset drag areas are representative values chosen to reproduce typical
  published terminal velocities, not measurements of any specific person
  or canopy.

## License

MIT — see [LICENSE](LICENSE).
