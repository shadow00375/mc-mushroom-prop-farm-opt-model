"""Shared utilities for isolated dual-species (Red + Brown) hybrid validation runs."""

from __future__ import annotations

import csv
import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
RUNS_DIR = (
    Path(os.environ["MUSHROOM_HYBRID_DIR"])
    if os.getenv("MUSHROOM_HYBRID_DIR")
    else BASE_DIR / "hybrid_runs"
)
LOGGER_DIR = (
    Path(os.environ["MUSHROOM_LOGGER_DIR"])
    if os.getenv("MUSHROOM_LOGGER_DIR")
    else PROJECT_ROOT / "Server" / "plugins" / "MushroomLogger"
)
SUMMARY_CSV = RUNS_DIR / "summary.csv"
DEFAULT_ORIGIN = (0, -60, 0)
DEFAULT_SIZE = 31
DEFAULT_HORIZON = 50_000
DEFAULT_RANDOM_TICK_SPEED = 3

# Validated Section 5 hybrid presets: (n_red, n_brown, spacing)
HYBRID_PRESETS = {
    "best": (25, 25, 6),        # Best risk-adjusted (c=0.5): mean final 88.73, new 38.73
    "max": (36, 36, 5),         # Max raw harvest (c=0.0):    mean final 120.26, new 48.26
    "asymmetric": (36, 25, 6),  # Asymmetric 6x6R + 5x5B:     mean final 104.79, new 43.79
}

