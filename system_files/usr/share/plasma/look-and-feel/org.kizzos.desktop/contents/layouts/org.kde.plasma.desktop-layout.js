// Desktop: our wallpaper
var all = desktops();
for (var i = 0; i < all.length; i++) {
    all[i].wallpaperPlugin = "org.kizzos.flow";
}

// Apps the user had pinned before, put here by /usr/libexec/kizzos-look. Used once
var pins = [
    "applications:org.kde.dolphin.desktop",
    "preferred://browser",
    "applications:org.kizzos.TaskManager.desktop",
    "applications:systemsettings.desktop"
];
var kept = ConfigFile("kizzosrc", "Taskbar");
try {
    pins = JSON.parse(kept.readEntry("pins"));
    kept.writeEntry("pins", "");
} catch (e) {
    // nothing kept
}

// Taskbar: bottom, floating, hidden until the mouse goes there
var bar = new Panel;
bar.location = "bottom";
bar.height = 60;
bar.floating = true;
bar.hiding = "autohide";

var start = bar.addWidget("org.kde.plasma.kickoff");
start.currentConfigGroup = ["General"];
start.writeConfig("icon", "kizz-start");
start.currentConfigGroup = ["Shortcuts"];
start.writeConfig("global", "Alt+F1");

var tasks = bar.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", pins);
tasks.writeConfig("iconSpacing", -1); // 50 px per app instead of 60 or more
tasks.writeConfig("groupedTaskVisualization", 1); // more than one window: a click shows them all, like Windows

bar.addWidget("org.kizzos.taskbarpop"); // icons pop out when pointed at
bar.addWidget("org.kde.plasma.marginsseparator");
bar.addWidget("org.kde.plasma.systemtray");
bar.addWidget("org.kde.plasma.digitalclock");
bar.addWidget("org.kde.plasma.showdesktop");
