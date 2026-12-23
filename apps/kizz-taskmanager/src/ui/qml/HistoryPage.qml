import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.Backend

ColumnLayout {
    id: page
    property int picked: 59
    readonly property var minutes: Backend.history
    readonly property var chosen: minutes[picked]
    spacing: 0

    PageHead {
        Layout.margins: 22
        Layout.bottomMargin: 14
        title: "The last hour"
        text: "Each bar is one minute of memory use. Pick one to see what happened. Red minutes were probably slow. This is only kept while the window is open, and never saved."
    }

    Item {
        id: chart
        Layout.fillWidth: true
        Layout.leftMargin: 22
        Layout.rightMargin: 22
        Layout.preferredHeight: 190
        activeFocusOnTab: true
        Accessible.role: Accessible.Slider
        Accessible.name: page.chosen.time + ". " + page.chosen.text
        Accessible.focusable: true
        Keys.onLeftPressed: page.picked = Math.max(0, page.picked - 1)
        Keys.onRightPressed: page.picked = Math.min(59, page.picked + 1)

        Rectangle {
            anchors.fill: parent
            anchors.margins: -6
            visible: chart.activeFocus
            color: "transparent"
            radius: 10
            border.width: 2
            border.color: Theme.text
        }
        Repeater {
            model: [0, 0.5, 1]
            Rectangle {
                required property real modelData
                y: Math.round((chart.height - 1) * (1 - modelData))
                width: chart.width - 40
                height: 1
                color: Theme.line
                Text {
                    x: parent.width + 6
                    y: modelData === 1 ? -2 : modelData === 0 ? -height + 2 : -height / 2
                    text: Math.round(parent.modelData * 100) + "%"
                    color: Theme.muted
                    font.pixelSize: 12
                }
            }
        }
        Row {
            id: bars
            width: chart.width - 40
            height: chart.height
            Repeater {
                model: 60
                Item {
                    id: slot
                    required property int index
                    readonly property var info: page.minutes[index]
                    width: bars.width / 60
                    height: bars.height
                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: Math.max(3, parent.width - 3)
                        height: slot.info.seen ? Math.max(3, parent.height * slot.info.mem) : 3
                        radius: 3
                        color: !slot.info.seen ? Theme.empty : slot.info.slow ? Theme.accent : Theme.quiet
                        border.width: page.picked === slot.index ? 2 : 0
                        border.color: Theme.text
                    }
                    TapHandler { onTapped: page.picked = slot.index }
                }
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: 22
        Layout.rightMargin: 62
        Layout.topMargin: 6
        Text { text: page.minutes[0].time; color: Theme.muted; font.pixelSize: 12 }
        Item { Layout.fillWidth: true }
        Text { text: page.minutes[30].time; color: Theme.muted; font.pixelSize: 12 }
        Item { Layout.fillWidth: true }
        Text { text: "Now"; color: Theme.muted; font.pixelSize: 12 }
    }
    Text {
        Layout.fillWidth: true
        Layout.margins: 22
        Layout.topMargin: 16
        text: page.chosen.time + ": " + page.chosen.text
        color: Theme.text
        font.pixelSize: 15
        wrapMode: Text.Wrap
    }
    Item { Layout.fillHeight: true }
}
