import QtQuick
import QtQuick.Controls.Basic

Button {
    id: control
    property bool main: false

    implicitHeight: 38
    leftPadding: 16
    rightPadding: 16
    font.pixelSize: 14
    font.weight: main ? Font.DemiBold : Font.Normal
    opacity: enabled ? 1 : 0.45
    Accessible.name: text

    contentItem: Text {
        text: control.text
        font: control.font
        color: control.main ? Theme.accentText : Theme.text
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        readonly property color base: control.main ? (control.hovered ? Theme.accentHover : Theme.accent)
                                                   : (control.hovered ? Theme.buttonHover : Theme.button)
        radius: Theme.radius
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.text : Theme.edge
        // Satin: a quiet fade, no shine. The accent only gets darker, so white text on it can be read
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.lighter(control.background.base, control.down || control.main ? 1.0 : 1.12) }
            GradientStop { position: 1; color: Qt.darker(control.background.base, control.down ? 1.3 : control.main ? 1.15 : 1.0) }
        }
    }
}
