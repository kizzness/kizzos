// Runs our Plasma scripts against a pretend Plasma. Usage: node test_layout.js
"use strict";

function widget(type, settings) {
    const all = settings || {};
    let group = "";
    const own = () => (all[group] = all[group] || {});
    return {
        type, all,
        set currentConfigGroup(g) { group = g.join("/"); },
        get configKeys() { return Object.keys(own()); },
        readConfig: (key, other) => key in own() ? own()[key] : other,
        writeConfig: (key, value) => { own()[key] = value; }
    };
}

function plasma(old) {
    const files = {}, list = old || [], desks = [{}, {}];
    const env = {
        files, list, desks,
        desktops: () => desks,
        panels: () => list,
        ConfigFile: (name, group) => {
            const file = files[name + "/" + group] = files[name + "/" + group] || {};
            return { readEntry: k => k in file ? file[k] : "", writeEntry: (k, v) => { file[k] = v; } };
        },
        Panel: function () { const p = panel([]); list.push(p); return p; }
    };
    return env;
}

function panel(widgets, more) {
    return Object.assign({
        location: "bottom", height: 0, all: widgets,
        widgets: type => widgets.filter(w => type === undefined || w.type === type),
        addWidget: type => { const w = widget(type); widgets.push(w); return w; }
    }, more);
}

function run(code, env) {
    new Function("desktops", "panels", "ConfigFile", "Panel", code)(env.desktops, env.panels, env.ConfigFile, env.Panel);
}

function tests(layout, keep, update) {
    const TASKS = "org.kde.plasma.icontasks", POP = "org.kizzos.taskbarpop";
    const same = (a, b, what) => {
        if (JSON.stringify(a) !== JSON.stringify(b)) {
            throw new Error(`${what}: got ${JSON.stringify(a)}, wanted ${JSON.stringify(b)}`);
        }
    };
    const pinsOf = env => env.list[0].widgets(TASKS)[0].all.General.launchers;
    const cases = {
        "a new user gets our taskbar": () => {
            const env = plasma();
            run(layout, env);
            const bar = env.list[0];
            same([bar.location, bar.height, bar.floating, bar.hiding], ["bottom", 60, true, "autohide"], "bar");
            same(bar.all.map(w => w.type), ["org.kde.plasma.kickoff", TASKS, POP, "org.kde.plasma.marginsseparator",
                "org.kde.plasma.systemtray", "org.kde.plasma.digitalclock", "org.kde.plasma.showdesktop"], "widgets");
            same(pinsOf(env).length, 4, "pins");
            same(env.desks.every(d => d.wallpaperPlugin === "org.kizzos.flow"), true, "wallpaper");
        },
        "changed pins survive a new layout, once": () => {
            const mine = ["applications:steam.desktop", "file:///home/me/a,b.desktop"];
            const env = plasma([panel([widget("org.kde.plasma.digitalclock")]), panel([widget(TASKS, { General: { launchers: mine } })])]);
            run(keep, env);
            env.list.length = 0;
            run(layout, env);
            same(pinsOf(env), mine, "kept pins");
            env.list.length = 0;
            run(layout, env);
            same(pinsOf(env).length, 4, "pins the second time");
        },
        "someone who removed every pin gets none back": () => {
            const env = plasma([panel([widget(TASKS, { General: { launchers: [] } })])]);
            run(keep, env);
            env.list.length = 0;
            run(layout, env);
            same(pinsOf(env), [], "pins");
        },
        "untouched pins give ours, also with old notes around": () => {
            const env = plasma([panel([widget(TASKS)])]);
            env.ConfigFile("kizzosrc", "Taskbar").writeEntry("pins", '["old"]');
            run(keep, env);
            env.list.length = 0;
            run(layout, env);
            same(pinsOf(env).length, 4, "pins");
        },
        "damaged notes don't break the layout": () => {
            const env = plasma();
            env.ConfigFile("kizzosrc", "Taskbar").writeEntry("pins", "[");
            run(layout, env);
            same(pinsOf(env).length, 4, "pins");
        },
        "an earlier kizzOS is updated in place": () => {
            const mine = ["applications:steam.desktop"];
            const env = plasma([panel([widget(TASKS, { General: { launchers: mine } }), widget("my.widget")], { height: 52, hiding: "none" })]);
            run(update, env);
            run(update, env);
            const bar = env.list[0];
            same([bar.height, bar.hiding], [60, "none"], "bar");
            same(bar.all.map(w => w.type), [TASKS, "my.widget", POP], "widgets");
            same(bar.all[0].all.General, { launchers: mine, iconSpacing: -1, groupedTaskVisualization: 1 }, "settings");
        },
        "the user's own choices win in an update": () => {
            const env = plasma([
                panel([widget(TASKS, { General: { iconSpacing: 3, groupedTaskVisualization: 0 } })], { height: 80 }),
                panel([widget(TASKS)], { location: "left", height: 52 }),
                panel([widget("my.widget")], { height: 52 })]);
            run(update, env);
            same(env.list.map(p => p.height), [80, 52, 52], "heights");
            same(env.list[0].all[0].all.General, { iconSpacing: 3, groupedTaskVisualization: 0 }, "settings");
            same(env.list.slice(1).map(p => p.all.length), [1, 1], "other panels");
        }
    };
    const out = [];
    let bad = 0;
    for (const name in cases) {
        try {
            cases[name]();
            out.push("ok: " + name);
        } catch (e) {
            bad++;
            out.push("FAILED: " + name + ": " + e.message);
        }
    }
    return { text: out.join("\n"), bad };
}

if (typeof require === "function") {
    const fs = require("fs"), path = require("path");
    const root = ["../system_files", "../../system_files"].map(p => path.join(__dirname, p)).find(p => fs.existsSync(p));
    const share = path.join(root, "usr/share");
    const read = f => fs.readFileSync(path.join(share, f), "utf8");
    const result = tests(read("plasma/look-and-feel/org.kizzos.desktop/contents/layouts/org.kde.plasma.desktop-layout.js"),
        read("kizzos/taskbar-keep-pins.js"), read("kizzos/taskbar-update.js"));
    console.log(result.text);
    process.exit(result.bad ? 1 : 0);
}
