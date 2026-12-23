/*
    SPDX-FileCopyrightText: KDE contributors (the original of this file)
    SPDX-FileCopyrightText: 2026 kizzOS

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick
import QtQuick.Effects
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3

// The card with the account, the password field and the messages, and the round buttons in the lower right corner.
// KDE's lock screen (MainBlock.qml) and sign-in screen (Login.qml) are both built on a file with this name and these
// properties. They keep doing everything that has to do with passwords, this only decides where things are and how they look.
FocusScope {
    id: root

    property alias notificationMessage: notificationsLabel.text
    property alias actionItems: actionItemsLayout.children
    property alias actionItemsVisible: actionItemsLayout.visible
    property alias userListModel: userListView.model
    property alias userListCurrentIndex: userListView.currentIndex
    property alias userListCurrentItem: userListView.currentItem
    property bool showUserList: true
    property alias userList: userListView
    property real fontSize: Kirigami.Theme.defaultFont.pointSize + 2
    property Item authenticationTypeItem: null
    default property alias _children: innerLayout.children

    signal userSelected()

    function playHighlightAnimation() {
        bounceAnimation.start();
    }

    // Both screens make this item a bit taller than the screen
    readonly property real screenHeight: Window.height > 0 ? Math.min(height, Window.height) : height
    readonly property real pad: Math.round(Kirigami.Units.gridUnit * 1.8)
    readonly property real gap: Math.round(Kirigami.Units.gridUnit * 0.6)
    // Doesn't look at showUserList: the lock screen works that out from the list's place, and it would go round in circles
    readonly property real fullHeight: pad * 2 + userListView.height + gap + prompts.implicitHeight

    // Where a mistake in the dressing below would show: the password field works either way, it only keeps KDE's look
    Component.onCompleted: {
        dress(innerLayout);
        // Read by kizzos-signin. Later, because then the whole screen around this is finished too
        Qt.callLater(() => console.info("kizzos-screens: ready"));
    }

    function dress(row: Item): void {
        let field = null;
        for (const item of row.children) {
            try {
                if (item.echoMode !== undefined && item.placeholderText !== undefined) {
                    item.background = fieldBackground.createObject(item, { control: item });
                    field = item;
                } else if (item.flat !== undefined && item.down !== undefined && item.popup === undefined) {
                    item.background = buttonBackground.createObject(item, { control: item });
                    item.horizontalPadding = Qt.binding(() => item.text ? Kirigami.Units.gridUnit : 0);
                    if (field) {
                        // The field's shape goes on behind the button, so the button sits inside of it
                        const box = field;
                        box.rightInset = Qt.binding(() => item.visible ? -(item.width + row.spacing) : 0);
                    }
                } else if (item.children.length > 0 && item.columns === undefined && item.spacing !== undefined && item.popup === undefined) {
                    dress(item);
                }
            } catch (problem) {
                console.warn("kizzos-screens: this part keeps KDE's look:", problem);
            }
        }
    }

    Component {
        id: fieldBackground
        Rectangle {
            required property Item control
            // KDE's fields take the space around their text from here
            property QtObject margins: QtObject {
                property real left: Math.round(Kirigami.Units.gridUnit * 1.1)
                property real right: Kirigami.Units.smallSpacing
                property real top: Kirigami.Units.smallSpacing
                property real bottom: Kirigami.Units.smallSpacing
            }
            implicitWidth: Kirigami.Units.gridUnit * 8
            implicitHeight: Math.round(Kirigami.Units.gridUnit * 2.5)
            radius: height / 2
            color: Qt.rgba(0, 0, 0, 0.55)
            border.width: control.activeFocus ? 2 : 1
            border.color: control.activeFocus ? Kirigami.Theme.focusColor : Qt.rgba(1, 1, 1, 0.25)
        }
    }

    Component {
        id: buttonBackground
        Item {
            id: back
            required property Item control
            implicitWidth: implicitHeight
            implicitHeight: Math.round(Kirigami.Units.gridUnit * 2.5)
            Rectangle {
                anchors.fill: parent
                anchors.margins: 4
                radius: height / 2
                border.width: back.control.activeFocus || back.control.hovered ? 2 : 0
                border.color: Qt.rgba(1, 1, 1, 0.75)
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.lighter(Kirigami.Theme.focusColor, back.control.down ? 1.0 : 1.35) }
                    GradientStop { position: 1; color: Qt.darker(Kirigami.Theme.focusColor, 1.25) }
                }
            }
        }
    }

    // Wider than the screen, because everything shakes a bit after a wrong password
    Rectangle {
        x: -width / 4
        width: parent.width * 2
        height: parent.height
        color: Qt.rgba(0.07, 0.03, 0.04, 0.35)
    }

    RectangularShadow {
        anchors.fill: card
        radius: card.radius
        blur: 48
        offset.y: 16
        color: Qt.rgba(0, 0, 0, 0.5)
    }

    Rectangle {
        id: card
        objectName: "card"
        width: Math.min(root.width - Kirigami.Units.gridUnit, Kirigami.Units.gridUnit * 22)
        height: root.pad * 2 + prompts.implicitHeight + (root.showUserList ? userListView.height + root.gap : 0)
        x: Math.round((root.width - width) / 2)
        y: root.showUserList ? userListView.y - root.pad : Math.max(0, Math.round((root.screenHeight - height) * 0.47))
        radius: Math.round(Kirigami.Units.gridUnit * 1.4)
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.14)
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(0.25, 0.18, 0.2, 0.86) }
            GradientStop { position: 0.4; color: Qt.rgba(0.12, 0.085, 0.095, 0.9) }
            GradientStop { position: 1; color: Qt.rgba(0.1, 0.07, 0.08, 0.93) }
        }
    }

    UserList {
        id: userListView
        objectName: "userList"
        visible: root.showUserList && y > 0
        width: card.width - 2
        x: card.x + 1
        y: Math.max(1, Math.round((root.screenHeight - root.fullHeight) * 0.47)) + root.pad
        fontSize: root.fontSize
        // bubble up the signal
        onUserSelected: root.userSelected()
    }

    ColumnLayout {
        id: prompts
        x: card.x + root.pad
        y: root.showUserList ? userListView.y + userListView.height + root.gap : card.y + root.pad
        width: card.width - root.pad * 2
        spacing: root.gap

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 0
            visible: root.authenticationTypeItem !== null
            children: [root.authenticationTypeItem]
        }

        ColumnLayout {
            id: innerLayout
            Layout.fillWidth: true
            spacing: root.gap
        }

        // Always one line high, so the card doesn't jump when a message comes
        Item {
            Layout.fillWidth: true
            implicitHeight: Math.max(hint.implicitHeight, notificationsLabel.implicitHeight)

            PlasmaComponents3.Label {
                id: hint
                objectName: "hint"
                anchors.horizontalCenter: parent.horizontalCenter
                visible: notificationsLabel.text === ""
                // Only the screens with a password field have this property
                text: root["mainPasswordBox"]?.visible ? "Enter your password" : " "
                textFormat: Text.PlainText
                color: Qt.rgba(1, 1, 1, 0.65)
            }
            PlasmaComponents3.Label {
                id: notificationsLabel
                objectName: "message"
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
                color: "white"
                font.weight: Font.DemiBold

                SequentialAnimation {
                    id: bounceAnimation
                    NumberAnimation { target: notificationsLabel; property: "scale"; from: 1.0; to: 1.1; duration: Kirigami.Units.longDuration; easing.type: Easing.OutQuad }
                    NumberAnimation { target: notificationsLabel; property: "scale"; from: 1.1; to: 1.0; duration: Kirigami.Units.longDuration; easing.type: Easing.InQuad }
                }
            }
        }
    }

    RowLayout {
        id: actionItemsLayout
        objectName: "buttons"
        x: root.width - width - Math.round(Kirigami.Units.gridUnit * 2.6)
        y: root.screenHeight - height - Math.round(Kirigami.Units.gridUnit * 3.5)
        spacing: Math.round(Kirigami.Units.gridUnit * 0.8)
    }
}
