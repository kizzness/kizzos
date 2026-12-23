// SPDX-License-Identifier: GPL-2.0-or-later
// The round button on the taskbar
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

MouseArea {
    id: button

    property string picture: ""
    property bool menuOpen: false
    // Height of the taskbar. 0 anywhere else, where the button is a plain icon
    property real barHeight: 0
    property bool wasOpen: false

    signal toggled(bool open)

    readonly property bool big: barHeight > 0

    implicitWidth: Kirigami.Units.iconSizes.large
    implicitHeight: Kirigami.Units.iconSizes.large
    Layout.minimumWidth: big ? Math.round(barHeight * 58 / 60) : -1
    Layout.preferredWidth: big ? Math.round(barHeight * 58 / 60) : -1
    Layout.maximumWidth: big ? Math.round(barHeight * 58 / 60) : -1

    hoverEnabled: true
    // A click outside has closed the menu by the time the button is released, so look when it is pressed
    onPressed: wasOpen = menuOpen
    onClicked: toggled(!wasOpen)

    Accessible.role: Accessible.Button
    Accessible.name: "Start"
    Accessible.onPressAction: toggled(!menuOpen)

    // Plasma marks an open menu with a square behind the button. The ring below does that here
    Binding {
        target: button.parent?.parent?.expandedFeedback ?? null
        property: "visible"
        value: false
        when: button.big
    }

    // Dragging a file over the button opens the menu
    DropArea {
        id: drop
        anchors.fill: parent
        onEntered: drag => {
            if (drag.hasUrls) {
                hold.start();
            }
        }
        onExited: hold.stop()
    }
    Timer {
        id: hold
        interval: 250
        onTriggered: button.toggled(true)
    }

    PopIcon {
        id: disc

        anchors.centerIn: parent
        anchors.verticalCenterOffset: button.big ? -5 : 0
        // The icon's disc is 59 of its 64 units wide
        width: button.big ? Math.round(button.barHeight * 63 / 60) : Math.min(button.width, button.height)
        height: width
        roundToIconSize: false
        source: button.picture
        fallback: "start-here-kde"
        hot: button.containsMouse || drop.containsDrag

        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 59 / 64
            height: width
            radius: width / 2
            color: "transparent"
            border.width: 2
            border.color: Kirigami.Theme.textColor
            visible: button.menuOpen || (button.activeFocus && button.Window.active)
                || ((button.parent?.activeFocus ?? false) && button.Window.active)
        }
    }
}
