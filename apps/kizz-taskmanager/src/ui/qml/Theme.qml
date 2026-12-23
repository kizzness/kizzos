pragma Singleton
import QtQuick

QtObject {
    readonly property color window: "#211719"
    readonly property color panel: "#1b181a"
    readonly property color button: "#3a3336"
    readonly property color buttonHover: "#4a4145"
    readonly property color text: "#f6f0f2"
    readonly property color muted: "#b8aaaf"
    readonly property color accent: "#d02031"
    readonly property color accentHover: "#db3344"
    // Red text on dark needs to be lighter than the red of a button.
    readonly property color accentText: "#ff8f98"
    readonly property color line: "#ffffff1a"
    readonly property color hover: "#12ffffff"
    readonly property color picked: "#1fffffff"
    readonly property int radius: 16
}
