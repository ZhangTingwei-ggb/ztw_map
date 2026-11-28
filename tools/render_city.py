#!/usr/bin/env python3
"""Phase 1 data pipeline: OSM .osm.pbf -> CIQ drawable tiles.

Reads config.json (city, PBF path, zoom layers, palette), extracts OSM ways
near the configured area with pyosmium, rasterises one indexed-PNG tile per
 Web-Mercator tile, then writes:

  * widget/resources/drawables/tile_<z>_<x>_<y>.png
  * widget/resources/resources.xml
  * widget/source/generated/TileMap.mc   (if/else-if chain, no Dictionary)

Run with the project venv:
  .venv\\Scripts\\python.exe tools/render_city.py
"""

import argparse
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import osmium
from PIL import Image, ImageDraw

TILE = 256
MAX_LAT = 85.05112878

STYLE_ORDER = {
    "water": 0,
    "green": 1,
    "green2": 2,
    "building": 3,
    "waterline": 4,
    "rail": 5,
    "minor": 6,
    "minor2": 7,
    "major": 8,
    "motorway": 9,
}


def merc(lon: float, lat: float, z: int):
    """Absolute Web-Mercator pixel coordinates at zoom z."""
    n = 2.0 ** z
    px = (lon + 180.0) / 360.0 * n * TILE
    clamped = max(-MAX_LAT, min(MAX_LAT, lat))
    rad = math.radians(clamped)
    py = (
        (1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi)
        / 2.0
        * n
        * TILE
    )
    return px, py


