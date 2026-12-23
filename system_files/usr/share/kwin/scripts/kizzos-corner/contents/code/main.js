// Opens Control Center at the bottom right. Apps can't choose their own place on Wayland.
// It only happens when the window opens, so it can still be moved and resized.

var GAP = 8;
var TASKBAR = 68; // a hidden taskbar isn't part of KWin's free area, so its room is kept here

workspace.windowAdded.connect(function (w) {
    if (!w || !w.normalWindow || w.desktopFileName !== "org.kizzos.Control") return;
    var free = workspace.clientArea(KWin.PlacementArea, w), screen = workspace.clientArea(KWin.ScreenArea, w);
    var bottom = Math.min(free.y + free.height, screen.y + screen.height - TASKBAR) - GAP;
    var g = w.frameGeometry, height = Math.min(g.height, bottom - free.y - GAP);
    w.frameGeometry = { x: free.x + free.width - g.width - GAP, y: bottom - height, width: g.width, height: height };
});
