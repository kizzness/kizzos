// Plasma script: brings the taskbar of an earlier kizzOS up to date. Pins, order and extra widgets stay
panels().forEach(function (panel) {
    var tasks = panel.widgets("org.kde.plasma.icontasks");
    if (panel.location !== "bottom" || tasks.length === 0) {
        return;
    }
    if (panel.height === 52) { // the size kizzOS set before
        panel.height = 60;
    }
    tasks[0].currentConfigGroup = ["General"];
    var changed = Array.from(tasks[0].configKeys);
    if (changed.indexOf("iconSpacing") === -1) {
        tasks[0].writeConfig("iconSpacing", -1);
    }
    if (changed.indexOf("groupedTaskVisualization") === -1) {
        tasks[0].writeConfig("groupedTaskVisualization", 1);
    }
    if (panel.widgets("org.kizzos.taskbarpop").length === 0) {
        panel.addWidget("org.kizzos.taskbarpop");
    }
});
