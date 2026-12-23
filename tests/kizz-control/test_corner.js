// Runs the corner script against a pretend desktop: node test_corner.js
function check(code) {
    const same = (a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(JSON.stringify(a) + " should be " + JSON.stringify(b)); };
    const open = (screen, free, height, change) => {
        let added;
        const w = Object.assign({ normalWindow: true, desktopFileName: "org.kizzos.Control", frameGeometry: { x: 5, y: 5, width: 440, height } }, change);
        new Function("workspace", "KWin", code)(
            { windowAdded: { connect(f) { added = f; } }, clientArea: (kind) => (kind === "screen" ? screen : free) },
            { PlacementArea: "free", ScreenArea: "screen" });
        added(w);
        return Object.values(w.frameGeometry);
    };
    const laptop = { x: 0, y: 0, width: 1366, height: 768 };
    same(open(laptop, laptop, 668), [918, 24, 440, 668]);                                       // hidden taskbar
    same(open(laptop, laptop, 930), [918, 8, 440, 684]);                                        // too tall: made to fit
    same(open(laptop, { x: 0, y: 0, width: 1366, height: 700 }, 668), [918, 24, 440, 668]);     // taskbar always shown
    const second = { x: 1366, y: 200, width: 1920, height: 1080 };
    same(open(second, second, 930), [2838, 274, 440, 930]);                                     // another screen
    same(open(laptop, laptop, 668, { desktopFileName: "org.kde.dolphin" }), [5, 5, 440, 668]);  // other apps stay
    same(open(laptop, laptop, 668, { normalWindow: false }), [5, 5, 440, 668]);
    return "corner script: all checks passed";
}

if (typeof require !== "undefined") {
    const path = require("path");
    const root = path.resolve(process.argv[2] || path.join(__dirname, ".."));
    console.log(check(require("fs").readFileSync(path.join(root, "system_files/usr/share/kwin/scripts/kizzos-corner/contents/code/main.js"), "utf8")));
}
