//! Phase 0 widget entry point: offline tile spike for fr265s.
using Toybox.Application as App;
using Toybox.Position as Pos;

class AmapApp extends App.AppBase {

    function initialize() {
        AppBase.initialize();
    }

    function onStart(state) {
    }

    function onStop(state) {
        // Never leave continuous GPS running after the widget exits.
        if (Pos has :enableLocationEvents) {
            Pos.enableLocationEvents(Pos.LOCATION_DISABLE, null);
        }
    }

    function getInitialView() {
        return [new AmapView(), new AmapBaseDelegate()];
    }
}
