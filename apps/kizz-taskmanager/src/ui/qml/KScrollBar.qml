import QtQuick
import QtQuick.Controls.Basic

ScrollBar {
    id: control
    policy: size < 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
    padding: 2
    contentItem: Rectangle {
        implicitWidth: 6
        implicitHeight: 6
        radius: 3
        color: control.pressed ? "#90ffffff" : control.hovered ? "#70ffffff" : "#45ffffff"
    }
    background: Item {}
}
