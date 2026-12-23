import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// One look: its picture, name and a few words
AbstractButton {
    id: look
    property string note
    property string preview
    property bool dark: true
    property bool current: false
    Layout.fillWidth: true
    implicitWidth: 180 // fixed for the same reason as in Tick.qml
    padding: 6
    opacity: enabled || current ? 1 : 0.6
    Accessible.role: Accessible.RadioButton
    Accessible.name: text + ", " + note
    Accessible.checked: current
    contentItem: Column {
        spacing: 6
        Rectangle {
            width: parent.width
            height: Math.round(width * 9 / 16)
            radius: 10
            color: look.dark ? "#2b2527" : "#cfe3ee"
            Image {
                anchors.fill: parent
                source: look.preview
                sourceSize.width: 300
                asynchronous: true
                fillMode: Image.PreserveAspectCrop
            }
        }
        Text {
            text: look.current ? look.text + "  \u2713" : look.text
            color: Theme.text
            font.pixelSize: 13
            font.bold: true
            leftPadding: 4
        }
        Text {
            text: look.note
            color: Theme.muted
            font.pixelSize: 12
            leftPadding: 4
            width: parent.width
            wrapMode: Text.WordWrap
        }
    }
    background: Rectangle {
        radius: 14
        color: look.hovered ? Theme.button : "transparent"
        border.width: look.current || look.visualFocus ? 2 : 0
        border.color: look.visualFocus ? Theme.text : Theme.accent
    }
}
