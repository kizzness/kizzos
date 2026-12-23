#include "check.h"

#include "monitor.h"
#include "text.h"

#include <algorithm>

using namespace kizz;
using namespace test;

namespace {

const std::string kApps = "/user.slice/user-1000.slice/user@1000.service/app.slice/";

DesktopIndex installed(const FakeRoot &root)
{
    const auto apps = root.dir() / "share/applications";
    write(apps / "brave-browser.desktop",
          "[Desktop Entry]\nName=Brave\nName[de]=Mutig\nIcon=brave-browser\nExec=/usr/bin/brave-browser %U\n\n"
          "[Desktop Action new]\nName=New window\nExec=/usr/bin/brave-browser --new\n");
    write(apps / "brave-app.desktop", "[Desktop Entry]\nName=Some web app\nExec=/usr/bin/brave-browser --app-id=abcdef %U\n");
    write(apps / "steam.desktop", "[Desktop Entry]\nName=Steam\nIcon=steam\nExec=/usr/bin/steam %U\n");
    write(apps / "org.kde.konsole.desktop", "[Desktop Entry]\nName=Konsole\nIcon=utilities-terminal\nExec=konsole\n");
    write(apps / "com.discordapp.Discord.desktop",
          "[Desktop Entry]\nName=Discord\nIcon=com.discordapp.Discord\nExec=/usr/bin/flatpak run com.discordapp.Discord\n");
    write(apps / "org.vinegarhq.Vinegar.desktop", "[Desktop Entry]\nName=Vinegar\nIcon=org.vinegarhq.Vinegar\nExec=flatpak run x\n");
    write(apps / "org.kde.tray.desktop", "[Desktop Entry]\nName=Tray thing\nNoDisplay=true\nExec=traything\n");
    write(apps / "org.gnome.Hidden.desktop", "[Desktop Entry]\nName=Gone\nHidden=true\nExec=gone\n");
    write(apps / "editor.desktop", "[Desktop Entry]\nName=Editor\nExec=env FOO=1 /usr/bin/editor --x\n");
    DesktopIndex index;
    index.load({root.dir() / "share"});
    return index;
}

Frame look(FakeRoot &root, double leftoverAfter = 0)
{
    MonitorOptions o;
    o.group = {1000, 999999};
    o.leftoverAfter = leftoverAfter;
    Monitor m(ProcReader(root.proc(), root.sys()), installed(root), o);
    return m.sample(0);
}

const App *byName(const Frame &f, const std::string &name)
{
    for (const App &a : f.apps)
        if (a.name == name)
            return &a;
    std::cout << "    no app named " << name << ", only:";
    for (const App &a : f.apps)
        std::cout << " [" << a.name << "]";
    std::cout << "\n";
    return nullptr;
}

std::string labelOf(const App &a, int pid)
{
    for (const Proc &p : a.procs)
        if (p.raw.id.pid == pid)
            return p.label;
    return "not in " + a.name;
}

std::string unitId(const std::string &unit, const DesktopIndex &index = {})
{
    const auto u = parseAppUnit(kApps + unit, index);
    return u ? u->id : "nothing";
}

} // namespace

TEST("unit names: every shape systemd, Plasma and Flatpak use")
{
    EQUAL(unitId("app-org.kde.konsole-1234.scope"), "org.kde.konsole");
    EQUAL(unitId("app-org.kde.konsole@0a1b2c3d.service"), "org.kde.konsole");
    EQUAL(unitId("app-brave\\x2dbrowser-1234.scope"), "brave-browser");
    EQUAL(unitId("app-gnome-firefox-1234.scope"), "firefox");
    EQUAL(unitId("app-flatpak-com.discordapp.Discord-99.scope"), "com.discordapp.Discord");
    EQUAL(unitId("app-org.kde.konsole-1.scope/tab(77).scope"), "org.kde.konsole");
    EQUAL(unitId("plasma-plasmashell.service"), "nothing");
    CHECK(parseAppUnit(kApps + "app-steam@autostart.service", {})->autostart);
    CHECK(!parseAppUnit(kApps + "app-steam@abc.service", {})->autostart);
    // A launcher that forgot to escape the dash.
    FakeRoot root;
    EQUAL(unitId("app-brave-browser-1234.scope", installed(root)), "brave-browser");
}

