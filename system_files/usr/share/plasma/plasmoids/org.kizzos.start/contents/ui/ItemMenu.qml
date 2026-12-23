// SPDX-License-Identifier: GPL-2.0-or-later
// The right-click menu. Entries are plain objects: { id, text, icon, argument } or { separator: true }
import QtQuick
import org.kde.plasma.extras as PlasmaExtras

Item {
    id: root

    property var entries: []

    signal chosen(var entry)

    visible: false

    function show(item: Item, at: var, items: var): void {
        entries = [];
        popup.visualParent = item;
        entries = items;
        if (at.x < 0) {
            popup.openRelative();
        } else {
            popup.open(at.x, at.y);
        }
    }

    PlasmaExtras.Menu {
        id: popup
        placement: PlasmaExtras.Menu.BottomPosedLeftAlignedPopup
    }

    Instantiator {
        model: root.entries
        delegate: PlasmaExtras.MenuItem {
            required property var modelData

            text: modelData.text ?? ""
            icon: modelData.icon ?? null
            separator: modelData.separator ?? false
            onClicked: root.chosen(modelData)
        }
        onObjectAdded: (index, object) => popup.addMenuItem(object)
        onObjectRemoved: (index, object) => popup.removeMenuItem(object)
    }
}
