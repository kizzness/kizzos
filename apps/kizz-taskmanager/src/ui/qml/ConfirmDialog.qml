import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Popup {
    id: dialog
    property string heading
    property string message
    property string acceptText
    property var action: null

    function ask(heading, message, acceptText, action) {
        dialog.heading = heading
        dialog.message = message
        dialog.acceptText = acceptText
        dialog.action = action
        open()
    }

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(440, parent ? parent.width - 40 : 440)
    padding: 22
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    // The safe choice has the focus, so Enter by accident changes nothing.
    onOpened: cancel.forceActiveFocus(Qt.TabFocusReason)

    Overlay.modal: Rectangle { color: "#a0000000" }
    background: Rectangle {
        color: Theme.dialog
        radius: Theme.radius
        border.width: 1
        border.color: Theme.dialogEdge
    }
    contentItem: ColumnLayout {
        spacing: 8
        Accessible.role: Accessible.Dialog
        Accessible.name: dialog.heading
        Accessible.description: dialog.message
        Text {
            Layout.fillWidth: true
            text: dialog.heading
            color: Theme.text
            font.pixelSize: 19
            font.weight: Font.DemiBold
            wrapMode: Text.Wrap
        }
        Text {
            Layout.fillWidth: true
            text: dialog.message
            color: Theme.muted
            font.pixelSize: 14
            lineHeight: 1.15
            wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.topMargin: 12
            Layout.alignment: Qt.AlignRight
            spacing: 8
            KButton {
                id: cancel
                text: "Cancel"
                onClicked: dialog.close()
                Keys.onReturnPressed: clicked()
            }
            KButton {
                text: dialog.acceptText
                main: true
                onClicked: {
                    dialog.close()
                    if (dialog.action)
                        dialog.action()
                }
                Keys.onReturnPressed: clicked()
            }
        }
    }
}
