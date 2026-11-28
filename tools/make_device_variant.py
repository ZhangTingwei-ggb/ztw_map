#!/usr/bin/env python3
"""Create a Device App variant of the widget project for full button/touch input.

Usage:
  py -3.12 tools/make_device_variant.py --src widget --out build/deviceproj
"""
import argparse
import shutil
import uuid
from pathlib import Path

DEVICE_APP = """//! Device-app variant: full input (UP/DOWN/tap) with no widget restrictions.
using Toybox.Application as App;
using Toybox.Position as Pos;

class AmapDeviceApp extends App.AppBase {

    function initialize() {
        AppBase.initialize();
    }

    function onStop(state) {
        if (Pos has :enableLocationEvents) {
            Pos.enableLocationEvents(Pos.LOCATION_DISABLE, null);
        }
    }

    function getInitialView() {
        var view = new AmapView();
        return [view, new AmapDelegate(view)];
    }
}
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", default="widget")
    ap.add_argument("--out", default="build/deviceproj")
    args = ap.parse_args()

    src = Path(args.src)
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out)

    manifest = out / "manifest.xml"
    text = manifest.read_text(encoding="utf-8-sig")
    import re
    text = re.sub(r'id="[0-9a-fA-F]{32}"', f'id="{uuid.uuid4().hex}"', text, count=1)
    text = text.replace('type="widget"', 'type="watch-app"')
    text = text.replace('entry="AmapApp"', 'entry="AmapDeviceApp"')
    text = text.replace('name="@Strings.AppName"', 'name="@Strings.DeviceAppName"')
    manifest.write_text(text, encoding="utf-8")

    strings = out / "resources" / "strings" / "strings.xml"
    body = strings.read_text(encoding="utf-8-sig")
    if "DeviceAppName" not in body:
        body = body.replace(
            "</strings>",
            '    <string id="DeviceAppName" translatable="false">AMAP MAP</string>\n</strings>',
        )
    strings.write_text(body, encoding="utf-8")

    (out / "source" / "AmapDeviceApp.mc").write_text(DEVICE_APP, encoding="utf-8")
    print(f"device variant written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
