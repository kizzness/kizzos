import QtQuick
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root

    readonly property string scene: root.configuration.Scene || "aqua"
    // Across, down and radius in the 1600 x 900 drawing, then seconds for one way up
    readonly property var bubbles: ({
        aqua: [[560, 380, 86, 7], [720, 520, 36, 11], [1090, 420, 58, 11], [250, 520, 46, 7], [1480, 520, 72, 7]],
        goo: [[880, 470, 70, 7], [270, 470, 92, 11], [1420, 250, 60, 7], [540, 250, 40, 11], [1040, 520, 30, 7], [90, 420, 44, 7], [1530, 640, 78, 11]]
    })[scene] || []
    readonly property bool wantsMovement: bubbles.length > 0 && root.configuration.Animate !== false
    // One slow clock drives everything. When it stops, nothing is redrawn at all.
    // It waits until we know that no window covers the desktop
    readonly property bool moving: wantsMovement && watcher.item !== null && !watcher.item.covered
    property real t: 0

    // From 0 to 1 and back, slow at both ends
    function sway(seconds) {
        return 0.5 - 0.5 * Math.cos(Math.PI * root.t / seconds);
    }

    Loader {
        id: watcher
        active: root.wantsMovement
        source: "Covered.qml"
    }

    Timer {
        interval: 40
        repeat: true
        running: root.moving
        onTriggered: root.t += 0.04
    }

    Rectangle {
        id: view
        anchors.fill: parent
        color: "#1a1a1a"
        clip: true

        // The drawing fills the screen and keeps its shape, like the picture behind it
        readonly property real unit: Math.max(width / 1600, height / 900)
        // Not left and top: every item in Qt already has those, and then nothing loads at all
        readonly property real startX: (width - 1600 * unit) / 2
        readonly property real startY: (height - 900 * unit) / 2

        Image {
            anchors.fill: parent
            visible: root.scene !== "bare"
            source: root.scene === "bare" ? "" : "../images/" + root.scene + ".png"
            fillMode: Image.PreserveAspectCrop
        }
        Image {
            visible: root.scene === "goo"
            source: visible ? "../images/fish.png" : ""
            x: view.startX + (500 + 260 * root.sway(24)) * view.unit
            y: view.startY + (320 - 40 * root.sway(24)) * view.unit
            width: 340 * view.unit
            height: 170 * view.unit
        }
        Repeater {
            model: root.bubbles
            Image {
                required property var modelData
                width: modelData[2] * 2.1 * view.unit
                height: width
                x: view.startX + modelData[0] * view.unit - width / 2
                y: view.startY + (modelData[1] - 46 * root.sway(modelData[3])) * view.unit - height / 2
                source: "../images/bubble.png"
            }
        }
    }
}
