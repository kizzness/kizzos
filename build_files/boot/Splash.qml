// The screen between login and desktop. The same drawing as the startup screen: our logo, and a light running around it.
// One file for all looks. makeboot.py puts it into each look, with that look's pictures and background.
import QtQuick
import org.kde.kirigami as Kirigami

Rectangle {
    id: root

    // ksplashqml counts this up: 2 the screen is ready, 6 the desktop is there and this program ends
    property int stage

    color: "#120b0d" // this look's

    Item {
        id: content

        // Even numbers, so the logo and the ring have exactly the same middle
        readonly property int size: 2 * Math.round(Math.min(Kirigami.Units.gridUnit * 28, root.width, root.height) / 2)

        width: size
        height: size
        x: Math.round((root.width - size) / 2)
        y: Math.round((root.height - size) / 2)
        opacity: root.stage >= 2 ? 1 : 0

        // KWin fades the finished screen into the desktop, so it only has to appear here
        Behavior on opacity {
            NumberAnimation {
                duration: Kirigami.Units.veryLongDuration
                easing.type: Easing.OutQuad
            }
        }

        Image {
            anchors.fill: parent
            source: "images/logo.png"
            asynchronous: true
            mipmap: true
        }

        Image {
            anchors.fill: parent
            source: "images/ring.png"
            asynchronous: true
            mipmap: true

            // Drawn by the graphics side, so it keeps turning while the desktop loads
            RotationAnimator on rotation {
                from: 0
                to: 360
                duration: 2000
                loops: Animation.Infinite
                running: Kirigami.Units.longDuration > 1 // still, if movement is turned off
            }
        }
    }
}
