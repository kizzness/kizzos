import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// One device in a list. Shows the real state, not what was clicked
AbstractButton {
    id: choice
    property bool on: false
    Layout.fillWidth: true
    implicitHeight: 40
    Accessible.role: Accessible.RadioButton
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: on
    contentItem: Item {
        Rectangle {
            id: ring
            anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
            width: 18
            height: 18
            radius: 9
            color: choice.on ? Theme.accent : Theme.panel
            border.width: choice.on ? 0 : 2
            border.color: Theme.muted
            Rectangle { anchors.centerIn: parent; visible: choice.on; width: 8; height: 8; radius: 4; color: Theme.accentText }
        }
        Text {
            anchors { left: ring.right; leftMargin: 10; right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            text: choice.text
            textFormat: Text.PlainText
            color: Theme.text
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }
    background: Rectangle {
        radius: 12
        color: choice.on || choice.hovered ? Theme.button : Theme.panel
        border.width: choice.visualFocus ? 2 : 0
        border.color: Theme.text
    }
}
