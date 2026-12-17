"""Convert square PNG slides into locked Minecraft 1.21.11 3x3 map_<id>.dat files + idcounts.dat.

Each square PNG is resized to 384x384 (3x3 tiles of 128x128), quantized to the
official Minecraft 1.21 map color palette, and written as locked GZip-NBT
`map_<id>.dat` files into `Server/world/data/`.

Usage (stop the Minecraft server first so it loads the new maps & idcounts.dat cleanly):
    python Rcon_hybrid/generate_map_dats.py --slides-dir "C:/Users/edwar/Downloads/Minecraft_Mushroom_Video_Slides"
"""

from __future__ import annotations

import argparse
import gzip
import struct
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORLD_DATA = PROJECT_ROOT / "Server" / "world" / "data"
DATA_VERSION = 4671  # Paper / Minecraft 1.21.11

# Official Minecraft 1.21 MapColor base RGB values (IDs 1..61; ID 0 is transparent)
BASE_COLORS = [
    (127, 178, 56),   # 1 GRASS
    (247, 233, 163),  # 2 SAND
    (199, 199, 199),  # 3 WOOL
    (255, 0, 0),      # 4 FIRE
    (160, 160, 255),  # 5 ICE
    (167, 167, 167),  # 6 METAL
    (0, 124, 0),      # 7 PLANT
    (255, 255, 255),  # 8 SNOW
    (164, 168, 184),  # 9 CLAY
    (151, 109, 77),   # 10 DIRT
    (112, 112, 112),  # 11 STONE
    (64, 64, 255),    # 12 WATER
    (143, 119, 72),   # 13 WOOD
    (255, 252, 245),  # 14 QUARTZ
    (216, 127, 51),   # 15 COLOR_ORANGE
    (178, 76, 216),   # 16 COLOR_MAGENTA
    (102, 153, 216),  # 17 COLOR_LIGHT_BLUE
    (229, 229, 51),   # 18 COLOR_YELLOW
    (127, 204, 25),   # 19 COLOR_LIGHT_GREEN
    (242, 127, 165),  # 20 COLOR_PINK
    (76, 76, 76),     # 21 COLOR_GRAY
    (153, 153, 153),  # 22 COLOR_LIGHT_GRAY
    (76, 127, 153),   # 23 COLOR_CYAN
    (127, 63, 178),   # 24 COLOR_PURPLE
    (51, 76, 178),    # 25 COLOR_BLUE
    (102, 76, 51),    # 26 COLOR_BROWN
    (102, 127, 51),   # 27 COLOR_GREEN
    (153, 51, 51),    # 28 COLOR_RED
    (25, 25, 25),     # 29 COLOR_BLACK
    (250, 238, 77),   # 30 GOLD
    (92, 219, 213),   # 31 DIAMOND
    (74, 128, 255),   # 32 LAPIS
    (0, 217, 58),     # 33 EMERALD
    (129, 86, 49),    # 34 PODZOL
    (112, 2, 0),      # 35 NETHER
    (209, 177, 161),  # 36 TERRACOTTA_WHITE
    (159, 82, 36),    # 37 TERRACOTTA_ORANGE
    (149, 87, 108),   # 38 TERRACOTTA_MAGENTA
    (112, 108, 138),  # 39 TERRACOTTA_LIGHT_BLUE
    (186, 133, 36),   # 40 TERRACOTTA_YELLOW
    (103, 117, 53),   # 41 TERRACOTTA_LIGHT_GREEN
    (160, 77, 78),    # 42 TERRACOTTA_PINK
    (57, 41, 35),     # 43 TERRACOTTA_GRAY
    (135, 107, 98),   # 44 TERRACOTTA_LIGHT_GRAY
    (87, 92, 92),     # 45 TERRACOTTA_CYAN
    (122, 73, 88),    # 46 TERRACOTTA_PURPLE
    (76, 62, 92),     # 47 TERRACOTTA_BLUE
    (76, 50, 35),     # 48 TERRACOTTA_BROWN
    (76, 82, 42),     # 49 TERRACOTTA_GREEN
    (142, 60, 46),    # 50 TERRACOTTA_RED
    (37, 22, 16),     # 51 TERRACOTTA_BLACK
    (189, 48, 49),    # 52 CRIMSON_NYLIUM
    (148, 63, 97),    # 53 CRIMSON_STEM
    (92, 25, 29),     # 54 CRIMSON_HYPHAE
    (22, 126, 134),   # 55 WARPED_NYLIUM
    (58, 142, 140),   # 56 WARPED_STEM
    (86, 44, 62),     # 57 WARPED_HYPHAE
    (20, 180, 133),   # 58 WARPED_WART_BLOCK
    (100, 100, 100),  # 59 DEEPSLATE
    (216, 175, 147),  # 60 RAW_IRON
    (127, 167, 150),  # 61 GLOW_LICHEN
]
SHADE_MULTS = (180, 220, 255, 135)


