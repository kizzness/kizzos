// KWin script: says how tall the title bar of Konsole's window is
workspace.windowList().forEach(function (w) {
    if (w.resourceClass.toString().indexOf("konsole") !== -1) {
        print("kizz-title-bar " + Math.round(w.clientGeometry.y - w.frameGeometry.y));
    }
});
