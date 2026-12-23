// Plasma script: what a user would do by hand. PINS and WIDGET are filled in by upgrade.py
panels().forEach(function (panel) {
    var tasks = panel.widgets("org.kde.plasma.icontasks");
    if (tasks.length === 0) {
        return;
    }
    tasks[0].currentConfigGroup = ["General"];
    tasks[0].writeConfig("launchers", PINS);
    panel.addWidget(WIDGET);
});
