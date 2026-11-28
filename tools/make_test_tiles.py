#!/usr/bin/env python3
"""Generate synthetic Phase-0 tiles for the Forerunner 265s CIQ widget.

Pure Python standard library only (struct + zlib). Generates:
  * N synthetic 256x256 indexed-PNG tiles (NOT OpenStreetMap data)
  * a 60x60 launcher icon
  * widget/resources/resources.xml
  * widget/source/generated/TileMap.mc  (if/else-if chain, no Dictionary)

Usage:
  py -3.12 tools/make_test_tiles.py --center LAT,LON --zoom 14 --count 4
  py -3.12 tools/make_test_tiles.py --count 1000  # resource-limit stress test
"""

import argparse
import math
import struct
import sys
import zlib
from pathlib import Path

TILE = 256
MAX_LAT = 85.05112878

# A deliberately tiny palette: keeps the graphics-pool cost low.
PALETTE = [
    (0xF2, 0xEF, 0xE8),  # 0 land
    (0xFF, 0xFF, 0xFF),  # 1 minor road
    (0xFF, 0xC8, 0x66),  # 2 main road
    (0xA8, 0xD5, 0xA0),  # 3 park
    (0x8A, 0xC8, 0xE8),  # 4 water
    (0x44, 0x44, 0x44),  # 5 border / crosshair
    (0xE0, 0x66, 0x66),  # 6 tile tint A
    (0x66, 0x88, 0xCC),  # 7 tile tint B
]


