/*
    SPDX-FileCopyrightText: KDE contributors (the original of this file)
    SPDX-FileCopyrightText: 2026 kizzOS

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick
import Qt5Compat.GraphicalEffects
import org.kde.kirigami as Kirigami
import org.kde.plasma.clock as PlasmaClock
import org.kde.plasma.components as PlasmaComponents3

// Big in the lower left corner while nobody is there, small once the password card is shown.
// KDE's screens center their clock and set its height above the card (y). So this item is only a thin line across the
// screen, and the texts find their own place from there.
Item {
    id: root

    readonly property bool softwareRendering: GraphicsInfo.api === GraphicsInfo.Software
    // Both screens call it that: true once a key was pressed or the mouse moved
    readonly property bool awake: parent?.uiVisible ?? false
    readonly property real margin: Kirigami.Units.gridUnit * 3.5
    readonly property real screenHeight: parent?.height ?? 0
    readonly property int normal: Kirigami.Theme.defaultFont.pointSize
    readonly property string time: Qt.formatTime(timeSource.dateTime, Qt.locale(), Locale.ShortFormat)
    // The year isn't needed here, where the language puts it at the end
    readonly property string date: Qt.locale().toString(timeSource.dateTime, Qt.locale().dateFormat(Locale.LongFormat).replace(/,?\s+y+$/, ""))

    width: parent?.width ?? 0
    height: 2

    component Line: PlasmaComponents3.Label {
        textFormat: Text.PlainText
        color: "white"
        renderType: Text.NativeRendering
        style: root.softwareRendering ? Text.Outline : Text.Normal
        styleColor: root.softwareRendering ? "black" : "transparent"
    }

    component Face: Column {
        id: face
        property bool shown
        x: root.margin
        y: root.screenHeight - root.y - height - root.margin
        opacity: shown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity {
            NumberAnimation { duration: Kirigami.Units.veryLongDuration; easing.type: Easing.InOutQuad }
        }
    }

    Face {
        objectName: "bigClock"
        shown: !root.awake
        layer.enabled: !root.softwareRendering
        layer.effect: DropShadow { radius: 12; samples: 25; verticalOffset: 1; color: Qt.rgba(0, 0, 0, 0.55); transparentBorder: true }
        Line { text: root.time; font.pointSize: Math.round(root.normal * 7.8); font.weight: Font.Light }
        Line { text: root.date; font.pointSize: Math.round(root.normal * 1.9); leftPadding: Kirigami.Units.smallSpacing }
    }

    Face {
        objectName: "smallClock"
        shown: root.awake
        Line { text: root.time; font.pointSize: Math.round(root.normal * 2.3); font.weight: Font.Light }
        Line { text: root.date }
    }

    PlasmaClock.Clock {
        id: timeSource
        trackSeconds: Qt.locale().timeFormat(Locale.ShortFormat).includes("s")
    }
}
