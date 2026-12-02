"""STEP 5/6: Finish at actual game time and count final mushrooms with RCON.

The final fill command counts and removes mushrooms inside the model boundary,
which also resets the farm for the next replicate. randomTickSpeed is restored
in finally. Use --wait to poll until the target game time.
"""

import argparse
import os
import time
from validation_common import (
    DEFAULT_RANDOM_TICK_SPEED, append_summary, execute, export_events,
    farm_bounds, fill_command, forceload_command, iso_time, latest_run_id,
    load_manifest, parse_fill_count, parse_gametime, save_manifest, utc_now,
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="default: most recent running manifest")
    parser.add_argument("--wait", action="store_true", help="wait until target game time")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    parser.add_argument("--keep-forceload", action="store_true")
    parser.add_argument("--host", default=os.getenv("RCON_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.getenv("RCON_PORT", "25575")))
    return parser.parse_args()


def main():
    args = parse_args()
    if args.poll_seconds <= 0:
        raise SystemExit("poll-seconds must be positive")
    run_id = args.run_id or latest_run_id(require_running=True)
    manifest = load_manifest(run_id)
    if manifest.get("status") != "running":
        raise SystemExit(f"Run {run_id} is not running (status={manifest.get('status')})")
    password = os.getenv("RCON_PASSWORD")
    if not password:
        raise SystemExit("Set RCON_PASSWORD before connecting")
    try:
        from mcrcon import MCRcon
    except ImportError as exc:
        raise SystemExit("Install mcrcon: python -m pip install mcrcon") from exc

    with MCRcon(args.host, password, port=args.port) as rcon:
        current = parse_gametime(rcon.command("time query gametime"))
        target = int(manifest["target_gametime"])
        if current < target and not args.wait:
            print(f"Run is not complete: {target-current} ticks remain. Re-run with --wait or try later.")
            return 2

        last_report = 0.0
        while current < target:
            now = time.monotonic()
            if now - last_report >= 30:
                print(f"{target-current} ticks remain ({current}/{target})", flush=True)
                last_report = now
            time.sleep(min(args.poll_seconds, max(0.05, (target-current) / 20.0)))
            current = parse_gametime(rcon.command("time query gametime"))

        origin = tuple(manifest["origin"])
        size = int(manifest["farm_size"])
        dimension = manifest["dimension"]
        mushroom = manifest["mushroom"]
        other = "brown" if mushroom == "red" else "red"
        completed = False
        try:
            rcon.command("gamerule randomTickSpeed 0")
            end_utc = iso_time(utc_now())
            end_gametime = parse_gametime(rcon.command("time query gametime"))
            count_command = fill_command(
                farm_bounds(origin, size), origin[1], "minecraft:air", dimension,
                f"minecraft:{mushroom}_mushroom",
            )
            count_response = rcon.command(count_command)
            final_count = parse_fill_count(count_response)
            other_response = rcon.command(fill_command(
                farm_bounds(origin, size), origin[1], "minecraft:air", dimension,
                f"minecraft:{other}_mushroom",
            ))
            unexpected_other = parse_fill_count(other_response)
            if not args.keep_forceload:
                rcon.command(forceload_command("remove", origin, size, dimension))

            manifest.update({
                "status": "completed",
                "end_utc": end_utc,
                "end_gametime": end_gametime,
                "elapsed_gametime": end_gametime - int(manifest["start_gametime"]),
                "overshoot_ticks": end_gametime - target,
                "final_count": final_count,
                "observed_new": final_count - int(manifest["initial_count"]),
                "unexpected_other_mushrooms_removed": unexpected_other,
                "count_source": "RCON fill ... air replace <mushroom> inside the bounded farm",
                "count_response": count_response,
                "forceload_removed": not args.keep_forceload,
            })
            completed = True
        finally:
            rcon.command(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}")
            if not completed:
                manifest["status"] = "failed"
                save_manifest(manifest)

    # Save the authoritative RCON count before optional logger post-processing.
    save_manifest(manifest)
    try:
        manifest["logging"] = export_events(manifest)
    except (OSError, ValueError) as exc:
        manifest["logging"] = {"status": f"event export failed: {exc}"}
    save_manifest(manifest)
    append_summary(manifest)

    print(f"Run {run_id} completed")
    print(f"Actual elapsed game time: {manifest['elapsed_gametime']} ticks")
    print(f"Final RCON-counted mushrooms: {manifest['final_count']}")
    print(f"Observed new mushrooms: {manifest['observed_new']}")
    if manifest["count"] == 24:
        print("Original Monte Carlo reference: mean final=61.92, mean new=37.92")
    elif manifest["count"] == 31:
        print("Latest notebook reference: mean final=75.72, mean new=44.72")
    print(f"Logger events: {manifest['logging'].get('logged_events', 'not exported')}")
    print(f"Summary appended to {manifest['run_id']} in the validation summary CSV")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
