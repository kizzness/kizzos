import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.HistoryBackend

ApplicationWindow {
    id: root
    readonly property var page: Backend.page
    readonly property var items: page.items ?? []
    readonly property var chosen: items[list.currentIndex] ?? null
    readonly property bool byName: page.byName ?? false // deleted things, each with its own name
    readonly property bool idle: Backend.working === ""
    // One sentence instead of the list: still looking, nothing there, or an error
    readonly property string instead: page.error ? page.error : page.empty ? page.empty
        : page.items === undefined ? "Looking for earlier versions…" : ""

    width: 760
    height: 480
    minimumWidth: 600
    minimumHeight: 380
    visible: true
    title: "File History"
    color: Theme.window

    // Restoring goes on until it's done, also without the window. If something went wrong the window comes back
    onClosing: close => {
        if (Backend.working === "restore") {
            close.accepted = false
            root.hide()
        } else {
            Backend.leave()
        }
    }
    Connections {
        target: Backend
        function onRestored(trouble) {
            if (root.visible)
                return
            if (trouble)
                root.show()
            else
                Backend.leave()
        }
    }

    Shortcut { sequence: "Esc"; onActivated: root.close() }

    component Words: Text {
        color: Theme.text
        font.pixelSize: 13
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        Layout.fillWidth: true
    }

    ColumnLayout {
        anchors { fill: parent; margins: 16 }
        spacing: 12

        ColumnLayout {
            visible: (root.page.heading ?? "") !== ""
            spacing: 3
            Words { text: root.page.heading ?? ""; font.pixelSize: 18; font.bold: true; wrapMode: Text.NoWrap; elide: Text.ElideMiddle }
            Words { text: root.page.text ?? ""; color: Theme.muted }
        }

        Rectangle {
            visible: root.instead !== ""
            radius: Theme.corner
            color: Theme.panel
            Layout.fillWidth: true
            Layout.fillHeight: true
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width - 48, 440)
                spacing: 18
                // After the last one was restored, the list is empty. It still has to say that it worked
                Words { visible: text !== ""; text: Backend.message; font.pixelSize: 14; font.bold: true; horizontalAlignment: Text.AlignHCenter }
                Words { text: root.instead; font.pixelSize: 14; horizontalAlignment: Text.AlignHCenter }
                PushButton { visible: root.idle; text: "Close"; Layout.alignment: Qt.AlignHCenter; onClicked: root.close() }
            }
        }

        RowLayout {
            visible: root.instead === ""
            spacing: 12
            Layout.fillWidth: true
            Layout.fillHeight: true

            Rectangle {
                radius: Theme.corner
                color: Theme.panel
                Layout.preferredWidth: 290
                Layout.fillHeight: true

                ListView {
                    id: list
                    anchors { fill: parent; margins: 8 }
                    clip: true
                    spacing: 4
                    focus: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: root.items
                    highlightMoveDuration: 0
                    ScrollBar.vertical: ScrollBar {}
                    Keys.onReturnPressed: copyButton.click()
                    Keys.onEnterPressed: copyButton.click()
                    Accessible.role: Accessible.List
                    Accessible.name: "Earlier versions"

                    delegate: ItemDelegate {
                        id: row
                        required property var modelData
                        required property int index
                        readonly property bool current: ListView.isCurrentItem
                        readonly property string first: root.byName ? modelData.name : modelData.when
                        readonly property string second: [root.byName ? modelData.when : "", modelData.size].filter(t => t).join(", ")
                        width: ListView.view.width
                        height: 52
                        focusPolicy: Qt.NoFocus
                        Accessible.name: first + ", " + second
                        onClicked: { list.currentIndex = index; list.forceActiveFocus() }
                        onDoubleClicked: copyButton.click()
                        verticalPadding: 0
                        contentItem: Item {
                            Column {
                                x: 4
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    text: row.first
                                    width: row.width - 28
                                    color: row.current ? Theme.accentText : Theme.text
                                    font { pixelSize: 13; bold: true }
                                    elide: Text.ElideMiddle
                                    textFormat: Text.PlainText
                                }
                                Text {
                                    text: row.second
                                    width: row.width - 28
                                    color: row.current ? Theme.accentText : Theme.muted
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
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

            Rectangle {
                radius: Theme.corner
                color: Theme.panel
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    anchors { fill: parent; margins: 18 }
                    spacing: 8
                    Words { text: root.chosen?.name ?? ""; font.pixelSize: 15; font.bold: true; maximumLineCount: 3; elide: Text.ElideRight }
                    Words { text: root.chosen?.when ?? ""; font.pixelSize: 14 }
                    Words { text: root.chosen?.size ?? ""; visible: text !== ""; color: Theme.muted }
                    Words {
                        Layout.topMargin: 6
                        text: (root.page.exists ?? false) ? "Restore brings this version back. What you have now is kept next to it under another name."
                            : "Restore puts it back where it was."
                    }
                    Item { Layout.fillHeight: true }
                    Words {
                        visible: text !== ""
                        text: Backend.working === "restore" ? "Bringing it back…" : Backend.working === "open" ? "Making a copy…" : Backend.message
                        font.bold: Backend.trouble
                        Accessible.role: Accessible.AlertMessage
                        Accessible.name: text
                    }
                    RowLayout {
                        spacing: 8
                        Layout.topMargin: 4
                        uniformCellSizes: true
                        PushButton {
                            id: copyButton
                            text: "Open a copy"
                            enabled: root.idle && root.chosen !== null
                            Layout.fillWidth: true
                            onClicked: Backend.openCopy(root.chosen.file, root.chosen.id)
                        }
                        PushButton {
                            text: "Restore"
                            strong: true
                            enabled: root.idle && root.chosen !== null
                            Layout.fillWidth: true
                            onClicked: Backend.restore(root.chosen.file, root.chosen.id)
                        }
                    }
                }
            }
        }

        Words {
            visible: root.instead === "" && text !== ""
            text: (root.page.notes ?? []).join("\n")
            color: Theme.muted
            font.pixelSize: 12
        }
    }
}
