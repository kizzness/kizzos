// Runs our Plasma scripts against a pretend Plasma. Usage: node test_layout.js
"use strict";

let number = 0;

function widget(type, settings) {
    const all = settings || {};
    let group = "";
    const own = () => (all[group] = all[group] || {});
    return {
        type, all, id: ++number, globalShortcut: "",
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
        addWidget: type => {
            const w = widget(type);
            widgets.push(w);
            // Like Plasma: the last place can't be asked for, and a removed widget is gone at once
            Object.defineProperty(w, "index", {
                get: () => widgets.indexOf(w),
                set: i => {
                    widgets.splice(widgets.indexOf(w), 1);
                    widgets.splice(Math.min(Math.max(0, i), widgets.length - 1), 0, w);
                }
            });
            w.remove = () => { widgets.splice(widgets.indexOf(w), 1); };
            return w;
        }
    }, more);
}

function run(code, env) {
    let out = "";
    new Function("desktops", "panels", "ConfigFile", "Panel", "print", code)(env.desktops, env.panels, env.ConfigFile, env.Panel,
        text => { out += text; });
    return out;
}

function tests(layout, keep, update, start) {
    const TASKS = "org.kde.plasma.icontasks", POP = "org.kizzos.taskbarpop";
    const START = "org.kizzos.start", KICKOFF = "org.kde.plasma.kickoff";
    // A taskbar as 0.3 leaves it, with things the user added
    const old = more => {
        const bar = panel([], Object.assign({ height: 60 }, more));
        [KICKOFF, TASKS, "org.kde.plasma.trash", POP, "org.kde.plasma.systemtray", "org.kde.plasma.digitalclock"].forEach(t => bar.addWidget(t));
        Object.assign(bar.all[0], { globalShortcut: "Alt+F1" });
        bar.all[0].all.General = { icon: "kizz-start" };
        bar.all[1].all.General = { launchers: ["applications:steam.desktop"] };
        return bar;
    };
    const everything = env => JSON.stringify(env.list.map(p => p.all.map(w => [w.id, w.type, w.globalShortcut, w.all.General])));
    const ids = env => env.list[0].all.map(w => [w.id, w.type]);
    // One login: works says whether the menu loads. between: what the taskbar looks like while it is being asked
    const login = (env, first, works, between) => {
        const said = [], step = s => said.push(run(`var step = '${s}', token = 'now';\n` + start, env));
        env.list.forEach(p => p.widgets(START).forEach(w => { w.all.General = Object.assign({}, w.all.General, { answer: "before" }); }));
        step(first);
        if (between) {
            between();
        }
        step("look");
        if (works) {
            env.list.forEach(p => p.widgets(START).forEach(w => { w.all.General.answer = w.all.General.ask; }));
        }
        step("look");
        step("settle");
        return said;
    };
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
            same(bar.all.map(w => w.type), [START, TASKS, POP, "org.kde.plasma.marginsseparator",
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
        },
        "0.3's Start menu is replaced in its place, everything else keeps number and order": () => {
            for (const place of [0, 2, 5]) {
                const env = plasma([old()]), bar = env.list[0];
                const first = bar.all[0];
                bar.all.splice(place, 0, bar.all.shift());
                const was = ids(env);
                const said = login(env, "bring", true, () => same(bar.all.length, 7, "both while asking"));
                same(said, ["asked", "waiting", "ready", "kept"], "answers");
                const now = ids(env);
                same(now[place][1], START, "place " + place);
                same(was.filter((w, i) => i !== place), now.filter((w, i) => i !== place), "the others");
                const menu = bar.all[place];
                same(menu.globalShortcut, "Alt+F1", "key");
                same(menu.all.General, { icon: "kizz-start", replaces: "", favoritesClient: KICKOFF + ".favorites.instance-" + first.id,
                    favoritesPortedToKAstats: true, ask: "now", answer: "now" }, "settings");
                same(bar.widgets(TASKS)[0].all.General.launchers, ["applications:steam.desktop"], "pins");
                same(login(env, "ask", true), ["asked", "waiting", "ready", "kept"], "next login");
                same(ids(env), now, "after the next login");
                login(env, "bring", true); // back to 0.3 and forward again
                same(ids(env), now, "after updating twice");
            }
        },
        "a Start menu that doesn't load leaves 0.3's exactly as it was": () => {
            const env = plasma([old()]), was = ids(env), settings = everything(env);
            same(login(env, "bring", false), ["asked", "waiting", "waiting", "back"], "answers");
            same(ids(env), was, "widgets");
            same(everything(env), settings, "settings");
            env.list.length = 0;
            run(layout, env);
            same(env.list[0].all[0].type, KICKOFF, "a new layout meanwhile");
            login(env, "bring", true);
            env.list.length = 0;
            run(layout, env);
            same(env.list[0].all[0].type, START, "a new layout once it works");
        },
        "a Start menu that stops loading later makes room for KDE's in the same place": () => {
            const env = plasma([old()]);
            login(env, "bring", true);
            env.list[0].all.splice(1, 0, env.list[0].all.shift());
            const was = ids(env);
            same(login(env, "ask", false)[3], "back", "answer");
            const now = ids(env), menu = env.list[0].all[1];
            same(now[1][1], KICKOFF, "place");
            same(was.filter((w, i) => i !== 1), now.filter((w, i) => i !== 1), "the others");
            same([menu.globalShortcut, menu.all.General], ["Alt+F1", { icon: "kizz-start", favoritesPortedToKAstats: true }], "KDE's");
        },
        "a login that was cut short is finished at the next one": () => {
            const env = plasma([old()]);
            run("var step = 'bring', token = 'x';\n" + start, env);
            same(login(env, "ask", true)[3], "kept", "answer");
            same(env.list[0].all.map(w => w.type).slice(0, 2), [START, TASKS], "widgets");
        },
        "other bars and other start menus are left alone": () => {
            const side = old({ location: "left" }), none = panel([]);
            none.addWidget(TASKS);
            none.addWidget("org.kde.plasma.kicker");
            const env = plasma([side, none, panel([widget(KICKOFF)])]);
            const was = everything(env);
            same(run("var step = 'bring', token = 'x';\n" + start, env), "none", "answer");
            same(everything(env), was, "widgets");
        },
        "the order of the pinned apps survives a new layout": () => {
            const env = plasma([old()]), client = KICKOFF + ".favorites.instance-" + env.list[0].all[0].id;
            for (let i = 0; i < 2; i++) { // from KDE's, then from ours
                run(keep, env);
                env.list.length = 0;
                run(layout, env);
                same(env.list[0].all[0].all.General.favoritesClient, client, "order");
            }
            env.list.length = 0;
            run(layout, env);
            same(env.list[0].all[0].all.General, { icon: "kizz-start" }, "a new user");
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
        read("kizzos/taskbar-keep-pins.js"), read("kizzos/taskbar-update.js"), read("kizzos/taskbar-start.js"));
    console.log(result.text);
    process.exit(result.bad ? 1 : 0);
}
