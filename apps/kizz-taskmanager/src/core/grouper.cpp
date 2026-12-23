#include "grouper.h"

#include "protect.h"
#include "text.h"

#include <algorithm>
#include <array>
#include <functional>
#include <map>
#include <sstream>
#include <unordered_map>

namespace kizz {

namespace {

const std::string kSystemKey = "system";

template <size_t N> bool oneOf(const std::string &s, const std::array<const char *, N> &list)
{
    return std::any_of(list.begin(), list.end(), [&](const char *x) { return s == x; });
}

// systemd writes "-" inside names as \x2d.
std::string unescapeUnit(const std::string &s)
{
    std::string out;
    for (size_t i = 0; i < s.size(); ++i) {
        if (s[i] == '\\' && i + 3 < s.size() && s[i + 1] == 'x') {
            const std::string hex = s.substr(i + 2, 2);
            if (hex.find_first_not_of("0123456789abcdefABCDEF") == std::string::npos) {
                out += static_cast<char>(std::stoi(hex, nullptr, 16));
                i += 3;
                continue;
            }
        }
        out += s[i];
    }
    return out;
}

std::string argValue(const RawProc &p, const std::string &prefix)
{
    for (const std::string &a : p.args)
        if (a.starts_with(prefix))
            return a.substr(prefix.size());
    return {};
}

bool isShell(const std::string &s)
{
    return oneOf(s, std::array{"sh", "bash", "dash", "zsh", "fish"});
}

std::string programOf(const RawProc &p)
{
    if (!p.args.empty()) {
        const std::string first = baseName(p.args[0]);
        if (lower(first).ends_with(".exe"))
            return first;
    }
    if (!p.exe.empty())
        return baseName(p.exe);
    if (!p.args.empty())
        return baseName(p.args[0]);
    return p.comm;
}

// A script is known by its own name, not by "python3" or "bash".
std::string scriptOf(const RawProc &p)
{
    const std::string program = programOf(p);
    if ((isShell(program) || program.starts_with("python")) && p.args.size() > 1 && !p.args[1].starts_with("-"))
        return baseName(p.args[1]);
    return {};
}

bool isBrowserProgram(const std::string &program)
{
    const std::string s = lower(program);
    for (const char *b : {"brave", "chromium", "vivaldi", "firefox", "librewolf", "msedge", "opera", "google-chrome"})
        if (s.starts_with(b))
            return true;
    return s == "chrome";
}

std::string prettyName(const std::string &id)
{
    std::string s = id;
    const size_t dots = static_cast<size_t>(std::count(s.begin(), s.end(), '.'));
    if (dots >= 2)
        s = s.substr(s.rfind('.') + 1);
    std::replace(s.begin(), s.end(), '-', ' ');
    std::replace(s.begin(), s.end(), '_', ' ');
    if (!s.empty() && s[0] >= 'a' && s[0] <= 'z')
        s[0] = static_cast<char>(s[0] - 'a' + 'A');
    return s.empty() ? "Unknown app" : s;
}

// "…/steamapps/common/Some Game/…" -> "Some Game"
std::string steamFolder(const RawProc &p)
{
    for (const std::string &arg : p.args) {
        std::string flat = arg;
        std::replace(flat.begin(), flat.end(), '\\', '/');
        const std::string mark = "steamapps/common/";
        for (size_t at = lower(flat).find(mark); at != std::string::npos; at = lower(flat).find(mark, at + 1)) {
            const size_t from = at + mark.size();
            const std::string name = flat.substr(from, flat.find('/', from) - from);
            // Steam's own tools live in the same folder as the games.
            if (!name.empty() && !name.starts_with("Proton") && !name.starts_with("SteamLinuxRuntime"))
                return name;
        }
    }
    return {};
}

// Every browser made from Chromium gives its unit Chromium's own name, also Brave.
bool isChromiumsOwnName(const AppUnit &unit)
{
    return !unit.flatpak && (unit.id == "org.chromium.Chromium" || unit.id.starts_with("org.chromium.Chromium."));
}

std::string folderOf(const std::string &path)
{
    const size_t slash = path.rfind('/');
    return path.starts_with("/") && slash > 0 ? path.substr(0, slash) : std::string();
}

// Chromium keeps tabs in a sandbox that also hides them from us. By design
// they can't use the graphics card or the drive directly, so their missing
// numbers don't make the app's total incomplete.
bool isConfined(const Proc &p)
{
    if (p.kind == ProcKind::Wrapper)
        return true;
    const std::string type = argValue(p.raw, "--type=");
    return p.kind == ProcKind::Helper && (type == "renderer" || type == "zygote");
}

} // namespace

std::optional<AppUnit> parseAppUnit(const std::string &cgroup, const DesktopIndex &index)
{
    // Terminals nest further scopes inside, so the last app unit wins.
    std::string unit;
    std::istringstream in(cgroup);
    for (std::string part; std::getline(in, part, '/');) {
        if (part.starts_with("app-") && (part.ends_with(".scope") || part.ends_with(".service")))
            unit = part;
    }
    if (unit.empty())
        return std::nullopt;

    AppUnit out;
    out.unit = unit;
    std::string body = unit.substr(4, unit.rfind('.') - 4);
    if (unit.ends_with(".service")) {
        const size_t at = body.rfind('@');
        if (at != std::string::npos) {
            out.autostart = body.substr(at + 1) == "autostart";
            body.resize(at);
        }
    } else {
        const size_t dash = body.rfind('-');
        if (dash != std::string::npos)
            body.resize(dash);
    }
    if (body.starts_with("flatpak-")) {
        out.flatpak = true;
        out.id = unescapeUnit(body.substr(8));
        return out;
    }
    // The part before the last dash should be the launcher, but some launchers
    // forget to escape dashes in the id. An installed app settles it.
    for (std::string rest = body;;) {
        const std::string id = unescapeUnit(rest);
        if (index.byId(id)) {
            out.id = id;
            return out;
        }
        const size_t dash = rest.find('-');
        if (dash == std::string::npos)
            break;
        rest = rest.substr(dash + 1);
    }
    out.id = unescapeUnit(body.substr(body.rfind('-') + 1));
    return out;
}

void classify(Proc &p)
{
    const RawProc &r = p.raw;
    const std::string program = programOf(r), low = lower(program), comm = lower(r.comm);
    const auto set = [&](ProcKind kind, const char *label) {
        p.kind = kind;
        p.label = label;
    };
    const std::string script = scriptOf(r);
    p.kind = ProcKind::Program;
    p.label = script.empty() ? program : script;

    if (contains(low, "crashpad") || contains(low, "crashhandler") || contains(low, "crash_handler")
        || contains(low, "crashreporter") || contains(comm, "crashpad"))
        return set(ProcKind::Helper, "Crash reporter");

    const std::string type = argValue(r, "--type=");
    if (!type.empty()) {
        const bool browser = isBrowserProgram(program) || (!r.args.empty() && isBrowserProgram(baseName(r.args[0])));
        const bool extension = std::find(r.args.begin(), r.args.end(), "--extension-process") != r.args.end();
        if (type == "renderer")
            return set(ProcKind::Helper, extension ? "Extension" : browser ? "Tab or page" : "Window or page");
        if (type == "gpu-process")
            return set(ProcKind::Helper, "Graphics helper");
        if (type == "zygote" || type == "broker")
            return set(ProcKind::Helper, "Starts new pages");
        if (type == "crashpad-handler")
            return set(ProcKind::Helper, "Crash reporter");
        if (type == "utility") {
            const std::string sub = argValue(r, "--utility-sub-type=");
            return set(ProcKind::Helper,
                       contains(sub, "NetworkService")     ? "Network helper"
                           : contains(sub, "AudioService") ? "Sound helper"
                           : contains(sub, "Storage")      ? "Storage helper"
                           : contains(sub, "VideoCapture") ? "Camera helper"
                                                           : "Small helper");
        }
    }
    if (std::find(r.args.begin(), r.args.end(), "-contentproc") != r.args.end()) {
        const std::string last = r.args.back();
        return set(ProcKind::Helper,
                   last == "tab"           ? "Tab or page"
                       : last == "gpu"     ? "Graphics helper"
                       : last == "socket"  ? "Network helper"
                       : last == "rdd"     ? "Video helper"
                                           : "Small helper");
    }

    // Wine and Proton
    if (oneOf(low, std::array{"services.exe", "winedevice.exe", "plugplay.exe", "svchost.exe", "explorer.exe", "rpcss.exe",
                              "tabtip.exe", "conhost.exe", "wineserver", "wineserver64", "wineserver32"})
        || comm == "wineserver")
        return set(ProcKind::Helper, "Windows compatibility");
    if (oneOf(low, std::array{"steam.exe", "wineboot.exe", "start.exe"}))
        return set(ProcKind::Launcher, "Windows compatibility");
    if (low == "robloxstudiobeta.exe")
        return set(ProcKind::Program, "Studio");
    if (low.ends_with(".exe"))
        p.label = program.substr(0, program.size() - 4);

    // Steam
    if (low == "steamwebhelper")
        return set(ProcKind::Helper, "Store and library pages");
    if (low == "reaper" && std::find(r.args.begin(), r.args.end(), "SteamLaunch") != r.args.end())
        return set(ProcKind::Launcher, "Started by Steam");
    if (script == "proton" || low == "proton")
        return set(ProcKind::Launcher, "Proton");

    if (oneOf(low, std::array{"bwrap", "xdg-dbus-proxy", "flatpak", "flatpak-spawn", "flatpak-bwrap", "srt-bwrap", "pv-bwrap",
                              "pv-adverb", "pressure-vessel-wrap", "zypak-helper", "zypak-sandbox"})
        || low.starts_with("steam-runtime-"))
        return set(ProcKind::Wrapper, "Sandbox");
    if (isShell(low) && !script.empty())
        p.kind = ProcKind::Launcher;
}

void addUp(App &app)
{
    app.cpu = app.mem = app.gpu = app.vram = app.disk = Sum();
    app.memExact = true;
    std::map<std::string, double> engines;
    for (const Proc &p : app.procs) {
        app.cpu.add(p.cpu);
        app.mem.add(p.mem);
        if (p.mem && *p.mem > 0 && !p.memExact)
            app.memExact = false;
        const bool confined = isConfined(p);
        if (p.gpu || !confined)
            app.gpu.add(p.gpu);
        for (const auto &[engine, percent] : p.engines)
            engines[engine] += percent;
        if (p.vram)
            app.vram.add(p.vram);
        const bool haveDisk = p.readBps && p.writeBps;
        if (haveDisk || !confined)
            app.disk.add(haveDisk ? std::optional(*p.readBps + *p.writeBps) : std::nullopt);
    }
    // Engines work side by side: 30% drawing and 30% video is not 60% busy.
    app.gpu.value = 0;
    for (const auto &[engine, percent] : engines)
        app.gpu.value = std::max(app.gpu.value, percent);
}

std::vector<App> groupProcesses(std::vector<Proc> procs, const DesktopIndex &index, const GroupOptions &options)
{
    std::unordered_map<int, size_t> byPid;
    for (size_t i = 0; i < procs.size(); ++i) {
        byPid[procs[i].raw.id.pid] = i;
        classify(procs[i]);
    }
    const auto parent = [&](size_t i) -> std::optional<size_t> {
        const auto it = byPid.find(procs[i].raw.ppid);
        // A child can't be older than its parent, unless the pid was reused.
        if (it == byPid.end() || it->second == i || procs[it->second].raw.id.start > procs[i].raw.id.start)
            return std::nullopt;
        return it->second;
    };

    struct Info {
        std::string key;
        std::string launch; // which start of the app this belongs to
        const DesktopEntry *entry = nullptr;
        std::string fallback;
        bool flatpak = false, autostart = false, game = false;
    };
    std::vector<Info> info(procs.size());

    // Units whose name isn't an installed app's, or is Chromium's, and which app they really are.
    std::vector<std::optional<AppUnit>> units(procs.size());
    std::map<std::string, const DesktopEntry *> really;
    const auto isUser = [&](const RawProc &r) { return !r.kernel && r.uid && *r.uid == options.uid; };
    const auto isUnclear = [&](const AppUnit &u) {
        return !u.flatpak && !u.autostart && (isChromiumsOwnName(u) || !index.byId(u.id));
    };
    for (size_t i = 0; i < procs.size(); ++i) {
        const RawProc &r = procs[i].raw;
        if (!isUser(r))
            continue;
        units[i] = parseAppUnit(r.cgroup, index);
        if (!units[i] || !isUnclear(*units[i]) || really.contains(units[i]->unit))
            continue;
        // The folder the program is in settles it. Tabs hide their program, but not their command.
        const std::string path = !r.exe.empty() ? r.exe : r.args.empty() ? std::string() : r.args[0];
        if (const DesktopEntry *e = index.byFolder(folderOf(path)))
            really[units[i]->unit] = e;
    }
    // Else what the browser left behind in the unit it was started in: its crash reporter, and two "cat" from its
    // start script.
    for (size_t i = 0; i < procs.size(); ++i) {
        const auto up = parent(i);
        if (!up || !units[i] || !units[*up] || !isChromiumsOwnName(*units[*up]) || isUnclear(*units[i])
            || really.contains(units[*up]->unit))
            continue;
        if (procs[i].label == "Crash reporter" || programOf(procs[i].raw) == "cat") {
            if (const DesktopEntry *e = index.byId(units[i]->id))
                really[units[*up]->unit] = e;
        }
    }

    for (size_t i = 0; i < procs.size(); ++i) {
        const RawProc &r = procs[i].raw;
        Info &out = info[i];
        if (r.id.pid == options.selfPid) {
            out.key = "self";
            continue;
        }
        if (r.kernel || !r.uid || *r.uid != options.uid || isCritical(r)) {
            out.key = kSystemKey;
            continue;
        }
        // A game started by Steam lives in Steam's cgroup. Only the process
        // tree tells them apart.
        size_t at = i;
        for (int depth = 0; depth < 32; ++depth) {
            const RawProc &a = procs[at].raw;
            if (std::find(a.args.begin(), a.args.end(), "SteamLaunch") != a.args.end()) {
                const std::string id = argValue(a, "AppId=");
                if (!id.empty()) {
                    out.key = "steam-game:" + id;
                    out.fallback = "Steam game";
                    out.game = true;
                    break;
                }
            }
            const auto up = parent(at);
            if (!up)
                break;
            at = *up;
        }
        if (!out.key.empty())
            continue;

        if (const auto &unit = units[i]) {
            const auto found = really.find(unit->unit);
            const DesktopEntry *named = found != really.end() ? found->second : index.byId(unit->id);
            out.entry = named;
            if (!out.entry && !unit->flatpak)
                out.entry = index.byProgram(programOf(r));
            // Small desktop services start through the same mechanism as apps
            // but have no name a person would recognise.
            const bool desktopPart = !unit->flatpak && unit->autostart
                && ((out.entry && out.entry->noDisplay) || (!out.entry && unit->id.starts_with("org.kde.")));
            if (desktopPart || isCriticalProgram(unit->id)) {
                out = Info();
                out.key = kSystemKey;
                continue;
            }
            // Keyed by the unit, so one app stays together even if a helper
            // happens to match another .desktop file.
            out.key = "app:" + lower(named ? named->id : unit->id);
            out.fallback = unit->id;
            out.launch = unit->flatpak ? std::string() : unit->unit;
            out.flatpak = unit->flatpak;
            out.autostart = unit->autostart;
            continue;
        }
        if (const DesktopEntry *e = index.byProgram(programOf(r))) {
            out.key = "app:" + lower(e->id);
            out.entry = e;
            out.fallback = e->id;
        }
    }

    // What is still unnamed belongs to the closest named parent.
    std::function<void(size_t, int)> inherit = [&](size_t i, int depth) {
        if (!info[i].key.empty())
            return;
        info[i].key = kSystemKey;
        const auto up = depth < 64 ? parent(i) : std::nullopt;
        if (!up)
            return;
        inherit(*up, depth + 1);
        if (info[*up].key != kSystemKey && info[*up].key != "self")
            info[i] = info[*up];
    };
    for (size_t i = 0; i < procs.size(); ++i)
        inherit(i, 0);

    std::map<std::string, App> apps;
    std::map<std::string, std::vector<std::string>> launches; // parallel to App::procs
    for (size_t i = 0; i < procs.size(); ++i) {
        const Info &in = info[i];
        App &app = apps[in.key];
        app.key = in.key;
        app.system = in.key == kSystemKey;
        app.self = in.key == "self";
        app.game = app.game || in.game;
        app.flatpak = app.flatpak || in.flatpak;
        app.autostart = app.autostart || in.autostart;
        if (app.name.empty() && in.entry && !in.entry->name.empty()) {
            app.name = in.entry->name;
            app.icon = in.entry->icon;
        }
        if (in.game && app.name.empty())
            app.name = steamFolder(procs[i].raw);
        launches[in.key].push_back(in.launch);
        app.procs.push_back(std::move(procs[i]));
    }

    std::vector<App> out;
    for (auto &[key, app] : apps) {
        if (app.system) {
            app.name = "System";
            app.icon = "preferences-system";
        } else if (app.self) {
            app.name = "Task Manager";
            app.icon = "utilities-system-monitor";
        } else if (app.game) {
            app.icon = app.icon.empty() ? "applications-games" : app.icon;
        }
        bool studio = false;
        for (const Proc &p : app.procs) {
            studio = studio || lower(programOf(p.raw)) == "robloxstudiobeta.exe";
            app.browser = app.browser || (p.kind == ProcKind::Program && isBrowserProgram(programOf(p.raw)));
        }
        if (studio)
            app.name = "Roblox Studio";
        if (app.name.empty()) {
            for (size_t i = 0; i < info.size() && app.name.empty(); ++i)
                if (info[i].key == key && !info[i].fallback.empty())
                    app.name = prettyName(info[i].fallback);
        }

        const auto &launch = launches[key];
        if (!app.system && !app.self) {
            // Helpers whose launch has no program left are probably leftovers.
            // Flatpak starts tabs in units of their own, so there the whole
            // app is looked at as one launch.
            std::map<std::string, bool> alive, helped;
            for (size_t i = 0; i < app.procs.size(); ++i) {
                const ProcKind kind = app.procs[i].kind;
                if (kind == ProcKind::Program || kind == ProcKind::Launcher)
                    alive[launch[i]] = true;
                // A crash reporter alone says nothing: it stays behind when a browser moves to a unit of its own.
                if (kind == ProcKind::Helper && app.procs[i].label != "Crash reporter")
                    helped[launch[i]] = true;
            }
            size_t programs = 0;
            for (size_t i = 0; i < app.procs.size(); ++i) {
                const Proc &p = app.procs[i];
                programs += p.kind == ProcKind::Program;
                if (alive[launch[i]] || !helped[launch[i]])
                    continue;
                app.leftovers.push_back(p.raw.id);
                app.leftoverMem += static_cast<double>(p.mem.value_or(0));
            }
            const auto stopped = [](const Proc &p) { return p.raw.state == 'T' || p.kind != ProcKind::Program; };
            app.paused = programs > 0 && std::all_of(app.procs.begin(), app.procs.end(), stopped);

            // The program at the top of the tree carries the app's name.
            const auto roots = closeTargets(app);
            for (Proc &p : app.procs) {
                if (p.kind == ProcKind::Program && p.label != "Studio"
                    && std::find(roots.begin(), roots.end(), p.raw.id) != roots.end())
                    p.label = "Main program";
            }
        } else if (app.self) {
            for (Proc &p : app.procs)
                p.label = "This window";
        }
        addUp(app);
        out.push_back(std::move(app));
    }
    return out;
}

std::vector<ProcId> closeTargets(const App &app)
{
    std::unordered_map<int, const Proc *> byPid;
    for (const Proc &p : app.procs)
        byPid[p.raw.id.pid] = &p;
    std::vector<ProcId> out;
    for (const Proc &p : app.procs) {
        if (p.kind != ProcKind::Program)
            continue;
        bool nested = false;
        int up = p.raw.ppid;
        for (int depth = 0; depth < 64 && !nested; ++depth) {
            const auto it = byPid.find(up);
            if (it == byPid.end())
                break;
            nested = it->second->kind == ProcKind::Program;
            up = it->second->raw.ppid;
        }
        if (!nested)
            out.push_back(p.raw.id);
    }
    return out.empty() ? allTargets(app) : out;
}

std::vector<ProcId> allTargets(const App &app)
{
    std::vector<ProcId> out;
    for (const Proc &p : app.procs)
        out.push_back(p.raw.id);
    return out;
}

const App *Frame::find(const std::string &key) const
{
    const auto it = std::find_if(apps.begin(), apps.end(), [&](const App &a) { return a.key == key; });
    return it == apps.end() ? nullptr : &*it;
}

uint64_t App::oldestStart() const
{
    uint64_t oldest = UINT64_MAX;
    for (const Proc &p : procs)
        oldest = std::min(oldest, p.raw.id.start);
    return oldest;
}

} // namespace kizz
