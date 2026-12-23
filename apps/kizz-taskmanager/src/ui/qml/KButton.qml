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
        color: "#ffffff"
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        readonly property color base: control.main ? (control.hovered ? Theme.accentHover : Theme.accent)
                                                   : (control.hovered ? Theme.buttonHover : Theme.button)
        radius: Theme.radius
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? "#ffffff" : "#26ffffff"
        // Satin: a quiet fade, no shine.
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.lighter(control.background.base, control.down ? 1.0 : 1.12) }
            GradientStop { position: 1; color: control.down ? Qt.darker(control.background.base, 1.15) : control.background.base }
        }
    }
}
