import QtQuick
import QtQuick.Controls.Basic

Switch {
    id: control
    padding: 4
    implicitWidth: 54
    implicitHeight: 34
    indicator: Rectangle {
        implicitWidth: 46
        implicitHeight: 26
        x: control.leftPadding
        y: (control.height - height) / 2
        radius: 13
        color: control.checked ? Theme.accent : "#57515a"
        border.width: control.visualFocus ? 2 : 0
        border.color: "#ffffff"
        Rectangle {
            width: 18
            height: 18
            radius: 9
            x: control.checked ? 24 : 4
            y: 4
            color: "#ffffff"
        }
    }
    contentItem: Item {}
}
