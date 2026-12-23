#!/usr/bin/env python3
"""Checks that the parts of Plasma we build on are still there, in KDE's source for the Plasma in the image.

Usage: test_upstream.py FOLDER, where FOLDER holds plasma-desktop, plasma-workspace and libplasma
"""
import pathlib, sys

TASKS = "plasma-desktop/applets/taskmanager/"
PANEL = "plasma-desktop/containments/panel/"
SHELL = "plasma-desktop/desktoppackage/contents/"
FACTS = [
    # What the pop-out helper finds in the panel
    (PANEL + "main.qml", 'child?.applet?.plasmoid?.pluginName', "widgets sit in containers with an applet property"),
    (PANEL + "main.qml", "applet.parent = container", "a widget's parent is its container"),
    (PANEL + "AppletContainer.qml", "PlasmaCore.Types.HiddenStatus", "hidden widgets take no room"),
    (TASKS + "qml/main.qml", "property alias taskList: taskList", "the list of buttons can be reached"),
    (TASKS + "qml/main.qml", "delegate: Task {", "buttons are direct children of that list"),
    (TASKS + "qml/Task.qml", "readonly property bool highlighted:", "a button knows it is pointed at"),
    (TASKS + "qml/Task.qml", "    Loader {\n        id: iconBox\n", "the icon sits in a Loader"),
    (TASKS + "qml/Task.qml", "        Kirigami.Icon {\n            id: icon\n\n            anchors.fill: parent\n", "the icon fills it"),
    (TASKS + "qml/Task.qml", 'source: "TaskBadgeOverlay.qml"', "the badge is in the same Loader"),
    ("plasma-desktop/applets/kickoff/main.qml", "        RowLayout {\n            id: iconLabelRow\n", "the Start button's row"),
    ("plasma-desktop/applets/kickoff/main.qml", "            Kirigami.Icon {\n                id: buttonIcon\n", "its icon"),
    ("plasma-desktop/applets/kickoff/main.qml", "Layout.minimumWidth: Layout.preferredWidth", "its width follows preferredWidth"),
    ("plasma-desktop/applets/kickoff/main.xml", 'name="menuLabel"', "its label setting"),
    (SHELL + "applet/CompactApplet.qml", "property Item expandedFeedback: expandedItem", "the square behind an open menu"),
    (SHELL + "applet/CompactApplet.qml", "compactRepresentation.parent = compactRepresentationParent", "its place"),
    # Settings and sizes
    (TASKS + "main.xml", '<entry name="iconSpacing" type="Int">', "icon spacing setting"),
    (TASKS + "main.xml", '<entry name="groupedTaskVisualization" type="Enum">', "group click setting"),
    (TASKS + "main.xml", '<entry name="launchers" type="StringList">', "pinned apps"),
    (TASKS + "qml/code/LayoutMetrics.js", "return tasks.height + horizontalMargins();", "width of a button"),
    (TASKS + "qml/code/LayoutMetrics.js", "* (tasks.vertical ? 1 : spacingAdjustment)", "spacing multiplies the margins"),
    (TASKS + "qml/main.qml", "Plasmoid.constraintHints: Plasmoid.CanFillArea", "buttons are as tall as the bar"),
    # What the theme draws
    (TASKS + "qml/Task.qml", 'imagePath: "widgets/tasks"', "button background comes from the theme"),
    (TASKS + "qml/Task.qml", 'frame.basePrefix: "focus"', "state of the active app"),
    (TASKS + "qml/code/TaskTools.js", '(prefix || "launcher") + "-hover"', "one hover look per state"),
    (TASKS + "qml/GroupExpanderOverlay.qml", '"group-expander-bottom"', "mark for several windows"),
    (TASKS + "qml/TaskProgressOverlay.qml", 'taskPrefix("progress"', "progress"),
    (SHELL + "views/Panel.qml", "prefix: ['floating', '']", "space around the bar"),
    (SHELL + "views/Panel.qml", '"solid/widgets/panel-background"', "bar without transparency"),
    (SHELL + "views/Panel.qml", "panel.visibilityMode != Panel.NormalPanel && floating", "a hiding bar always floats"),
    ("plasma-workspace/shell/panelshadows.cpp", '"shadow-topleft"', "shadow"),
    # Shortcuts, scripts, speed
    (TASKS + "backend.cpp", "QKeySequence(Qt::META | key)", "Win+1 to 9"),
    ("plasma-workspace/shell/shellcorona.cpp", "QString ShellCorona::evaluateScript", "scripts"),
    ("plasma-workspace/shell/scripting/scriptengine.cpp", "function ConfigFile(config, group)", "scripts can read settings"),
    ("libplasma/src/declarativeimports/kirigamiplasmastyle/units.cpp", "longDuration = qMax(1, longDuration)", "1 ms means animations are off"),
]


def check(folder):
    problems, texts = [], {}
    for name, piece, why in FACTS:
        path = folder / name
        if name not in texts:
            texts[name] = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.exists() else None
        if texts[name] is None:
            problems.append(f"{name} is gone ({why})")
        elif piece not in texts[name]:
            problems.append(f"{name}: changed ({why})")
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    found = check(pathlib.Path(sys.argv[1]))
    print("\n".join(found) or f"all {len(FACTS)} are still there")
    sys.exit(1 if found else 0)
