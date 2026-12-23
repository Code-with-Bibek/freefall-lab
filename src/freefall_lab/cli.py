"""Command line interface: simulate / compare / demo-html."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict

from .html_demo import write_html
from .physics import PRESETS, Scenario, simulate


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--mass", type=float, default=80.0, help="jumper + gear, kg")
    p.add_argument("--exit-altitude", type=float, default=4000.0, help="metres AGL")
    p.add_argument("--deploy-altitude", type=float, default=900.0, help="metres AGL")
    p.add_argument("--wind", type=float, default=5.0, help="wind speed, m/s")
    p.add_argument("--deploy-duration", type=float, default=2.5,
                   help="canopy inflation time, s")


def _scenario(args, preset: str) -> Scenario:
    return Scenario.preset(
        preset, mass_kg=args.mass, exit_altitude_m=args.exit_altitude,
        deployment_altitude_m=args.deploy_altitude, wind_mps=args.wind,
        deployment_duration_s=args.deploy_duration)


def _print_summary(summary: dict) -> None:
    for key, value in summary.items():
        print(f"  {key:38s} {value}")


def cmd_simulate(args) -> int:
    sc = _scenario(args, args.preset)
    if args.drag_area is not None:
        sc.body_drag_area_m2 = args.drag_area
        sc.name = f"{args.preset}-custom"
        sc.validate()
    result = simulate(sc)
    print(f"Scenario: {result.summary['name']}")
    _print_summary(result.summary)
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(asdict(result.samples[0])))
            writer.writeheader()
            for s in result.samples:
                writer.writerow(asdict(s))
        print(f"Wrote {len(result.samples)} samples to {args.csv}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(result.to_dict(), fh, indent=2)
        print(f"Wrote {args.json}")
    return 0


def cmd_compare(args) -> int:
    results = [simulate(_scenario(args, name)) for name in PRESETS]
    cols = ["name", "freefall_time_s", "total_time_s", "max_speed_kmh",
            "terminal_velocity_sea_level_mps", "opening_shock_g",
            "landing_speed_mps", "wind_drift_m"]
    print(" | ".join(c.replace("_", " ") for c in cols))
    for r in results:
        print(" | ".join(str(r.summary[c]) for c in cols))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump([r.to_dict() for r in results], fh, indent=2)
        print(f"Wrote {args.json}")
    if args.html:
        write_html(results, args.html)
        print(f"Wrote {args.html}")
    return 0


def cmd_demo_html(args) -> int:
    results = [simulate(_scenario(args, name)) for name in PRESETS]
    write_html(results, args.output)
    print(f"Wrote self-contained demo to {args.output} "
          f"({len(results)} scenarios, embedded simulation data)")
    for r in results:
        print(f"  {r.summary['name']:10s} freefall {r.summary['freefall_time_s']} s, "
              f"max {r.summary['max_speed_kmh']} km/h, "
              f"opening shock {r.summary['opening_shock_g']} g")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="freefall-lab",
        description="Skydiving / parachute descent physics simulation (educational).")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("simulate", help="simulate one descent")
    p.add_argument("--preset", choices=sorted(PRESETS), default="belly")
    p.add_argument("--drag-area", type=float, default=None,
                   help="override body effective drag area CdA, m^2")
    p.add_argument("--csv", help="write time series CSV to this path")
    p.add_argument("--json", help="write full result JSON to this path")
    _add_common(p)
    p.set_defaults(func=cmd_simulate)

    p = sub.add_parser("compare", help="compare belly vs head-down vs wingsuit")
    p.add_argument("--json", help="write all results JSON to this path")
    p.add_argument("--html", help="also write the HTML demo to this path")
    _add_common(p)
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("demo-html", help="generate the self-contained HTML demo")
    p.add_argument("--output", default="freefall-demo.html")
    _add_common(p)
    p.set_defaults(func=cmd_demo_html)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:  # invalid input fails closed, no partial output claim
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
