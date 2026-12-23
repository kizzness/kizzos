// Plasma script: prints the taskbar and desktop settings as JSON. Changes nothing
function setting(widget, key) {
    return Array.from(widget.configKeys).indexOf(key) === -1 ? null : widget.readConfig(key, "");
}
var result = { panels: [], desktops: [] };
panels().forEach(function (panel) {
    var widgets = Array.from(panel.widgets()).sort(function (a, b) { return a.index - b.index; });
    result.panels.push({
        id: panel.id, location: panel.location, height: panel.height, hiding: panel.hiding,
        widgets: widgets.map(function (widget) {
            var found = { id: widget.id, type: widget.type };
            if (widget.type === "org.kde.plasma.icontasks") {
                widget.currentConfigGroup = ["General"];
                found.pins = setting(widget, "launchers") === null ? null : Array.from(widget.readConfig("launchers", []));
                found.iconSpacing = setting(widget, "iconSpacing");
                found.groupedTaskVisualization = setting(widget, "groupedTaskVisualization");
            }
            return found;
        })
    });
});
desktops().forEach(function (desktop) {
    var found = { id: desktop.id, plugin: desktop.wallpaperPlugin, image: null };
    if (found.plugin === "org.kde.image") {
        desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
        found.image = desktop.readConfig("Image", "");
    }
    result.desktops.push(found);
});
print(JSON.stringify(result));
