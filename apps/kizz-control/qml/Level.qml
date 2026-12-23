import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// A slider that sends its value at most every 120 ms
RowLayout {
    id: level
    property string label
    property int shown: 0
    property int from: 0
    signal picked(int value)
    spacing: 12
    Layout.fillWidth: true

    onShownChanged: if (!slider.pressed && !send.running) slider.value = shown

    Timer {
        id: send
        interval: 120
        onTriggered: level.picked(Math.round(slider.value))
    }
    Text { text: level.label; color: Theme.text; font.pixelSize: 13; Layout.preferredWidth: 78 }
    Slider {
        id: slider
        Layout.fillWidth: true
        from: level.from
        to: 100
        stepSize: 1
        Accessible.name: level.label
        Component.onCompleted: value = level.shown
        onMoved: if (!send.running) send.start()
        background: Rectangle {
            x: slider.leftPadding
            y: slider.topPadding + (slider.availableHeight - height) / 2
            width: slider.availableWidth
            height: 8
            radius: 4
            color: Theme.button
            Rectangle { width: slider.visualPosition * parent.width; height: parent.height; radius: 4; color: Theme.accent }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: slider.topPadding + (slider.availableHeight - height) / 2
            width: 20
            height: 20
            radius: 10
            color: Theme.text
            border.width: slider.visualFocus ? 3 : 0
            border.color: Theme.accent
        }
    }
    Text {
        text: Math.round(slider.value) + "%"
        color: Theme.muted
        font.pixelSize: 13
        horizontalAlignment: Text.AlignRight
        Layout.preferredWidth: 40
    }
}
