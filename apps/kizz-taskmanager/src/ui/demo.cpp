#include "demo.h"

#include "grouper.h"

#include <cmath>
#include <ctime>

using namespace kizz;

namespace demo {

namespace {

constexpr double MB = 1024.0 * 1024.0;
constexpr int kSelf = 9000;

struct Builder {
    std::vector<Proc> procs;
    int next = 1000;
    uint64_t start = 100000;

    int add(const std::string &unit, std::vector<std::string> args, double cpu, double mem, std::optional<double> gpu = 0,
            std::optional<double> disk = 0, int parent = 1)
    {
        Proc p;
        p.raw.id = {next++, start += 10};
        p.raw.ppid = parent;
        const size_t slash = args[0].find_last_of("/\\");
        p.raw.comm = args[0].substr(slash == std::string::npos ? 0 : slash + 1).substr(0, 15);
        p.raw.args = std::move(args);
        p.raw.uid = p.raw.euid = 1000;
        p.raw.state = 'S';
        p.raw.cgroup = "/user.slice/user-1000.slice/user@1000.service/" + unit;
        p.cpu = cpu;
        p.mem = static_cast<uint64_t>(mem * MB);
        p.memExact = true;
        p.gpu = gpu;
        if (gpu && *gpu > 0)
            p.engines["card|gfx"] = *gpu;
        if (disk) {
            p.readBps = *disk * MB * 0.7;
            p.writeBps = *disk * MB * 0.3;
        }
        procs.push_back(std::move(p));
        return procs.back().raw.id.pid;
    }
};

DesktopIndex installed()
{
    DesktopIndex index;
    const auto app = [&](const char *id, const char *name, const char *icon, const char *exec) {
        DesktopEntry e;
        e.id = id;
        e.name = name;
        e.icon = icon;
        e.exec = exec;
        index.add(e);
    };
    app("brave-browser", "Brave", "internet-web-browser", "brave");
    app("steam", "Steam", "", "steam");
    app("com.discordapp.Discord", "Discord", "", "flatpak run com.discordapp.Discord");
    app("org.vinegarhq.Vinegar", "Vinegar", "applications-development", "flatpak run org.vinegarhq.Vinegar");
    app("org.kde.dolphin", "Files", "system-file-manager", "dolphin");
    app("launcher", "Game launcher", "applications-games", "launcher");
    return index;
}

} // namespace

Frame frame(const std::string &scene)
{
    const bool calm = scene == "calm";
    Builder b;

    const std::string web = "app.slice/app-brave\\x2dbrowser-1.scope", brave = "/opt/brave.com/brave/brave";
    const int browser = b.add(web, {brave}, 2, 420, 1, 0.4);
    b.add(web, {brave, "--type=gpu-process"}, 2, 360, 4, 0, browser);
    b.add(web, {brave, "--type=utility", "--utility-sub-type=network.mojom.NetworkService"}, 0.4, 120, 0, 0.1, browser);
    b.add(web, {brave, "--type=utility", "--utility-sub-type=audio.mojom.AudioService"}, 0.6, 60, 0, 0, browser);
    const int pages = calm ? 4 : 21;
    for (int i = 0; i < pages; ++i)
        b.add(web, {brave, "--type=renderer"}, i == 0 ? 6 : i < 4 ? 0.6 : 0, i == 0 ? 780 : i < 4 ? 340 : 160, std::nullopt, std::nullopt, browser);

    if (!calm) {
        const std::string studio = "app.slice/app-flatpak-org.vinegarhq.Vinegar-2.scope";
        const int box = b.add(studio, {"/usr/bin/bwrap"}, 0, 2, std::nullopt, std::nullopt);
        b.add(studio, {"C:\\roblox\\RobloxStudioBeta.exe"}, 14, 2700, 22, 0.2, box);
        b.add(studio, {"/app/wine/bin/wineserver"}, 1.5, 30, 0, 0, box);
        b.add(studio, {"C:\\windows\\system32\\services.exe"}, 0, 20, 0, 0, box);
        b.add(studio, {"C:\\roblox\\RobloxCrashHandler.exe"}, 0, 40, 0, 0, box);

        const std::string steam = "app.slice/app-steam@autostart.service";
        const int client = b.add(steam, {"/home/user/.steam/ubuntu12_32/steam"}, 4, 330, 0, 38);
        for (int i = 0; i < 5; ++i)
            b.add(steam, {"/home/user/.steam/steamwebhelper", "--type=renderer"}, 0.2, 104, 0, 0, client);
    }

    const std::string chat = "app.slice/app-flatpak-com.discordapp.Discord-3.scope";
    const int discord = b.add(chat, {"/app/discord/Discord"}, 0.8, 160, 0, 0);
    b.add(chat, {"/app/discord/Discord", "--type=renderer"}, 1.1, 420, std::nullopt, std::nullopt, discord);
    b.add(chat, {"/app/discord/Discord", "--type=gpu-process"}, 0.3, 150, 1, 0, discord);

    b.add("app.slice/app-org.kde.dolphin-4.scope", {"/usr/bin/dolphin"}, 0, 95, 0, 0);

    if (!calm) {
        const std::string left = "app.slice/app-launcher-5.scope";
        for (const double mem : {190.0, 160.0, 130.0})
            b.add(left, {"/opt/launcher/launcher", "--type=renderer"}, 0.7, mem, 0, 0);
    }

    b.add("session.slice/plasma-plasmashell.service", {"/usr/bin/plasmashell"}, 1, 410, 1, 0);
    b.add("session.slice/plasma-kwin_wayland.service", {"/usr/bin/kwin_wayland"}, 1.4, 180, std::nullopt, std::nullopt);
    b.add("session.slice/pipewire.service", {"/usr/bin/pipewire"}, 0.3, 20, 0, 0);
    b.add("session.slice/wireplumber.service", {"/usr/bin/wireplumber"}, 0, 24, 0, 0);
    for (int i = 0; i < 6; ++i) {
        b.add("/system.slice/x.service", {"/usr/lib/systemd/systemd-service"}, 0.1, 40, std::nullopt, std::nullopt);
        b.procs.back().raw.uid = 0;
        b.procs.back().memExact = false;
    }
    b.next = kSelf;
    b.add("app.slice/app-org.kizzos.TaskManager-9.scope", {"/usr/bin/kizz-taskmanager"}, 0.3, 70, 0, 0);

    Frame f;
    f.apps = groupProcesses(std::move(b.procs), installed(), {1000, kSelf});
    f.sys.memTotal = static_cast<uint64_t>(15.6 * 1024 * MB);
    f.sys.memAvailable = static_cast<uint64_t>((calm ? 11.2 : 1.3) * 1024 * MB);
    f.sys.swapTotal = static_cast<uint64_t>(8 * 1024 * MB);
    f.sys.swapFree = static_cast<uint64_t>((calm ? 8.0 : 5.9) * 1024 * MB);
    f.sys.swapIsZram = true;
    f.sys.cpu = calm ? 19 : 43;
    f.sys.gpu = calm ? 6 : 29;
    f.sys.netRxBps = calm ? 0.2 * MB : 5.1 * MB;
    f.sys.netTxBps = 0.1 * MB;
    f.sys.diskBps = calm ? 0.5 * MB : 38.7 * MB;
    f.sys.diskPartial = true;
    // Opened about two hours ago, whatever the time is now.
    f.sys.bootTime = static_cast<uint64_t>(std::time(nullptr) - 7200 - 1000);
    f.sys.ticksPerSecond = 100;
    return f;
}

History history(const Frame &now, int64_t unixSeconds)
{
    History h;
    for (int i = 59; i >= 0; --i) {
        if (i > 38 && i < 44)
            continue; // the window was closed
        Frame f = now;
        const double wave = 0.5 + 0.5 * std::sin(i * 0.35);
        const double used = i < 14 ? 0.915 : 0.42 + 0.22 * wave + (59 - i) * 0.003;
        f.sys.memAvailable = static_cast<uint64_t>(static_cast<double>(*f.sys.memTotal) * (1 - used));
        f.sys.cpu = 12 + 40 * wave;
        h.add(f, unixSeconds - i * 60);
    }
    return h;
}

std::vector<StartupItem> startup()
{
    const auto item = [](const char *id, const char *name, const char *icon, const char *comment, bool on, bool locked) {
        StartupItem i;
        i.id = id;
        i.name = name;
        i.icon = icon;
        i.comment = comment;
        i.enabled = on;
        i.fromSystem = locked;
        i.locked = locked;
        return i;
    };
    return {
        item("discord.desktop", "Discord", "", "Chat and voice calls", true, false),
        item("launcher.desktop", "Game launcher", "applications-games", "Keeps your games up to date", false, false),
        item("steam.desktop", "Steam", "", "Application for managing and playing games on Steam", true, false),
        item("polkit.desktop", "Password prompts", "preferences-system", "", true, true),
        item("powerdevil.desktop", "Power and sleep", "preferences-system", "", true, true),
    };
}

} // namespace demo
