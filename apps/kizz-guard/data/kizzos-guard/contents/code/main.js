// Tells Background Guard which windows are open, each time one opens or closes. It changes nothing.
// Titles stay here: only "this one had a mark for unsaved changes" is passed on.

// KWin's own windows, like the red line around pinned ones, have no program and no name
function drawnByKWin(w) {
    return !(w.pid > 0) && !w.resourceClass && !w.desktopFileName;
}

function counts(w) {
    return !!w && !w.deleted && w.managed && !drawnByKWin(w) && !(w.desktopWindow || w.dock || w.popupWindow || w.tooltip || w.notification ||
        w.criticalNotification || w.onScreenDisplay || w.appletPopup || w.inputMethod);
}

// "*notes.txt", "notes.txt *", "● main.js", "file [modified]"
function unsaved(title) {
    return /^\s*[*●]|[*●]\s*$|\*\s+[-–—]\s|\[(modified|\*)\]/i.test(String(title || ""));
}

function describe(w) {
    return {
        pid: Number(w.pid) || 0,
        desktop: String(w.desktopFileName || ""),
        "class": String(w.resourceClass || ""),
        normal: !!w.normalWindow,
        unsaved: unsaved(w.caption)
    };
}

function report(closed) {
    var open = workspace.windowList().filter(function (w) { return w !== closed && counts(w); }).map(describe);
    callDBus("org.kizzos.Guard", "/Guard", "org.kizzos.Guard", "Windows",
        JSON.stringify({ version: 1, windows: open, closed: closed ? describe(closed) : null }));
}

workspace.windowAdded.connect(function (w) { if (counts(w)) report(null); });
workspace.windowRemoved.connect(function (w) {
    // A closed window already counts as deleted, so only its kind matters here
    if (w && !w.popupWindow && !w.tooltip && !w.notification && !w.onScreenDisplay && !drawnByKWin(w)) report(w);
});
report(null);