TEST("desktop files: the plain browser wins over its web apps, hidden ones are ignored")
{
    FakeRoot root;
    const DesktopIndex i = installed(root);
    REQUIRE(i.byProgram("brave-browser"));
    EQUAL(i.byProgram("brave-browser")->name, "Brave");
    REQUIRE(i.byProgram("editor"));
    CHECK(!i.byProgram("flatpak"));
    CHECK(!i.byProgram("env"));
    CHECK(!i.byProgram("gone"));
    CHECK(!i.byId("org.gnome.Hidden"));
}

TEST("Brave: one row, every helper named")
{
    FakeRoot root;
    const std::string cg = kApps + "app-brave\\x2dbrowser-10.scope", exe = "/opt/brave.com/brave/brave";
    root.add({.pid = 10, .comm = "brave", .args = {exe, "--enable-features=x"}, .exe = exe, .cgroup = cg});
    root.add({.pid = 11, .ppid = 1, .comm = "chrome_crashpad", .args = {"/opt/brave.com/brave/chrome_crashpad_handler"}, .cgroup = cg});
    root.add({.pid = 12, .ppid = 10, .comm = "brave", .args = {exe, "--type=zygote"}, .cgroup = cg});
    root.add({.pid = 13, .ppid = 12, .comm = "brave", .args = {exe, "--type=renderer", "--lang=en"}, .cgroup = cg, .joinArgsWithSpaces = true});
    root.add({.pid = 14, .ppid = 12, .comm = "brave", .args = {exe, "--type=renderer", "--extension-process"}, .cgroup = cg});
    root.add({.pid = 15, .ppid = 10, .comm = "brave", .args = {exe, "--type=gpu-process"}, .cgroup = cg});
    root.add({.pid = 16, .ppid = 10, .comm = "brave", .args = {exe, "--type=utility", "--utility-sub-type=network.mojom.NetworkService"}, .cgroup = cg});
    root.add({.pid = 17, .ppid = 10, .comm = "brave", .args = {exe, "--type=utility", "--utility-sub-type=audio.mojom.AudioService"}, .cgroup = cg});
    const Frame f = look(root);
    const App *a = byName(f, "Brave");
    REQUIRE(a);
    EQUAL(a->procs.size(), 8u);
    EQUAL(a->icon, "brave-browser");
    CHECK(a->browser);
    EQUAL(labelOf(*a, 10), "Main program");
    EQUAL(labelOf(*a, 11), "Crash reporter");
    EQUAL(labelOf(*a, 12), "Starts new pages");
    EQUAL(labelOf(*a, 13), "Tab or page");
    EQUAL(labelOf(*a, 14), "Extension");
    EQUAL(labelOf(*a, 15), "Graphics helper");
    EQUAL(labelOf(*a, 16), "Network helper");
    EQUAL(labelOf(*a, 17), "Sound helper");
    CHECK(a->leftovers.empty());
    // Only the browser itself is asked to close, so it can save the session.
    const auto targets = closeTargets(*a);
    EQUAL(targets.size(), 1u);
    EQUAL(targets[0].pid, 10);
}

TEST("Brave in a unit with Chromium's name: still one row called Brave")
{
    // As on kizzOS: the browser moves to a unit of its own, its start script's two "cat" and the crash reporter stay
    const std::string started = kApps + "app-brave\\x2dbrowser@0a1b2c3d.service", moved = kApps + "app-org.chromium.Chromium-10.scope";
    const std::string exe = "/opt/brave.com/brave/brave";
    FakeRoot root;
    root.add({.pid = 10, .comm = "brave", .args = {exe}, .exe = exe, .cgroup = moved});
    root.add({.pid = 11, .ppid = 10, .comm = "cat", .args = {"cat"}, .exe = "/usr/bin/cat", .cgroup = started});
    root.add({.pid = 12, .ppid = 10, .comm = "cat", .args = {"cat"}, .exe = "/usr/bin/cat", .cgroup = started});
    root.add({.pid = 13, .ppid = 1, .comm = "chrome_crashpad", .args = {"/opt/brave.com/brave/chrome_crashpad_handler"}, .cgroup = started});
    root.add({.pid = 14, .ppid = 10, .comm = "brave", .args = {exe, "--type=zygote"}, .cgroup = moved});
    root.add({.pid = 15, .ppid = 14, .comm = "brave", .args = {exe, "--type=renderer"}, .cgroup = moved});
    const Frame f = look(root);
    const App *a = byName(f, "Brave");
    REQUIRE(a);
    EQUAL(a->procs.size(), 6u);
    EQUAL(a->icon, "brave-browser");
    CHECK(a->browser);
    CHECK(a->leftovers.empty());
    const auto targets = closeTargets(*a);
    EQUAL(targets.size(), 1u);
    EQUAL(targets[0].pid, 10);
    for (const App &other : f.apps)
        CHECK(other.name != "Chromium");
}

