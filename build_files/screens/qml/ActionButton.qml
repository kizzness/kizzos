/*
    SPDX-FileCopyrightText: KDE contributors (the original of this file)
    SPDX-FileCopyrightText: 2026 kizzOS

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3

// A round button. What it does is written above it while the mouse or the keyboard is on it
PlasmaComponents3.AbstractButton {
    id: root

    readonly property bool lit: hovered || activeFocus

    implicitWidth: Math.round(Kirigami.Units.gridUnit * 2.6)
    implicitHeight: implicitWidth
    padding: 0
    hoverEnabled: true
    icon.width: Kirigami.Units.iconSizes.smallMedium
    icon.height: Kirigami.Units.iconSizes.smallMedium

    Accessible.name: text.replace(/&(?=\S)/, "")
    Kirigami.MnemonicData.enabled: root.enabled && root.visible
    Kirigami.MnemonicData.controlType: Kirigami.MnemonicData.SecondaryControl
    Kirigami.MnemonicData.label: root.text

    Shortcut {
        //in case of explicit & the button manages it by itself
        enabled: !(RegExp(/\&[^\&]/).test(root.text))
        sequence: root.Kirigami.MnemonicData.sequence
        onActivated: root.animateClick()
    }

    background: Rectangle {
        radius: width / 2
        border.width: root.activeFocus ? 2 : 1
        border.color: root.activeFocus ? Kirigami.Theme.focusColor : Qt.rgba(1, 1, 1, root.lit ? 0.4 : 0.18)
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, root.down ? 0.12 : root.lit ? 0.34 : 0.24) }
            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, root.lit ? 0.16 : 0.07) }
        }
    }

    contentItem: Item {
        Kirigami.Icon {
            anchors.centerIn: parent
            width: root.icon.width
            height: root.icon.height
            source: root.icon.name
            color: "white"
            isMask: true
        }
        PlasmaComponents3.Label {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.top
            anchors.bottomMargin: Kirigami.Units.smallSpacing * 2
            text: root.Kirigami.MnemonicData.richTextLabel
            textFormat: Text.StyledText
            color: "white"
            opacity: root.lit ? 1 : 0
        }
    }

    Keys.onEnterPressed: clicked()
    Keys.onReturnPressed: clicked()
}
