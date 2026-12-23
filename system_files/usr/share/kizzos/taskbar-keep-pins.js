// Plasma script: notes the pinned apps before a look replaces the taskbar. The new look's layout reads them back
var pins = null;
panels().forEach(function (panel) {
    panel.widgets().forEach(function (widget) {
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
ConfigFile("kizzosrc", "Taskbar").writeEntry("pins", pins ? JSON.stringify(pins) : "");
