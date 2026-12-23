import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.AudioBackend

ApplicationWindow {
    id: root
    readonly property string outputLabel: (Backend.items[Backend.output] ?? ({})).label ?? ""

    width: 460
    // Leaves room for the title bar and the taskbar on small screens
    height: Math.min(900, Math.max(420, Screen.height - 130))
    minimumWidth: 380
    minimumHeight: 420
    visible: true
    title: "Kizz Audio"
    color: Theme.window

    function ask(title, text, button, action) {
        confirm.title = title
        confirm.text = text
        confirm.button = button
        confirm.action = action
        confirm.open()
    }

    component Note: Text {
        color: Theme.muted
        font.pixelSize: 12
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        Layout.fillWidth: true
    }

    ScrollView {
        id: scroll
        anchors.fill: parent
        contentWidth: availableWidth

        ColumnLayout {
            x: 16
            width: scroll.availableWidth - 32
            spacing: 12

            Item { implicitHeight: 4 }

            Card {
                visible: Backend.ready && !Backend.works
                title: "Sound isn't answering"
                Note { text: "Reset sound, at the bottom, can start it again." }
            }

            Card {
                visible: Backend.works
                title: "Output"
                Note { visible: Backend.outputs.length === 0; text: "No speakers or headphones found." }
                Repeater {
                    model: Backend.outputs
                    delegate: Choice {
                        required property string modelData
                        text: (Backend.items[modelData] ?? ({})).label ?? ""
                        on: modelData === Backend.output
                        onClicked: Backend.choose(modelData)
                    }
                }
                VolumeRow { visible: Backend.output !== ""; key: Backend.output; label: "Volume" }
            }

            Card {
                visible: Backend.works
                title: "Input"
                Note { visible: Backend.inputs.length === 0; text: "No microphone found." }
                Repeater {
                    model: Backend.inputs
                    delegate: Choice {
                        required property string modelData
                        text: (Backend.items[modelData] ?? ({})).label ?? ""
                        on: modelData === Backend.input
                        onClicked: Backend.choose(modelData)
                    }
                }
                VolumeRow { visible: Backend.input !== ""; key: Backend.input; label: "Volume" }
            }

            Card {
                visible: Backend.works
                title: "Apps playing sound"
                Note { visible: Backend.playing.length === 0; text: "Nothing is playing." }
                Repeater {
                    model: Backend.playing
                    delegate: VolumeRow {
                        required property string modelData
                        key: modelData
                    }
                }
            }

            Card {
                visible: Backend.recording.length > 0
                title: "Apps using the microphone"
                Repeater {
                    model: Backend.recording
                    delegate: VolumeRow {
                        required property string modelData
                        key: modelData
                    }
                }
            }

            Card {
                visible: Backend.works && (Backend.output !== "" || Backend.channels)
                title: "Game and chat"
                Note {
                    text: Backend.channels
                        ? "Pick Game or Chat as the output in an app's own sound settings, for example Chat in Discord."
                        : "Adds two extra outputs, Game and Chat, with their own volume. Both play on " + root.outputLabel + ". They're gone after you sign out."
                }
                VolumeRow { visible: Backend.channels; key: "game"; label: "Game" }
                VolumeRow { visible: Backend.channels; key: "chat"; label: "Chat" }
                PushButton {
                    enabled: Backend.busy === ""
                    text: Backend.channels ? "Turn off" : "Turn on"
                    onClicked: Backend.setChannels(!Backend.channels)
                }
            }

            Card {
                title: "No sound?"
                Note { text: "Restarts the sound system and turns your output back on." }
                PushButton {
                    enabled: Backend.busy === ""
                    strong: true
                    text: "Reset sound"
                    onClicked: root.ask("Reset sound?",
                        "Sound stops for a few seconds, and calls or recordings can drop. Your output is unmuted and set to at least 30%. Game and chat channels are turned off. Nothing you saved is deleted.",
                        "Reset", () => Backend.reset())
                }
            }

            Item { implicitHeight: 48 }
        }
    }

    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12 }
        visible: status.text !== ""
        implicitHeight: status.implicitHeight + 20
        radius: 12
        color: Theme.button
        Text {
            id: status
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 }
            text: Backend.busy !== "" ? Backend.busy : Backend.message
            textFormat: Text.PlainText
            color: Theme.text
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }
    }

    Popup {
        id: confirm
        property string title
        property string text
        property string button
        property var action: null
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 40, 380)
        padding: 18
        modal: true
        focus: true
        background: Rectangle { radius: Theme.corner; color: Theme.panel; border.width: 1; border.color: Theme.button }
        contentItem: ColumnLayout {
            spacing: 14
            Text { text: confirm.title; color: Theme.text; font.pixelSize: 16; font.bold: true; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Note { text: confirm.text; font.pixelSize: 13 }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                PushButton { text: "Cancel"; focus: true; onClicked: confirm.close() }
                PushButton {
                    strong: true
                    text: confirm.button
                    onClicked: {
                        const go = confirm.action
                        confirm.close()
                        if (go) go()
                    }
                }
            }
        }
    }
}
