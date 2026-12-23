// Plasma script: puts our Start menu where KDE's is, and KDE's back if ours doesn't work. Run by kizzos-look, which
// writes one line above this: step and token. It prints one word.
//   "bring"  add our menu next to KDE's on a taskbar at the bottom, then do the same as "ask"
//   "ask"    ask each of our menus whether it works. Prints "asked", or "none" if there isn't one
//   "look"   prints "ready" once all of them have answered, else "waiting"
//   "settle" a menu that answered stays and KDE's next to it goes. Otherwise it is the other way round.
//            Prints "kept" or "back"
var OURS = "org.kizzos.start", KDES = "org.kde.plasma.kickoff";

function general(widget) {
    widget.currentConfigGroup = ["General"];
    return widget;
}

function works(menu) {
    return String(general(menu).readConfig("answer", "")) === token;
}

// The other menu this one is about to replace, if it is still there
function partner(panel, menu) {
    var number = String(general(menu).readConfig("replaces", ""));
    return panel.widgets(KDES).filter(function (w) { return String(w.id) === number; })[0];
}

// Two widgets can't have the same key, so the old one has to go first. Meta needs none of this: Plasma gives it to
// whichever start menu is there
function swap(old, fresh) {
    var key = old.globalShortcut;
    old.remove();
    if (key) {
        fresh.globalShortcut = key;
    }
}

function bring(panel) {
    var old = panel.widgets(KDES)[0];
    if (panel.location !== "bottom" || !old || panel.widgets(OURS).length > 0
            || panel.widgets("org.kde.plasma.icontasks").length === 0) {
        return;
    }
    var menu = general(panel.addWidget(OURS));
    menu.writeConfig("icon", String(general(old).readConfig("icon", "") || "kizz-start"));
    menu.writeConfig("replaces", String(old.id));
    // The pinned apps are shared by all start menus. Only their order has a name of its own
    menu.writeConfig("favoritesClient", KDES + ".favorites.instance-" + old.id);
    menu.writeConfig("favoritesPortedToKAstats", true);
    menu.index = old.index;
}

function goBack(panel, menu) {
    var old = partner(panel, menu);
    if (old) {
        menu.remove();
        return;
    }
    old = general(panel.addWidget(KDES));
    old.writeConfig("icon", String(general(menu).readConfig("icon", "") || "kizz-start"));
    old.writeConfig("favoritesPortedToKAstats", true);
    old.index = menu.index;
    swap(menu, old);
}

var menus = 0, working = 0;
panels().forEach(function (panel) {
    if (step === "bring") {
        bring(panel);
    }
    panel.widgets(OURS).forEach(function (menu) {
        menus++;
        if (step === "bring" || step === "ask") {
            general(menu).writeConfig("ask", token);
        } else if (works(menu)) {
            working++;
            var old = step === "settle" ? partner(panel, menu) : null;
            if (old) {
                swap(old, menu);
            }
            if (step === "settle" && general(menu).readConfig("replaces", "")) {
                menu.writeConfig("replaces", "");
            }
        } else if (step === "settle") {
            goBack(panel, menu);
        }
    });
});
if (step === "settle") {
    // For the next new layout, for example after choosing another look
    ConfigFile("kizzosrc", "Taskbar").writeEntry("start", working === menus ? "" : "kickoff");
    print(working === menus ? "kept" : "back");
} else if (step === "look") {
    print(working === menus ? "ready" : "waiting");
} else {
    print(menus > 0 ? "asked" : "none");
}
