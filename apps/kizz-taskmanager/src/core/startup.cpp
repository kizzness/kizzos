#include "startup.h"

#include "procreader.h"
#include "protect.h"
#include "text.h"

#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <sstream>

namespace fs = std::filesystem;

namespace kizz {

namespace {

// Marks a file that exists only because we switched a system entry off, so
// switching it on again can simply delete the file.
const std::string kMarker = "X-KizzOS-Override";

std::string value(const DesktopEntry &e, const std::string &key)
{
    const auto it = e.keys.find(key);
    return it == e.keys.end() ? std::string() : it->second;
}

bool listed(const std::string &list, const std::string &item)
{
    std::istringstream in(list);
    for (std::string part; std::getline(in, part, ';');)
        if (part == item)
            return true;
    return false;
}

bool isEnabled(const DesktopEntry &e)
{
    return !e.hidden && value(e, "X-GNOME-Autostart-enabled") != "false";
}

bool isLocked(const DesktopEntry &e, bool fromSystem)
{
    if (!fromSystem)
        return false;
    std::string program = execProgram(e.exec);
    if (isCriticalProgram(program))
        return true;
    for (const char *prefix : {"org.kde.plasma", "org.kde.kded", "org.kde.kwin", "org.freedesktop.", "polkit-", "pam_kwallet",
                               "gnome-keyring", "at-spi", "xdg-user-dirs", "klipper", "powerdevil", "org.kizzos.", "kizzos-"})
        if (e.id.starts_with(prefix))
            return true;
    return !value(e, "X-KDE-autostart-phase").empty() && value(e, "X-KDE-autostart-phase") != "2";
}

// Copies a .desktop file, dropping some keys of the main section and adding
// others right under its header. Everything else stays byte for byte.
std::string rewrite(const std::string &text, const std::vector<std::string> &drop, const std::vector<std::string> &add)
{
    std::string out;
    bool inside = false;
    std::istringstream in(text);
    for (std::string line; std::getline(in, line);) {
        if (!line.empty() && line[0] == '[') {
            inside = line.starts_with("[Desktop Entry]");
            out += line + "\n";
            if (inside)
                for (const std::string &a : add)
                    out += a + "\n";
            continue;
        }
        std::string key = line.substr(0, line.find('='));
        key.erase(key.find_last_not_of(" \t") + 1);
        if (inside && std::find(drop.begin(), drop.end(), key) != drop.end())
            continue;
        out += line + "\n";
    }
    return out;
}

// Writes next to the target, then swaps it in. A link is replaced, never
// followed: it may point at an installed app's own file.
bool replaceFile(const fs::path &target, const std::string &text)
{
    const fs::path temp = target.string() + ".kizz-new";
    {
        std::ofstream out(temp, std::ios::trunc | std::ios::binary);
        out << text;
        out.flush();
        if (!out) {
            std::error_code ec;
            fs::remove(temp, ec);
            return false;
        }
    }
    std::error_code ec;
    fs::rename(temp, target, ec);
    if (ec) {
        std::error_code ignored;
        fs::remove(temp, ignored);
    }
    return !ec;
}

} // namespace

Startup::Startup(fs::path userDir, std::vector<fs::path> systemDirs, std::string desktop)
    : m_user(std::move(userDir))
    , m_system(std::move(systemDirs))
    , m_desktop(std::move(desktop))
{
}

fs::path Startup::defaultUserDir()
{
    if (const char *config = std::getenv("XDG_CONFIG_HOME"); config && *config)
        return fs::path(config) / "autostart";
    const char *home = std::getenv("HOME");
    return home && *home ? fs::path(home) / ".config/autostart" : fs::path();
}

std::vector<fs::path> Startup::defaultSystemDirs()
{
    std::vector<fs::path> out;
    const char *env = std::getenv("XDG_CONFIG_DIRS");
    std::istringstream in(env && *env ? env : "/etc/xdg");
    for (std::string dir; std::getline(in, dir, ':');)
        if (!dir.empty())
            out.push_back(fs::path(dir) / "autostart");
    if (std::find(out.begin(), out.end(), fs::path("/etc/xdg/autostart")) == out.end())
        out.push_back("/etc/xdg/autostart");
    return out;
}

std::optional<fs::path> Startup::systemFile(const std::string &id) const
{
    for (const fs::path &dir : m_system) {
        std::error_code ec;
        if (fs::exists(dir / id, ec))
            return dir / id;
    }
    return std::nullopt;
}

std::vector<StartupItem> Startup::list() const
{
    std::map<std::string, fs::path> files; // first folder wins
    const auto scan = [&](const fs::path &dir) {
        std::error_code ec;
        for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec))
            if (it->path().extension() == ".desktop")
                files.emplace(it->path().filename().string(), it->path());
    };
    if (!m_user.empty())
        scan(m_user);
    for (const fs::path &dir : m_system)
        scan(dir);

    std::vector<StartupItem> out;
    for (const auto &[id, path] : files) {
        auto e = readDesktopFile(path);
        if (!e)
            continue;
        const auto original = systemFile(id);
        // A user file may hold nothing but Hidden=true. The name then comes
        // from the system file it hides.
        if (original && *original != path) {
            if (const auto sys = readDesktopFile(*original)) {
                if (e->name.empty())
                    e->name = sys->name;
                if (e->icon.empty())
                    e->icon = sys->icon;
                if (e->exec.empty())
                    e->exec = sys->exec;
                for (const auto &[k, v] : sys->keys)
                    e->keys.emplace(k, v);
            }
        }
        const std::string only = value(*e, "OnlyShowIn"), never = value(*e, "NotShowIn");
        if ((!only.empty() && !listed(only, m_desktop)) || listed(never, m_desktop))
            continue;
        StartupItem item;
        item.id = id;
        item.name = e->name.empty() ? e->id : e->name;
        item.icon = e->icon;
        item.comment = value(*e, "Comment");
        item.enabled = isEnabled(*e);
        item.fromSystem = original.has_value();
        item.locked = isLocked(*e, item.fromSystem);
        out.push_back(std::move(item));
    }
    std::sort(out.begin(), out.end(), [](const StartupItem &a, const StartupItem &b) {
        if (a.locked != b.locked)
            return !a.locked;
        return lower(a.name) < lower(b.name);
    });
    return out;
}

