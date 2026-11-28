//! Offline map view for fr265s: follows GPS, supports z12/z14/z16.
//!
//! Discipline:
//!   * onUpdate allocates no Dictionary / Array / objects.
//!   * all maths runs in onPosition / recomputeTile and is cached in scalars.
//!   * each bitmap is loaded, drawn, then immediately set to null (<=1 held).
using Toybox.WatchUi as Ui;
using Toybox.Graphics as Gfx;
using Toybox.Lang;
using Toybox.Position as Pos;
using Toybox.System as Sys;
using Toybox.Timer;
using Toybox.Application as App;
using Toybox.Math;

class AmapView extends Ui.View {

    var mZoom as Lang.Number = 14;
    var mLat as Lang.Numeric = 0.0;
    var mLon as Lang.Numeric = 0.0;
    var mTileX as Lang.Number = 0;
    var mTileY as Lang.Number = 0;
    var mPx as Lang.Number = 0;
    var mPy as Lang.Number = 0;
    var mHaveFix as Lang.Boolean = false;
    var mHeading as Lang.Numeric = 0.0;
    var mArrowOuter;
    var mArrowInner;
    var mCacheZ as Lang.Array<Lang.Number>;
    var mCacheX as Lang.Array<Lang.Number>;
    var mCacheY as Lang.Array<Lang.Number>;
    var mCacheBmp;
    var mCacheNext as Lang.Number = 0;

    function initialize() {
        Ui.View.initialize();
        mCacheZ = [0, 0, 0];
        mCacheX = [0, 0, 0];
        mCacheY = [0, 0, 0];
        mCacheBmp = [null, null, null];
        updateArrow();
    }

    //! Build the heading arrow polygons once, off the onUpdate path.
    //! heading is radians, 0 = true north.
    function updateArrow() as Void {
        var settings = Sys.getDeviceSettings();
        var cx = settings.screenWidth / 2;
        var cy = (settings.screenHeight * 62) / 100;
        var s = Math.sin(mHeading);
        var c = Math.cos(mHeading);
        mArrowOuter = [
            [cx + 15 * s, cy - 15 * c],
            [cx - 10 * s + 10 * c, cy + 10 * c + 10 * s],
            [cx - 10 * s - 10 * c, cy + 10 * c - 10 * s]
        ];
        mArrowInner = [
            [cx + 11 * s, cy - 11 * c],
            [cx - 6 * s + 6 * c, cy + 6 * c + 6 * s],
            [cx - 6 * s - 6 * c, cy + 6 * c - 6 * s]
        ];
    }

    function onShow() {
        if (Pos has :enableLocationEvents) {
            Pos.enableLocationEvents(Pos.LOCATION_CONTINUOUS, method(:onPosition));
        }
        Ui.requestUpdate();
    }

    function onHide() {
        if (Pos has :enableLocationEvents) {
            Pos.enableLocationEvents(Pos.LOCATION_DISABLE, null);
        }
        clearCache();
    }

    //! Release at most three cached bitmap references.
    function clearCache() as Void {
        var i = 0;
        while (i < 3) {
            mCacheBmp[i] = null;
            i++;
        }
        mCacheNext = 0;
    }

    //! Recompute tile coordinates for the current zoom and cached position.
    //! Falls back one level when the centre tile is not in the pack.
    function recomputeTile() as Void {
        if (!mHaveFix) {
            return;
        }
        var z = mZoom;
        var fpx = TileMath.pixelX(mLon, z);
        var fpy = TileMath.pixelY(mLat, z);
        var tx = (fpx / TileMath.TILE_SIZE).toNumber();
        var ty = (fpy / TileMath.TILE_SIZE).toNumber();

        if (TileMap.getTileResource(z, tx, ty) == null) {
            var lower = z;
            if (z == 16) {
                lower = 15;
            } else if (z == 15) {
                lower = 14;
            } else if (z == 14) {
                lower = 12;
            }
            if (lower != z) {
                mZoom = lower;
                recomputeTile();
                return;
            }
        }

        mZoom = z;
        mTileX = tx;
        mTileY = ty;
        mPx = (fpx - tx * TileMath.TILE_SIZE).toNumber();
        mPy = (fpy - ty * TileMath.TILE_SIZE).toNumber();
    }

    //! GPS callback: the only place where position maths happens.
    function onPosition(info as Pos.Info) as Void {
        var loc = info.position;
        if (loc == null) {
            return;
        }
        var deg = loc.toDegrees();
        mLat = deg[0];
        mLon = deg[1];

        var oldHeading = mHeading;
        if (info has :heading && info.heading != null) {
            var diff = info.heading - mHeading;
            while (diff > Math.PI) {
                diff -= 2 * Math.PI;
            }
            while (diff < -Math.PI) {
                diff += 2 * Math.PI;
            }
            mHeading = mHeading + 0.25 * diff;
        }
        if (mHeading != oldHeading) {
            updateArrow();
        }

        if (!mHaveFix) {
            mHaveFix = true;
            recomputeTile();
            Ui.requestUpdate();
            return;
        }

        // Only redraw when the rendered tile or the in-tile position changed.
        var oldX = mTileX;
        var oldY = mTileY;
        var oldPx = mPx;
        var oldPy = mPy;
        var oldZoom = mZoom;
        recomputeTile();
        if (mTileX != oldX || mTileY != oldY || mPx != oldPx ||
            mPy != oldPy || mZoom != oldZoom || mHeading != oldHeading) {
            Ui.requestUpdate();
        }
    }

