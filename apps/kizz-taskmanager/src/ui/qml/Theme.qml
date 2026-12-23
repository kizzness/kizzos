pragma Singleton
import QtQuick

// The colors of the chosen look. Plasma fills the system palette from its color scheme, also while the window is open.
// Everything else is mixed from those, so it fits dark and light looks
QtObject {
    readonly property SystemPalette system: SystemPalette {}
    readonly property color window: system.window
    readonly property color panel: system.base
    readonly property color button: system.button
    readonly property color text: system.windowText
    readonly property color muted: system.placeholderText
    readonly property color accent: system.accent
    readonly property color accentText: system.highlightedText // for text on the accent color
    readonly property bool dark: luminance(window) < 0.18

    readonly property color buttonHover: mix(button, text, 0.08)
    readonly property color accentHover: Qt.lighter(accent, 1.1)
    // Numbers that stand out. The accent itself is too dark to read on a dark panel
    readonly property color loud: dark ? mix(accent, Qt.rgba(1, 1, 1, 1), 0.5) : mix(accent, Qt.rgba(0, 0, 0, 1), 0.2)
    readonly property color hover: fade(text, 0.07)
    readonly property color picked: fade(text, 0.12)
    readonly property color line: fade(text, 0.1)
    readonly property color edge: fade(text, 0.15)
    readonly property color dialogEdge: fade(text, 0.25)
    readonly property color empty: mix(panel, button, 0.6)
    readonly property color quiet: mix(button, text, 0.25)
    readonly property color dialog: mix(window, text, 0.04)
    readonly property color notice: dark ? "#e0a34a" : "#a86a10"
    readonly property color good: dark ? "#6fae7d" : "#3c8050"
    readonly property int radius: 16

    function mix(from, to, part) {
        return Qt.rgba(from.r + (to.r - from.r) * part, from.g + (to.g - from.g) * part, from.b + (to.b - from.b) * part, 1)
    }
    function fade(from, part) {
        return Qt.rgba(from.r, from.g, from.b, part)
    }
    function luminance(of) {
        const part = c => c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)
        return 0.2126 * part(of.r) + 0.7152 * part(of.g) + 0.0722 * part(of.b)
    }
    // Black or white, whichever can be read better on this color. It's never worse than 4.5 to 1
    function readable(back) {
        return luminance(back) > 0.179 ? "#000000" : "#ffffff"
    }
}
