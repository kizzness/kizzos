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
        color: control.strong ? Theme.accentText : Theme.text
        font.pixelSize: 13
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 12
        // Soft satin top
        gradient: Gradient {
            GradientStop { position: 0; color: control.strong ? Qt.lighter(Theme.accent, control.hovered ? 1.1 : 1.0) : Qt.lighter(Theme.button, control.hovered ? 1.25 : 1.18) }
            GradientStop { position: 1; color: control.strong ? Qt.darker(Theme.accent, control.down ? 1.45 : 1.2) : Qt.darker(Theme.button, control.down ? 1.25 : 1.0) }
        }
        // The thin line keeps a light button visible on a light card
        border.width: control.visualFocus ? 2 : control.strong ? 0 : 1
        border.color: control.visualFocus ? Theme.text : Qt.alpha(Theme.text, 0.2)
    }
}
