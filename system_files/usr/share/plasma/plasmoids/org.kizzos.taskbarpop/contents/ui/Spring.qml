// SPDX-License-Identifier: GPL-2.0-or-later
// The mockup's spring: 170 ms, cubic-bezier(.3, 2.2, .5, 1). Follows the system's animation speed
import QtQuick
import org.kde.kirigami as Kirigami

NumberAnimation {
    // Plasma reports 1 ms when animations are off
    readonly property bool off: Kirigami.Units.longDuration <= 1

    property: "scale"
    duration: Math.round(Kirigami.Units.longDuration * 0.85)
    easing.type: Easing.BezierSpline
    easing.bezierCurve: [0.3, 2.2, 0.5, 1, 1, 1]
}
