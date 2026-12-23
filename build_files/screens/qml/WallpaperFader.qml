/*
    SPDX-FileCopyrightText: KDE contributors (the original of this file)
    SPDX-FileCopyrightText: 2026 kizzOS

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick
import Qt5Compat.GraphicalEffects
import org.kde.kirigami as Kirigami

// Only for the lock screen: blurs the wallpaper behind the card. The sign-in screen has a program of its own for that
Item {
    id: wallpaperFader

    property Item clock
    property Item mainStack
    property Item footer
    property alias source: wallpaperBlur.source
    property bool alwaysShowClock: false
    property real factor: state === "on" ? 1 : 0

    state: "on"

    Behavior on factor {
        NumberAnimation { duration: Kirigami.Units.veryLongDuration * 2; easing.type: Easing.InOutQuad }
    }

    FastBlur {
        id: wallpaperBlur
        anchors.fill: parent
        radius: 50 * wallpaperFader.factor
    }
    Rectangle {
        anchors.fill: parent
        color: "black"
        opacity: 0.3 * wallpaperFader.factor
    }

    states: [
        State {
            name: "on"
            PropertyChanges { target: wallpaperFader.mainStack; opacity: 1 }
            PropertyChanges { target: wallpaperFader.footer; opacity: 1 }
            PropertyChanges { target: wallpaperFader.clock; opacity: 1 }
        },
        State {
            name: "off"
            PropertyChanges { target: wallpaperFader.mainStack; opacity: 0 }
            PropertyChanges { target: wallpaperFader.footer; opacity: 0 }
            PropertyChanges { target: wallpaperFader.clock; opacity: wallpaperFader.alwaysShowClock ? 1 : 0 }
        }
    ]
    transitions: Transition {
        NumberAnimation {
            targets: [wallpaperFader.mainStack, wallpaperFader.footer, wallpaperFader.clock]
            property: "opacity"
            duration: Kirigami.Units.veryLongDuration
            easing.type: Easing.InOutQuad
        }
    }
}