TEST("Brave in a unit with Chromium's name: known by its folder when nothing was left behind")
{
    FakeRoot root;
    const auto folder = root.dir() / "opt/brave-origin", apps = root.dir() / "share/applications", bin = root.dir() / "bin";
    write(folder / "brave-origin", "start script");
    std::filesystem::create_directories(bin);
    std::filesystem::create_symlink(folder / "brave-origin", bin / "brave-origin");
    write(apps / "brave-origin.desktop", "[Desktop Entry]\nName=Brave Origin\nIcon=brave-origin\nExec=" + (bin / "brave-origin").string() + " %U\n");
    write(apps / "tool.desktop", "[Desktop Entry]\nName=Tool\nExec=" + (bin / "tool").string() + "\n");
    write(bin / "tool", "a program in a folder many share");
    const std::string exe = (std::filesystem::canonical(folder) / "brave").string();
    const std::string moved = kApps + "app-org.chromium.Chromium-10.scope";
    root.add({.pid = 10, .comm = "brave", .args = {exe}, .exe = exe, .cgroup = moved});
    root.add({.pid = 12, .ppid = 1, .comm = "chrome_crashpad", .args = {folder.string() + "/chrome_crashpad_handler"}, .cgroup = kApps + "app-brave\\x2dorigin@1.service"});
    // The kernel doesn't show which program a tab runs
    root.add({.pid = 11, .ppid = 10, .comm = "brave", .args = {exe, "--type=renderer"}, .cgroup = moved});
    root.add({.pid = 20, .comm = "other", .args = {"other"}, .exe = (std::filesystem::canonical(bin) / "other").string(), .cgroup = kApps + "app-other-20.scope"});
    const Frame f = look(root);
    const App *a = byName(f, "Brave Origin");
    REQUIRE(a);
    EQUAL(a->procs.size(), 3u);
    EQUAL(a->icon, "brave-origin");
    CHECK(a->leftovers.empty());
    CHECK(byName(f, "Other"));
}

TEST("Chromium itself keeps its name")
{
    FakeRoot root;
    root.add({.pid = 10, .comm = "chrome", .args = {"/usr/lib64/chromium/chrome"}, .exe = "/usr/lib64/chromium/chrome", .cgroup = kApps + "app-org.chromium.Chromium-10.scope"});
    CHECK(byName(look(root), "Chromium"));
}

TEST("leftovers: helpers whose main program is gone, but not a running copy's")
{
    FakeRoot root;
    const std::string exe = "/opt/brave.com/brave/brave";
    const std::string oldOne = kApps + "app-brave\\x2dbrowser-10.scope", newOne = kApps + "app-brave\\x2dbrowser-50.scope";
    root.add({.pid = 13, .comm = "brave", .args = {exe, "--type=renderer"}, .cgroup = oldOne, .rss = 200 * MB});
    root.add({.pid = 15, .comm = "brave", .args = {exe, "--type=gpu-process"}, .cgroup = oldOne, .rss = 100 * MB});
    root.add({.pid = 50, .comm = "brave", .args = {exe}, .exe = exe, .cgroup = newOne});
    root.add({.pid = 51, .ppid = 50, .comm = "brave", .args = {exe, "--type=renderer"}, .cgroup = newOne});
    Frame f = look(root);
    const App *a = byName(f, "Brave");
    REQUIRE(a);
    EQUAL(a->procs.size(), 4u);
    EQUAL(a->leftovers.size(), 2u);
    EQUAL(a->leftoverMem, 300.0 * MB);
    for (const ProcId &id : a->leftovers)
        CHECK(id.pid == 13 || id.pid == 15);
    // Right after closing they are normal, so they need to stay a while.
    f = look(root, 10);
    CHECK(byName(f, "Brave")->leftovers.empty());
}

TEST("leftovers: an app we don't know is never called a leftover")
{
    FakeRoot root;
    root.add({.pid = 20, .comm = "mystery", .args = {"/usr/bin/mystery"}, .cgroup = kApps + "app-foo-20.scope"});
    const Frame f = look(root);
    REQUIRE(byName(f, "Foo"));
    CHECK(byName(f, "Foo")->leftovers.empty());
}

