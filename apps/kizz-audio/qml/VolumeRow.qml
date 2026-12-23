import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.AudioBackend

// Name, percentage, mute and slider for one device or app
ColumnLayout {
    id: row
    property string key
    property string label: entry.label ?? ""
    readonly property var entry: Backend.items[key] ?? ({})
    readonly property bool adjustable: (entry.volume ?? -1) >= 0
    readonly property int shown: Math.min(100, Math.max(0, entry.volume ?? 0))
    readonly property string detail: entry.active === false ? "Paused" : entry.count > 1 ? entry.count + " sounds" : ""
    spacing: 2
    Layout.fillWidth: true

    // Leave the slider alone while it's in use, then show what the system really says
    function sync() {
        if (!slider.pressed && !send.running && !settle.running)
            slider.value = shown
    }
    onShownChanged: sync()

    Timer {
        id: send
        interval: 120
        onTriggered: {
            settle.restart()
            Backend.setVolume(row.key, Math.round(slider.value))
        }
    }
    Timer {
        id: settle
        interval: 1500
        onTriggered: row.sync()
    }

    RowLayout {
        spacing: 10
        Layout.fillWidth: true
        Text {
            text: row.label
            textFormat: Text.PlainText
            color: Theme.text
            font.pixelSize: 13
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
        Text {
            visible: text !== ""
            text: row.detail
            color: Theme.muted
            font.pixelSize: 12
        }
        Text {
            text: !row.adjustable ? "" : row.entry.muted ? "Muted" : Math.round(slider.value) + "%"
            color: Theme.muted
            font.pixelSize: 13
            horizontalAlignment: Text.AlignRight
            Layout.preferredWidth: 44
        }
        PushButton {
            enabled: row.adjustable
            text: row.entry.muted ? "Unmute" : "Mute"
            Accessible.name: text + ", " + row.label
            Layout.preferredWidth: 92
            onClicked: Backend.setMuted(row.key, !row.entry.muted)
        }
    }
    Slider {
        id: slider
        Layout.fillWidth: true
        enabled: row.adjustable
        opacity: !enabled ? 0.3 : row.entry.muted ? 0.5 : 1
        from: 0
        to: 100
        stepSize: 1
        Accessible.name: row.label
        Component.onCompleted: value = row.shown
        onMoved: if (!send.running) send.start()
        onPressedChanged: if (!pressed) row.sync()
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
            implicitWidth: 20
            implicitHeight: 20
            radius: 10
            color: Theme.text
            border.width: slider.visualFocus ? 3 : 0
            border.color: Theme.accent
        }
    }
}
