// SPDX-License-Identifier: GPL-2.0-or-later
// One app or file as a line: icon, name and, if there is one, a small second line
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.extras as PlasmaExtras

Item {
    id: row

    required property var model
    required property int index
    readonly property string label: model.display ?? ""
    property string note: ""
    // Marked although the keyboard is somewhere else: the search field while searching
    property bool selected: false

    signal launched()
    signal menuWanted(point at)

    implicitHeight: Kirigami.Units.iconSizes.medium + Kirigami.Units.largeSpacing

    Accessible.role: Accessible.ListItem
    Accessible.name: label
    Accessible.description: note
    Accessible.focusable: true
    Accessible.selected: selected || activeFocus
    Accessible.onPressAction: launched()

    Keys.onReturnPressed: launched()
    Keys.onEnterPressed: launched()
    Keys.onSpacePressed: launched()
    Keys.onMenuPressed: menuWanted(Qt.point(-1, -1))

    PlasmaExtras.Highlight {
        anchors.fill: parent
        visible: row.activeFocus || row.selected || mouse.containsMouse
        hovered: true
        pressed: mouse.pressed
        active: row.activeFocus || row.selected
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: Kirigami.Units.largeSpacing
        anchors.rightMargin: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        PopIcon {
            Layout.preferredWidth: Kirigami.Units.iconSizes.medium
            Layout.preferredHeight: Kirigami.Units.iconSizes.medium
            source: row.model.decoration
            hot: mouse.containsMouse
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            PC3.Label {
                id: name
                Layout.fillWidth: true
                text: row.label
                textFormat: Text.PlainText
                elide: Text.ElideRight
                maximumLineCount: 1
                Accessible.ignored: true
            }
            PC3.Label {
                Layout.fillWidth: true
                visible: row.note !== ""
                text: row.note
                textFormat: Text.PlainText
                font: Kirigami.Theme.smallFont
                opacity: 0.7
                elide: Text.ElideRight
                maximumLineCount: 1
                Accessible.ignored: true
            }
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: event => {
            if (event.button === Qt.RightButton) {
                row.menuWanted(Qt.point(event.x, event.y));
            } else {
                row.launched();
            }
        }
        onPressAndHold: event => row.menuWanted(Qt.point(event.x, event.y))
    }

    PC3.ToolTip.text: label
    PC3.ToolTip.delay: Kirigami.Units.toolTipDelay
    PC3.ToolTip.visible: name.truncated && mouse.containsMouse
}
