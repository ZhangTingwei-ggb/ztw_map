#!/usr/bin/env python3
"""Self-check for the Web Mercator maths shared by the tile generator and Widget.

The Monkey C implementation lives in widget/source/TileMath.mc; keep this file
in sync when changing the formula. Run:

  py -3.12 tools/verify_tile_math.py
"""

import math

TILE = 256
MAX_LAT = 85.05112878


def pixel_coords(lat: float, lon: float, z: int):
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    n = 2.0 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (
        1.0
        - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat)))
        / math.pi
    ) / 2.0 * n
    # Guard the exact Mercator limits: FP error can push them outside [0, n*256).
    limit = n * TILE - 0.0001
    x = min(max(x * TILE, 0.0), limit)
    y = min(max(y * TILE, 0.0), limit)
    return x, y


def tile_and_offset(lat: float, lon: float, z: int):
    fx, fy = pixel_coords(lat, lon, z)
    tx, ty = int(fx // TILE), int(fy // TILE)
    return tx, ty, int(fx - tx * TILE), int(fy - ty * TILE)


def main() -> None:
    cases = [
        # lat, lon, zoom, expected x, expected y
        (0.0, 0.0, 0, 0, 0),
        (0.0, 0.0, 1, 1, 1),
        (MAX_LAT, -180.0, 14, 0, 0),
        (-MAX_LAT, 180.0, 14, 16383, 16383),
        (31.2304, 121.4737, 14, None, None),  # Shanghai demo centre
        (51.5074, -0.1278, 14, None, None),   # London smoke test
    ]
    for lat, lon, z, ex, ey in cases:
        tx, ty, px, py = tile_and_offset(lat, lon, z)
        if ex is not None:
            assert (tx, ty) == (ex, ey), (lat, lon, z, tx, ty, ex, ey)
        print(f"z{z:>2} lat={lat:>10.4f} lon={lon:>10.4f} -> tile {tx}/{ty} px {px},{py}")
    print("OK: tile maths self-check passed")


if __name__ == "__main__":
    main()