HYBRID_REFERENCES = {
    (25, 25, 6): "mean final=88.73 (±0.93), mean new=38.73 (obj_c05=13.40)",
    (36, 36, 5): "mean final=120.26 (±0.85), mean new=48.26 (obj_c00=47.95)",
    (36, 25, 6): "mean final=104.79, mean new=43.79 (obj_c05=12.95)",
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_time(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def parse_gametime(response: str) -> int:
    """Parse, for example, 'The game time is 123456'."""
    numbers = re.findall(r"-?\d+", response or "")
    if not numbers:
        raise ValueError(f"Could not parse game time from: {response!r}")
    return int(numbers[-1])


def parse_fill_count(response: str) -> int:
    response = response or ""
    if re.search(r"\bno blocks were filled\b", response, re.IGNORECASE):
        return 0
    match = re.search(r"filled\s+(\d+)\s+block", response, re.IGNORECASE)
    if not match:
        raise ValueError(f"Could not parse fill count from: {response!r}")
    return int(match.group(1))


def setblock_succeeded(response: str) -> bool:
    return "changed the block" in (response or "").lower()


def _make_grid_with_shift(
    n_initial: int,
    spacing: int,
    origin_shift=(0, 0),
    center_extent: int | None = None,
    size: int = DEFAULT_SIZE,
):
    n_initial, spacing = int(n_initial), int(spacing)
    if n_initial < 1 or spacing < 1:
        raise ValueError("count and spacing must be positive integers")
    side = math.ceil(math.sqrt(n_initial))
    centre = (side - 1) / 2
    slots = [(ix, iz) for iz in range(side) for ix in range(side)]
    slots.sort(key=lambda p: (
        max(abs(p[0] - centre), abs(p[1] - centre)),
        abs(p[0] - centre) + abs(p[1] - centre), p[1], p[0],
    ))
    slots = slots[:n_initial]
    extent = (side - 1) * spacing if center_extent is None else center_extent
    x0 = (size - 1 - extent) // 2 + origin_shift[0]
    z0 = (size - 1 - extent) // 2 + origin_shift[1]
    coords = tuple((x0 + ix * spacing, z0 + iz * spacing) for ix, iz in slots)
    for x, z in coords:
        if not (0 <= x < size and 0 <= z < size):
            raise ValueError(f"Coordinate {(x, z)} is outside {size}x{size} farm")
    return coords


def make_dual_layout(n_red: int, n_brown: int, spacing: int = 6, size: int = DEFAULT_SIZE):
    """Return non-overlapping interleaved (red_layout, brown_layout) matching 2310.ipynb Section 5."""
    n_red, n_brown, spacing = int(n_red), int(n_brown), int(spacing)
    if n_red < 0 or n_brown < 0 or (n_red + n_brown) == 0:
        raise ValueError("At least one red or brown mushroom must be planted")
    if n_brown == 0:
        return _make_grid_with_shift(n_red, spacing, size=size), ()
    if n_red == 0:
        return (), _make_grid_with_shift(n_brown, spacing, size=size)

    side_r = math.ceil(math.sqrt(n_red))
    side_b = math.ceil(math.sqrt(n_brown))
    ext_r = (side_r - 1) * spacing
    ext_b = (side_b - 1) * spacing
    shift = max(1, spacing // 2)

    if side_r == side_b:
        if spacing < 2:
            raise ValueError("Spacing must be >= 2 to interleave two grids without overlap")
        comb_ext = ext_r + shift
        if comb_ext >= size:
            raise ValueError(f"Dual {side_r}x{side_r} at spacing {spacing} does not fit inside {size}x{size} farm")
        red = _make_grid_with_shift(n_red, spacing, (0, 0), comb_ext, size)
        brown = _make_grid_with_shift(n_brown, spacing, (shift, shift), comb_ext, size)
    else:
        red = _make_grid_with_shift(n_red, spacing, size=size)
        brown = _make_grid_with_shift(n_brown, spacing, size=size)
        if set(red) & set(brown):
            comb_ext = max(ext_r, ext_b + shift)
            if comb_ext >= size:
                raise ValueError("Asymmetric dual layout collides and cannot be shifted inside farm")
            red = _make_grid_with_shift(n_red, spacing, (0, 0), comb_ext, size)
            brown = _make_grid_with_shift(n_brown, spacing, (shift, shift), comb_ext, size)

    if set(red) & set(brown):
        raise ValueError("Red and brown initial layouts overlap")
    return red, brown


def world_positions(layout, origin=DEFAULT_ORIGIN):
    ox, oy, oz = origin
    return tuple((ox + x, oy, oz + z) for x, z in layout)


def farm_bounds(origin=DEFAULT_ORIGIN, size=DEFAULT_SIZE, margin=0):
    ox, _, oz = origin
    return ox - margin, ox + size - 1 + margin, oz - margin, oz + size - 1 + margin


def execute(dimension: str, command: str) -> str:
    return f"execute in {dimension} run {command}"


def fill_command(bounds, y, block, dimension, filter_block=None):
    x0, x1, z0, z1 = bounds
    command = f"fill {x0} {y} {z0} {x1} {y} {z1} {block}"
    if filter_block:
        command += f" replace {filter_block}"
    return execute(dimension, command)


def border_commands(origin, size, dimension, block="minecraft:glass"):
    """A one-cell occupied ring makes the simulator's finite boundary physical."""
    ox, oy, oz = origin
    x0, x1, z0, z1 = farm_bounds(origin, size, margin=1)
    return [
        fill_command((x0, x1, z0, z0), oy, block, dimension),
        fill_command((x0, x1, z1, z1), oy, block, dimension),
        fill_command((x0, x0, z0 + 1, z1 - 1), oy, block, dimension),
        fill_command((x1, x1, z0 + 1, z1 - 1), oy, block, dimension),
    ]


def forceload_command(action, origin, size, dimension):
    x0, x1, z0, z1 = farm_bounds(origin, size, margin=1)
    if action == "query":
        return execute(dimension, "forceload query")
    if action not in {"add", "remove"}:
        raise ValueError("action must be add, remove, or query")
    return execute(dimension, f"forceload {action} {x0} {z0} {x1} {z1}")


def latest_logger_csv():
    files = sorted(
        path for path in LOGGER_DIR.glob("mushroom_spread_*.csv")
        if not path.name.endswith("_with_tick.csv")
    )
    return str(files[-1]) if files else None


def run_directory(run_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
        raise ValueError("run_id may contain only letters, numbers, underscores, and hyphens")
    return RUNS_DIR / run_id


def manifest_path(run_id: str) -> Path:
    return run_directory(run_id) / "manifest.json"


def save_manifest(manifest: dict):
    path = manifest_path(manifest["run_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    temporary.replace(path)


def load_manifest(run_id: str) -> dict:
    return json.loads(manifest_path(run_id).read_text(encoding="utf-8"))


def latest_run_id(require_running=False):
    candidates = []
    for path in RUNS_DIR.glob("*/manifest.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if require_running and data.get("status") != "running":
            continue
        candidates.append((path.stat().st_mtime, data["run_id"]))
    if not candidates:
        raise FileNotFoundError("No matching hybrid validation manifests found")
    return max(candidates)[1]


def export_events(manifest: dict):
    """Filter both RED_MUSHROOM and BROWN_MUSHROOM events for one hybrid run."""
    logger_csv = manifest.get("logger_csv")
    if not logger_csv or not Path(logger_csv).exists():
        return {"status": "logger CSV not found", "logged_events": 0, "logged_red_events": 0, "logged_brown_events": 0}
    if manifest.get("status") != "completed":
        raise ValueError("Events can only be exported after validation completion")

    start_time = parse_time(manifest["start_utc"])
    end_time = parse_time(manifest["end_utc"])
    start_tick = int(manifest["start_gametime"])
    end_tick = int(manifest["end_gametime"])
    wall_seconds = max((end_time - start_time).total_seconds(), 1e-9)
    average_tps = (end_tick - start_tick) / wall_seconds
    origin = tuple(manifest["origin"])
    size = int(manifest["farm_size"])
    x0, x1, z0, z1 = farm_bounds(origin, size)
    valid_types = {"RED_MUSHROOM", "BROWN_MUSHROOM"}
    selected = []
    red_events = 0
    brown_events = 0

    with open(logger_csv, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        original_fields = list(reader.fieldnames or [])
        for row in reader:
            timestamp = parse_time(row["timestamp"])
            inside_time = start_time <= timestamp <= end_time
            inside_farm = (
                x0 <= int(row["srcX"]) <= x1 and z0 <= int(row["srcZ"]) <= z1
                and x0 <= int(row["tgtX"]) <= x1 and z0 <= int(row["tgtZ"]) <= z1
            )
            if inside_time and inside_farm and row["type"] in valid_types:
                fraction = (timestamp - start_time).total_seconds() / wall_seconds
                row["est_tick"] = str(round(start_tick + fraction * (end_tick - start_tick)))
                row["tps_used"] = f"{average_tps:.6f}"
                row["tick_estimation"] = "linear_between_actual_rcon_gametime_anchors"
                selected.append(row)
                if row["type"] == "RED_MUSHROOM":
                    red_events += 1
                else:
                    brown_events += 1

    output = run_directory(manifest["run_id"]) / "events.csv"
    fields = original_fields + ["est_tick", "tps_used", "tick_estimation"]
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(selected)
    targets = {(row["tgtX"], row["tgtY"], row["tgtZ"]) for row in selected}
    return {
        "status": "exported; RCON final block counts remain authoritative because the plugin flushes periodically",
        "logged_events": len(selected),
        "logged_red_events": red_events,
        "logged_brown_events": brown_events,
        "logged_unique_targets": len(targets),
        "events_csv": str(output),
        "average_tps_between_anchors": average_tps,
    }


def append_summary(manifest: dict):
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    fields = [
        "run_id", "red_count", "brown_count", "total_initial", "spacing",
        "start_utc", "end_utc", "start_gametime", "end_gametime",
        "elapsed_gametime", "overshoot_ticks",
        "final_red", "final_brown", "final_total",
        "observed_new_red", "observed_new_brown", "observed_new_total",
        "logged_events", "status",
    ]
    exists = SUMMARY_CSV.exists()
    with SUMMARY_CSV.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow({
            "run_id": manifest["run_id"],
            "red_count": manifest["red_count"],
            "brown_count": manifest["brown_count"],
            "total_initial": manifest["total_initial"],
            "spacing": manifest["spacing"],
            "start_utc": manifest["start_utc"],
            "end_utc": manifest["end_utc"],
            "start_gametime": manifest["start_gametime"],
            "end_gametime": manifest["end_gametime"],
            "elapsed_gametime": manifest["elapsed_gametime"],
            "overshoot_ticks": manifest["overshoot_ticks"],
            "final_red": manifest["final_red"],
            "final_brown": manifest["final_brown"],
            "final_total": manifest["final_total"],
            "observed_new_red": manifest["observed_new_red"],
            "observed_new_brown": manifest["observed_new_brown"],
            "observed_new_total": manifest["observed_new_total"],
            "logged_events": manifest.get("logging", {}).get("logged_events", ""),
            "status": manifest["status"],
        })
