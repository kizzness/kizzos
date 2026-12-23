import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.ControlBackend

ApplicationWindow {
    id: root
    readonly property var s: Backend.s
    readonly property var system: s.system ?? ({})
    readonly property var lookInfo: s.looks ?? ({})
    property var ticked: []
    property bool looksOpen: false

    width: 440
    // Leaves room for the title bar and the taskbar on small screens
    height: Math.min(900, Math.max(360, Screen.height - 130))
    minimumWidth: 380
    minimumHeight: 320
    visible: true
    title: "Control Center"
    color: Theme.window

    function ask(title, text, button, action) {
        confirm.title = title
        confirm.text = text
        confirm.button = button
        confirm.action = action
        confirm.open()
    }

    // An update may have arrived while the user was elsewhere
    onActiveChanged: if (active) Backend.refreshSystem()

    Shortcut { sequence: "Esc"; enabled: !confirm.visible; onActivated: root.close() }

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

            GridLayout {
                columns: 2
                uniformCellWidths: true
                columnSpacing: 10
                rowSpacing: 10
                Layout.fillWidth: true
                Tile {
                    visible: root.s.wifiPresent ?? false
                    text: "Wi-Fi"
                    on: root.s.wifi ?? false
                    detail: !on ? "Off" : root.s.network ? root.s.network : "Not connected"
                    onClicked: Backend.setWifi(!on)
                }
                Tile {
                    visible: root.s.bluetoothPresent ?? false
                    text: "Bluetooth"
                    on: root.s.bluetooth ?? false
                    detail: on ? "On" : "Off"
                    onClicked: Backend.setBluetooth(!on)
                }
                Tile {
                    text: "VPN"
                    on: (root.s.vpn ?? "") !== ""
                    detail: on ? root.s.vpn : "Off. Click to open"
                    onClicked: Backend.open("vpn")
                }
                Tile {
                    visible: root.s.nightPresent ?? false
                    text: "Night light"
                    on: root.s.night ?? false
                    detail: on ? "Warmer colors at night" : "Off"
                    onClicked: Backend.setNightLight(!on)
                }
            }

            Card {
                visible: (root.s.soundPresent ?? false) || (root.s.brightPresent ?? false)
                Level {
                    visible: root.s.soundPresent ?? false
                    label: root.s.muted ? "Muted" : "Volume"
                    shown: root.s.volume ?? 0
                    onPicked: value => Backend.setVolume(value)
                }
                Level {
                    visible: root.s.brightPresent ?? false
                    label: "Brightness"
                    from: 5
                    shown: root.s.brightness ?? 0
                    onPicked: value => Backend.setBrightness(value)
                }
                Flow {
                    spacing: 8
                    Layout.fillWidth: true
                    PushButton {
                        visible: root.s.soundPresent ?? false
                        text: root.s.muted ? "Unmute" : "Mute"
                        onClicked: Backend.setMuted(!root.s.muted)
                    }
                    PushButton { text: "Sound"; onClicked: Backend.open("sound") }
                    PushButton { text: "Networks"; onClicked: Backend.open("wifi") }
                }
            }

            Card {
                visible: root.lookInfo.known ?? false
                title: "Look"
                Note {
                    text: root.lookInfo.unfinished ? "The last change was cut off. Undo puts your look back."
                        : (root.lookInfo.name ?? "") + (root.lookInfo.effects === "light" ? ", with light effects." : ".")
                }
                GridLayout {
                    visible: root.looksOpen
                    columns: 2
                    columnSpacing: 6
                    rowSpacing: 6
                    Layout.fillWidth: true
                    Repeater {
                        // Pictures are only loaded while the list is open
                        model: root.looksOpen ? root.lookInfo.looks ?? [] : []
                        delegate: Look {
                            required property var modelData
                            Layout.alignment: Qt.AlignTop
                            Layout.preferredWidth: 1 // both columns get the same share
                            text: modelData.name
                            note: modelData.note
                            preview: modelData.preview
                            dark: modelData.dark
                            current: modelData.current
                            enabled: Backend.busy === "" && !(root.lookInfo.unfinished ?? false)
                            onClicked: if (!current || wallpaperToo.checked) Backend.setLook(modelData.id, wallpaperToo.visible && wallpaperToo.checked)
                        }
                    }
                }
                Tick {
                    id: wallpaperToo
                    visible: root.looksOpen && (root.lookInfo.wallpaper === "own" || root.lookInfo.wallpaper === "mixed")
                    text: "Change the wallpaper too"
                    detail: "You picked your own. It stays unless you tick this. Undo brings it back."
                }
                Tick {
                    id: light
                    visible: root.looksOpen
                    enabled: Backend.busy === "" && !(root.lookInfo.unfinished ?? false)
                    text: "Light effects"
                    detail: "No blur, shadows or movement. Easier on a slow computer."
                    // Shows what is really set, not what was clicked
                    readonly property bool real: root.lookInfo.effects === "light"
                    onRealChanged: checked = real
                    Component.onCompleted: checked = real
                    onToggled: {
                        const want = checked
                        checked = real
                        Backend.setLightEffects(want)
                    }
                }
                Flow {
                    spacing: 8
                    Layout.fillWidth: true
                    PushButton {
                        text: root.looksOpen ? "Close the list" : "Change look"
                        onClicked: root.looksOpen = !root.looksOpen
                    }
                    PushButton {
                        visible: (root.lookInfo.canUndo ?? false) || (root.lookInfo.unfinished ?? false)
                        strong: root.lookInfo.unfinished ?? false
                        enabled: Backend.busy === ""
                        text: "Undo look change"
                        onClicked: Backend.undoLook()
                    }
                }
            }

            Card {
                title: "Updates"
                Note {
                    text: !root.system.known ? "The system version couldn't be read."
                        : root.system.restart ? "Version " + root.system.version + ". A different version is ready and starts after a restart."
                        : "Version " + root.system.version + "."
                }
                Note { text: root.s.checked ? "Last check: " + root.s.checked : "Not checked since the computer started." }
                Note { visible: root.s.paused ?? false; color: Theme.text; text: "Updates are paused because you went back a version." }
                Flow {
                    spacing: 8
                    Layout.fillWidth: true
                    PushButton {
                        visible: root.system.restart ?? false
                        strong: true
                        text: "Restart"
                        onClicked: root.ask("Restart now?", "Save your work first.", "Restart", () => Backend.restart())
                    }
                    PushButton {
                        visible: !(root.s.paused ?? false)
                        enabled: Backend.busy === ""
                        text: "Check now"
                        onClicked: Backend.checkUpdates()
                    }
                    PushButton {
                        visible: root.s.paused ?? false
                        enabled: Backend.busy === ""
                        text: "Turn updates on"
                        onClicked: Backend.resumeUpdates()
                    }
                    PushButton {
                        visible: root.system.canUndo ?? false
                        enabled: Backend.busy === ""
                        text: "Undo last update"
                        onClicked: root.ask("Go back to " + root.system.undoTo + "?",
                            "Your files and apps stay. System settings changed since that update go back too. Updates are paused until you turn them on again.",
                            "Go back", () => Backend.undoUpdate())
                    }
                }
            }

            Card {
                title: "Storage"
                Note { visible: Backend.storage.length === 0; text: "See what can be cleaned up. Nothing is deleted until you pick it." }
                Repeater {
                    model: Backend.storage
                    delegate: Tick {
                        required property var modelData
                        text: modelData.name + "  \u00b7  " + modelData.size
                        detail: modelData.note
                        enabled: !modelData.empty && Backend.busy === ""
                        checked: root.ticked.indexOf(modelData.id) >= 0
                        onToggled: root.ticked = checked ? root.ticked.concat([modelData.id]) : root.ticked.filter(i => i !== modelData.id)
                    }
                }
                Flow {
                    spacing: 8
                    Layout.fillWidth: true
                    PushButton {
                        enabled: Backend.busy === ""
                        text: Backend.storage.length ? "Measure again" : "Measure"
                        onClicked: Backend.measureStorage()
                    }
                    PushButton {
                        visible: Backend.storage.length > 0
                        enabled: root.ticked.length > 0 && Backend.busy === ""
                        strong: true
                        text: "Clean up"
                        onClicked: {
                            const names = Backend.storage.filter(i => root.ticked.indexOf(i.id) >= 0).map(i => i.name + " (" + i.size + ")")
                            root.ask("Delete these for good?", names.join("\n"), "Delete", () => { Backend.clean(root.ticked); root.ticked = [] })
                        }
                    }
                }
            }

            Card {
                title: "Kizz Scan"
                Note { text: root.s.scan ?? "Reading the last results." }
                PushButton { text: "Open"; onClicked: Backend.open("scan") }
            }

            Card {
                title: "More"
                Flow {
                    spacing: 8
                    Layout.fillWidth: true
                    PushButton { text: "Startup apps"; onClicked: Backend.open("startup") }
                    PushButton { text: "All settings"; onClicked: Backend.open("settings") }
                    PushButton { text: "Restart to BIOS"; onClicked: Backend.open("bios") }
                }
                Note { text: "The BIOS holds the computer's own settings, like memory speed and what it starts from. It asks before restarting." }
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
