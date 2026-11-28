#!/usr/bin/env python3
"""Fill missing zoom-15 tiles by upscaling quadrants of existing zoom-14 tiles.

Keeps any z15 tiles already derived from z16 (better detail), only writes
tiles that are still missing. Then rebuilds resources.xml and TileMap.mc.
"""
import re
from pathlib import Path

from PIL import Image

from make_z15_and_resources import PALETTE, DRAW, make_palette_image, rebuild_resources

BG = tuple(int(PALETTE[0][i:i + 2], 16) for i in (0, 2, 4))


def main() -> int:
    palette_img = make_palette_image()
    made = 0
    for path in sorted(DRAW.glob("tile_14_*.png")):
        match = re.match(r"tile_14_(\d+)_(\d+)\.png", path.name)
        if not match:
            continue
        x, y = int(match.group(1)), int(match.group(2))
        source = Image.open(path).convert("RGB")
        for dy in range(2):
            for dx in range(2):
                name = f"tile_15_{2 * x + dx}_{2 * y + dy}.png"
                if (DRAW / name).exists():
                    continue
                quadrant = source.crop((dx * 128, dy * 128, dx * 128 + 128, dy * 128 + 128))
                enlarged = quadrant.resize((256, 256), Image.Resampling.LANCZOS)
                enlarged.quantize(palette=palette_img, dither=Image.Dither.NONE).save(
                    DRAW / name, optimize=True
                )
                made += 1
    print(f"added {made} z15 tiles from z14 quadrants")
    rebuild_resources()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
