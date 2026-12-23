import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.GameModeBackend

ApplicationWindow {
    id: root
    readonly property var s: Backend.s
    readonly property var profiles: s.profiles ?? []
    readonly property int cap: s.cap ?? 0
    readonly property bool hudInstalled: (s.hudNative ?? false) || (s.hudFlatpak ?? false)

    width: 440
    // Leaves room for the title bar and the taskbar on small screens
    height: Math.min(720, Math.max(420, Screen.height - 130))
    minimumWidth: 380
    minimumHeight: 420
    visible: true
    title: "Game Mode"
    color: Theme.window

    // Read the real state again whenever the user comes back to this window
    onActiveChanged: if (active) Backend.refresh()

    Shortcut { sequence: "Esc"; onActivated: root.close() }

    component Note: Text {
        color: Theme.muted
        font.pixelSize: 12
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        Layout.fillWidth: true
    }

    // One of several. The tick is there so the color isn't the only sign
    component Choice: PushButton {
        property bool picked: false
        property string label
        strong: picked
        text: picked ? "\u2713 " + label : label
        Accessible.role: Accessible.RadioButton
        Accessible.name: label
        Accessible.checked: picked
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
                title: "Power"
                Flow {
                    spacing: 8
                    visible: root.profiles.length > 0
                    Layout.fillWidth: true
                    Repeater {
                        model: root.profiles
                        delegate: Choice {
                            required property var modelData
                            label: modelData.name
                            picked: root.s.profile === modelData.id
                            onClicked: Backend.setProfile(modelData.id)
                        }
                    }
                }
                Note {
                    text: root.profiles.length > 0 ? "Stays like this until you change it. Full speed uses more battery and makes more heat."
                        : "This computer reports no power settings."
                }
            }

            Card {
                title: "Clips"
                Tile {
                    visible: root.s.clips ?? false
                    enabled: root.s.clipsRunning ?? false
                    opacity: enabled ? 1 : 0.45
                    text: "Instant replay"
                    on: root.s.replay ?? false
                    detail: !enabled ? "Open the recorder first" : on ? "On. Win+Alt+G saves the last moments" : "Off"
                    onClicked: Backend.setReplay(!on)
                }
                Note { visible: root.s.record ?? false; color: Theme.text; text: "A normal recording is running." }
                Flow {
                    spacing: 8
                    visible: root.s.clips ?? false
                    Layout.fillWidth: true
                    PushButton {
                        strong: true
                        enabled: root.s.replay ?? false
                        text: "Save clip"
                        onClicked: Backend.saveReplay()
                    }
                    PushButton { text: "Open"; onClicked: Backend.openRecorder() }
                }
                Note {
                    text: !(root.s.checked ?? false) ? "Looking for the clip recorder."
                        : root.s.clips ? "Clip length, quality and folder are set in the recorder. Longer clips use more memory."
                        : "GPU Screen Recorder isn't installed."
                }
            }

            Card {
                title: "FPS overlay"
                Tile {
                    visible: root.hudInstalled
                    text: "Show FPS and temperatures"
                    on: root.s.hud ?? false
                    detail: on ? "On, in games set up below" : root.s.hudReady ? "Off" : "Not set up yet"
                    onClicked: Backend.setHud(!on)
                }
                Note { visible: root.hudInstalled; color: Theme.text; font.pixelSize: 13; text: "Frame cap" }
                Flow {
                    spacing: 8
                    visible: root.hudInstalled
                    Layout.fillWidth: true
                    Repeater {
                        model: [0, 30, 60, 120, 144]
                        delegate: Choice {
                            required property int modelData
                            label: modelData === 0 ? "None" : String(modelData)
                            picked: root.cap === modelData
                            onClicked: Backend.setCap(modelData)
                        }
                    }
                }
                Note {
                    visible: root.hudInstalled && [0, 30, 60, 120, 144].indexOf(root.cap) < 0
                    text: "Now capped at " + root.cap + ", from your own settings file."
                }
                Note {
                    visible: root.hudInstalled
                    text: "Both only work in games started with MangoHud. For a Steam game, paste this in its Launch Options once:"
                }
                Flow {
                    spacing: 8
                    visible: root.hudInstalled
                    Layout.fillWidth: true
                    Rectangle {
                        width: option.implicitWidth + 28
                        height: 36
                        radius: 12
                        color: Theme.window
                        TextInput {
                            id: option
                            anchors.centerIn: parent
                            readOnly: true
                            selectByMouse: true
                            text: Backend.launchOption
                            color: Theme.text
                            selectionColor: Theme.accent
                            selectedTextColor: Theme.accentText
                            font.family: "monospace"
                            font.pixelSize: 13
                            Accessible.name: "Steam launch option"
                        }
                    }
                    PushButton { text: "Copy"; onClicked: Backend.copyLaunchOption() }
                }
                Note {
                    visible: (root.s.steamFlatpak ?? false) && !(root.s.hudFlatpak ?? false)
                    color: Theme.text
                    text: "Your Steam is the Flatpak version. It needs its own MangoHud add-on, which isn't installed."
                }
                Note { visible: !root.hudInstalled && (root.s.checked ?? false); text: "MangoHud isn't installed." }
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
            text: Backend.message
            color: Theme.text
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }
    }
}
