import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.Backend

Rectangle {
    id: row
    required property string key
    required property string app
    required property bool isApp
    required property string name
    required property string sub
    required property string iconName
    required property string cpu
    required property string mem
    required property string gpu
    required property string disk
    required property bool cpuHeavy
    required property bool memHeavy
    required property bool gpuHeavy
    required property bool expanded
    required property bool leftover
    required property string spoken
    property var columns
    property bool focusShown: false
    signal clicked()
    readonly property bool picked: isApp && Backend.selected === key

    height: isApp ? 46 : 28
    radius: isApp ? Theme.radius - 4 : 8
    color: picked ? Theme.picked : hover.hovered ? Theme.hover : "transparent"
    border.width: picked ? (focusShown ? 2 : 1) : 0
    border.color: focusShown ? "#ffffff" : "#26ffffff"

    Accessible.role: Accessible.ListItem
    Accessible.name: spoken
    Accessible.selected: picked
    Accessible.onPressAction: Backend.select(app)

    HoverHandler { id: hover }
    TapHandler {
        onTapped: { Backend.select(row.app); row.clicked() }
        onDoubleTapped: if (row.isApp) Backend.toggle(row.key)
    }

    RowLayout {
        anchors.fill: parent
        anchors.rightMargin: 10
        spacing: 0

        Item {
            Layout.preferredWidth: 26
            Layout.fillHeight: true
            visible: row.isApp
            Text {
                anchors.centerIn: parent
                text: "\u203a"
                rotation: row.expanded ? 90 : 0
                color: Theme.muted
                font.pixelSize: 18
            }
            TapHandler { onTapped: Backend.toggle(row.key); gesturePolicy: TapHandler.ReleaseWithinBounds }
            Accessible.role: Accessible.Button
            Accessible.name: (row.expanded ? "Hide parts of " : "Show parts of ") + row.name
            Accessible.onPressAction: Backend.toggle(row.key)
        }
        AppIcon {
            visible: row.isApp
            iconName: row.iconName
            appName: row.name
            Layout.preferredWidth: 30
            Layout.preferredHeight: 30
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.leftMargin: row.isApp ? 9 : 65
            spacing: 0
            Text {
                Layout.fillWidth: true
                text: row.name + (row.leftover ? ", left over" : "")
                color: row.isApp || row.leftover ? Theme.text : Theme.muted
                font.pixelSize: row.isApp ? 14 : 13
                elide: Text.ElideRight
            }
            Text {
                Layout.fillWidth: true
                visible: row.isApp
                text: row.sub
                color: Theme.muted
                font.pixelSize: 12
                elide: Text.ElideRight
            }
        }
        Repeater {
            model: row.columns
            Text {
                required property var modelData
                readonly property bool heavy: modelData.key === "cpu" ? row.cpuHeavy : modelData.key === "mem" ? row.memHeavy
                                            : modelData.key === "gpu" ? row.gpuHeavy : false
                Layout.preferredWidth: modelData.width
                text: row[modelData.key]
                color: heavy ? Theme.accentText : row.isApp ? Theme.text : Theme.muted
                font.pixelSize: row.isApp ? 14 : 13
                font.weight: heavy ? Font.DemiBold : Font.Normal
                horizontalAlignment: Text.AlignRight
            }
        }
    }
}
