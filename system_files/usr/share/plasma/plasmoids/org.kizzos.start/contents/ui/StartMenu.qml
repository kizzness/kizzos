// SPDX-License-Identifier: GPL-2.0-or-later
// The menu itself. Pages: "home" (pinned and recent), "all" (every app, A to Z) and, while searching, the results
import QtQuick
import QtQuick.Layouts
import org.kde.coreaddons as KCoreAddons
import org.kde.kcmutils as KCM
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.components as KirigamiComponents
import org.kde.plasma.components as PC3
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.private.kicker as Kicker

FocusScope {
    id: menu

    required property var rootModel
    required property var runnerModel
    property bool shown: false
    property size screenSize: Qt.size(0, 0)

    readonly property var pinnedModel: rootModel.favoritesModel
    property alias searchText: searchField.text
    readonly property bool searching: searchText.trim() !== ""
    property string page: "home"
    // Every app in one list. KDE's menu model makes a new one each time apps come or go
    property var allApps: null
    // Set once everything here has been made. See "answer" in main.qml
    property bool ready: false
    // Enter was pressed before the results were in
    property bool openFirst: false

    signal closeWanted()

    readonly property int maxWidth: screenSize.width > 0 ? screenSize.width - Kirigami.Units.gridUnit * 2 : 10000
    readonly property int maxHeight: screenSize.height > 0 ? screenSize.height - Kirigami.Units.gridUnit * 8 : 10000
    implicitWidth: Math.min(Kirigami.Units.gridUnit * 34, maxWidth)
    implicitHeight: Math.min(Kirigami.Units.gridUnit * 36, maxHeight)
    Layout.minimumWidth: implicitWidth
    Layout.preferredWidth: implicitWidth
    Layout.maximumWidth: implicitWidth
    Layout.minimumHeight: implicitHeight
    Layout.preferredHeight: implicitHeight
    Layout.maximumHeight: implicitHeight

    // ---- doing things

    // What was opened may take a moment, so the menu goes away either way. Only a search result can say that it opened
    // nothing: some put a new search in the field instead
    function launch(model: var, row: int): void {
        if (model && row >= 0) {
            const opened = model.trigger(row, "", null);
            if (opened || model !== results.model) {
                closeWanted();
            }
        }
    }

    function launchResult(): void {
        if (!searching) {
            return;
        }
        if (runnerModel.querying) {
            openFirst = true;
            patience.waited = 0;
            patience.restart();
        } else if (results.count > 0) {
            openFirst = false;
            launch(results.model, results.row);
        } else {
            // The search is done and found nothing
            openFirst = false;
        }
    }

    function reloadApps(): void {
        // Row 0 is "All Applications". The old list is gone by now, so let go of it first
        allApps = null;
        allApps = rootModel.modelForRow(0);
    }

    function reset(): void {
        openFirst = false;
        searchField.clear();
        page = "home";
        pinned.currentIndex = 0;
        pinned.positionViewAtBeginning();
        files.currentIndex = 0;
        apps.currentIndex = 0;
        searchField.forceActiveFocus();
    }

    function type(text: string): void {
        searchField.forceActiveFocus();
        searchField.insert(searchField.cursorPosition, text);
    }

    // Arrow keys between the parts of a page, from top to bottom
    function step(from: Item, by: int): void {
        const stops = searching ? [searchField]
            : page === "all" ? [pageButton, everyApp.item?.list, searchField]
            : [pageButton, pinned, files, apps, searchField];
        let i = stops.indexOf(from) + by;
        while (stops[i] && !(stops[i].visible && stops[i].count !== 0)) {
            i += by;
        }
        stops[i]?.forceActiveFocus(Qt.TabFocusReason);
    }

    onShownChanged: {
        if (shown) {
            searchField.forceActiveFocus();
        } else {
            reset();
        }
    }
    onSearchTextChanged: {
        openFirst = false;
        results.chosen = false;
        results.currentIndex = 0;
    }

    Component.onCompleted: {
        rootModel.refresh();
        reloadApps();
        ready = true;
    }

    Connections {
        target: menu.rootModel
        function onRefreshed(): void {
            menu.reloadApps();
        }
    }
    Connections {
        target: menu.runnerModel
        function onQueryingChanged(): void {
            if (menu.openFirst && !menu.runnerModel.querying) {
                menu.launchResult();
            }
        }
    }
    // Some searches look through files and take long. An app is opened without waiting for them. Apps come first in the
    // list, so if the first line isn't one they may not be in yet, and then it waits up to three times as long
    Timer {
        id: patience

        property int waited: 0

        interval: 600
        onTriggered: {
            if (!menu.openFirst) {
                return;
            }
            waited++;
            const app = (results.list.itemAtIndex(results.row)?.model.favoriteId ?? "") !== "";
            if (results.count > 0 && (app || waited >= 3)) {
                menu.openFirst = false;
                menu.launch(results.model, results.row);
            } else {
                patience.restart();
            }
        }
    }

    // Typing anywhere in the menu searches
    Keys.onPressed: event => {
        const plain = !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier));
        if (searchField.activeFocus || !plain) {
            return;
        }
        if (event.key === Qt.Key_Backspace) {
            searchField.forceActiveFocus();
            event.accepted = true;
        } else if (event.text.trim() !== "" && event.key !== Qt.Key_Escape && event.key !== Qt.Key_Delete) {
            type(event.text);
            event.accepted = true;
        }
    }

    // ---- right-click menu

    ItemMenu {
        id: itemMenu

        property var target: null
        property int row: -1
        property string pin: ""

        // KDE's actions in plain words. The ones that aren't here, like editing the menu entry, are left out
        readonly property var words: ({
            addToTaskManager: ["Pin to taskbar", "pin"],
            addToDesktop: ["Add to desktop", "user-desktop"],
            manageApplication: ["Uninstall…", "edit-delete"],
            openParentFolder: ["Show in its folder", "folder-open"],
            forget: ["Remove from this list", "list-remove"]
        })

        function openFor(item: Item, model: var, row: int, at: var, data: var): void {
            target = model;
            itemMenu.row = row;
            pin = String(data.favoriteId ?? "");
            // The recent apps leave out the first part, and then KDE doesn't see that an app is pinned already
            if (pin.endsWith(".desktop") && !pin.includes(":")) {
                pin = "applications:" + pin;
            }
            const favourites = menu.pinnedModel;
            const own = [], known = [], items = [{ id: "open", text: "Open", icon: "document-open" }];
            for (const action of Array.from((data.hasActionList ? data.actionList : null) ?? [])) {
                const id = action.actionId ?? "";
                if (id === "_kicker_jumpListAction") {
                    own.push({ id: id, text: action.text, icon: action.icon, argument: action.actionArgument });
                } else if (words[id]) {
                    known.push({ id: id, text: words[id][0], icon: words[id][1], argument: action.actionArgument });
                }
            }
            if (own.length > 0) {
                items.push({ separator: true }, ...own);
            }
            items.push({ separator: true });
            if (pin !== "" && favourites) {
                if (favourites.isFavorite(pin)) {
                    items.push({ id: "unpin", text: "Unpin from Start", icon: "window-unpin" });
                } else {
                    items.push({ id: "pin", text: "Pin to Start", icon: "window-pin" });
                }
            }
            if (model === favourites) {
                if (row > 0) {
                    items.push({ id: "earlier", text: "Move left", icon: "go-previous" });
                }
                if (row < favourites.count - 1) {
                    items.push({ id: "later", text: "Move right", icon: "go-next" });
                }
            }
            itemMenu.show(item, at, items.concat(known));
        }

        onChosen: entry => {
            const favourites = menu.pinnedModel;
            switch (entry.id) {
            case "open":
                menu.launch(target, row);
                break;
            case "pin":
                favourites.addFavorite(pin);
                break;
            case "unpin":
                favourites.removeFavorite(pin);
                break;
            case "earlier":
                favourites.moveRow(row, row - 1);
                break;
            case "later":
                favourites.moveRow(row, row + 1);
                break;
            default:
                if (target.trigger(row, entry.id, entry.argument ?? null) || entry.id === "openParentFolder") {
                    menu.closeWanted();
                }
            }
        }
    }

    // ---- what you see

    Kicker.RecentUsageModel {
        id: recentFiles
        favoritesModel: menu.pinnedModel
        shownItems: Kicker.RecentUsageModel.OnlyDocs
    }
    Kicker.RecentUsageModel {
        id: recentApps
        favoritesModel: menu.pinnedModel
        shownItems: Kicker.RecentUsageModel.OnlyApps
    }
    Kicker.SystemModel {
        id: systemModel
    }
    KCoreAddons.KUser {
        id: user
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.smallSpacing
        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: Kirigami.Units.largeSpacing

            Kirigami.Heading {
                Layout.fillWidth: true
                level: 3
                text: menu.searching ? "Results" : menu.page === "all" ? "All apps" : "Pinned"
                elide: Text.ElideRight
            }
            PC3.Button {
                id: pageButton
                visible: !menu.searching
                text: menu.page === "all" ? "Back" : "All apps"
                icon.name: menu.page === "all" ? "go-previous" : "view-list-text"
                onClicked: menu.page = menu.page === "all" ? "home" : "all"
                Keys.onReturnPressed: clicked()
                Keys.onEnterPressed: clicked()
                Keys.onDownPressed: menu.step(pageButton, 1)
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
                anchors.fill: parent
                spacing: Kirigami.Units.smallSpacing
                visible: !menu.searching && menu.page === "home"

                PC3.ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: pinned.count > 0
                    PC3.ScrollBar.horizontal.policy: PC3.ScrollBar.AlwaysOff

                    GridView {
                        id: pinned

                        clip: true
                        focus: true
                        activeFocusOnTab: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: menu.pinnedModel
                        currentIndex: 0
                        // Room for the scroll bar, so nothing moves when it comes
                        cellWidth: Math.max(1, Math.floor((width - Kirigami.Units.gridUnit) / 5))
                        cellHeight: Kirigami.Units.iconSizes.large + Kirigami.Units.gridUnit * 2 + Kirigami.Units.largeSpacing

                        // Only when the grid itself has nowhere left to go
                        Keys.priority: Keys.AfterItem
                        Keys.onUpPressed: menu.step(pinned, -1)
                        Keys.onDownPressed: menu.step(pinned, 1)

                        delegate: AppTile {
                            id: tile
                            width: GridView.view?.cellWidth ?? 0
                            height: GridView.view?.cellHeight ?? 0
                            onLaunched: menu.launch(menu.pinnedModel, tile.index)
                            onMenuWanted: at => itemMenu.openFor(tile, menu.pinnedModel, tile.index, at, tile.model)
                        }
                    }
                }

                PC3.Label {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: pinned.count === 0
                    text: "Right-click an app and choose “Pin to Start” to keep it here."
                    wrapMode: Text.Wrap
                    horizontalAlignment: Text.AlignHCenter
                    opacity: 0.7
                }

                Kirigami.Heading {
                    Layout.fillWidth: true
                    Layout.leftMargin: Kirigami.Units.largeSpacing
                    level: 4
                    visible: files.count > 0 || apps.count > 0
                    text: "Pick up where you left off"
                    elide: Text.ElideRight
                }
                RecentStrip {
                    id: files
                    Layout.fillWidth: true
                    visible: count > 0
                    model: recentFiles
                    Keys.onUpPressed: menu.step(files, -1)
                    Keys.onDownPressed: menu.step(files, 1)
                    onLaunched: row => menu.launch(recentFiles, row)
                    onMenuWanted: (item, row, at) => itemMenu.openFor(item, recentFiles, row, at, item.model)
                }
                RecentStrip {
                    id: apps
                    Layout.fillWidth: true
                    visible: count > 0
                    model: recentApps
                    note: "App"
                    Keys.onUpPressed: menu.step(apps, -1)
                    Keys.onDownPressed: menu.step(apps, 1)
                    onLaunched: row => menu.launch(recentApps, row)
                    onMenuWanted: (item, row, at) => itemMenu.openFor(item, recentApps, row, at, item.model)
                }
            }

            // Made when it is first looked at and thrown away when the menu closes
            Loader {
                id: everyApp
                anchors.fill: parent
                active: menu.page === "all"
                visible: active && !menu.searching
                sourceComponent: AppList {
                    id: appList
                    model: menu.allApps
                    letters: true
                    Keys.onUpPressed: menu.step(appList.list, -1)
                    Keys.onDownPressed: menu.step(appList.list, 1)
                    onLaunched: row => menu.launch(menu.allApps, row)
                    onMenuWanted: (item, row, at) => itemMenu.openFor(item, menu.allApps, row, at, item.model)
                }
            }

            AppList {
                id: results
                anchors.fill: parent
                visible: menu.searching
                // "count" makes this look again once the first search has made its list
                model: menu.searching && menu.runnerModel.count > 0 ? menu.runnerModel.modelForRow(0) : null
                notes: true
                alwaysSelected: true
                onLaunched: row => menu.launch(results.model, row)
                onMenuWanted: (item, row, at) => itemMenu.openFor(item, results.model, row, at, item.model)
            }
            PC3.Label {
                anchors.centerIn: parent
                visible: menu.searching && results.count === 0 && !menu.runnerModel.querying
                text: "Nothing with that name."
                opacity: 0.7
            }
        }

        PlasmaExtras.SearchField {
            id: searchField
            Layout.fillWidth: true
            focus: true
            placeholderText: "Search apps and files"
            Accessible.name: "Search apps and files"
            onAccepted: menu.launchResult()
            Keys.onUpPressed: {
                if (menu.searching) {
                    results.choose(-1);
                } else {
                    menu.step(searchField, -1);
                }
            }
            // From the empty field into the page, at its top
            Keys.onDownPressed: {
                if (menu.searching) {
                    results.choose(1);
                } else {
                    menu.step(pageButton, 1);
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            KirigamiComponents.AvatarButton {
                id: avatar
                Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                text: "Your account"
                name: user.fullName || user.loginName
                source: user.faceIconUrl
                // The picture keeps its file name when it changes
                cache: false
                onClicked: {
                    KCM.KCMLauncher.openSystemSettings("kcm_users");
                    menu.closeWanted();
                }
                Keys.onReturnPressed: clicked()
                Keys.onEnterPressed: clicked()
            }
            PC3.Label {
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.smallSpacing
                text: avatar.name
                textFormat: Text.PlainText
                elide: Text.ElideRight
            }

            Repeater {
                model: systemModel
                delegate: PC3.ToolButton {
                    id: power

                    required property var model
                    required property int index

                    // KDE lists only what this computer can do. Hibernating and the like stay out
                    text: ({
                        "lock-screen": "Lock",
                        "logout": "Sign out",
                        "suspend": "Sleep",
                        "reboot": "Restart",
                        "shutdown": "Shut down"
                    })[model.favoriteId] ?? ""
                    visible: text !== ""
                    icon.name: model.decoration
                    display: PC3.ToolButton.IconOnly
                    onClicked: {
                        menu.closeWanted();
                        systemModel.trigger(power.index, "", null);
                    }
                    Keys.onReturnPressed: clicked()
                    Keys.onEnterPressed: clicked()

                    PC3.ToolTip.text: text
                    PC3.ToolTip.delay: Kirigami.Units.toolTipDelay
                    PC3.ToolTip.visible: hovered || visualFocus
                }
            }
        }
    }
}
