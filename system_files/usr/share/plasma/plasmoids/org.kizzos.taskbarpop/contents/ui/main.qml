// SPDX-License-Identifier: GPL-2.0-or-later
// Adds the kizzOS look to KDE's own taskbar and Start button on the same panel. It never replaces them:
// if a KDE update renames something used here, the icons just stop popping. tests/test_upstream.py checks the names.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    // Hidden widgets get no room in the panel. In edit mode Plasma shows them, so it can be removed there
    Plasmoid.status: PlasmaCore.Types.HiddenStatus
    preferredRepresentation: fullRepresentation
    fullRepresentation: Kirigami.Icon { source: Plasmoid.icon }

    readonly property bool wanted: Plasmoid.location === PlasmaCore.Types.BottomEdge
    // The panel keeps each widget in a container, side by side in one layout
    readonly property var widgets: Array.from(parent?.parent?.children ?? []).map(box => box?.applet).filter(w => w?.plasmoid)
    readonly property Item start: wanted ? find("org.kde.plasma.kickoff") : null
    readonly property Item taskList: wanted ? find("org.kde.plasma.icontasks")?.taskList ?? null : null

    function find(id: string): Item {
        return widgets.find(w => w.plasmoid.pluginName === id) ?? null;
    }

    function popOf(task: Item): Item {
        return Array.from(task.children).find(c => c instanceof Pop) ?? null;
    }

    function attach(): void {
        for (const task of Array.from(taskList?.children ?? [])) {
            if (task.highlighted === undefined || popOf(task)) {
                continue;
            }
            const box = Array.from(task.children).find(c => c instanceof Loader
                && Array.from(c.children).some(i => i instanceof Kirigami.Icon));
            if (box) {
                popComponent.createObject(task, {
                    task: task,
                    box: box,
                    icon: Array.from(box.children).find(i => i instanceof Kirigami.Icon)
                });
            }
        }
    }

    function detach(list: Item): void {
        for (const task of Array.from(list?.children ?? [])) {
            popOf(task)?.destroy();
        }
    }

    property Item attachedTo: null
    onTaskListChanged: {
        detach(attachedTo);
        attachedTo = taskList;
        attach();
    }
    Component.onDestruction: detach(attachedTo)

    Connections {
        target: root.taskList
        // New buttons announce themselves before their icon exists, so wait for the end of this round
        function onChildrenChanged(): void {
            Qt.callLater(root.attach);
        }
    }

    Component {
        id: popComponent
        Pop {}
    }

    StartButton {
        start: root.start
    }
}
