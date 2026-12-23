pragma Singleton
import QtQuick

// The colors of the chosen look. Plasma fills the system palette from its color scheme, also while the window is open
QtObject {
    readonly property SystemPalette system: SystemPalette {}
    readonly property color window: system.window
    readonly property color panel: system.base
    readonly property color button: system.button
    readonly property color text: system.windowText
    readonly property color muted: system.placeholderText
    readonly property color accent: system.accent
    readonly property color accentText: system.highlightedText // for text on the accent color
    readonly property int corner: 16
}
