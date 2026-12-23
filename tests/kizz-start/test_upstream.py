#!/usr/bin/env python3
"""Checks that everything the Start menu uses from KDE is still in KDE's source for the Plasma in the image.

Usage: test_upstream.py FOLDER, where FOLDER holds plasma-desktop, plasma-workspace and libplasma
"""
import pathlib, re, sys

KICKER = "plasma-workspace/applets/kicker/"
QUICK = "libplasma/src/plasmaquick/"
EXTRAS = "libplasma/src/declarativeimports/plasmaextracomponents/"
SHELL = "plasma-desktop/desktoppackage/contents/applet/"
# Header: properties and methods the QML files use from it
MEMBERS = {
    KICKER + "abstractmodel.h": "count favoritesModel trigger refresh modelForRow",
    KICKER + "appsmodel.h": "autoPopulate flat sorted showSeparators showTopLevelItems appNameFormat appletInterface",
    KICKER + "rootmodel.h": "showAllApps showAllAppsCategorized showRecentApps showRecentDocs showPowerSession showFavoritesPlaceholder refreshed",
    KICKER + "runnermodel.h": "count favoritesModel appletInterface query mergeResults querying modelForRow requestUpdateQuery",
    KICKER + "runnermatchesmodel.h": "trigger",
    KICKER + "recentusagemodel.h": "shownItems OnlyApps OnlyDocs",
    KICKER + "systemmodel.h": "trigger",
    KICKER + "kastatsfavoritesmodel.h": "initForClient portOldFavorites isFavorite addFavorite removeFavorite moveRow",
    QUICK + "appletquickitem.h": "compactRepresentation compactRepresentationItem fullRepresentation fullRepresentationItem "
                                 "preferredRepresentation preloadFullRepresentation expanded activationTogglesExpanded",
    QUICK + "plasmoid/plasmoiditem.h": "toolTipMainText toolTipSubText screenGeometry",
    EXTRAS + "qmenu.h": "visualParent placement BottomPosedLeftAlignedPopup open openRelative addMenuItem removeMenuItem",
    EXTRAS + "qmenuitem.h": "text icon separator clicked",
    "libplasma/src/plasma/applet.h": "configuration icon location",
    "plasma-workspace/shell/scripting/widget.h": "id type globalShortcut index remove",
}
FACTS = [
    (KICKER + "rootmodel.cpp", "m_entryList.prepend(new AllAppsGroupEntry(this, allModel));", "row 0 is every app"),
    (KICKER + "rootmodel.cpp", "Q_EMIT refreshed();", "a new list is announced"),
    (KICKER + "abstractmodel.cpp", '"favoriteId"', "role"), (KICKER + "abstractmodel.cpp", '"decoration"', "role"),
    (KICKER + "abstractmodel.cpp", '"display"', "role"), (KICKER + "abstractmodel.cpp", '"description"', "role"),
    (KICKER + "abstractmodel.cpp", '"group"', "role"), (KICKER + "abstractmodel.cpp", '"actionList"', "role"),
    (KICKER + "abstractmodel.cpp", '"hasActionList"', "role"),
    (KICKER + "actionlist.cpp", '"_kicker_jumpListAction"', "an app's own actions"), (KICKER + "actionlist.cpp", '"addToTaskManager"', "pin to taskbar"),
    (KICKER + "actionlist.cpp", '"addToDesktop"', "add to desktop"), (KICKER + "actionlist.cpp", '"manageApplication"', "uninstall"),
    (KICKER + "recentusagemodel.cpp", '"openParentFolder"', "show in its folder"), (KICKER + "recentusagemodel.cpp", '"forget"', "remove from the list"),
    (KICKER + "systementry.cpp", '"lock-screen"', "power button"), (KICKER + "systementry.cpp", '"logout"', "power button"),
    (KICKER + "systementry.cpp", '"suspend"', "power button"), (KICKER + "systementry.cpp", '"reboot"', "power button"),
    (KICKER + "systementry.cpp", '"shutdown"', "power button"),
    (KICKER + "kastatsfavoritesmodel.cpp", '".favorites.instance-"', "how the order of the pinned apps is named"),
    ("plasma-workspace/shell/shellcorona.cpp", "org.kde.plasma.launchermenu", "Meta opens whatever says it is a start menu"),
    ("plasma-workspace/shell/scripting/widget.cpp", '"reorderApplets"', "a script can put a widget in its place"),
    ("plasma-workspace/shell/scripting/applet.cpp", "Q_EMIT configScheme->configChanged();", "a widget sees what a script writes"),
    ("plasma-desktop/containments/panel/main.qml", "applet.parent = container", "a widget's parent is its container"),
    (SHELL + "CompactApplet.qml", "property Item expandedFeedback: expandedItem", "the square behind an open menu"),
    (SHELL + "CompactApplet.qml", "compactRepresentation.parent = compactRepresentationParent", "its place"),
    (SHELL + "CompactApplet.qml", "Keys.onEscapePressed", "Escape closes the menu"),
    (EXTRAS + "qml/Highlight.qml", "property bool hovered", "the mark behind an app"), (EXTRAS + "qml/Highlight.qml", "property bool pressed", "same"),
    (EXTRAS + "qml/Highlight.qml", "property bool active", "same"),
    (EXTRAS + "qml/SearchField.qml", "PlasmaExtras.ActionTextField", "the search field is a text field"),
    (EXTRAS + "qml/ListSectionHeader.qml", "PlasmaComponents.ItemDelegate", "letters in the list"),
]


def check(folder):
    problems = []
    texts = {}
    def text(name):
        if name not in texts:
            path = folder / name
            texts[name] = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.exists() else ""
            if not texts[name]:
                problems.append(f"{name} is gone")
        return texts[name]
    for name, members in MEMBERS.items():
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text(name), flags=re.S)
        problems += [f"{name}: {m} is gone" for m in members.split() if code and not re.search(rf"\b{m}\b", code)]
    problems += [f"{name}: changed ({why})" for name, piece, why in FACTS if text(name) and piece not in text(name)]
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    found = check(pathlib.Path(sys.argv[1]))
    print("\n".join(found) or f"all {len(FACTS) + sum(len(m.split()) for m in MEMBERS.values())} are still there")
    sys.exit(1 if found else 0)
