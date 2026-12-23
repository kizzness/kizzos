import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.Backend

ColumnLayout {
    id: page
    // Without a running Background Guard this page only shows what it would do.
    readonly property bool on: Backend.guardOn
    readonly property var names: ({ none: "Only watch", allow: "Let it run", ask: "Ask me", close: "Close it" })
    spacing: 0
    Component.onCompleted: Backend.reloadGuard()

    Timer {
        interval: 5000
        repeat: true
        running: Qt.application.state === Qt.ApplicationActive
        onTriggered: Backend.reloadGuard()
    }

    PageHead {
        Layout.margins: 22
        Layout.bottomMargin: 10
        title: page.on ? "Apps that stay open in the background" : "What Background Guard would do"
        text: page.on ? "Choose what happens when an app's last window closes. An app is only closed if you chose that here, or said yes when asked."
                      : "It isn't running. It only watches and shows what it would do. Nothing on this page closes, limits or changes an app."
    }
    Rectangle {
        Layout.leftMargin: 22
        Layout.maximumWidth: page.width - 44
        implicitWidth: badge.implicitWidth + 24
        implicitHeight: 28
        radius: 14
        color: Theme.button
        Text {
            id: badge
            anchors.centerIn: parent
            width: Math.min(implicitWidth, parent.width - 24)
            text: !page.on ? "Watching only" : Backend.guardProblem !== "" ? Backend.guardProblem + " Nothing is closed." : "Background Guard is on"
            textFormat: Text.PlainText
            elide: Text.ElideRight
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
        Accessible.name: page.on ? "Apps Background Guard sees" : "Apps Background Guard would act on"
        delegate: Item {
            id: item
            required property int index
            readonly property var info: Backend.guard[index] ?? ({ name: "", icon: "", text: "", would: "" })
            readonly property bool asking: !!info.ask
            width: list.width - 12
            height: 60
            Accessible.role: Accessible.ListItem
            Accessible.name: info.name + ". " + info.text + " " + info.would
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            RowLayout {
                anchors.fill: parent
                spacing: 12
                AppIcon { iconName: item.info.icon; appName: item.info.name; Layout.preferredWidth: 32; Layout.preferredHeight: 32 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 1
                    Text { Layout.fillWidth: true; text: item.info.name; textFormat: Text.PlainText; color: Theme.text; font.pixelSize: 14; elide: Text.ElideRight }
                    Text { Layout.fillWidth: true; text: item.info.text; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 13; elide: Text.ElideRight }
                }
                Text {
                    visible: text !== ""
                    text: item.info.locked ? "Never closed" : item.info.would
                    color: item.info.locked ? Theme.muted : Theme.text
                    font.pixelSize: 13
                }
                KButton {
                    visible: item.asking
                    main: true
                    text: "Close it now"
                    onClicked: Backend.answerGuard(item.info.ask, true)
                }
                KButton {
                    visible: item.asking
                    text: "Keep it"
                    onClicked: Backend.answerGuard(item.info.ask, false)
                }
                KButton {
                    id: choose
                    visible: page.on && !item.info.locked && !item.asking
                    text: page.names[item.info.rule] ?? ""
                    Accessible.name: "When " + item.info.name + " closes its last window: " + text
                    onClicked: {
                        // The list can change its order while the menu is open, so the menu keeps the app it was opened for.
                        menu.app = item.info.key
                        menu.rule = item.info.rule
                        menu.popup(choose, 0, choose.height + 4)
                    }
                }
            }
        }
        Text {
            visible: list.count === 0
            width: parent.width
            text: page.on ? "No apps are running." : "Nothing stands out right now."
            color: Theme.text
            font.pixelSize: 14
        }
    }

    component Choice: MenuItem {
        id: choice
        property bool chosen
        font.pixelSize: 14
        Accessible.name: text + (chosen ? ", chosen" : "")
        contentItem: Text {
            leftPadding: 8
            text: choice.text
            font: choice.font
            color: Theme.text
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            implicitHeight: 36
            radius: Theme.radius
            color: choice.highlighted ? Theme.buttonHover : choice.chosen ? Theme.picked : "transparent"
        }
    }
    Menu {
        id: menu
        property string app: ""
        property string rule: ""
        background: Rectangle {
            implicitWidth: 170
            radius: Theme.radius
            color: Theme.button
            border.width: 1
            border.color: Theme.dialogEdge
        }
        Choice { text: page.names.none; chosen: menu.rule === "none"; onTriggered: Backend.setGuardRule(menu.app, "none") }
        Choice { text: page.names.allow; chosen: menu.rule === "allow"; onTriggered: Backend.setGuardRule(menu.app, "allow") }
        Choice { text: page.names.ask; chosen: menu.rule === "ask"; onTriggered: Backend.setGuardRule(menu.app, "ask") }
        Choice { text: page.names.close; chosen: menu.rule === "close"; onTriggered: Backend.setGuardRule(menu.app, "close") }
    }
}