def tile_range(bbox, z):
    west, south, east, north = bbox
    x0, y0 = merc(west, north, z)
    x1, y1 = merc(east, south, z)
    return (
        int(x0 // TILE),
        int(x1 // TILE),
        int(y0 // TILE),
        int(y1 // TILE),
    )


def classify(tags):
    highway = tags.get("highway")
    waterway = tags.get("waterway")
    # Rivers, streams and canals are mapped as LINE features in OSM.
    # Ignoring them is what made the Pearl River tributaries disappear.
    if waterway in ("river", "stream", "canal", "ditch", "drain", "dock"):
        return "waterline"
    if (
        tags.get("natural") == "water"
        or waterway == "riverbank"
        or tags.get("landuse") == "reservoir"
        or "water" in tags
    ):
        return "water"
    if tags.get("natural") in ("wood", "scrub") or tags.get("landuse") in (
        "forest",
        "meadow",
    ):
        return "green2"
    if (
        tags.get("leisure") in ("park", "garden")
        or tags.get("landuse") in ("grass", "recreation_ground")
    ):
        return "green"
    if "building" in tags:
        return "building"
    if highway in ("motorway", "motorway_link", "trunk", "trunk_link"):
        return "motorway"
    if highway in ("primary", "secondary", "primary_link", "secondary_link"):
        return "major"
    if highway in ("service", "pedestrian", "footway", "path", "cycleway", "steps"):
        return "minor2"
    if highway in (
        "tertiary",
        "residential",
        "unclassified",
        "living_street",
        "tertiary_link",
        "road",
    ):
        return "minor"
    if tags.get("railway") in ("rail", "light_rail", "subway", "tram"):
        return "rail"
    return None


class Collector(osmium.SimpleHandler):
    """Keep only nodes in the union bbox and ways with a renderable style."""

    def __init__(self, bbox):
        super().__init__()
        self.west, self.south, self.east, self.north = bbox
        self.nodes = {}
        self.ways = []

    def node(self, obj):
        if not obj.location.valid():
            return
        lon, lat = obj.location.lon, obj.location.lat
        if self.west <= lon <= self.east and self.south <= lat <= self.north:
            self.nodes[obj.id] = (lon, lat)

    def way(self, obj):
        style = classify(dict(obj.tags))
        if style is None:
            return
        coords = []
        for ref in obj.nodes:
            point = self.nodes.get(ref.ref)
            if point is not None:
                coords.append(point)
        if len(coords) < 2:
            return
        lons = [c[0] for c in coords]
        lats = [c[1] for c in coords]
        if (
            max(lons) < self.west
            or min(lons) > self.east
            or max(lats) < self.south
            or min(lats) > self.north
        ):
            return
        self.ways.append((coords, style))


def line_width(style: str, z: int) -> int:
    if style == "motorway":
        return {12: 2, 14: 2, 15: 3, 16: 4}.get(z, 3)
    if style == "major":
        return {12: 1, 14: 2, 15: 2, 16: 3}.get(z, 2)
    if style == "minor":
        return {12: 1, 14: 1, 15: 2, 16: 2}.get(z, 1)
    if style == "minor2":
        return {12: 1, 14: 1, 15: 1, 16: 2}.get(z, 1)
    if style == "waterline":
        return {12: 1, 14: 2, 15: 2, 16: 3}.get(z, 2)
    return 1


def make_palette_image(hex_colors):
    img = Image.new("P", (1, 1))
    flat = []
    for value in hex_colors:
        flat.extend(
            (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))
        )
    flat.extend([0, 0, 0] * (256 - len(hex_colors)))
    img.putpalette(flat)
    return img


def rgb_colors(hex_colors):
    return [
        (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)) for v in hex_colors
    ]


def render_layer(layer, ways, colors, palette_img, attribution, draw_dir):
    z = layer["zoom"]
    bbox = layer["bbox"]
    x_start, x_stop, y_start, y_stop = tile_range(bbox, z)

    # Bucket each way into the tiles it touches, so every tile only draws
    # its own geometry instead of scanning all ways.
    buckets = defaultdict(list)
    for coords, style in ways:
        pts = [merc(lon, lat, z) for lon, lat in coords]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        tx0 = max(x_start, int(min(xs) // TILE))
        tx1 = min(x_stop, int(max(xs) // TILE))
        ty0 = max(y_start, int(min(ys) // TILE))
        ty1 = min(y_stop, int(max(ys) // TILE))
        if tx0 > tx1 or ty0 > ty1:
            continue
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                buckets[(tx, ty)].append((pts, style))

    style_color = {
        "water": colors[1],
        "waterline": colors[2],
        "green": colors[3],
        "green2": colors[4],
        "building": colors[5],
        "minor": colors[7],
        "minor2": colors[8],
        "major": colors[9],
        "motorway": colors[10],
        "rail": colors[11],
    }

    written = []
    for index, ((tx, ty), items) in enumerate(sorted(buckets.items())):
        img = Image.new("RGB", (TILE, TILE), colors[0])
        draw = ImageDraw.Draw(img)
        for pts, style in sorted(items, key=lambda pair: STYLE_ORDER[pair[1]]):
            pixel_pts = [
                (int(px - tx * TILE), int(py - ty * TILE)) for px, py in pts
            ]
            color = style_color[style]
            if style in ("water", "green", "green2", "building") and len(pixel_pts) >= 3:
                draw.polygon(pixel_pts, fill=color)
            else:
                draw.line(
                    pixel_pts,
                    fill=color,
                    width=line_width(style, z),
                    joint="curve",
                )
        if attribution:
            text_x = TILE - 2 - draw.textlength(attribution)
            draw.text((text_x, TILE - 12), attribution, fill=colors[12])
        quantized = img.quantize(palette=palette_img, dither=Image.Dither.NONE)
        name = f"tile_{z}_{tx}_{ty}.png"
        quantized.save(draw_dir / name, optimize=True)
        written.append((z, tx, ty))
        if (index + 1) % 100 == 0:
            print(f"  z{z}: {index + 1}/{len(buckets)} tiles", flush=True)
    return written


def write_resources(root, layers):
    by_z = defaultdict(lambda: defaultdict(list))
    for z, tx, ty in layers:
        by_z[z][tx].append(ty)

    # Launcher icon uses the synthetic palette; keep it as generated.
    palette = CONFIG["palette"]
    lines = [
        '<?xml version="1.0"?>',
        '<resources xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
        '    xsi:noNamespaceSchemaLocation="http://developer.garmin.com/downloads/connect-iq/resources.xsd">',
        '    <bitmap id="LauncherIcon" filename="drawables/launcher_icon.png"',
        '        automaticPalette="false">',
        '        <palette disableTransparency="true">',
    ]
    for color in ("F2EFE8", "FFFFFF", "FFC866", "A8D5A0", "8AC8E8", "444444", "E06666", "6688CC"):
        lines.append(f"            <color>{color}</color>")
    lines.extend(["        </palette>", "    </bitmap>"])
    for z, tx, ty in layers:
        rid = f"tile_{z}_{tx}_{ty}"
        lines.extend(
            [
                f'    <bitmap id="{rid}" filename="drawables/{rid}.png"',
                '        packingFormat="png" compress="true" automaticPalette="false">',
                '        <palette disableTransparency="true">',
            ]
        )
        for color in palette:
            lines.append(f"            <color>{color}</color>")
        lines.extend(["        </palette>", "    </bitmap>"])
    lines.append("</resources>")
    (root / "resources" / "resources.xml").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    mc = [
        "// GENERATED by tools/render_city.py -- do not edit by hand.",
        "using Toybox.Lang;",
        "module TileMap {",
        "    function getTileResource(z as Lang.Number, x as Lang.Number,",
        "        y as Lang.Number) as Lang.ResourceId or Null {",
    ]
    first_z = True
    for z in sorted(by_z):
        mc.append(f"        {'if' if first_z else 'else if'} (z == {z}) {{")
        first_z = False
        first_x = True
        for tx in sorted(by_z[z]):
            mc.append(f"            {'if' if first_x else 'else if'} (x == {tx}) {{")
            first_x = False
            for index, ty in enumerate(sorted(by_z[z][tx])):
                word = "if" if index == 0 else "else if"
                mc.append(f"                {word} (y == {ty}) {{")
                mc.append(f"                    return Rez.Drawables.tile_{z}_{tx}_{ty};")
                mc.append("                }")
            mc.append("            }")
        mc.append("        }")
    mc.extend(["        return null;", "    }", "}"])
    gen = root / "source" / "generated"
    gen.mkdir(parents=True, exist_ok=True)
    (gen / "TileMap.mc").write_text("\n".join(mc) + "\n", encoding="utf-8")

    strings = root / "resources" / "strings" / "strings.xml"
    strings.parent.mkdir(parents=True, exist_ok=True)
    attr = CONFIG.get("attribution", "© OpenStreetMap contributors")
    strings.write_text(
        '<?xml version="1.0"?>\n<strings>\n'
        '    <string id="AppName" translatable="false">AMAP</string>\n'
        f'    <string id="Attribution" translatable="false">{attr}</string>\n'
        "</strings>\n",
        encoding="utf-8",
    )


CONFIG = {}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--project", default="widget")
    parser.add_argument("--limit", type=int, default=0, help="debug: max tiles per layer")
    args = parser.parse_args()

    global CONFIG
    CONFIG = json.loads(Path(args.config).read_text(encoding="utf-8"))
    root = Path(args.project)
    pbf = Path(CONFIG["pbf"])

    union_bbox = [
        min(layer["bbox"][0] for layer in CONFIG["zoom_layers"]),
        min(layer["bbox"][1] for layer in CONFIG["zoom_layers"]),
        max(layer["bbox"][2] for layer in CONFIG["zoom_layers"]),
        max(layer["bbox"][3] for layer in CONFIG["zoom_layers"]),
    ]
    print(f"city: {CONFIG['city']}, pbf: {pbf} ({pbf.stat().st_size / 1e6:.1f} MB)")
    print(f"union bbox: {union_bbox}")

    started = time.time()
    collector = Collector(union_bbox)
    collector.apply_file(str(pbf), locations=True)
    print(
        f"extracted {len(collector.nodes)} nodes, {len(collector.ways)} ways "
        f"in {time.time() - started:.1f}s"
    )

    colors = rgb_colors(CONFIG["palette"])
    palette_img = make_palette_image(CONFIG["palette"])
    draw_dir = root / "resources" / "drawables"
    draw_dir.mkdir(parents=True, exist_ok=True)
    for old in draw_dir.glob("tile_*.png"):
        old.unlink()

    all_tiles = []
    for layer in CONFIG["zoom_layers"]:
        layer_started = time.time()
        z = layer["zoom"]
        x0, x1, y0, y1 = tile_range(layer["bbox"], z)
        print(f"z{z}: x {x0}..{x1}, y {y0}..{y1}, bbox {layer['bbox']}")
        tiles = render_layer(
            layer,
            collector.ways,
            colors,
            palette_img,
            CONFIG.get("attribution", ""),
            draw_dir,
        )
        if args.limit:
            tiles = tiles[: args.limit]
        print(f"z{z}: {len(tiles)} tiles in {time.time() - layer_started:.1f}s")
        all_tiles.extend(tiles)

    write_resources(root, all_tiles)
    total_bytes = sum((draw_dir / f"tile_{z}_{tx}_{ty}.png").stat().st_size for z, tx, ty in all_tiles)
    print(f"TOTAL: {len(all_tiles)} tiles, {total_bytes / 1e6:.2f} MB PNG")
    print(f"elapsed: {time.time() - started:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
