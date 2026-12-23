// Plasma script: notes the pinned apps before a look replaces the taskbar, and the order of those in Start. The new look's layout reads them back
var pins = null, order = "";
panels().forEach(function (panel) {
    panel.widgets().forEach(function (widget) {
        if (widget.type === "org.kde.plasma.kickoff") {
            order = order || widget.type + ".favorites.instance-" + widget.id;
        } else if (widget.type === "org.kizzos.start") {
            widget.currentConfigGroup = ["General"];
            order = order || String(widget.readConfig("favoritesClient", ""));
        }
        if (pins || (widget.type !== "org.kde.plasma.icontasks" && widget.type !== "org.kde.plasma.taskmanager")) {
            return;
        }
        widget.currentConfigGroup = ["General"];
        // Not in the settings: the user never changed the pins
        if (Array.from(widget.configKeys).indexOf("launchers") !== -1) {
            pins = Array.from(widget.readConfig("launchers", []));
        }
    });
});
var kept = ConfigFile("kizzosrc", "Taskbar");
kept.writeEntry("pins", pins ? JSON.stringify(pins) : "");
kept.writeEntry("order", order);
