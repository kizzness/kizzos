import QtQuick

// The kizzOS icon rule: every icon sits on the same dark disc.
Rectangle {
    id: disc
    property string iconName
    property string appName
    width: 30
    height: 30
    radius: width / 2
    border.width: 1
    border.color: "#24ffffff"
    gradient: Gradient {
        GradientStop { position: 0; color: "#4b4146" }
        GradientStop { position: 1; color: "#2a2427" }
    }
    Accessible.ignored: true

    Image {
        anchors.centerIn: parent
        width: Math.round(disc.width * 0.62)
        height: width
        sourceSize: Qt.size(width, height)
        visible: disc.iconName !== ""
        source: disc.iconName !== "" ? "image://icon/" + encodeURIComponent(disc.iconName) : ""
    }
    Text {
        anchors.centerIn: parent
        visible: disc.iconName === ""
        text: disc.appName.charAt(0).toUpperCase()
        color: "#ffffff"
        font.pixelSize: Math.round(disc.width * 0.48)
        font.weight: Font.DemiBold
    }
}
