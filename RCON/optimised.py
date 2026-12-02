"""Plant the validated mushroom layout through Minecraft RCON.

The defaults reproduce the notebook's validated recommendation:
31 initial red mushrooms, 6-block spacing, on a 31x31 same-level farm.
Simulation cell (0, 0) maps to world origin (0, -60, 0) by default.

Examples (run from the project root):
    python RCON/optimised.py --dry-run
    $env:RCON_PASSWORD = "your-password"  # PowerShell
    python RCON/optimised.py

Live execution checks the server with "list", forceloads the complete
planting rectangle, and then places the mushrooms. Use --no-forceload to skip
the persistent chunk-loading step. No network connection is made for --dry-run.
The default setblock mode is "keep", which only places a mushroom in an air
block. Use --replace only when overwriting existing blocks is intentional.
"""

from __future__ import annotations

import argparse
import math
import os
import time


RECOMMENDED_COUNT = 31
RECOMMENDED_SPACING = 6
FARM_WIDTH = 31
FARM_DEPTH = 31
DEFAULT_ORIGIN = (0, -60, 0)  # x, y, z; matches the logger experiments' y level


def make_initial_layout(
    n_initial: int = RECOMMENDED_COUNT,
    spacing: int = RECOMMENDED_SPACING,
    width: int = FARM_WIDTH,
    depth: int = FARM_DEPTH,
) -> tuple[tuple[int, int], ...]:
    """Return the same centred compact grid used by the notebook.

    Coordinates are simulation (x, z) cells. For non-square counts, slots
    closest to the centre are filled first. For the default 31-count layout,
    this fills a 6x6 grid except (0, 0), (30, 0), (0, 30), (24, 30),
    and (30, 30).
    """
    n_initial, spacing = int(n_initial), int(spacing)
    if n_initial < 1 or spacing < 1:
        raise ValueError("n_initial and spacing must be positive integers")

    side = math.ceil(math.sqrt(n_initial))
    centre = (side - 1) / 2
    slots = [(ix, iz) for iz in range(side) for ix in range(side)]
    slots.sort(
        key=lambda p: (
            max(abs(p[0] - centre), abs(p[1] - centre)),
            abs(p[0] - centre) + abs(p[1] - centre),
            p[1],
            p[0],
        )
    )
    slots = slots[:n_initial]

    extent = (side - 1) * spacing
    if extent >= width or extent >= depth:
        raise ValueError("The requested layout does not fit inside the farm")
    x0 = (width - 1 - extent) // 2
    z0 = (depth - 1 - extent) // 2
    return tuple((x0 + ix * spacing, z0 + iz * spacing) for ix, iz in slots)


def world_positions(
    layout: tuple[tuple[int, int], ...],
    origin: tuple[int, int, int],
) -> tuple[tuple[int, int, int], ...]:
    """Translate simulation cells to integer Minecraft block coordinates."""
    origin_x, origin_y, origin_z = origin
    return tuple(
        (origin_x + cell_x, origin_y, origin_z + cell_z)
        for cell_x, cell_z in layout
    )


def setblock_command(
    position: tuple[int, int, int],
    mushroom: str,
    dimension: str,
    replace: bool = False,
) -> str:
    """Build one dimension-explicit RCON setblock command."""
    x, y, z = position
    mode = "replace" if replace else "keep"
    return (
        f"execute in {dimension} run setblock {x} {y} {z} "
        f"minecraft:{mushroom}_mushroom {mode}"
    )


def forceload_command(
    positions: tuple[tuple[int, int, int], ...],
    dimension: str,
) -> str:
    """Build a command keeping the complete planting rectangle loaded."""
    min_x = min(position[0] for position in positions)
    max_x = max(position[0] for position in positions)
    min_z = min(position[2] for position in positions)
    max_z = max(position[2] for position in positions)
    return (
        f"execute in {dimension} run forceload add "
        f"{min_x} {min_z} {max_x} {max_z}"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Plant the validated 31-mushroom, 6-block-spacing layout via RCON. "
            "Set RCON_PASSWORD before connecting; use --dry-run to preview."
        )
    )
    parser.add_argument(
        "--host",
        default=os.getenv("RCON_HOST", "localhost"),
        help="RCON host (default: RCON_HOST or localhost)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("RCON_PORT", "25575")),
        help="RCON port (default: RCON_PORT or 25575)",
    )
    parser.add_argument(
        "--origin-x",
        type=int,
        default=DEFAULT_ORIGIN[0],
        help="world x corresponding to simulation cell x=0 (default: 0)",
    )
    parser.add_argument(
        "--origin-y",
        type=int,
        default=DEFAULT_ORIGIN[1],
        help="mushroom y level (default: -60)",
    )
    parser.add_argument(
        "--origin-z",
        type=int,
        default=DEFAULT_ORIGIN[2],
        help="world z corresponding to simulation cell z=0 (default: 0)",
    )
    parser.add_argument(
        "--mushroom",
        choices=("red", "brown"),
        default="red",
        help="mushroom type to place (default: red)",
    )
    parser.add_argument(
        "--dimension",
        default="minecraft:overworld",
        help="dimension used by execute-in (default: minecraft:overworld)",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="replace existing blocks instead of the safe default keep mode",
    )
    parser.add_argument(
        "--forceload",
        dest="forceload",
        action="store_true",
        help="forceload the planting rectangle before planting (default)",
    )
    parser.add_argument(
        "--no-forceload",
        dest="forceload",
        action="store_false",
        help="skip chunk loading when the farm is already loaded",
    )
    parser.set_defaults(forceload=True)
    parser.add_argument(
        "--delay",
        type=float,
        default=0.05,
        help="delay between RCON commands in seconds (default: 0.05)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print commands without importing mcrcon or connecting",
    )
    args = parser.parse_args()
    if args.delay < 0:
        parser.error("--delay must be non-negative")
    return args


def main() -> int:
    args = parse_args()
    layout = make_initial_layout()
    origin = (args.origin_x, args.origin_y, args.origin_z)
    positions = world_positions(layout, origin)
    commands = ["list"]
    if args.forceload:
        commands.append(forceload_command(positions, args.dimension))
    commands.extend(
        setblock_command(position, args.mushroom, args.dimension, args.replace)
        for position in positions
    )

    print(
        f"Layout: {len(layout)} {args.mushroom} mushrooms, "
        f"spacing={RECOMMENDED_SPACING}, origin={origin}"
    )
    print(f"Placement mode: {'replace' if args.replace else 'keep (air only)'}")

    if args.dry_run:
        for command in commands:
            print(command)
        print("Dry run only; no RCON connection was made.")
        return 0

    password = os.getenv("RCON_PASSWORD")
    if not password:
        raise SystemExit(
            "RCON_PASSWORD is not set. Set it before connecting, for example: "
            '$env:RCON_PASSWORD = "your-password"'
        )

    try:
        from mcrcon import MCRcon
    except ImportError as exc:
        raise SystemExit(
            "The mcrcon package is required for server changes. "
            "Install it with: python -m pip install mcrcon"
        ) from exc

    try:
        with MCRcon(args.host, password, port=args.port) as rcon:
            print(f"Connected to RCON at {args.host}:{args.port}")
            for index, command in enumerate(commands, start=1):
                response = rcon.command(command)
                print(f"[{index}/{len(commands)}] {command}")
                if response:
                    print(f"  {response}")
                if args.delay:
                    time.sleep(args.delay)
    except Exception as exc:
        raise SystemExit(f"RCON planting failed: {exc}") from exc

    print(f"Finished sending {len(commands)} RCON commands.")
    print("Check the server responses and verify support blocks, light, and chunk loading.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