TEST("Flatpak: named from its id, the sandbox is not the app")
{
    FakeRoot root;
    const std::string cg = kApps + "app-flatpak-com.discordapp.Discord-30.scope";
    const std::string tab = kApps + "app-flatpak-com.discordapp.Discord-34.scope";
    root.add({.pid = 30, .comm = "bwrap", .args = {"/usr/bin/bwrap", "--args", "40"}, .cgroup = cg});
    root.add({.pid = 31, .ppid = 30, .comm = "bwrap", .args = {"/usr/bin/bwrap", "--args", "40"}, .cgroup = cg});
    root.add({.pid = 32, .ppid = 31, .comm = "Discord", .args = {"/app/discord/Discord"}, .cgroup = cg});
    root.add({.pid = 33, .ppid = 1, .comm = "xdg-dbus-proxy", .args = {"/usr/bin/xdg-dbus-proxy"}, .cgroup = cg});
    // Flatpak puts sandboxed pages in a unit of their own.
    root.add({.pid = 34, .ppid = 1, .comm = "Discord", .args = {"/app/discord/Discord", "--type=renderer"}, .cgroup = tab});
    const Frame f = look(root);
    const App *a = byName(f, "Discord");
    REQUIRE(a);
    EQUAL(a->procs.size(), 5u);
    CHECK(a->flatpak);
    CHECK(a->leftovers.empty());
    EQUAL(labelOf(*a, 32), "Main program");
    EQUAL(labelOf(*a, 33), "Sandbox");
    EQUAL(labelOf(*a, 34), "Window or page");
    const auto t = closeTargets(*a);
    EQUAL(t.size(), 1u);
    EQUAL(t[0].pid, 32);
}

TEST("Steam: a Proton game gets its own row and name")
{
    FakeRoot root;
    const std::string cg = kApps + "app-steam@autostart.service";
    const std::string lib = "/games/steamapps/common/";
    root.add({.pid = 60, .comm = "steam.sh", .args = {"bash", "/usr/lib/steam/steam.sh"}, .exe = "/usr/bin/bash", .cgroup = cg});
    root.add({.pid = 61, .ppid = 60, .comm = "steam", .args = {"/s/ubuntu12_32/steam"}, .exe = "/s/ubuntu12_32/steam", .cgroup = cg});
    root.add({.pid = 62, .ppid = 61, .comm = "steamwebhelper", .args = {"/s/steamwebhelper", "--type=renderer"}, .cgroup = cg});
    root.add({.pid = 63, .ppid = 61, .comm = "steamwebhelper", .args = {"/s/steamwebhelper", "-lang=en"}, .cgroup = cg});
    root.add({.pid = 70, .ppid = 61, .comm = "reaper", .args = {"/s/ubuntu12_32/reaper", "SteamLaunch", "AppId=1234", "--", lib + "Proton 9.0/proton", "waitforexitandrun", lib + "Space Game/space.exe"}, .cgroup = cg});
    root.add({.pid = 71, .ppid = 70, .comm = "python3", .args = {"python3", lib + "Proton 9.0/proton", "waitforexitandrun"}, .exe = "/usr/bin/python3", .cgroup = cg});
    root.add({.pid = 72, .ppid = 70, .comm = "wineserver", .args = {lib + "Proton 9.0/files/bin/wineserver"}, .cgroup = cg});
    root.add({.pid = 73, .ppid = 70, .comm = "services.exe", .args = {"C:\\windows\\system32\\services.exe"}, .cgroup = cg});
    root.add({.pid = 74, .ppid = 70, .comm = "space.exe", .args = {"Z:\\games\\steamapps\\common\\Space Game\\space.exe"}, .exe = "/p/wine64-preloader", .cgroup = cg});
    const Frame f = look(root);
    const App *steam = byName(f, "Steam"), *game = byName(f, "Space Game");
    REQUIRE(steam && game);
    EQUAL(steam->procs.size(), 4u);
    EQUAL(game->procs.size(), 5u);
    CHECK(game->game);
    CHECK(steam->autostart);
    EQUAL(labelOf(*steam, 61), "Main program");
    EQUAL(labelOf(*steam, 63), "Store and library pages");
    EQUAL(labelOf(*game, 72), "Windows compatibility");
    EQUAL(labelOf(*game, 73), "Windows compatibility");
    EQUAL(labelOf(*game, 71), "Proton");
    EQUAL(labelOf(*game, 74), "Main program");
    EQUAL(closeTargets(*steam).size(), 1u);
    EQUAL(closeTargets(*steam)[0].pid, 61);
    EQUAL(closeTargets(*game).size(), 1u);
    EQUAL(closeTargets(*game)[0].pid, 74);
}

