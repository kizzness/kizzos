import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card
    property string title
    default property alias content: column.data
    Layout.fillWidth: true
    implicitHeight: column.implicitHeight + 28
    radius: Theme.corner
    color: Theme.panel

    ColumnLayout {
        id: column
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
        spacing: 10
        Text {
            text: card.title
            visible: text.length > 0
            color: Theme.text
            font.pixelSize: 15
            font.bold: true
        }
    }
}
