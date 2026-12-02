"""STEP 2/6: Reset the isolated validation farm and build its boundary.

WARNING: --apply replaces every block at the farm's y level within the
origin-plus-margin rectangle with air, then builds a glass border. Use a
dedicated experimental area. Without --apply this is only a dry run.
"""

import argparse
import os
from validation_common import (
    DEFAULT_ORIGIN, DEFAULT_RANDOM_TICK_SPEED, DEFAULT_SIZE, border_commands,
    farm_bounds, fill_command,
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin-x", type=int, default=DEFAULT_ORIGIN[0])
    parser.add_argument("--origin-y", type=int, default=DEFAULT_ORIGIN[1])
    parser.add_argument("--origin-z", type=int, default=DEFAULT_ORIGIN[2])
    parser.add_argument("--size", type=int, default=DEFAULT_SIZE)
    parser.add_argument("--margin", type=int, default=4)
    parser.add_argument("--dimension", default="minecraft:overworld")
    parser.add_argument("--host", default=os.getenv("RCON_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.getenv("RCON_PORT", "25575")))
    parser.add_argument("--apply", action="store_true", help="execute changes; otherwise preview only")
    return parser.parse_args()


def main():
    args = parse_args()
    if args.size < 1 or args.margin < 1:
        raise SystemExit("size must be positive and margin must be at least 1")
    origin = (args.origin_x, args.origin_y, args.origin_z)
    commands = [fill_command(farm_bounds(origin, args.size, args.margin), args.origin_y, "minecraft:air", args.dimension)]
    commands += border_commands(origin, args.size, args.dimension)

    print("WARNING: this resets every block at the configured y level in the reset rectangle.")
    print(f"Origin={origin}, size={args.size}, reset margin={args.margin}")
    print("gamerule randomTickSpeed 0")
    for command in commands:
        print(command)
    print(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}")
    if not args.apply:
        print("Dry run only. Re-run with --apply to change the server.")
        return 0

    password = os.getenv("RCON_PASSWORD")
    if not password:
        raise SystemExit("Set RCON_PASSWORD before applying changes")
    try:
        from mcrcon import MCRcon
    except ImportError as exc:
        raise SystemExit("Install mcrcon: python -m pip install mcrcon") from exc

    with MCRcon(args.host, password, port=args.port) as rcon:
        rcon.command("gamerule randomTickSpeed 0")
        try:
            for command in commands:
                print(rcon.command(command))
        finally:
            print(rcon.command(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}"))
    print("Farm reset complete. Next step: python Rcon_opti/forceload.py add")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
