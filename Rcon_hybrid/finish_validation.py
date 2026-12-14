"""STEP 5/6: Finish a hybrid run at actual game time and count both Red & Brown mushrooms."""

import argparse
import os
import time
from validation_common import (
    DEFAULT_RANDOM_TICK_SPEED, HYBRID_REFERENCES, append_summary, export_events,
    farm_bounds, fill_command, forceload_command, iso_time, latest_run_id,
    load_manifest, parse_fill_count, parse_gametime, save_manifest, utc_now,
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="default: most recent running hybrid manifest")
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
        completed = False
        try:
            rcon.command("gamerule randomTickSpeed 0")
            end_utc = iso_time(utc_now())
            end_gametime = parse_gametime(rcon.command("time query gametime"))
            red_resp = rcon.command(fill_command(
                farm_bounds(origin, size), origin[1], "minecraft:air", dimension, "minecraft:red_mushroom",
            ))
            brown_resp = rcon.command(fill_command(
                farm_bounds(origin, size), origin[1], "minecraft:air", dimension, "minecraft:brown_mushroom",
            ))
            final_red = parse_fill_count(red_resp)
            final_brown = parse_fill_count(brown_resp)
            final_total = final_red + final_brown
            if not args.keep_forceload:
                rcon.command(forceload_command("remove", origin, size, dimension))

            manifest.update({
                "status": "completed",
                "end_utc": end_utc,
                "end_gametime": end_gametime,
                "elapsed_gametime": end_gametime - int(manifest["start_gametime"]),
                "overshoot_ticks": end_gametime - target,
                "final_red": final_red,
                "final_brown": final_brown,
                "final_total": final_total,
                "observed_new_red": final_red - int(manifest["red_count"]),
                "observed_new_brown": final_brown - int(manifest["brown_count"]),
                "observed_new_total": final_total - int(manifest["total_initial"]),
                "count_source": "RCON fill ... air replace red_mushroom + brown_mushroom inside bounded farm",
                "red_count_response": red_resp,
                "brown_count_response": brown_resp,
                "forceload_removed": not args.keep_forceload,
            })
            completed = True
        finally:
            rcon.command(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}")
            if not completed:
                manifest["status"] = "failed"
                save_manifest(manifest)

    save_manifest(manifest)
    try:
        manifest["logging"] = export_events(manifest)
    except (OSError, ValueError) as exc:
        manifest["logging"] = {"status": f"event export failed: {exc}"}
    save_manifest(manifest)
    append_summary(manifest)

    print(f"Hybrid run {run_id} completed")
    print(f"Actual elapsed game time: {manifest['elapsed_gametime']} ticks")
    print(f"Final RCON counts: Red={manifest['final_red']} (+{manifest['observed_new_red']}), "
          f"Brown={manifest['final_brown']} (+{manifest['observed_new_brown']}), "
          f"Total={manifest['final_total']} (+{manifest['observed_new_total']})")
    ref = HYBRID_REFERENCES.get((manifest["red_count"], manifest["brown_count"], manifest["spacing"]))
    if ref:
        print(f"Monte Carlo 3D reference: {ref}")
    print(f"Logger events: {manifest['logging'].get('logged_events', 'not exported')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
