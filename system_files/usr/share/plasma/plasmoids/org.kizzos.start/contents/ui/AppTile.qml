// SPDX-License-Identifier: GPL-2.0-or-later
// One pinned app: a big icon with its name below. Lives in a GridView
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.extras as PlasmaExtras

Item {
    id: tile

    required property var model
    required property int index
    readonly property string label: model.display ?? ""

    signal launched()
    signal menuWanted(point at)

    Accessible.role: Accessible.Button
    Accessible.name: label
    Accessible.focusable: true
    Accessible.onPressAction: launched()

    Keys.onReturnPressed: launched()
    Keys.onEnterPressed: launched()
    Keys.onSpacePressed: launched()
    Keys.onMenuPressed: menuWanted(Qt.point(-1, -1))

    PlasmaExtras.Highlight {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.smallSpacing / 2
        visible: tile.activeFocus || mouse.containsMouse
        hovered: true
        pressed: mouse.pressed
        active: tile.activeFocus
    }

    PopIcon {
        id: picture
        anchors.horizontalCenter: parent.horizontalCenter
        y: Kirigami.Units.largeSpacing
        width: Kirigami.Units.iconSizes.large
        height: width
        source: tile.model.decoration
        hot: mouse.containsMouse || tile.activeFocus
    }

    PC3.Label {
        id: name
        anchors {
            left: parent.left
            right: parent.right
            top: picture.bottom
            margins: Kirigami.Units.smallSpacing
        }
        text: tile.label
        textFormat: Text.PlainText
        elide: Text.ElideRight
        maximumLineCount: 1
        horizontalAlignment: Text.AlignHCenter
        Accessible.ignored: true
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: event => {
            if (event.button === Qt.RightButton) {
                tile.menuWanted(Qt.point(event.x, event.y));
            } else {
                tile.launched();
            }
        }
        onPressAndHold: event => tile.menuWanted(Qt.point(event.x, event.y))
    }

    PC3.ToolTip.text: label
    PC3.ToolTip.delay: Kirigami.Units.toolTipDelay
    PC3.ToolTip.visible: name.truncated && mouse.containsMouse
}
