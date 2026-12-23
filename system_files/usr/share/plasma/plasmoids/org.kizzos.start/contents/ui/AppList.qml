// SPDX-License-Identifier: GPL-2.0-or-later
// A long list of apps. Only the lines that can be seen are made
import QtQuick
import org.kde.plasma.components as PC3
import org.kde.plasma.extras as PlasmaExtras

PC3.ScrollView {
    id: scroll

    property alias model: list.model
    property alias count: list.count
    property alias currentIndex: list.currentIndex
    readonly property alias list: list
    property bool letters: false
    property bool notes: false
    // The keyboard stays in the search field while this list shows the results
    property bool alwaysSelected: false
    // The arrow keys were used. Until then the first line counts: when better results come in above the marked line, Qt
    // keeps the old line marked and moves it down
    property bool chosen: false
    readonly property int row: chosen || list.activeFocus ? Math.max(0, list.currentIndex) : 0

    signal launched(int row)
    signal menuWanted(Item item, int row, point at)

    function choose(by: int): void {
        if (list.count > 0) {
            const next = Math.max(0, Math.min(list.count - 1, row + by));
            chosen = true;
            list.currentIndex = next;
        }
    }

    function backToFirst(): void {
        if (alwaysSelected && !chosen && !list.activeFocus) {
            list.currentIndex = 0;
        }
    }

    PC3.ScrollBar.horizontal.policy: PC3.ScrollBar.AlwaysOff

    ListView {
        id: list

        clip: true
        focus: true
        activeFocusOnTab: true
        // KDE's Start menu has this off too: reused lines go wrong when the list gets another model
        reuseItems: false
        boundsBehavior: Flickable.StopAtBounds
        highlightMoveDuration: 0
        currentIndex: 0
        onCountChanged: {
            if (count > 0 && currentIndex < 0) {
                currentIndex = 0;
            }
        }

        // Later, because Qt is still working on the list here
        onCurrentIndexChanged: Qt.callLater(scroll.backToFirst)

        section.property: scroll.letters ? "group" : ""
        section.delegate: PlasmaExtras.ListSectionHeader {
            required property string section

            width: list.width
            text: section === "#" ? "0 – 9" : section === "&" ? "Other" : section
        }

        delegate: AppRow {
            id: line

            width: ListView.view?.width ?? 0
            note: scroll.notes ? (line.model.group ?? "") : ""
            selected: scroll.alwaysSelected && line.index === scroll.row
            onLaunched: scroll.launched(line.index)
            onMenuWanted: at => scroll.menuWanted(line, line.index, at)
        }
    }
}
