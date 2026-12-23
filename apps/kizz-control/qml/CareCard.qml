import QtQuick
import QtQuick.Layouts
import Kizz.ControlBackend

// Free space, cleanup and a short health check. kizz-care does the work, this only shows it
Card {
    id: care
    readonly property var info: Backend.s.storageInfo ?? ({})
    readonly property var health: Backend.s.health ?? ({})
    readonly property var downloads: info.downloads ?? []
    property var ticked: []
    readonly property var picked: Backend.storage.filter(i => !i.empty && ticked.indexOf(i.id) >= 0)
    signal asks(string heading, string body, string button, var action)
    title: "Storage and health"

    component Line: Text {
        color: Theme.muted
        font.pixelSize: 12
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        Layout.fillWidth: true
    }

    // Only what needs a look
    Repeater {
        model: care.health.lines ?? []
        delegate: ColumnLayout {
            id: line
            required property var modelData
            spacing: 8
            Layout.fillWidth: true
            RowLayout {
                spacing: 10
                Layout.fillWidth: true
                Rectangle {
                    implicitWidth: 22
                    implicitHeight: 22
                    radius: 7
                    color: line.modelData.problem ? Theme.accent : Theme.button
                    Layout.alignment: Qt.AlignTop
                    Text { anchors.centerIn: parent; text: "!"; color: line.modelData.problem ? Theme.accentText : Theme.text; font.pixelSize: 14; font.bold: true }
                }
                ColumnLayout {
                    spacing: 2
                    Layout.fillWidth: true
                    Line { text: line.modelData.text; color: Theme.text; font.pixelSize: 13 }
                    Line { visible: text !== ""; text: line.modelData.detail ?? ""; font.pixelSize: 11 }
                }
            }
            PushButton {
                visible: line.modelData.resume
                enabled: Backend.busy === ""
                text: "Turn updates on"
                onClicked: Backend.resumeUpdates()
            }
        }
    }
    Line { visible: text !== ""; text: care.health.calm ?? "" }
    Line { visible: text !== ""; text: care.info.space ?? care.health.space ?? "" }
    Line { visible: Backend.storage.length === 0 && text !== ""; text: care.info.history ?? "" }
    Line { visible: Backend.storage.length === 0; text: "See what can be cleaned up. Nothing is deleted until you pick it." }

    Repeater {
        model: Backend.storage
        delegate: Tick {
            required property var modelData
            text: modelData.size === "" ? modelData.name : modelData.name + "  \u00b7  " + modelData.size
            detail: modelData.note
            enabled: !modelData.empty && Backend.busy === ""
            checked: !modelData.empty && care.ticked.indexOf(modelData.id) >= 0
            onToggled: care.ticked = checked ? care.ticked.concat([modelData.id]) : care.ticked.filter(i => i !== modelData.id)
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
            enabled: care.picked.length > 0 && Backend.busy === ""
            strong: true
            text: "Clean"
            onClicked: {
                const ids = care.picked.map(i => i.id)
                care.asks("Delete these for good?", care.picked.map(i => i.name + " (" + i.size + ")").join("\n"), "Delete",
                    () => { Backend.clean(ids); care.ticked = [] })
            }
        }
    }

    Line { visible: care.downloads.length > 0; text: "Biggest files in Downloads. They are never deleted from here:\n" + care.downloads.join("\n") }
    PushButton { visible: care.downloads.length > 0; text: "Open Downloads"; onClicked: Backend.open("downloads") }
}
