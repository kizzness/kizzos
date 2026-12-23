import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.ScanBackend

ApplicationWindow {
    id: root
    readonly property var page: Backend.page
    readonly property var items: page.items ?? []
    readonly property var chosen: items[list.currentIndex] ?? null
    readonly property bool scanning: Backend.working === "scan"
    readonly property bool idle: Backend.working === ""
    property string asking: "" // "restore" or "delete": the second step is open
    property bool away: false // closed, but something still has to finish

    width: 760
    height: 480
    minimumWidth: 640
    minimumHeight: 420
    visible: true
    title: "Kizz Scan"
    color: Theme.window

    // Closing stops a scan. The other steps take a moment and are finished first. Only an error of theirs brings the window back
    onClosing: close => {
        if (root.scanning || Backend.working === "restore" || Backend.working === "delete") {
            close.accepted = false
            root.away = true
            root.hide()
            Backend.stop()
        } else {
            Backend.leave()
        }
    }
    Connections {
        target: Backend
        function onFinished(what, trouble) {
            if (root.away && (what === "scan" || !trouble)) {
                Backend.leave()
                return
            }
            if (root.away) {
                root.away = false
                root.show()
            }
        }
        function onPageChanged() {
            root.asking = ""
            if (root.items.length > 0)
                list.forceActiveFocus()
            else
                downloads.forceActiveFocus()
        }
    }
    onScanningChanged: if (scanning) stopButton.forceActiveFocus()
    // The question belongs to one file
    onChosenChanged: asking = ""

    Shortcut { sequence: "Esc"; onActivated: root.asking !== "" ? root.cancel() : root.close() }

    function askFor(what) {
        asking = what
        no.forceActiveFocus() // so pressing the same key again does nothing
    }
    function cancel() {
        asking = ""
        list.forceActiveFocus()
    }

    // Names of files are only ever shown as plain text
    component Words: Text {
        color: Theme.text
        font.pixelSize: 13
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        Layout.fillWidth: true
    }

    RowLayout {
        anchors { fill: parent; margins: 16 }
        spacing: 12

        Rectangle {
            radius: Theme.corner
            color: Theme.panel
            Layout.preferredWidth: 210
            Layout.fillHeight: true
            ColumnLayout {
                anchors { fill: parent; margins: 14 }
                spacing: 8
                PushButton {
                    id: downloads
                    text: "Scan my downloads"
                    strong: true
                    focus: true
                    enabled: root.idle
                    Layout.fillWidth: true
                    onClicked: Backend.scan("downloads")
                }
                PushButton { text: "Scan all my files"; enabled: root.idle; Layout.fillWidth: true; onClicked: Backend.scan("home") }
                PushButton { text: "Scan a folder…"; enabled: root.idle; Layout.fillWidth: true; onClicked: Backend.scan("folder") }
                Item { Layout.fillHeight: true }
                Words {
                    text: "New files are also checked by themselves while nobody uses the computer."
                    color: Theme.muted
                    font.pixelSize: 12
                }
                Words { visible: text !== ""; text: (root.page.notes ?? []).join("\n"); color: Theme.muted; font.pixelSize: 12 }
            }
        }

        // While a scan runs
        Rectangle {
            visible: root.scanning
            radius: Theme.corner
            color: Theme.panel
            Layout.fillWidth: true
            Layout.fillHeight: true
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width - 48, 360)
                spacing: 14
                Words {
                    text: Backend.stopping ? "Stopping…" : Backend.total === 0 ? "Looking for files…"
                        : Backend.done === 0 ? "Getting the threat list ready. This can take a minute."
                        : "Checked " + Backend.done + " of " + Backend.total + " files"
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                    Accessible.role: Accessible.StaticText
                    Accessible.name: text
                }
                Rectangle {
                    color: Theme.button
                    radius: 4
                    Layout.fillWidth: true
                    implicitHeight: 8
                    Rectangle {
                        width: parent.width * (Backend.total > 0 ? Math.min(1, Backend.done / Backend.total) : 0)
                        height: parent.height
                        radius: 4
                        color: Theme.accent
                    }
                }
                PushButton { id: stopButton; text: "Stop"; enabled: !Backend.stopping; Layout.alignment: Qt.AlignHCenter; onClicked: Backend.stop() }
                Words {
                    text: "Closing this window stops the scan too. What was already checked is remembered."
                    color: Theme.muted
                    font.pixelSize: 12
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }

        // Between two scans
        ColumnLayout {
            visible: !root.scanning
            spacing: 10
            Layout.fillWidth: true
            Layout.fillHeight: true

            Words {
                text: root.page.error ?? root.page.heading ?? "Looking at the last results…"
                font.pixelSize: 18
                font.bold: true
            }
            Words { visible: text !== ""; text: root.page.text ?? ""; color: Theme.muted }
            Words {
                visible: text !== ""
                text: Backend.message
                font.bold: Backend.trouble
                Accessible.role: Accessible.AlertMessage
                Accessible.name: text
            }

            Rectangle {
                visible: root.items.length > 0
                radius: Theme.corner
                color: Theme.panel
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 70

                ListView {
                    id: list
                    anchors { fill: parent; margins: 8 }
                    clip: true
                    spacing: 4
                    activeFocusOnTab: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: root.items
                    highlightMoveDuration: 0
                    ScrollBar.vertical: ScrollBar {}
                    Accessible.role: Accessible.List
                    Accessible.name: "What was found"

                    delegate: ItemDelegate {
                        id: row
                        required property var modelData
                        required property int index
                        readonly property bool current: ListView.isCurrentItem
                        width: ListView.view.width
                        height: 48
                        focusPolicy: Qt.NoFocus
                        verticalPadding: 0
                        Accessible.name: modelData.name + ", " + modelData.word + ", " + modelData.place
                        onClicked: { list.currentIndex = index; list.forceActiveFocus() }
                        contentItem: Item {
                            Column {
                                x: 4
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    text: row.modelData.name
                                    width: row.width - 28
                                    color: row.current ? Theme.accentText : Theme.text
                                    font { pixelSize: 13; bold: true }
                                    elide: Text.ElideMiddle
                                    textFormat: Text.PlainText
                                }
                                Text {
                                    text: [row.modelData.word, row.modelData.id !== "" && row.modelData.done !== "" ? "set aside" : "", row.modelData.place].filter(t => t).join(", ")
                                    width: row.width - 28
                                    color: row.current ? Theme.accentText : Theme.muted
                                    font.pixelSize: 12
                                    elide: Text.ElideMiddle
                                    textFormat: Text.PlainText
                                }
                            }
                        }
                        background: Rectangle {
                            radius: 12
                            color: row.current ? Theme.accent : row.hovered ? Theme.button : "transparent"
                            border.width: row.current && list.activeFocus ? 1 : 0
                            border.color: Theme.text
                        }
                    }
                }
            }

            // The chosen file: why, what was done, what to do
            Rectangle {
                visible: root.chosen !== null
                radius: Theme.corner
                color: Theme.panel
                Layout.fillWidth: true
                implicitHeight: about.implicitHeight + 28
                ColumnLayout {
                    id: about
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
                    spacing: 6
                    Words {
                        visible: root.asking === ""
                        text: [root.chosen?.why, root.chosen?.done, root.chosen?.advice].filter(t => t).join(" ")
                        maximumLineCount: 6
                        elide: Text.ElideRight
                    }
                    Words {
                        visible: root.asking !== ""
                        text: (root.asking === "restore" ? root.chosen?.askRestore : root.asking === "delete" ? root.chosen?.askDelete : "") ?? ""
                        font.bold: true
                        maximumLineCount: 8
                        elide: Text.ElideRight
                        Accessible.role: Accessible.AlertMessage
                        Accessible.name: text
                    }
                    RowLayout {
                        visible: root.asking === ""
                        spacing: 8
                        Item { Layout.fillWidth: true }
                        PushButton {
                            visible: (root.chosen?.askDelete ?? "") !== ""
                            text: root.chosen?.lost ? "Remove from the list…" : "Delete…"
                            enabled: root.idle
                            onClicked: root.askFor("delete")
                        }
                        PushButton {
                            visible: (root.chosen?.askRestore ?? "") !== ""
                            text: "Put it back…"
                            enabled: root.idle
                            onClicked: root.askFor("restore")
                        }
                        PushButton {
                            visible: (root.chosen?.file ?? "") !== ""
                            text: "Show in folder"
                            enabled: root.idle
                            onClicked: Backend.show(root.chosen.file)
                        }
                    }
                    RowLayout {
                        visible: root.asking !== ""
                        spacing: 8
                        Item { Layout.fillWidth: true }
                        PushButton { id: no; text: "Cancel"; onClicked: root.cancel() }
                        PushButton {
                            text: root.asking === "restore" ? "Put it back" : root.chosen?.lost ? "Remove" : "Delete for good"
                            strong: true
                            enabled: root.idle
                            onClicked: root.asking === "restore" ? Backend.restore(root.chosen.id) : Backend.remove(root.chosen.id)
                        }
                    }
                }
            }
            Item { visible: root.items.length === 0; Layout.fillHeight: true }
        }
    }
}
