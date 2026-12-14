"""STEP 3/6: Add, remove, or query force-loading for the hybrid validation farm."""

import argparse
import os
from validation_common import DEFAULT_ORIGIN, DEFAULT_SIZE, forceload_command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("add", "remove", "query"), nargs="?", default="add")
    parser.add_argument("--origin-x", type=int, default=DEFAULT_ORIGIN[0])
    parser.add_argument("--origin-y", type=int, default=DEFAULT_ORIGIN[1])
    parser.add_argument("--origin-z", type=int, default=DEFAULT_ORIGIN[2])
    parser.add_argument("--size", type=int, default=DEFAULT_SIZE)
    parser.add_argument("--dimension", default="minecraft:overworld")
    parser.add_argument("--host", default=os.getenv("RCON_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.getenv("RCON_PORT", "25575")))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    origin = (args.origin_x, args.origin_y, args.origin_z)
    command = forceload_command(args.action, origin, args.size, args.dimension)
    print(command)
    if args.dry_run:
        return 0
    password = os.getenv("RCON_PASSWORD")
    if not password:
        raise SystemExit("Set RCON_PASSWORD before connecting")
    try:
        from mcrcon import MCRcon
    except ImportError as exc:
        raise SystemExit("Install mcrcon: python -m pip install mcrcon") from exc
    with MCRcon(args.host, password, port=args.port) as rcon:
        print(rcon.command(command))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
