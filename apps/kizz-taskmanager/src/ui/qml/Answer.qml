import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: item
    property string question
    property string answer
    Layout.fillWidth: true
    Layout.topMargin: 10
    spacing: 1
    Accessible.role: Accessible.StaticText
    Accessible.name: question + " " + answer
    Text {
        Layout.fillWidth: true
        text: item.question
        color: Theme.muted
        font.pixelSize: 13
        font.weight: Font.DemiBold
    }
    Text {
        Layout.fillWidth: true
        text: item.answer
        color: Theme.text
        font.pixelSize: 14
        wrapMode: Text.Wrap
    }
}
