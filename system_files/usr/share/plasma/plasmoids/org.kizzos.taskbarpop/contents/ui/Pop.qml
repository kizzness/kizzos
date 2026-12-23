// SPDX-License-Identifier: GPL-2.0-or-later
// Pops one taskbar icon. Lives inside KDE's button, so it goes away together with it
import QtQuick
import org.kde.kirigami as Kirigami

Item {
    id: pop

    required property Item task
    required property Item box  // the button's icon area
    required property Item icon // the icon in it

    readonly property real grow: 1.42
    // "highlighted" is KDE's: pointed at, or its menu is open. The rest is for moving through the panel with the keyboard
    readonly property bool hot: task.highlighted || (task.activeFocus && pop.Window.active)

    property Item target: null
    property real low: 1

    // Drawing the icon larger and shrinking it keeps it sharp. With a number badge KDE draws icon and badge
    // as one picture the size of the area, so then the whole area grows instead
    function begin(): void {
        target = box.active ? box : icon;
        target.transformOrigin = Item.Bottom;
        if (target === icon) {
            icon.anchors.leftMargin = icon.anchors.rightMargin = -box.width * (grow - 1) / 2;
            icon.anchors.topMargin = -box.height * (grow - 1);
        }
        low = target === icon ? 1 / grow : 1;
        target.scale = low;
    }

    function end(): void {
        if (!target) {
            return;
        }
        icon.anchors.leftMargin = icon.anchors.rightMargin = icon.anchors.topMargin = 0;
        target.scale = 1;
        target.transformOrigin = Item.Center;
        target = null;
    }

    onHotChanged: {
        spring.stop();
        if (hot && !target) {
            begin();
        }
        if (!target) {
            return;
        }
        spring.to = hot ? low * grow : low;
        if (!spring.off) {
            spring.start();
        } else if (hot) {
            target.scale = spring.to;
        } else {
            end();
        }
    }

    // KDE rounds icons down to 32 px here
    Component.onCompleted: icon.roundToIconSize = false
    Component.onDestruction: {
        spring.stop();
        if (icon) {
            end();
            icon.roundToIconSize = true;
        }
    }

    Spring {
        id: spring
        target: pop.target
        onFinished: if (!pop.hot) {
            pop.end();
        }
    }
}