    //! Called by the input delegate. Kept off the onUpdate path.
    function changeZoom(delta as Lang.Number) as Void {
        var z = mZoom;
        if (delta > 0) {
            if (z == 12) {
                z = 14;
            } else if (z == 14 || z == 15) {
                z = z + 1;
            }
        } else {
            if (z == 16 || z == 15) {
                z = z - 1;
            } else if (z == 14) {
                z = 12;
            }
        }
        if (z == mZoom) {
            return;
        }
        mZoom = z;
        clearCache();
        recomputeTile();
        Ui.requestUpdate();
    }

    //! Load -> draw -> release. At most one reference is held here.
    function drawOneTile(dc as Gfx.Dc, z as Lang.Number, x as Lang.Number,
        y as Lang.Number, dx as Lang.Number, dy as Lang.Number) as Lang.Boolean {
        var slot = -1;
        var i = 0;
        while (i < 3) {
            if (mCacheBmp[i] != null && mCacheZ[i] == z &&
                mCacheX[i] == x && mCacheY[i] == y) {
                slot = i;
            }
            i++;
        }

        var bmp = null;
        if (slot >= 0) {
            bmp = mCacheBmp[slot];
        } else {
            var res = TileMap.getTileResource(z, x, y);
            if (res != null) {
                try {
                    bmp = App.loadResource(res) as Gfx.BitmapReference;
                } catch (ex instanceof Lang.Exception) {
                    Sys.println("AMAP: tile load failed");
                }
                if (bmp != null) {
                    var s = mCacheNext;
                    mCacheBmp[s] = null;
                    mCacheZ[s] = z;
                    mCacheX[s] = x;
                    mCacheY[s] = y;
                    mCacheBmp[s] = bmp;
                    mCacheNext = (s + 1) % 3;
                }
            }
        }

        if (bmp != null) {
            dc.drawBitmap(dx, dy, bmp);
            return true;
        }
        return false;
    }

    function onUpdate(dc as Gfx.Dc) as Void {
        dc.setColor(Gfx.COLOR_WHITE, Gfx.COLOR_BLACK);
        dc.clear();

        if (!mHaveFix) {
            dc.setColor(Gfx.COLOR_LT_GRAY, Gfx.COLOR_TRANSPARENT);
            dc.drawText(dc.getWidth() / 2, dc.getHeight() / 2 - 20,
                Gfx.FONT_SMALL, "Waiting for GPS", Gfx.TEXT_JUSTIFY_CENTER);
            return;
        }

        var w = dc.getWidth();
        var h = dc.getHeight();
        var centreX = w / 2;
        var centreY = (h * 62) / 100;
        var size = TileMath.TILE_SIZE;

        // The 360x360 window centred on (mPx,mPy) spans up to 3 tiles per axis.
        var x0 = mTileX;
        var x1 = mTileX;
        var y0 = mTileY;
        var y1 = mTileY;
        if (mPx < centreX) {
            x0 = mTileX - 1;
        }
        if (mPx + centreX >= size) {
            x1 = mTileX + 1;
        }
        if (mPy < centreY) {
            y0 = mTileY - 1;
        }
        if (mPy + centreY >= size) {
            y1 = mTileY + 1;
        }

        // Draw tiles behind the marker first, ahead last: the three-slot
        // cache then keeps the tiles we are about to move into.
        var xStep = 1;
        var yStep = -1;
        var hs = Math.sin(mHeading);
        var hc = Math.cos(mHeading);
        if (hs < -0.3) {
            xStep = -1;
        }
        if (hc < -0.3) {
            yStep = 1;
        }

        var drawn = false;
        var tx = x0;
        if (xStep < 0) {
            tx = x1;
        }
        var tyStart = y0;
        if (yStep < 0) {
            tyStart = y1;
        }
        while ((xStep > 0 && tx <= x1) || (xStep < 0 && tx >= x0)) {
            var ty = tyStart;
            while ((yStep > 0 && ty <= y1) || (yStep < 0 && ty >= y0)) {
                var dx = centreX - mPx + (tx - mTileX) * size;
                var dy = centreY - mPy + (ty - mTileY) * size;
                if (drawOneTile(dc, mZoom, tx, ty, dx, dy)) {
                    drawn = true;
                }
                ty += yStep;
            }
            tx += xStep;
        }

        if (!drawn) {
            dc.setColor(Gfx.COLOR_LT_GRAY, Gfx.COLOR_TRANSPARENT);
            dc.drawText(centreX, centreY, Gfx.FONT_SMALL, "No tile in pack",
                Gfx.TEXT_JUSTIFY_CENTER);
        }

        // Heading arrow at screen centre (white outline + red body).
        dc.setColor(Gfx.COLOR_WHITE, Gfx.COLOR_TRANSPARENT);
        dc.fillPolygon(mArrowOuter);
        dc.setColor(Gfx.COLOR_RED, Gfx.COLOR_TRANSPARENT);
        dc.fillPolygon(mArrowInner);
    }
}
