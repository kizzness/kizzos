// Runs the window helper against a pretend desktop: node test_windows.js
function check(code) {
    const same = (a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(JSON.stringify(a) + " should be " + JSON.stringify(b)); };
    const area = { x: 0, y: 0, width: 1366, height: 768 }, W = 683, H = 384, keys = {}, d1 = { id: 1 };
    const normal = () => ({ x: 100, y: 100, width: 600, height: 400 });
    const make = () => ({
        normalWindow: true, maximizable: true, minimizable: true, minimized: false, skipTaskbar: false, onAllDesktops: false,
        desktops: [d1], maximizeMode: 0, frameGeometry: normal(),
        setMaximize(v, h) { this.maximizeMode = v && h ? 3 : 0; this.frameGeometry = v ? Object.assign({}, area) : normal(); }
    });
    const wins = [make(), make(), make()], w = wins[0];
    const tile = (x, y, h) => function () { this.activeWindow.frameGeometry = { x, y, width: W, height: h }; };
    const workspace = {
        activeWindow: w, desktops: [d1], currentDesktop: d1, clientArea: () => area, windowList: () => wins.slice(),
        slotWindowQuickTileLeft: tile(0, 0, 768), slotWindowQuickTileRight: tile(W, 0, 768),
        slotWindowQuickTileTopLeft: tile(0, 0, H), slotWindowQuickTileTopRight: tile(W, 0, H),
        slotWindowQuickTileBottomLeft: tile(0, H, H), slotWindowQuickTileBottomRight: tile(W, H, H),
        slotToggleShowDesktop() {}, createDesktop(at, name) { this.desktops = this.desktops.concat({ name }); },
        removeDesktop(d) { this.desktops = this.desktops.filter((x) => x !== d); this.currentDesktop = this.desktops[0]; }
    };
    new Function("workspace", "KWin", "registerShortcut", code)(workspace, { MaximizeArea: 2 }, (n, t, k, f) => { keys[k] = f; return true; });
    const at = () => [w.frameGeometry.x, w.frameGeometry.y, w.frameGeometry.height];
    const down = () => wins.map((x) => x.minimized);

    keys["Meta+Up"](); same(w.maximizeMode, 3);
    keys["Meta+Down"](); same([w.maximizeMode, w.minimized], [0, false]);
    keys["Meta+Down"](); same(w.minimized, true); w.minimized = false;
    workspace.slotWindowQuickTileRight();
    keys["Meta+Up"](); same(at(), [W, 0, H]);
    keys["Meta+Down"](); same(at(), [W, 0, 768]);
    keys["Meta+Down"](); same(at(), [W, H, H]);
    keys["Meta+Down"](); same(w.minimized, true); w.minimized = false;
    wins[2].minimized = true;
    keys["Meta+M"](); same(down(), [true, true, true]);
    keys["Meta+Shift+M"](); same(down(), [false, false, true]);
    keys["Meta+Home"](); same(down(), [false, true, true]);
    keys["Meta+Home"](); same(down(), [false, false, true]);
    keys["Alt+Esc"](); same(workspace.activeWindow === wins[1], true);
    keys["Alt+Esc"](); same(workspace.activeWindow === w, true);
    keys["Meta+Ctrl+F4"](); same(workspace.desktops.length, 1);
    keys["Meta+Ctrl+D"](); same([workspace.desktops.length, workspace.currentDesktop === workspace.desktops[1]], [2, true]);
    keys["Meta+Ctrl+F4"](); same(workspace.desktops.length, 1);
    workspace.activeWindow = null;
    ["Meta+Up", "Meta+Down", "Meta+Home"].forEach((k) => keys[k]());
    return "window helper: all checks passed";
}

if (typeof require !== "undefined") {
    const path = require("path");
    const root = path.resolve(__dirname, "../..");
    console.log(check(require("fs").readFileSync(path.join(root, "system_files/usr/share/kwin/scripts/kizzos-windows/contents/code/main.js"), "utf8")));
}
