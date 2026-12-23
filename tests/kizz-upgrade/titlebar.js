// KWin script: writes to the journal how tall the title bar of Konsole's window is
workspace.windowList().forEach(function (w) {
    if (w.resourceClass.toString().indexOf("konsole") !== -1) {
        // Not print(): that is a debug message, and Fedora leaves those out of the journal
        console.error("kizz-title-bar " + Math.round(w.clientGeometry.y - w.frameGeometry.y));
    }
});
