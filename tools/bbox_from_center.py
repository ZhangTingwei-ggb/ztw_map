#!/usr/bin/env python3
"""Compute a city bbox (west,south,east,north) from a centre and radius,
and estimate the number of Web-Mercator tiles at a given zoom.

Usage:
  python tools/bbox_from_center.py --center 23.1291,113.2644 --radius 12 --zoom 16
"""
import argparse
import math

EARTH_KM = 6371.0088


def bbox_from_center(lat: float, lon: float, radius_km: float):
    dlat = radius_km / EARTH_KM * 180.0 / math.pi
    dlon = radius_km / (EARTH_KM * math.cos(math.radians(lat))) * 180.0 / math.pi
    return [round(lon - dlon, 5), round(lat - dlat, 5), round(lon + dlon, 5), round(lat + dlat, 5)]


def tile_count(bbox, zoom: int) -> int:
    def xy(lat, lon):
        n = 2 ** zoom
        x = (lon + 180.0) / 360.0 * n
        y = (1.0 - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat))) / math.pi) / 2.0 * n
        return x, y

    x0, y0 = xy(bbox[3], bbox[0])
    x1, y1 = xy(bbox[1], bbox[2])
    return (int(x1) - int(x0) + 1) * (int(y1) - int(y0) + 1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--center", required=True, help="lat,lon")
    ap.add_argument("--radius", type=float, required=True, help="radius in km")
    ap.add_argument("--zoom", type=int, default=16)
    args = ap.parse_args()
    lat, lon = (float(v) for v in args.center.split(","))
    bbox = bbox_from_center(lat, lon, args.radius)
    count = tile_count(bbox, args.zoom)
    print(f"centre   : {lat}, {lon}")
    print(f"radius   : {args.radius} km")
    print(f"bbox     : {bbox}")
    print(f"z{args.zoom} tiles  : {count}")
    if count > 1200:
        print("WARNING: too many tiles for one zoom level on fr265s (2047 bitmap limit).")


if __name__ == "__main__":
    main()
