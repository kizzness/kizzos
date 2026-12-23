// Runs the window reporter against a pretend KWin: node test_windows.js
function check(code) {
    const same = (a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(JSON.stringify(a) + " should be " + JSON.stringify(b)); };
    const signal = () => ({ f: [], connect(f) { this.f.push(f); }, fire(w) { this.f.forEach((f) => f(w)); } });
    const make = (o) => Object.assign({ pid: 10, desktopFileName: "com.discordapp.Discord", resourceClass: "discord", caption: "Discord",
        normalWindow: true, managed: true, deleted: false }, o);
    const wins = [make(), make({ dock: true }), make({ pid: 11, caption: "*notes.txt" }), make({ popupWindow: true }), make({ managed: false }),
        make({ pid: -1, desktopFileName: "", resourceClass: "", caption: "" }), make({ pid: -1 })];
    const sent = [], workspace = { windowAdded: signal(), windowRemoved: signal(), windowList: () => wins.slice() };
    new Function("workspace", "callDBus", code)(workspace, (...a) => { same(a.slice(0, 4), ["org.kizzos.Guard", "/Guard", "org.kizzos.Guard", "Windows"]); same(a.length, 5); sent.push(JSON.parse(a[4])); });
    const last = () => sent[sent.length - 1];

    // Reports at once. Only KWin's own nameless windows are left out: one without a program still counts
    same(sent.length, 1);
    same(last(), { version: 1, windows: [
        { pid: 10, desktop: "com.discordapp.Discord", class: "discord", normal: true, unsaved: false },
        { pid: 11, desktop: "com.discordapp.Discord", class: "discord", normal: true, unsaved: true },
        { pid: 0 - 1, desktop: "com.discordapp.Discord", class: "discord", normal: true, unsaved: false }], closed: null });
    same(JSON.stringify(sent).includes("notes.txt"), false);

    // Nobody hears about menus
    workspace.windowAdded.fire(make({ popupWindow: true }));
    workspace.windowRemoved.fire(make({ popupWindow: true }));
    same(sent.length, 1);

    // Closed, but KWin may still have it in its list
    const gone = wins[0];
    gone.deleted = true;
    workspace.windowRemoved.fire(gone);
    same([last().windows.length, last().closed.pid], [2, 10]);
    gone.deleted = false;
    workspace.windowRemoved.fire(gone);
    same([last().windows.length, last().closed.pid], [2, 10]);

    // Marks for unsaved changes, and titles that only look like it
    const mark = (caption) => { workspace.windowRemoved.fire(make({ caption })); return last().closed.unsaved; };
    ["*notes.txt", "\u25cf main.js - Code", "notes.txt *", "notes.txt * - Editor", "file [modified] - Vim"].forEach((t) => same([t, mark(t)], [t, true]));
    ["", "(1) Discord | #general", "\u2022 Discord", "2 * 3 = 6", "Song - Artist"].forEach((t) => same([t, mark(t)], [t, false]));
    return "window reporter: all checks passed";
}
if (typeof require === "function") {
    const fs = require("fs"), path = require("path");
    console.log(check(fs.readFileSync(process.argv[2] || path.join(__dirname, "../data/kizzos-guard/contents/code/main.js"), "utf8")));
}
