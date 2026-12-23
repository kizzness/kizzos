// SPDX-License-Identifier: GPL-2.0-or-later
// The kizzOS Start menu. It shows what KDE's own Start menu knows (org.kde.plasma.private.kicker), so apps, search,
// pinned apps and power buttons work the same. tests/kizz-start checks every name used from KDE.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.private.kicker as Kicker

PlasmoidItem {
    id: root

    width: Kirigami.Units.iconSizes.huge
    height: Kirigami.Units.iconSizes.huge

    readonly property Kicker.RootModel rootModel: Kicker.RootModel {
        autoPopulate: false
        appletInterface: root
        appNameFormat: 0 // just the name
        flat: true
        sorted: true
        showSeparators: false
        showTopLevelItems: true
        // Row 0 is then a list of every app
        showAllApps: true
        showAllAppsCategorized: false
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        showFavoritesPlaceholder: false
    }

    readonly property Kicker.RunnerModel runnerModel: Kicker.RunnerModel {
        appletInterface: root
        mergeResults: true
        favoritesModel: root.rootModel.favoritesModel
        query: root.fullRepresentationItem?.searchText.trim() ?? ""
        onRequestUpdateQuery: query => {
            if (root.fullRepresentationItem) {
                root.fullRepresentationItem.searchText = query;
            }
        }
    }

    function setUpPins(): void {
        rootModel.favoritesModel.initForClient(Plasmoid.configuration.favoritesClient);
        if (!Plasmoid.configuration.favoritesPortedToKAstats) {
            // Pinned apps are shared by all start menus, so there may be some already
            if (rootModel.favoritesModel.count < 1) {
                rootModel.favoritesModel.portOldFavorites(Plasmoid.configuration.favorites);
            }
            Plasmoid.configuration.favoritesPortedToKAstats = true;
        }
    }

    Plasmoid.icon: Plasmoid.configuration.icon
    toolTipMainText: "Start"
    toolTipSubText: ""
    preferredRepresentation: compactRepresentation

    compactRepresentation: StartButton {
        picture: Plasmoid.icon
        menuOpen: root.expanded
        // The panel keeps each widget in a container, side by side in one layout
        barHeight: Plasmoid.location === PlasmaCore.Types.BottomEdge ? root.parent?.parent?.height ?? 0 : 0
        onToggled: open => root.expanded = open
    }

    fullRepresentation: StartMenu {
        focus: true
        rootModel: root.rootModel
        runnerModel: root.runnerModel
        shown: root.expanded
        screenSize: Qt.size(root.screenGeometry.width, root.screenGeometry.height)
        onCloseWanted: root.expanded = false
    }

    // kizzos-look asks at every login whether this menu works: it writes something in "ask" and waits for the same
    // in "answer". If this file or one it uses can't be loaded there is no answer, and KDE's Start menu comes back
    Timer {
        interval: 500
        repeat: true
        running: Plasmoid.configuration.ask !== "" && Plasmoid.configuration.ask !== Plasmoid.configuration.answer
        onTriggered: {
            if (!root.fullRepresentationItem) {
                root.preloadFullRepresentation = true;
            }
            // A taskbar that is hidden gives its widgets no size, and without one Plasma doesn't make the button
            const button = root.compactRepresentationItem !== null || root.width <= 0 || root.height <= 0;
            if (button && root.fullRepresentationItem?.ready && root.rootModel.count > 0) {
                Plasmoid.configuration.answer = Plasmoid.configuration.ask;
                Plasmoid.configuration.writeConfig();
            }
        }
    }

    Component.onCompleted: {
        // Meta opens and closes
        activationTogglesExpanded = true;
        // After the script that added this widget has written its settings
        Qt.callLater(setUpPins);
    }
}
