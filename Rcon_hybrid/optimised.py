"""STEP 4/6: Plant an interleaved Red + Brown hybrid layout and record starting game time.

Defaults to the best risk-adjusted dual-species layout from 2310.ipynb Section 5:
  --preset best       -> 25 Red + 25 Brown, spacing 6 (50 total; expected ~88.7 final)
  --preset max        -> 36 Red + 36 Brown, spacing 5 (72 total; expected ~120.3 final)
  --preset asymmetric -> 36 Red + 25 Brown, spacing 6 (61 total; expected ~104.8 final)

Complete steps 2 and 3 first: clear_mushroom.py --apply, then forceload.py add.
Finish with step 5: finish_validation.py --run-id <RUN_ID> --wait.
"""

import argparse
import os
import time
from validation_common import (
    DEFAULT_HORIZON, DEFAULT_ORIGIN, DEFAULT_RANDOM_TICK_SPEED, DEFAULT_SIZE,
    HYBRID_PRESETS, HYBRID_REFERENCES, border_commands, execute, farm_bounds,
    fill_command, iso_time, latest_logger_csv, make_dual_layout, manifest_path,
    parse_fill_count, parse_gametime, run_directory, save_manifest,
    setblock_succeeded, utc_now, world_positions,
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preset", choices=tuple(HYBRID_PRESETS.keys()),
                        help="shortcut for validated layouts: best (25+25@6), max (36+36@5), asymmetric (36+25@6)")
    parser.add_argument("--red", type=int, default=None, help="initial red mushrooms (default: 25)")
    parser.add_argument("--brown", type=int, default=None, help="initial brown mushrooms (default: 25)")
    parser.add_argument("--spacing", type=int, default=None, help="same-species grid spacing (default: 6)")
    parser.add_argument("--horizon-ticks", type=int, default=DEFAULT_HORIZON)
    parser.add_argument("--run-id", help="default: hybrid_<red>R_<brown>B_s<spacing>_<UTC timestamp>")
    parser.add_argument("--origin-x", type=int, default=DEFAULT_ORIGIN[0])
    parser.add_argument("--origin-y", type=int, default=DEFAULT_ORIGIN[1])
    parser.add_argument("--origin-z", type=int, default=DEFAULT_ORIGIN[2])
    parser.add_argument("--size", type=int, default=DEFAULT_SIZE)
    parser.add_argument("--dimension", default="minecraft:overworld")
    parser.add_argument("--host", default=os.getenv("RCON_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.getenv("RCON_PORT", "25575")))
    parser.add_argument("--delay", type=float, default=0.05)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def resolve_design(args):
    base_r, base_b, base_s = HYBRID_PRESETS[args.preset] if args.preset else HYBRID_PRESETS["best"]
    n_red = base_r if args.red is None else args.red
    n_brown = base_b if args.brown is None else args.brown
    spacing = base_s if args.spacing is None else args.spacing
    return n_red, n_brown, spacing


def main():
    args = parse_args()
    if args.horizon_ticks < 1 or args.delay < 0:
        raise SystemExit("horizon-ticks must be positive and delay non-negative")
    n_red, n_brown, spacing = resolve_design(args)
    origin = (args.origin_x, args.origin_y, args.origin_z)
    red_layout, brown_layout = make_dual_layout(n_red, n_brown, spacing, args.size)
    red_positions = world_positions(red_layout, origin)
    brown_positions = world_positions(brown_layout, origin)
    run_id = args.run_id or f"hybrid_{n_red}R_{n_brown}B_s{spacing}_{utc_now().strftime('%Y%m%d_%H%M%S')}"
    directory = run_directory(run_id)
    if directory.exists() and not args.dry_run:
        raise SystemExit(f"Run already exists: {directory}")

    prep = [
        fill_command(farm_bounds(origin, args.size), args.origin_y, "minecraft:air", args.dimension, "minecraft:red_mushroom"),
        fill_command(farm_bounds(origin, args.size), args.origin_y, "minecraft:air", args.dimension, "minecraft:brown_mushroom"),
        *border_commands(origin, args.size, args.dimension),
    ]
    planting = [
        ("red", pos, execute(args.dimension, f"setblock {pos[0]} {pos[1]} {pos[2]} minecraft:red_mushroom keep"))
        for pos in red_positions
    ] + [
        ("brown", pos, execute(args.dimension, f"setblock {pos[0]} {pos[1]} {pos[2]} minecraft:brown_mushroom keep"))
        for pos in brown_positions
    ]

    print(f"Run {run_id}: {len(red_positions)} red + {len(brown_positions)} brown mushrooms (total {len(planting)}), spacing={spacing}")
    ref = HYBRID_REFERENCES.get((n_red, n_brown, spacing))
    if ref:
        print(f"Monte Carlo 3D reference: {ref}")
    print("gamerule randomTickSpeed 0")
    for command in prep:
        print(command)
    for _, _, command in planting:
        print(command)
    print("time query gametime")
    print(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}")
    print(f"Target duration: {args.horizon_ticks} actual game ticks")
    if args.dry_run:
        print("Dry run only; no connection or manifest was created.")
        return 0

    password = os.getenv("RCON_PASSWORD")
    if not password:
        raise SystemExit("Set RCON_PASSWORD before connecting")
    try:
        from mcrcon import MCRcon
    except ImportError as exc:
        raise SystemExit("Install mcrcon: python -m pip install mcrcon") from exc

    manifest = None
    with MCRcon(args.host, password, port=args.port) as rcon:
        rcon.command("gamerule randomTickSpeed 0")
        try:
            residual = {}
            for colour in ("red", "brown"):
                response = rcon.command(prep[0 if colour == "red" else 1])
                residual[colour] = parse_fill_count(response)
            for command in prep[2:]:
                rcon.command(command)

            responses = []
            failed = []
            for colour, pos, command in planting:
                response = rcon.command(command)
                responses.append({"species": colour, "position": pos, "response": response})
                if not setblock_succeeded(response):
                    failed.append({"species": colour, "position": pos, "response": response})
                if args.delay:
                    time.sleep(args.delay)
            if failed:
                raise RuntimeError(f"Planting failed at {len(failed)} positions: {failed}")

            start_gametime = parse_gametime(rcon.command("time query gametime"))
            manifest = {
                "schema_version": 2,
                "mode": "hybrid_dual_species",
                "run_id": run_id,
                "status": "planted",
                "red_count": len(red_positions),
                "brown_count": len(brown_positions),
                "total_initial": len(planting),
                "spacing": spacing,
                "horizon_ticks": args.horizon_ticks,
                "origin": origin,
                "farm_size": args.size,
                "farm_bounds_xz": farm_bounds(origin, args.size),
                "dimension": args.dimension,
                "random_tick_speed": DEFAULT_RANDOM_TICK_SPEED,
                "start_utc": iso_time(utc_now()),
                "start_gametime": start_gametime,
                "target_gametime": start_gametime + args.horizon_ticks,
                "logger_csv": latest_logger_csv(),
                "initial_red_positions": red_positions,
                "initial_brown_positions": brown_positions,
                "residual_mushrooms_removed": residual,
                "planting_responses": responses,
            }
            save_manifest(manifest)
            rcon.command(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}")
            manifest["status"] = "running"
            save_manifest(manifest)
        except Exception:
            rcon.command(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}")
            if manifest is not None:
                manifest["status"] = "failed"
                save_manifest(manifest)
            raise

    print(f"Manifest: {manifest_path(run_id)}")
    print(f"Run started at game time {manifest['start_gametime']}; target {manifest['target_gametime']}.")
    print(f"Next: python Rcon_hybrid/finish_validation.py --run-id {run_id} --wait")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
