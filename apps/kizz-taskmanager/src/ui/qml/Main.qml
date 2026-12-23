import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.Backend

ApplicationWindow {
    id: win
    property int tab: 0
    readonly property var tabs: ["Apps", "Background Guard", "Startup", "History"]

    width: 960
    height: 600
    minimumWidth: 760
    minimumHeight: 460
    visible: true
    title: "Task Manager"
    color: Theme.window

    function confirmClose(key) {
        const name = Backend.nameOf(key)
        if (name === "")
            return
        confirm.ask("Close " + name + "?",
                    name + " will be asked to close. Save your work first: Task Manager can't see if something is unsaved.",
                    "Close " + name, () => Backend.closeApp(key))
    }
    function confirmPause(key) {
        const name = Backend.nameOf(key)
        confirm.ask("Pause " + name + "?",
                    name + " will freeze until you resume it. Calls, downloads and online games in it will drop.",
                    "Pause", () => Backend.pauseApp(key))
    }
    function confirmLower(key) {
        const name = Backend.nameOf(key)
        confirm.ask("Let other apps go before " + name + "?",
                    name + " keeps running, but slower when your PC is busy. This lasts until you close and open it again.",
                    "Lower priority", () => Backend.lowerApp(key))
    }
    function offerForce(name) {
        confirm.ask("Force it to close?",
                    "Your PC asked " + name + " to close, but it is still running. Forcing it stops it at once. Anything that isn't saved will be lost.",
                    "Force close", () => Backend.forceClose())
    }
    // Used by --dialog, for screenshots.
    function showDialog(which) {
        if (which === "force")
            offerForce(Backend.detail.name)
        else
            confirmClose(Backend.selected)
    }

    Shortcut { sequence: "Ctrl+1"; onActivated: win.tab = 0 }
    Shortcut { sequence: "Ctrl+2"; onActivated: win.tab = 1 }
    Shortcut { sequence: "Ctrl+3"; onActivated: win.tab = 2 }
    Shortcut { sequence: "Ctrl+4"; onActivated: win.tab = 3 }
    Shortcut { sequences: ["Ctrl+Q", "Ctrl+W"]; onActivated: win.close() }

    Connections {
        target: Backend
        function onNotice(text) { toast.show(text) }
        function onForceOffered(name) { win.offerForce(name) }
    }

    // Satin fade behind everything.
    Rectangle {
        width: parent.width
        height: 130
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, Theme.dark ? 0.12 : 0.5) }
            GradientStop { position: 1; color: "#00ffffff" }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 10

        ColumnLayout {
            Layout.preferredWidth: 156
            Layout.minimumWidth: 156
            Layout.maximumWidth: 156
            Layout.fillHeight: true
            spacing: 2
            Accessible.role: Accessible.PageTabList
            Accessible.name: "Sections"

            Repeater {
                model: win.tabs
                AbstractButton {
                    id: tabButton
                    required property int index
                    required property string modelData
                    readonly property bool current: win.tab === index
                    Layout.fillWidth: true
                    implicitHeight: 42
                    text: modelData
                    onClicked: win.tab = index
                    Keys.onDownPressed: nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
                    Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason)
                    Accessible.role: Accessible.PageTab
                    Accessible.name: text
                    Accessible.selected: current
                    background: Rectangle {
                        radius: Theme.radius
                        color: tabButton.current ? Theme.picked : tabButton.hovered ? Theme.hover : "transparent"
                        border.width: tabButton.visualFocus ? 2 : tabButton.current ? 1 : 0
                        border.color: tabButton.visualFocus ? Theme.text : Theme.edge
                    }
                    contentItem: Text {
                        leftPadding: 12
                        text: tabButton.text
                        color: tabButton.current ? Theme.text : Theme.muted
                        font.pixelSize: 14
                        font.weight: tabButton.current ? Font.DemiBold : Font.Normal
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
            Item { Layout.fillHeight: true }
            Text {
                Layout.fillWidth: true
                Layout.margins: 10
                visible: Backend.demo
                text: "Sample data"
                color: Theme.muted
                font.pixelSize: 12
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: Theme.radius
            color: Theme.panel
            border.width: 1
            border.color: Theme.line

            // Only the open page exists, which keeps memory low.
            Loader {
                id: page
                anchors.fill: parent
                sourceComponent: [apps, guard, startup, history][win.tab]
            }
        }
    }
    Component { id: apps; AppsPage {
        onCloseRequested: key => win.confirmClose(key)
        onPauseRequested: key => win.confirmPause(key)
        onLowerRequested: key => win.confirmLower(key)
    } }
    Component { id: guard; GuardPage {} }
    Component { id: startup; StartupPage {} }
    Component { id: history; HistoryPage {} }

    ConfirmDialog { id: confirm }

    Rectangle {
        id: toast
        function show(text) {
            label.text = text
            visible = true
            hide.restart()
        }
        visible: false
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 26
        width: Math.min(label.implicitWidth + 40, win.width - 40)
        height: label.height + 22
        radius: Theme.radius
        color: Theme.button
        border.width: 1
        border.color: Theme.dialogEdge
        Accessible.role: Accessible.AlertMessage
        Accessible.name: label.text
        Text {
            id: label
            anchors.centerIn: parent
            width: Math.min(implicitWidth, win.width - 80)
            color: Theme.text
            font.pixelSize: 14
            wrapMode: Text.Wrap
        }
        Timer { id: hide; interval: 5000; onTriggered: toast.visible = false }
    }
}
