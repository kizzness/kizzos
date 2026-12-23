import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

CheckBox {
    id: box
    property string detail
    Accessible.name: text + ", " + detail
    Layout.fillWidth: true
    // Fixed, because the text is as wide as the box. While hidden no layout sets a width, and then
    // the box would take its width from the text, the text from the box, and both would grow forever
    implicitWidth: 300
    opacity: enabled ? 1 : 0.5
    indicator: Rectangle {
        x: 0
        y: (box.height - height) / 2
        width: 22
        height: 22
        radius: 7
        color: box.checked ? Theme.accent : Theme.button
        border.width: box.visualFocus ? 2 : 0
        border.color: Theme.text
        Text { anchors.centerIn: parent; visible: box.checked; text: "\u2713"; color: Theme.accentText; font.pixelSize: 14 }
    }
    contentItem: Column {
        leftPadding: 32
        Text { text: box.text; color: Theme.text; font.pixelSize: 13 }
        Text { text: box.detail; color: Theme.muted; font.pixelSize: 12; width: box.availableWidth - 32; wrapMode: Text.WordWrap }
    }
}
