/*
    SPDX-FileCopyrightText: KDE contributors (the original of this file)
    SPDX-FileCopyrightText: 2026 kizzOS

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick
import Qt5Compat.GraphicalEffects
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3

// The account's picture in a ring, or its first letter, with the name below. The properties are the ones KDE's screens use
Item {
    id: wrapper

    readonly property bool softwareRendering: GraphicsInfo.api === GraphicsInfo.Software

    property bool isCurrent: true
    property string name
    property string userName
    property string avatarPath
    property string iconSource
    property bool needsPassword
    property var vtNumber
    property bool constrainText: true
    property alias nameFontSize: usernameDelegate.font.pointSize
    property real fontSize: Kirigami.Theme.defaultFont.pointSize + 2
    property real faceSize: Math.round(Kirigami.Units.gridUnit * 5.6)
    // For accounts without a picture, KDE's sign-in screen gives its own general one
    readonly property bool hasPicture: avatarPath !== "" && !avatarPath.endsWith("/.face.icon") && face.status !== Image.Error
    readonly property string letter: userName === "" ? "" : (Array.from(name.trim())[0] ?? "").toLocaleUpperCase()

    signal clicked()

    opacity: isCurrent ? 1.0 : 0.6
    Behavior on opacity {
        OpacityAnimator { duration: Kirigami.Units.longDuration }
    }

    Rectangle {
        id: disc
        anchors.top: parent.top
        // The names of all accounts stay on one line, also below the smaller pictures
        anchors.topMargin: 4 + wrapper.faceSize - width
        anchors.horizontalCenter: parent.horizontalCenter
        width: wrapper.isCurrent ? wrapper.faceSize : wrapper.faceSize - Kirigami.Units.gridUnit
        height: width
        radius: width / 2
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.26) }
            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0.07) }
        }
        Behavior on width {
            NumberAnimation { duration: Kirigami.Units.longDuration }
        }

        PlasmaComponents3.Label {
            anchors.centerIn: parent
            visible: !wrapper.hasPicture && wrapper.letter !== ""
            text: wrapper.letter
            textFormat: Text.PlainText
            color: "white"
            font.pixelSize: Math.round(disc.width * 0.42)
            font.weight: Font.Light
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.round(disc.width * 0.5)
            height: width
            visible: !wrapper.hasPicture && wrapper.letter === ""
            source: wrapper.iconSource || "user-identity"
        }
        Image {
            id: face
            anchors.fill: parent
            source: wrapper.avatarPath
            sourceSize: Qt.size(wrapper.faceSize * Screen.devicePixelRatio, wrapper.faceSize * Screen.devicePixelRatio)
            fillMode: Image.PreserveAspectCrop
            visible: wrapper.hasPicture
            // Without graphics acceleration the picture stays square, which is fine for an emergency
            layer.enabled: !wrapper.softwareRendering
            layer.effect: OpacityMask {
                maskSource: Rectangle { width: face.width; height: face.height; radius: width / 2 }
            }
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: width / 2
            color: "transparent"
            border.width: 3
            border.color: wrapper.isCurrent ? Kirigami.Theme.focusColor : Qt.rgba(1, 1, 1, 0.3)
        }
    }

    PlasmaComponents3.Label {
        id: usernameDelegate
        anchors.top: disc.bottom
        anchors.topMargin: Math.round(Kirigami.Units.gridUnit * 0.7)
        anchors.horizontalCenter: parent.horizontalCenter
        width: wrapper.constrainText ? parent.width - Kirigami.Units.largeSpacing : Math.min(implicitWidth, Kirigami.Units.gridUnit * 18)
        font.pointSize: wrapper.fontSize + 4
        font.underline: wrapper.activeFocus
        text: wrapper.name
        textFormat: Text.PlainText
        color: "white"
        elide: Text.ElideRight
        horizontalAlignment: Text.AlignHCenter
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onClicked: wrapper.clicked()
    }

    Keys.onSpacePressed: wrapper.clicked()

    Accessible.name: name
    Accessible.role: Accessible.Button
    function accessiblePressAction() { wrapper.clicked() }
}
