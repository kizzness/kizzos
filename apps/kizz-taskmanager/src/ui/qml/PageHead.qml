import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: head
    property string title
    property string text
    Layout.fillWidth: true
    spacing: 4
    Text {
        Layout.fillWidth: true
        text: head.title
        color: Theme.text
        font.pixelSize: 21
        font.weight: Font.DemiBold
        wrapMode: Text.Wrap
        Accessible.role: Accessible.Heading
        Accessible.name: text
    }
    Text {
        Layout.fillWidth: true
        Layout.maximumWidth: 640
        text: head.text
        color: Theme.muted
        font.pixelSize: 14
        wrapMode: Text.Wrap
        Accessible.role: Accessible.StaticText
        Accessible.name: text
    }
}
