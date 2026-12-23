// A thin red line around every pinned window. Four narrow strips instead of one big see-through
// window, so there is almost nothing to draw, and clicks go straight through them.
import QtQuick
import QtQuick.Window as QuickWindow
import org.kde.kwin

Item {
    Instantiator {
        model: WindowModel {}

        delegate: Instantiator {
            id: pin
            required property QtObject window
            readonly property bool here: window !== null
                && (window.onAllDesktops || window.desktops.indexOf(Workspace.currentDesktop) >= 0)
            readonly property bool shown: here && window.keepAbove && window.normalWindow
                && !window.minimized && !window.fullScreen && !window.hidden && !window.deleted
            readonly property rect box: window ? window.frameGeometry : Qt.rect(0, 0, 0, 0)

            active: shown
            model: 4 // top, bottom, left, right

            delegate: QuickWindow.Window {
                required property int index
                readonly property int line: 2

                flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint | Qt.WindowTransparentForInput
                color: "#d02031"
                visible: true
                x: index === 3 ? pin.box.x + pin.box.width - line : pin.box.x
                y: index === 1 ? pin.box.y + pin.box.height - line : pin.box.y
                width: index < 2 ? Math.max(1, pin.box.width) : line
                height: index < 2 ? line : Math.max(1, pin.box.height)
            }
        }
    }
}
