//! Web Mercator helpers. Keep in sync with tools/verify_tile_math.py.
using Toybox.Lang;
using Toybox.Math;

module TileMath {

    const MAX_LAT = 85.05112878;
    const TILE_SIZE = 256;

    //! Absolute pixel X at the given zoom.
    function pixelX(lon as Lang.Numeric, z as Lang.Numeric) as Lang.Numeric {
        var n = Math.pow(2.0, z);
        var px = (lon + 180.0) / 360.0 * n * TILE_SIZE;
        var limit = n * TILE_SIZE - 0.0001;
        if (px > limit) {
            return limit;
        } else if (px < 0.0) {
            return 0.0;
        }
        return px;
    }

    //! Absolute pixel Y at the given zoom.
    function pixelY(lat as Lang.Numeric, z as Lang.Numeric) as Lang.Numeric {
        var clamped = lat;
        if (clamped > MAX_LAT) {
            clamped = MAX_LAT;
        } else if (clamped < -MAX_LAT) {
            clamped = -MAX_LAT;
        }
        var rad = Math.toRadians(clamped);
        var n = Math.pow(2.0, z);
        var y = (1.0 - Math.ln(Math.tan(rad) + 1.0 / Math.cos(rad)) / Math.PI) / 2.0;
        var py = y * n * TILE_SIZE;
        var limit = n * TILE_SIZE - 0.0001;
        if (py > limit) {
            return limit;
        } else if (py < 0.0) {
            return 0.0;
        }
        return py;
    }
}
