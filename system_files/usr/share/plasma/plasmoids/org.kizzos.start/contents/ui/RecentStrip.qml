// SPDX-License-Identifier: GPL-2.0-or-later
// The three newest files or apps, side by side
import QtQuick
import org.kde.kirigami as Kirigami

GridView {
    id: strip

    readonly property int columns: 3
    readonly property int shown: Math.min(count, columns)
    // Second line of each. Empty: the folder the file is in
    property string note: ""

    signal launched(int row)
    signal menuWanted(Item item, int row, point at)

    implicitHeight: cellHeight
    cellWidth: Math.max(1, Math.floor(width / columns))
    cellHeight: Kirigami.Units.iconSizes.medium + Kirigami.Units.largeSpacing
    // Everything after the third is below the edge and never made
    clip: true
    interactive: false
    cacheBuffer: 0
    activeFocusOnTab: true
    currentIndex: 0

    Keys.onLeftPressed: currentIndex = Math.max(0, currentIndex - 1)
    Keys.onRightPressed: currentIndex = Math.max(0, Math.min(shown - 1, currentIndex + 1))

    delegate: AppRow {
        id: line

        width: GridView.view?.cellWidth ?? 0
        height: GridView.view?.cellHeight ?? 0
        note: strip.note || (line.model.description ?? "")
        onLaunched: strip.launched(line.index)
        onMenuWanted: at => strip.menuWanted(line, line.index, at)
    }
}
