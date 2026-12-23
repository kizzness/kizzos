import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.Backend

ColumnLayout {
    id: page
    spacing: 0
    Component.onCompleted: Backend.reloadStartup()

    PageHead {
        Layout.margins: 22
        Layout.bottomMargin: 12
        title: "Apps that start with your PC"
        text: "Turning one off doesn't uninstall it. It just waits until you open it. The change counts from the next time you sign in, and you can turn it back on here."
    }
    ListView {
        id: list
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 22
        Layout.rightMargin: 10
        Layout.bottomMargin: 12
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: Backend.startup.length
        ScrollBar.vertical: KScrollBar {}
        Accessible.role: Accessible.List
        Accessible.name: "Apps that start with your PC"
        delegate: Item {
            id: item
            required property int index
            readonly property var info: Backend.startup[index] ?? ({ id: "", name: "", icon: "", comment: "", enabled: false, locked: true })
            width: list.width - 14
            height: 58
            Rectangle { width: parent.width; height: 1; color: "#1affffff" }
            RowLayout {
                anchors.fill: parent
                spacing: 12
                AppIcon { iconName: item.info.icon; appName: item.info.name; Layout.preferredWidth: 32; Layout.preferredHeight: 32 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 1
                    Text { Layout.fillWidth: true; text: item.info.name; color: Theme.text; font.pixelSize: 14; elide: Text.ElideRight }
                    Text {
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: item.info.comment
                        color: Theme.muted
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                }
                Text {
                    visible: item.info.locked
                    text: "Needed by the desktop"
                    color: Theme.muted
                    font.pixelSize: 13
                }
                KSwitch {
                    visible: !item.info.locked
                    checked: item.info.enabled
                    Accessible.name: "Start " + item.info.name + " with your PC"
                    onToggled: {
                        const wanted = checked
                        // The list decides what is shown, not the click.
                        checked = Qt.binding(() => item.info.enabled)
                        Backend.setStartup(item.info.id, wanted)
                    }
                    onActiveFocusChanged: if (activeFocus) list.positionViewAtIndex(item.index, ListView.Contain)
                }
            }
        }
        Text {
            visible: list.count === 0
            text: "No apps start with your PC."
            color: Theme.text
            font.pixelSize: 14
        }
    }
}