TEST("Vinegar: Roblox Studio is shown under its real name")
{
    FakeRoot root;
    const std::string cg = kApps + "app-flatpak-org.vinegarhq.Vinegar-80.scope";
    root.add({.pid = 80, .comm = "bwrap", .args = {"bwrap"}, .cgroup = cg});
    root.add({.pid = 81, .ppid = 80, .comm = "wineserver", .args = {"/app/wine/bin/wineserver"}, .cgroup = cg});
    root.add({.pid = 82, .ppid = 80, .comm = "RobloxStudioBet", .args = {"C:\\roblox\\RobloxStudioBeta.exe"}, .cgroup = cg});
    root.add({.pid = 83, .ppid = 80, .comm = "RobloxCrashHand", .args = {"C:\\roblox\\RobloxCrashHandler.exe"}, .cgroup = cg});
    Frame f = look(root);
    const App *a = byName(f, "Roblox Studio");
    REQUIRE(a);
    EQUAL(labelOf(*a, 82), "Studio");
    EQUAL(labelOf(*a, 83), "Crash reporter");
    CHECK(a->leftovers.empty());
    // Studio closed, Wine stayed.
    root.remove(82);
    f = look(root);
    REQUIRE(byName(f, "Vinegar"));
    EQUAL(byName(f, "Vinegar")->leftovers.size(), 3u);
}

TEST("no app unit: the .desktop file decides, then the parent")
{
    FakeRoot root;
    root.add({.pid = 90, .comm = "editor", .args = {"/usr/bin/editor"}, .exe = "/usr/bin/editor", .cgroup = "/"});
    root.add({.pid = 91, .ppid = 90, .comm = "plugin-host", .args = {"/usr/lib/plugin-host"}, .cgroup = "/"});
    root.add({.pid = 92, .ppid = 91, .comm = "deep", .args = {"/usr/lib/deep"}, .cgroup = "/"});
    root.add({.pid = 93, .ppid = 1, .comm = "lonely", .args = {"/usr/lib/lonely"}, .cgroup = "/"});
    const Frame f = look(root);
    const App *a = byName(f, "Editor"), *s = byName(f, "System");
    REQUIRE(a && s);
    EQUAL(a->procs.size(), 3u);
    EQUAL(labelOf(*a, 91), "plugin-host");
    EQUAL(labelOf(*s, 93), "lonely");
}

TEST("no app unit: a reused parent pid is not a parent")
{
    FakeRoot root;
    root.add({.pid = 90, .comm = "editor", .args = {"/usr/bin/editor"}, .cgroup = "/", .start = 9000});
    root.add({.pid = 91, .ppid = 90, .comm = "older", .args = {"/usr/lib/older"}, .cgroup = "/", .start = 100});
    const Frame f = look(root);
    REQUIRE(byName(f, "System"));
    EQUAL(labelOf(*byName(f, "System"), 91), "older");
}

TEST("System: the desktop, other users, and small desktop services")
{
    FakeRoot root;
    const std::string session = "/user.slice/user-1000.slice/user@1000.service/session.slice/";
    root.add({.pid = 1, .ppid = 0, .comm = "systemd", .cgroup = "/init.scope", .uid = 0});
    root.add({.pid = 100, .comm = "plasmashell", .args = {"/usr/bin/plasmashell"}, .cgroup = session + "plasma-plasmashell.service"});
    root.add({.pid = 101, .comm = "kwin_wayland", .args = {"/usr/bin/kwin_wayland"}, .cgroup = kApps + "app-foo-1.scope"});
    root.add({.pid = 102, .comm = "NetworkManager", .cgroup = "/system.slice/NetworkManager.service", .uid = 0});
    root.add({.pid = 103, .comm = "traything", .args = {"traything"}, .cgroup = kApps + "app-org.kde.tray@autostart.service"});
    root.add({.pid = 104, .comm = "unknownthing", .cgroup = session + "whatever.service"});
    const Frame f = look(root);
    EQUAL(f.apps.size(), 1u);
    const App *s = byName(f, "System");
    REQUIRE(s);
    CHECK(s->system);
    EQUAL(s->procs.size(), 6u);
    CHECK(s->leftovers.empty());
}

TEST("paused apps are recognised")
{
    FakeRoot root;
    root.add({.pid = 90, .comm = "editor", .args = {"/usr/bin/editor"}, .cgroup = "/", .state = 'T'});
    const Frame f = look(root);
    REQUIRE(byName(f, "Editor"));
    CHECK(byName(f, "Editor")->paused);
}

TEST_MAIN