bool Startup::setEnabled(const std::string &id, bool enabled, std::string *error) const
{
    const auto fail = [&](const char *why) {
        if (error)
            *error = why;
        return false;
    };
    if (m_user.empty() || id.empty() || id.find('/') != std::string::npos || !id.ends_with(".desktop"))
        return fail("That startup entry isn't valid.");
    const auto items = list();
    const auto item = std::find_if(items.begin(), items.end(), [&](const StartupItem &i) { return i.id == id; });
    if (item == items.end())
        return fail("That startup entry no longer exists.");
    if (item->locked)
        return fail("The desktop needs this one to start.");
    if (item->enabled == enabled)
        return true;

    const fs::path mine = m_user / id;
    const auto system = systemFile(id);
    std::error_code ec;
    const bool haveMine = fs::exists(mine, ec);

    if (enabled && haveMine && system) {
        const auto e = readDesktopFile(mine);
        const auto original = readDesktopFile(*system);
        if (e && original && value(*e, kMarker) == "true" && isEnabled(*original))
            return fs::remove(mine, ec) || fail("The change could not be saved.");
    }

    const auto text = readFile(haveMine ? mine : *system);
    if (!text)
        return fail("The startup entry could not be read.");
    fs::create_directories(m_user, ec);

    std::vector<std::string> drop = {"Hidden", kMarker}, add;
    if (enabled) {
        drop.push_back("X-GNOME-Autostart-enabled");
        // The user's file might have been only an off switch.
        const auto e = readDesktopFile(haveMine ? mine : *system);
        if (e && e->exec.empty() && system) {
            const auto original = readFile(*system);
            if (!original)
                return fail("The startup entry could not be read.");
            return replaceFile(mine, rewrite(*original, drop, add)) || fail("The change could not be saved.");
        }
    } else {
        add.push_back("Hidden=true");
        if (!haveMine)
            add.push_back(kMarker + "=true");
    }
    return replaceFile(mine, rewrite(*text, drop, add)) || fail("The change could not be saved.");
}

} // namespace kizz
