// SPDX-License-Identifier: GPL-2.0-or-later
// Draws the big round Start button over KDE's own one, which still gets every click, key and screen reader request
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Item {
    id: button

    required property Item start

    readonly property Item compact: start?.compactRepresentationItem ?? null
    readonly property Item plain: findIcon(compact)
    readonly property real barHeight: start?.parent?.parent?.height ?? 0
    // With a text label or the user's own picture on the button, leave it as KDE made it
    readonly property bool wanted: plain !== null && barHeight > 0 && start.plasmoid.configuration.menuLabel === ""
        && !String(start.plasmoid.icon).startsWith("/")

    function findIcon(item: Item): Item {
        const row = Array.from(item?.children ?? []).find(c => c instanceof RowLayout);
        return Array.from(row?.children ?? []).find(c => c instanceof Kirigami.Icon) ?? null;
    }

    parent: compact
    anchors.fill: parent
    visible: wanted

    Binding {
        id: cell
        target: button.compact?.Layout ?? null
        property: "preferredWidth"
        value: Math.round(button.barHeight * 58 / 60)
        when: button.wanted
    }
    Binding {
        id: hideIcon
        target: button.plain
        property: "opacity"
        value: 0
        when: button.wanted
    }
    // KDE marks an open menu with a square behind the button. The ring below does that here
    Binding {
        id: hideSquare
        target: button.compact?.parent?.parent?.expandedFeedback ?? null
        property: "visible"
        value: false
        when: button.wanted
    }
    Component.onDestruction: {
        cell.when = false;
        hideIcon.when = false;
        hideSquare.when = false;
    }

    Kirigami.Icon {
        id: disc

        readonly property bool hot: button.compact?.containsMouse ?? false

        anchors.centerIn: parent
        anchors.verticalCenterOffset: -5
        // The icon's disc is 59 of its 64 units wide
        width: Math.round(button.barHeight * 63 / 60)
        height: width
        roundToIconSize: false
        source: button.plain?.source ?? ""

        onHotChanged: {
            spring.stop();
            spring.to = hot ? 1.12 : 1;
            if (spring.off) {
                scale = spring.to;
            } else {
                spring.start();
            }
        }

        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 59 / 64
            height: width
            radius: width / 2
            color: "transparent"
            border.width: 2
            border.color: "white"
            visible: (button.start?.expanded ?? false) || ((button.compact?.parent?.activeFocus ?? false) && button.Window.active)
        }
    }

    Spring {
        id: spring
        target: disc
    }
}
