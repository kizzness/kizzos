import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.Backend

ColumnLayout {
    id: page
    spacing: 0

    PageHead {
        Layout.margins: 22
        Layout.bottomMargin: 10
        title: "What Background Guard would do"
        text: "It isn't switched on in this version. It only watches and shows what it would do. Nothing on this page closes, limits or changes an app."
    }
    Rectangle {
        Layout.leftMargin: 22
        implicitWidth: badge.implicitWidth + 24
        implicitHeight: 28
        radius: 14
        color: Theme.button
        Text {
            id: badge
            anchors.centerIn: parent
            text: "Watching only"
            color: Theme.text
            font.pixelSize: 13
            font.weight: Font.DemiBold
        }
    }
    ListView {
        id: list
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.margins: 22
        Layout.topMargin: 12
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        activeFocusOnTab: true
        model: Backend.guard.length
        ScrollBar.vertical: KScrollBar {}
        Accessible.role: Accessible.List
        Accessible.name: "Apps Background Guard would act on"
        delegate: Item {
            id: item
            required property int index
            readonly property var info: Backend.guard[index] ?? ({ name: "", icon: "", text: "", would: "" })
            width: list.width - 12
            height: 60
            Accessible.role: Accessible.ListItem
            Accessible.name: info.name + ". " + info.text + " " + info.would
            Rectangle { width: parent.width; height: 1; color: "#1affffff" }
            RowLayout {
                anchors.fill: parent
                spacing: 12
                AppIcon { iconName: item.info.icon; appName: item.info.name; Layout.preferredWidth: 32; Layout.preferredHeight: 32 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 1
                    Text { text: item.info.name; color: Theme.text; font.pixelSize: 14 }
                    Text { Layout.fillWidth: true; text: item.info.text; color: Theme.muted; font.pixelSize: 13; elide: Text.ElideRight }
                }
                Text { text: item.info.would; color: Theme.text; font.pixelSize: 13 }
            }
        }
        Text {
            visible: list.count === 0
            width: parent.width
            text: "Nothing stands out right now."
            color: Theme.text
            font.pixelSize: 14
        }
    }
}
