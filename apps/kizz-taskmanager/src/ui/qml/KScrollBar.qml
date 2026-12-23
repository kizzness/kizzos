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
        color: Theme.fade(Theme.text, control.pressed ? 0.56 : control.hovered ? 0.44 : 0.27)
    }
    background: Item {}
}
