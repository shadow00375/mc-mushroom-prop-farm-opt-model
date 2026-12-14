"""STEP 1/6: Read-only RCON checks before starting a dual-species hybrid experiment."""

import os
from validation_common import DEFAULT_ORIGIN, DEFAULT_SIZE, forceload_command


def main():
    host = os.getenv("RCON_HOST", "localhost")
    port = int(os.getenv("RCON_PORT", "25575"))
    password = os.getenv("RCON_PASSWORD")
    if not password:
        raise SystemExit("Set RCON_PASSWORD before connecting")
    try:
        from mcrcon import MCRcon
    except ImportError as exc:
        raise SystemExit("Install mcrcon: python -m pip install mcrcon") from exc
    commands = [
        "list", "tps", "gamerule randomTickSpeed", "time query gametime",
        forceload_command("query", DEFAULT_ORIGIN, DEFAULT_SIZE, "minecraft:overworld"),
    ]
    with MCRcon(host, password, port=port) as rcon:
        for command in commands:
            print(f"> {command}")
            print(rcon.command(command))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
