import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// A switch the size of a tile. Shows the real state, not what was clicked
AbstractButton {
    id: tile
    property bool on: false
    property string detail
    Layout.fillWidth: true
    implicitHeight: 64
    Accessible.role: Accessible.CheckBox
    Accessible.name: text + ", " + detail
    Accessible.checked: on
    contentItem: Column {
        leftPadding: 14
        topPadding: 12
        spacing: 3
        Text { text: tile.text; color: Theme.text; font.pixelSize: 14; font.bold: true }
        Text {
            text: tile.detail
            color: tile.on ? Theme.text : Theme.muted
            font.pixelSize: 12
            width: tile.width - 28
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }
    }
    background: Rectangle {
        radius: Theme.corner
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.lighter(tile.on ? Theme.accent : Theme.button, tile.hovered ? 1.35 : 1.18) }
            GradientStop { position: 1; color: Qt.darker(tile.on ? Theme.accent : Theme.button, tile.down ? 1.25 : 1.0) }
        }
        border.width: tile.visualFocus ? 2 : 0
        border.color: Theme.text
    }
}
