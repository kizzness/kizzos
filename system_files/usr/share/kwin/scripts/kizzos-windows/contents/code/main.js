// Window keys that KDE doesn't have, or that behave differently from Windows 10

var MAXIMIZED = 3;
var broughtDown = [];

function near(a, b) {
    return Math.abs(a - b) <= 24; // room for gaps and rounding
}

// "left", "right", "top-left", "top-right", "bottom-left", "bottom-right" or ""
function snapped(w) {
    var area = workspace.clientArea(KWin.MaximizeArea, w), g = w.frameGeometry;
    if (!near(g.width, area.width / 2)) return "";
    var side = near(g.x, area.x) ? "left" : near(g.x + g.width, area.x + area.width) ? "right" : "";
    if (!side) return "";
    if (near(g.height, area.height)) return side;
    if (!near(g.height, area.height / 2)) return "";
    if (near(g.y, area.y)) return "top-" + side;
    return near(g.y + g.height, area.y + area.height) ? "bottom-" + side : "";
}

function snap(where) {
    ({
        "left": workspace.slotWindowQuickTileLeft,
        "right": workspace.slotWindowQuickTileRight,
        "top-left": workspace.slotWindowQuickTileTopLeft,
        "top-right": workspace.slotWindowQuickTileTopRight,
        "bottom-left": workspace.slotWindowQuickTileBottomLeft,
        "bottom-right": workspace.slotWindowQuickTileBottomRight
    })[where].call(workspace);
}

function up() {
    var w = workspace.activeWindow;
    if (!w || !w.normalWindow) return;
    var at = snapped(w);
    if (at === "left" || at === "right") snap("top-" + at);
    else if (at.indexOf("bottom-") === 0) snap(at.slice(7));
    else if (w.maximizable) w.setMaximize(true, true);
}

function down() {
    var w = workspace.activeWindow;
    if (!w || !w.normalWindow) return;
    var at = snapped(w);
    if (w.maximizeMode === MAXIMIZED) w.setMaximize(false, false);
    else if (at === "left" || at === "right") snap("bottom-" + at);
    else if (at.indexOf("top-") === 0) snap(at.slice(4));
    else if (w.minimizable) w.minimized = true;
}

function here(w) {
    return w.normalWindow && !w.skipTaskbar &&
        (w.onAllDesktops || w.desktops.indexOf(workspace.currentDesktop) >= 0);
}

function minimizeAll(except) {
    broughtDown = workspace.windowList().filter(function (w) {
        return here(w) && !w.minimized && w.minimizable && w !== except;
    });
    broughtDown.forEach(function (w) { w.minimized = true; });
}

function bringBack() {
    var open = workspace.windowList();
    broughtDown.forEach(function (w) { if (open.indexOf(w) >= 0) w.minimized = false; });
    broughtDown = [];
}

// Win+Home: once to clear everything else away, again to bring it back
function onlyThis() {
    var w = workspace.activeWindow;
    if (!w || !w.normalWindow) return;
    var others = workspace.windowList().some(function (o) { return here(o) && !o.minimized && o !== w; });
    if (others) minimizeAll(w);
    else {
        bringBack();
        workspace.activeWindow = w;
    }
}

function nextWindow() {
    var all = workspace.windowList().filter(function (w) { return here(w) && !w.minimized; });
    if (all.length) workspace.activeWindow = all[(all.indexOf(workspace.activeWindow) + 1) % all.length];
}

function newDesktop() {
    var n = workspace.desktops.length;
    workspace.createDesktop(n, "Desktop " + (n + 1));
    if (workspace.desktops.length > n) workspace.currentDesktop = workspace.desktops[n];
}

function closeDesktop() {
    if (workspace.desktops.length > 1) workspace.removeDesktop(workspace.currentDesktop);
}

registerShortcut("Kizz Window Up", "Maximize, or move a snapped window up", "Meta+Up", up);
registerShortcut("Kizz Window Down", "Shrink, then minimize", "Meta+Down", down);
registerShortcut("Kizz Minimize All", "Minimize everything", "Meta+M", function () { minimizeAll(null); });
registerShortcut("Kizz Bring Back", "Bring minimized windows back", "Meta+Shift+M", bringBack);
registerShortcut("Kizz Only This", "Minimize all but this window", "Meta+Home", onlyThis);
registerShortcut("Kizz Peek", "Peek at the desktop", "Meta+,", function () { workspace.slotToggleShowDesktop(); });
registerShortcut("Kizz Next Window", "Cycle through windows", "Alt+Esc", nextWindow);
registerShortcut("Kizz New Desktop", "New virtual desktop", "Meta+Ctrl+D", newDesktop);
registerShortcut("Kizz Close Desktop", "Close this virtual desktop", "Meta+Ctrl+F4", closeDesktop);