def png_chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def write_png(path: Path, width: int, height: int, palette, pixels: bytearray) -> None:
    """Write an 8-bit indexed PNG (colour type 3), filter type 0 per row."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * width : (y + 1) * width])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0)
    plte = b"".join(bytes(rgb) for rgb in palette)
    blob = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"PLTE", plte)
        + png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + png_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(blob)


def pixel_coords(lat: float, lon: float, z: int):
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    n = 2.0 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (
        1.0
        - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat)))
        / math.pi
    ) / 2.0 * n
    limit = n * TILE - 0.0001
    x = min(max(x * TILE, 0.0), limit)
    y = min(max(y * TILE, 0.0), limit)
    return x, y


def make_tile(x: int, y: int) -> bytearray:
    """Synthetic map: grid roads, a park, a river, tint, border and crosshair."""
    px = bytearray([0]) * (TILE * TILE)
    tint = 6 if (x + y) % 2 == 0 else 7

    for row in range(TILE):
        for col in range(TILE):
            i = row * TILE + col
            # faint tint bands so different tiles are easy to tell apart
            if (col // 32 + row // 32) % 4 == 0:
                px[i] = tint
            # park block
            if 150 <= col <= 220 and 40 <= row <= 110:
                px[i] = 3
            # river diagonal
            if abs(row - (col + 30)) < 6:
                px[i] = 4
            # roads
            if col % 64 < 3 or row % 64 < 3:
                px[i] = 1
            if row == 128 or col == 128:
                px[i] = 2
            # tile border + centre crosshair
            if col < 3 or col >= TILE - 3 or row < 3 or row >= TILE - 3:
                px[i] = 5
            if abs(col - 128) <= 2 and 108 <= row <= 148:
                px[i] = 5
            if abs(row - 128) <= 2 and 108 <= col <= 148:
                px[i] = 5
    return px


def make_launcher() -> bytearray:
    p = bytearray([1]) * (60 * 60)
    for row in range(60):
        for col in range(60):
            i = row * 60 + col
            if 4 <= col <= 55 and 4 <= row <= 55:
                p[i] = 4
            if 10 <= col <= 49 and 10 <= row <= 49:
                p[i] = 0
            # simple pin
            if (col - 30) ** 2 + (row - 24) ** 2 < 64:
                p[i] = 6
            if 26 <= col <= 33 and 32 <= row <= 50:
                p[i] = 6
    return p


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--center", default="31.2304,121.4737", help="lat,lon")
    ap.add_argument("--zoom", type=int, default=14)
    ap.add_argument("--count", type=int, default=4, help="number of tiles (1..2000)")
    ap.add_argument("--out", default="widget", help="CIQ project root")
    args = ap.parse_args()

    if not 1 <= args.count <= 2000:
        ap.error("--count must be between 1 and 2000")

    lat, lon = (float(v) for v in args.center.split(","))
    root = Path(args.out)
    if not root.is_dir():
        ap.error(f"project root not found: {root}")

    fpx, fpy = pixel_coords(lat, lon, args.zoom)
    cx, cy = int(fpx // TILE), int(fpy // TILE)

    # Row-major square-ish grid around the centre.
    side = math.ceil(math.sqrt(args.count))
    coords = []
    for k in range(args.count):
        coords.append((cx + (k % side), cy + (k // side)))
    # For the default 2x2 case, put the centre tile first for readability.
    if args.count == 4:
        coords = [(cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)]

    draw_dir = root / "resources" / "drawables"
    for tx, ty in coords:
        write_png(
            draw_dir / f"tile_{args.zoom}_{tx}_{ty}.png",
            TILE,
            TILE,
            PALETTE,
            make_tile(tx, ty),
        )
    write_png(draw_dir / "launcher_icon.png", 60, 60, PALETTE, make_launcher())

    # resources.xml
    lines = [
        '<?xml version="1.0"?>',
        '<resources xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
        '    xsi:noNamespaceSchemaLocation="http://developer.garmin.com/downloads/connect-iq/resources.xsd">',
        '    <bitmap id="LauncherIcon" filename="drawables/launcher_icon.png"',
        '        automaticPalette="false">',
        '        <palette disableTransparency="true">',
    ]
    for r, g, b in PALETTE:
        lines.append(f"            <color>{r:02X}{g:02X}{b:02X}</color>")
    lines.extend(
        [
            "        </palette>",
            "    </bitmap>",
        ]
    )
    for tx, ty in coords:
        rid = f"tile_{args.zoom}_{tx}_{ty}"
        lines.extend(
            [
                f'    <bitmap id="{rid}" filename="drawables/{rid}.png"',
                '        packingFormat="png" compress="true" automaticPalette="false">',
                '        <palette disableTransparency="true">',
            ]
        )
        for r, g, b in PALETTE:
            lines.append(f"            <color>{r:02X}{g:02X}{b:02X}</color>")
        lines.extend(["        </palette>", "    </bitmap>"])
    lines.append("</resources>")
    (root / "resources" / "resources.xml").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    # TileMap.mc: if/else-if chain, grouped by z then x then y. No Dictionary.
    by_z = {}
    for tx, ty in coords:
        by_z.setdefault(args.zoom, {}).setdefault(tx, []).append(ty)

    mc = [
        "// GENERATED by tools/make_test_tiles.py -- do not edit by hand.",
        "// Synthetic Phase-0 tiles only; replace via the Phase-1 data pipeline.",
        "using Toybox.Lang;",
        "module TileMap {",
        "    function getTileResource(z as Lang.Number, x as Lang.Number,",
        "        y as Lang.Number) as Lang.ResourceId or Null {",
    ]
    first_z = True
    for z, xs in by_z.items():
        mc.append(f"        {'if' if first_z else 'else if'} (z == {z}) {{")
        first_z = False
        first_x = True
        for tx, tys in xs.items():
            mc.append(f"            {'if' if first_x else 'else if'} (x == {tx}) {{")
            first_x = False
            first_y = True
            for ty in tys:
                word = "if" if first_y else "else if"
                first_y = False
                mc.append(f"                {word} (y == {ty}) {{")
                mc.append(f"                    return Rez.Drawables.tile_{z}_{tx}_{ty};")
                mc.append("                }")
            mc.append("            }")
        mc.append("        }")
    mc.extend(["        return null;", "    }", "}"])
    gen_dir = root / "source" / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "TileMap.mc").write_text("\n".join(mc) + "\n", encoding="utf-8")

    total_bytes = sum(
        (draw_dir / f"tile_{args.zoom}_{tx}_{ty}.png").stat().st_size
        for tx, ty in coords
    )
    print(f"centre = ({lat}, {lon}) at z{args.zoom} -> tile {cx}/{cy}, pixel {fpx:.2f},{fpy:.2f}")
    print(f"generated {len(coords)} tiles, {total_bytes} bytes total")
    print(f"resources.xml and TileMap.mc written under {root}")


if __name__ == "__main__":
    sys.exit(main())
