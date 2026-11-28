//! Input: UP zooms in, DOWN zooms out. Nothing else is drawn on screen.
using Toybox.WatchUi as Ui;
using Toybox.Lang;

class AmapDelegate extends Ui.BehaviorDelegate {

    var mView as AmapView;

    function initialize(view as AmapView) {
        Ui.BehaviorDelegate.initialize();
        mView = view;
    }

    function onKey(keyEvent as Ui.KeyEvent) as Lang.Boolean {
        var key = keyEvent.getKey();
        if (key == Ui.KEY_UP) {
            mView.changeZoom(1);
            return true;
        } else if (key == Ui.KEY_DOWN) {
            mView.changeZoom(-1);
            return true;
        }
        return false;
    }

    function onBack() as Lang.Boolean {
        Ui.popView(Ui.SLIDE_IMMEDIATE);
        return true;
    }
}
