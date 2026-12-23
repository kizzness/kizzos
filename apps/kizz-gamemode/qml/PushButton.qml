import QtQuick
import QtQuick.Controls.Basic

Button {
    id: control
    property bool strong: false
    implicitHeight: 36
    leftPadding: 16
    rightPadding: 16
    opacity: enabled ? 1 : 0.45
    contentItem: Text {
        text: control.text
        color: Theme.text
        font.pixelSize: 13
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 12
        // Soft satin top
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.lighter(control.strong ? Theme.accent : Theme.button, control.hovered ? 1.35 : 1.18) }
            GradientStop { position: 1; color: Qt.darker(control.strong ? Theme.accent : Theme.button, control.down ? 1.25 : 1.0) }
        }
        border.width: control.visualFocus ? 2 : 0
        border.color: Theme.text
    }
}
