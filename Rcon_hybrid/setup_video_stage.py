"""Set up a YouTube video recording stage via RCON:
1. Two side-by-side 31x31 mushroom farms (Single-Species on the left, Hybrid Red+Brown on the right)
   with mycelium floors, glass borders, and a walkway in between.
2. A 3x3 vertical display wall with a shelf right between the two farms, holding 9 invisible
   glow_item_frames + NEXT / PREV buttons wired to command blocks that cycle 3x3 map slides
   (maps 1-9, 10-18, 19-27, ...).

Examples (run from project root):
    python Rcon_hybrid/setup_video_stage.py --dry-run
    $env:RCON_PASSWORD = "2310"
    python Rcon_hybrid/setup_video_stage.py --num-slides 15 --start-map-id 1
    python Rcon_hybrid/setup_video_stage.py --hybrid-preset max --num-slides 15
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validation_common import (
    DEFAULT_ORIGIN,
    DEFAULT_RANDOM_TICK_SPEED,
    DEFAULT_SIZE,
    HYBRID_PRESETS,
    border_commands,
    execute,
    farm_bounds,
    fill_command,
    make_dual_layout,
    world_positions,
)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--origin-x", type=int, default=DEFAULT_ORIGIN[0], help="Left (single-species) farm origin X (default: 0)")
    p.add_argument("--origin-y", type=int, default=DEFAULT_ORIGIN[1], help="Farm floor mushroom Y level (default: -60)")
    p.add_argument("--origin-z", type=int, default=DEFAULT_ORIGIN[2], help="Farm origin Z (default: 0)")
    p.add_argument("--size", type=int, default=DEFAULT_SIZE, help="Farm size (default: 31)")
    p.add_argument("--gap", type=int, default=7, help="Blocks between left and right farms (default: 7)")
    p.add_argument("--single-count", type=int, default=36, help="Single-species mushroom count (default: 36)")
    p.add_argument("--single-spacing", type=int, default=5, help="Single-species spacing (default: 5)")
    p.add_argument("--single-mushroom", choices=("red", "brown"), default="red")
    p.add_argument("--hybrid-preset", choices=tuple(HYBRID_PRESETS.keys()), default="best",
                   help="Hybrid preset: best (25R+25B@6), max (36R+36B@5), asymmetric (36R+25B@6)")
    p.add_argument("--num-slides", type=int, default=15, help="Number of 3x3 map slides to cycle (default: 15)")
    p.add_argument("--start-map-id", type=int, default=1, help="First map_id for slide 1 top-left (default: 1 -> 1-9, 10-18, ...)")
    p.add_argument("--no-actionbar", action="store_true", help="Do not show slide number in actionbar when pressing buttons")
    p.add_argument("--dimension", default="minecraft:overworld")
    p.add_argument("--host", default=os.getenv("RCON_HOST", "localhost"))
    p.add_argument("--port", type=int, default=int(os.getenv("RCON_PORT", "25575")))
    p.add_argument("--delay", type=float, default=0.02, help="Seconds between RCON commands (default: 0.02)")
    p.add_argument("--dry-run", action="store_true", help="Print commands without connecting")
    return p.parse_args()


def _snbt_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _cmd_block(dimension: str, x: int, y: int, z: int, block_type: str, facing: str, command: str, auto: bool = True) -> str:
    """Place a command block with SNBT Command string (Minecraft 1.21+ format)."""
    auto_b = "1b" if auto else "0b"
    escaped = _snbt_escape(command)
    return execute(
        dimension,
        f'setblock {x} {y} {z} minecraft:{block_type}[facing={facing}]{{Command:"{escaped}",auto:{auto_b}}} replace',
    )


def build_stage_commands(args) -> list[str]:
    dim = args.dimension
    ox, oy, oz = args.origin_x, args.origin_y, args.origin_z
    size = args.size
    gap = max(5, args.gap)

    left_origin = (ox, oy, oz)
    right_origin = (ox + size + gap, oy, oz)

    # Centre X of the walkway between the two farms
    wall_cx = ox + size + gap // 2
    wall_z = oz - 4       # Backing wall Z (frames sit at wall_z + 1 facing South/+Z)
    frame_z = wall_z + 1
    base_y = oy + 1       # Bottom row of the 3x3 display sits 1 block above the shelf at oy

    cmds: list[str] = []
    cmds.append("gamerule randomTickSpeed 0")

    # 1. Clear airspace & lay mycelium floor + glass border for BOTH farms
    for farm_origin in (left_origin, right_origin):
        fx0, fx1, fz0, fz1 = farm_bounds(farm_origin, size, margin=1)
        cmds.append(execute(dim, f"fill {fx0} {oy - 1} {fz0} {fx1} {oy - 1} {fz1} minecraft:mycelium"))
        cmds.append(execute(dim, f"fill {fx0} {oy} {fz0} {fx1} {oy + 4} {fz1} minecraft:air"))
        cmds.extend(border_commands(farm_origin, size, dim, block="minecraft:glass"))

    # Walkway between the two farms + viewing platform in front of the 3x3 wall
    wx0, wx1 = ox + size + 1, ox + size + gap - 1
    cmds.append(execute(dim, f"fill {wx0} {oy - 1} {oz - 6} {wx1} {oy - 1} {oz + size} minecraft:smooth_quartz"))
    cmds.append(execute(dim, f"fill {wx0} {oy} {oz - 6} {wx1} {oy + 5} {oz + size} minecraft:air"))

    # 2. Plant Left Farm (Single-Species)
    single_layout, _ = make_dual_layout(args.single_count, 0, args.single_spacing, size)
    for x, y, z in world_positions(single_layout, left_origin):
        cmds.append(execute(dim, f"setblock {x} {y} {z} minecraft:{args.single_mushroom}_mushroom replace"))

    # 3. Plant Right Farm (Hybrid Red + Brown)
    nr, nb, sp = HYBRID_PRESETS[args.hybrid_preset]
    red_layout, brown_layout = make_dual_layout(nr, nb, sp, size)
    for x, y, z in world_positions(red_layout, right_origin):
        cmds.append(execute(dim, f"setblock {x} {y} {z} minecraft:red_mushroom replace"))
    for x, y, z in world_positions(brown_layout, right_origin):
        cmds.append(execute(dim, f"setblock {x} {y} {z} minecraft:brown_mushroom replace"))

    # 4. Build the 3x3 Vertical Display Wall + Shelf + Buttons
    # Backing wall (5 wide x 4 tall frame of polished deepslate around a 3x3 smooth_quartz screen)
    cmds.append(execute(dim, f"fill {wall_cx - 2} {oy} {wall_z} {wall_cx + 2} {base_y + 3} {wall_z} minecraft:polished_deepslate"))
    cmds.append(execute(dim, f"fill {wall_cx - 1} {base_y} {wall_z} {wall_cx + 1} {base_y + 2} {wall_z} minecraft:smooth_quartz"))

    # Shelf directly below the 3x3 screen (at y = oy, z = frame_z)
    cmds.append(execute(dim, f"fill {wall_cx - 2} {oy} {frame_z} {wall_cx + 2} {oy} {frame_z} minecraft:spruce_slab[type=top]"))
    # Control blocks flanking the shelf for PREV (left) and NEXT (right) buttons
    prev_x, next_x = wall_cx - 2, wall_cx + 2
    cmds.append(execute(dim, f"setblock {prev_x} {oy} {frame_z} minecraft:chiseled_stone_bricks"))
    cmds.append(execute(dim, f"setblock {next_x} {oy} {frame_z} minecraft:chiseled_stone_bricks"))
    cmds.append(execute(dim, f"setblock {prev_x} {oy + 1} {frame_z} minecraft:stone_button[face=floor,facing=south]"))
    cmds.append(execute(dim, f"setblock {next_x} {oy + 1} {frame_z} minecraft:stone_button[face=floor,facing=south]"))

    # Remove any old slide_frame entities in this area and summon 9 fresh invisible glow_item_frames
    # Viewer stands at +Z looking North (-Z): Left = wall_cx - 1, Right = wall_cx + 1, Top = base_y + 2
    cmds.append(execute(dim, "kill @e[type=minecraft:glow_item_frame,tag=slide_frame]"))
    slot_coords = [
        (wall_cx - 1, base_y + 2), (wall_cx, base_y + 2), (wall_cx + 1, base_y + 2),  # Top row:    slots 0, 1, 2 (maps 1, 2, 3)
        (wall_cx - 1, base_y + 1), (wall_cx, base_y + 1), (wall_cx + 1, base_y + 1),  # Middle row: slots 3, 4, 5 (maps 4, 5, 6)
        (wall_cx - 1, base_y),     (wall_cx, base_y),     (wall_cx + 1, base_y),      # Bottom row: slots 6, 7, 8 (maps 7, 8, 9)
    ]
    for slot_idx, (fx, fy) in enumerate(slot_coords):
        init_map_id = args.start_map_id + slot_idx
        cmds.append(execute(
            dim,
            f'summon minecraft:glow_item_frame {fx} {fy} {frame_z} '
            f'{{Facing:3b,Fixed:1b,Invisible:1b,Tags:["slide_frame","slot_{slot_idx}"],'
            f'Item:{{id:"minecraft:filled_map",count:1,components:{{"minecraft:map_id":{init_map_id}}}}}}}',
        ))

    # 5. Scoreboard & Command-Block Slide Cycler hidden behind the wall (z <= wall_z - 1)
    n_slides = args.num_slides
    cmds.append("scoreboard objectives add slide_idx dummy")
    cmds.append("scoreboard players set #cur slide_idx 1")

    # Shared update-chain trigger block location (redstone_block placed here fires the whole update chain)
    trig_x, trig_y, trig_z = wall_cx, oy - 2, wall_z - 2
    # Clear underground command-block room behind the wall & forceload its chunks so all slides work reliably
    chain_len = 2 + n_slides * (9 + (0 if args.no_actionbar else 1))
    cmds.append(execute(dim, f"forceload add {wall_cx - 2} {wall_z - 3 - chain_len} {wall_cx + 2} {frame_z}"))
    cmds.append(execute(dim, f"fill {wall_cx - 4} {oy - 3} {wall_z - 3 - chain_len} {wall_cx + 4} {oy + 1} {wall_z - 1} minecraft:air"))

    # NEXT button handler directly under next_x block (y = oy - 1, z = frame_z)
    cmds.append(_cmd_block(dim, next_x, oy - 1, frame_z, "command_block", "north",
                           "scoreboard players add #cur slide_idx 1", auto=False))
    cmds.append(_cmd_block(dim, next_x, oy - 1, frame_z - 1, "chain_command_block", "north",
                           f"execute if score #cur slide_idx matches {n_slides + 1}.. run scoreboard players set #cur slide_idx 1"))
    cmds.append(_cmd_block(dim, next_x, oy - 1, frame_z - 2, "chain_command_block", "north",
                           f"setblock {trig_x} {trig_y} {trig_z + 1} minecraft:redstone_block replace"))

    # PREV button handler directly under prev_x block (y = oy - 1, z = frame_z)
    cmds.append(_cmd_block(dim, prev_x, oy - 1, frame_z, "command_block", "north",
                           "scoreboard players remove #cur slide_idx 1", auto=False))
    cmds.append(_cmd_block(dim, prev_x, oy - 1, frame_z - 1, "chain_command_block", "north",
                           f"execute if score #cur slide_idx matches ..0 run scoreboard players set #cur slide_idx {n_slides}"))
    cmds.append(_cmd_block(dim, prev_x, oy - 1, frame_z - 2, "chain_command_block", "north",
                           f"setblock {trig_x} {trig_y} {trig_z + 1} minecraft:redstone_block replace"))

    # Shared update chain running North (-Z) starting at (trig_x, trig_y, trig_z)
    # First block is an impulse command block powered by the redstone_block at trig_z + 1;
    # it immediately removes the redstone_block so the next button press triggers cleanly!
    cur_z = trig_z
    cmds.append(_cmd_block(dim, trig_x, trig_y, cur_z, "command_block", "north",
                           f"setblock {trig_x} {trig_y} {trig_z + 1} minecraft:air replace", auto=False))
    cur_z -= 1

    for slide_k in range(1, n_slides + 1):
        first_map = args.start_map_id + (slide_k - 1) * 9
        last_map = first_map + 8
        for slot_idx in range(9):
            map_id = first_map + slot_idx
            update_cmd = (
                f'execute if score #cur slide_idx matches {slide_k} run '
                f'data merge entity @e[type=minecraft:glow_item_frame,tag=slide_frame,tag=slot_{slot_idx},limit=1] '
                f'{{Item:{{id:"minecraft:filled_map",count:1,components:{{"minecraft:map_id":{map_id}}}}}}}'
            )
            cmds.append(_cmd_block(dim, trig_x, trig_y, cur_z, "chain_command_block", "north", update_cmd))
            cur_z -= 1
        if not args.no_actionbar:
            bar_cmd = (
                f'execute if score #cur slide_idx matches {slide_k} run '
                f'title @a actionbar {{"text":"Slide {slide_k}/{n_slides}  (Maps {first_map}-{last_map})","color":"green"}}'
            )
            cmds.append(_cmd_block(dim, trig_x, trig_y, cur_z, "chain_command_block", "north", bar_cmd))
            cur_z -= 1

    # Restore randomTickSpeed? Keep at 0 for clean video recording unless user changes it, or restore to 3:
    cmds.append(f"gamerule randomTickSpeed {DEFAULT_RANDOM_TICK_SPEED}")
    return cmds


def main():
    args = parse_args()
    if args.num_slides < 1:
        raise SystemExit("--num-slides must be at least 1")
    cmds = build_stage_commands(args)
    nr, nb, sp = HYBRID_PRESETS[args.hybrid_preset]
    print(f"Video stage summary:")
    print(f"  Left farm  (Single): {args.single_count} {args.single_mushroom} mushrooms, spacing={args.single_spacing} @ x={args.origin_x}..{args.origin_x + args.size - 1}")
    print(f"  Right farm (Hybrid): {nr} red + {nb} brown, spacing={sp} @ x={args.origin_x + args.size + args.gap}..{args.origin_x + 2*args.size + args.gap - 1}")
    print(f"  3x3 Slide Wall:      {args.num_slides} slides (map_ids {args.start_map_id}..{args.start_map_id + args.num_slides*9 - 1}), PREV (left) & NEXT (right) buttons on shelf")
    print(f"  Total RCON commands: {len(cmds)}")

    if args.dry_run:
        print("\n--- Preview (first 25 commands) ---")
        for c in cmds[:25]:
            print(c)
        print(f"... ({len(cmds) - 25} more commands; last 3 below) ...")
        for c in cmds[-3:]:
            print(c)
        print("\nDry run complete; no connection was made.")
        return 0

    password = os.getenv("RCON_PASSWORD")
    if not password:
        raise SystemExit("Set RCON_PASSWORD before connecting")
    try:
        from mcrcon import MCRcon
    except ImportError as exc:
        raise SystemExit("Install mcrcon: python -m pip install mcrcon") from exc

    with MCRcon(args.host, password, port=args.port) as rcon:
        for i, cmd in enumerate(cmds, 1):
            resp = rcon.command(cmd)
            if resp and ("error" in resp.lower() or "unknown" in resp.lower() or "incorrect" in resp.lower()):
                print(f"[WARN #{i}] {cmd}\n  -> {resp}")
            if args.delay:
                time.sleep(args.delay)
    print(f"Stage built! Executed {len(cmds)} commands.")
    print("Note: Make sure enable-command-block=true in Server/server.properties and restart the server if needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
