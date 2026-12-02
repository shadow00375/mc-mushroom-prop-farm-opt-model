"""STEP 4/6: Plant the selected layout and record actual starting game time.

Use --count 24 to reproduce the original RCON/README experiment or --count 31
for the latest notebook recommendation. Complete steps 2 and 3 first:
clear_mushroom.py --apply, then forceload.py add. Finish with step 5.
"""

import argparse
import os
import time
from validation_common import (
    DEFAULT_HORIZON, DEFAULT_ORIGIN, DEFAULT_RANDOM_TICK_SPEED, DEFAULT_SIZE,
    border_commands, farm_bounds, fill_command, iso_time,
    latest_logger_csv, make_initial_layout, manifest_path, parse_fill_count,
    parse_gametime, run_directory, save_manifest, setblock_succeeded, utc_now,
    world_positions, execute,
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=24)
    parser.add_argument("--spacing", type=int, default=6)
    parser.add_argument("--horizon-ticks", type=int, default=DEFAULT_HORIZON)
    parser.add_argument("--run-id", help="default: validation_<count>_<UTC timestamp>")
    parser.add_argument("--mushroom", choices=("red", "brown"), default="red")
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


def main():
    args = parse_args()
    if args.horizon_ticks < 1 or args.delay < 0:
        raise SystemExit("horizon-ticks must be positive and delay non-negative")
    origin = (args.origin_x, args.origin_y, args.origin_z)
    layout = make_initial_layout(args.count, args.spacing, args.size)
    positions = world_positions(layout, origin)
    run_id = args.run_id or f"validation_{args.count}_{utc_now().strftime('%Y%m%d_%H%M%S')}"
    directory = run_directory(run_id)
    if directory.exists() and not args.dry_run:
        raise SystemExit(f"Run already exists: {directory}")

    prep = [
        fill_command(farm_bounds(origin, args.size), args.origin_y, "minecraft:air", args.dimension, "minecraft:red_mushroom"),
        fill_command(farm_bounds(origin, args.size), args.origin_y, "minecraft:air", args.dimension, "minecraft:brown_mushroom"),
        *border_commands(origin, args.size, args.dimension),
    ]
    planting = [
        execute(args.dimension, f"setblock {x} {y} {z} minecraft:{args.mushroom}_mushroom keep")
        for x, y, z in positions
    ]
    print(f"Run {run_id}: {len(positions)} {args.mushroom} mushrooms, spacing={args.spacing}")
    print("gamerule randomTickSpeed 0")
    for command in [*prep, *planting]:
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
            for position, command in zip(positions, planting):
                response = rcon.command(command)
                responses.append({"position": position, "response": response})
                if not setblock_succeeded(response):
                    failed.append({"position": position, "response": response})
                if args.delay:
                    time.sleep(args.delay)
            if failed:
                raise RuntimeError(f"Planting failed at {len(failed)} positions: {failed}")

            start_gametime = parse_gametime(rcon.command("time query gametime"))
            manifest = {
                "schema_version": 1,
                "run_id": run_id,
                "status": "planted",
                "count": args.count,
                "initial_count": len(positions),
                "spacing": args.spacing,
                "mushroom": args.mushroom,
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
                "initial_positions": positions,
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
    print(f"Next: python Rcon_opti/finish_validation.py --run-id {run_id} --wait")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