def build_palette() -> tuple[np.ndarray, np.ndarray]:
    """Return (palette_rgb [N,3] float32, palette_byte_ids [N] uint8)."""
    rgbs, ids = [], []
    for base_idx, (r, g, b) in enumerate(BASE_COLORS, start=1):
        for shade_idx, mult in enumerate(SHADE_MULTS):
            rgbs.append((r * mult // 255, g * mult // 255, b * mult // 255))
            ids.append(base_idx * 4 + shade_idx)
    return np.asarray(rgbs, dtype=np.float32), np.asarray(ids, dtype=np.uint8)


# ----- Minimal pure-Python NBT binary writer -----
def _nbt_str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def _tag_byte(name: str, val: int) -> bytes:
    return b"\x01" + _nbt_str(name) + struct.pack(">b", val)


def _tag_int(name: str, val: int) -> bytes:
    return b"\x03" + _nbt_str(name) + struct.pack(">i", val)


def _tag_string(name: str, val: str) -> bytes:
    return b"\x08" + _nbt_str(name) + _nbt_str(val)


def _tag_byte_array(name: str, data: bytes) -> bytes:
    return b"\x07" + _nbt_str(name) + struct.pack(">i", len(data)) + data


def _tag_compound(name: str, body: bytes) -> bytes:
    return b"\x0a" + _nbt_str(name) + body + b"\x00"


def write_map_dat(path: Path, color_bytes: bytes, data_version: int = DATA_VERSION):
    assert len(color_bytes) == 128 * 128
    data_body = (
        _tag_byte("scale", 0)
        + _tag_string("dimension", "minecraft:overworld")
        + _tag_byte("trackingPosition", 0)
        + _tag_byte("unlimitedTracking", 0)
        + _tag_byte("locked", 1)
        + _tag_int("xCenter", 0)
        + _tag_int("zCenter", 0)
        + _tag_byte_array("colors", color_bytes)
    )
    root = _tag_compound("", _tag_int("DataVersion", data_version) + _tag_compound("data", data_body))
    with gzip.open(path, "wb") as f:
        f.write(root)


def write_idcounts_dat(path: Path, max_map_id: int, data_version: int = DATA_VERSION):
    root = _tag_compound("", _tag_int("DataVersion", data_version) + _tag_compound("data", _tag_int("map", max_map_id)))
    with gzip.open(path, "wb") as f:
        f.write(root)


def quantize_rgb_to_map_bytes(img_rgb: np.ndarray, pal_rgb: np.ndarray, pal_ids: np.ndarray) -> bytes:
    """Nearest perceptual-RGB match for a 128x128x3 uint8 tile -> 16384 unsigned bytes (stored as signed NBT bytes)."""
    flat = img_rgb.reshape(-1, 3).astype(np.float32)
    # Perceptual RGB weighting (2, 4, 3) gives sharper text & cleaner greens/reds
    weights = np.array([2.0, 4.0, 3.0], dtype=np.float32)
    diff = flat[:, None, :] - pal_rgb[None, :, :]
    dist2 = np.sum((diff ** 2) * weights, axis=-1)
    best = pal_ids[np.argmin(dist2, axis=1)]
    return best.tobytes()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--slides-dir", required=True, help="Directory of ordered square PNG slides")
    p.add_argument("--world-data", default=str(DEFAULT_WORLD_DATA), help="Target Server/world/data directory")
    p.add_argument("--start-map-id", type=int, default=1, help="First map ID (default: 1)")
    p.add_argument("--data-version", type=int, default=DATA_VERSION, help=f"NBT DataVersion (default: {DATA_VERSION})")
    args = p.parse_args()

    slides = sorted(Path(args.slides_dir).glob("*.png"))
    if not slides:
        raise SystemExit(f"No PNG slides found in {args.slides_dir}")

    world_data = Path(args.world_data)
    world_data.mkdir(parents=True, exist_ok=True)
    pal_rgb, pal_ids = build_palette()

    cur_id = args.start_map_id
    for slide_idx, png_path in enumerate(slides, start=1):
        img = Image.open(png_path).convert("RGB").resize((384, 384), Image.Resampling.LANCZOS)
        arr = np.asarray(img, dtype=np.uint8)
        first_id = cur_id
        # 3x3 tiles in reading order: top-left -> top-right, mid-left -> mid-right, bot-left -> bot-right
        for row in range(3):
            for col in range(3):
                tile = arr[row * 128:(row + 1) * 128, col * 128:(col + 1) * 128, :]
                color_bytes = quantize_rgb_to_map_bytes(tile, pal_rgb, pal_ids)
                write_map_dat(world_data / f"map_{cur_id}.dat", color_bytes, args.data_version)
                cur_id += 1
        print(f"Slide {slide_idx:02d} ({png_path.name}) -> map_{first_id}.dat .. map_{cur_id - 1}.dat")

    max_id = cur_id - 1
    write_idcounts_dat(world_data / "idcounts.dat", max_id, args.data_version)
    print(f"\nWrote {max_id - args.start_map_id + 1} locked map_*.dat files + idcounts.dat (map={max_id}) to {world_data}")


if __name__ == "__main__":
    main()
