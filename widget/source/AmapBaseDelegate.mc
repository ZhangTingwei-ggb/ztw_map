//! Widget base view delegate: START/tap pushes an interactive child view.
using Toybox.WatchUi as Ui;
using Toybox.Lang;

class AmapBaseDelegate extends Ui.BehaviorDelegate {

    function initialize() {
        Ui.BehaviorDelegate.initialize();
    }

    function onSelect() as Lang.Boolean {
        var next = new AmapView();
        Ui.pushView(next, new AmapDelegate(next), Ui.SLIDE_IMMEDIATE);
        return true;
    }
}
