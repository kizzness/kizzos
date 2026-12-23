#include "desktop.h"

#include "procreader.h"
#include "text.h"

#include <algorithm>
#include <cstdlib>
#include <set>
#include <sstream>

namespace fs = std::filesystem;

namespace kizz {

std::optional<DesktopEntry> readDesktopFile(const fs::path &path)
{
    const auto text = readFile(path);
    if (!text)
        return std::nullopt;
    DesktopEntry e;
    e.id = path.stem().string();
    bool inside = false, found = false;
    std::istringstream in(*text);
    for (std::string line; std::getline(in, line);) {
        if (!line.empty() && line.back() == '\r')
            line.pop_back();
        if (line.empty() || line[0] == '#')
            continue;
        if (line[0] == '[') {
            inside = line == "[Desktop Entry]";
            found = found || inside;
            continue;
        }
        const size_t eq = line.find('=');
        if (!inside || eq == std::string::npos)
            continue;
        std::string key = line.substr(0, eq), value = line.substr(eq + 1);
        key.erase(key.find_last_not_of(" \t") + 1);
        value.erase(0, value.find_first_not_of(" \t"));
        e.keys.emplace(std::move(key), std::move(value));
    }
    if (!found)
        return std::nullopt;
    const auto get = [&](const char *k) {
        const auto it = e.keys.find(k);
        return it == e.keys.end() ? std::string() : it->second;
    };
    e.name = get("Name");
    e.icon = get("Icon");
    e.comment = get("Comment");
    e.exec = get("Exec");
    e.noDisplay = get("NoDisplay") == "true";
    e.hidden = get("Hidden") == "true";
    return e;
}

namespace {

// The word of an Exec line that names the program, with its path if it has one.
std::string execWord(const std::string &exec)
{
    static const std::set<std::string> vague = {"sh", "bash", "python", "python3", "perl", "java", "electron", "flatpak",
                                                "wine", "gjs", "node", "kioclient", "kcmshell6", "pkexec", "sudo",
                                                "gtk-launch", "gdbus", "dbus-send", "systemctl", "xdg-open", "steam-run"};
    std::istringstream in(exec);
    bool first = true, afterEnv = false;
    for (std::string word; in >> word;) {
        word.erase(std::remove(word.begin(), word.end(), '"'), word.end());
        if (word.empty())
            continue;
        const std::string base = baseName(word);
        if (first && base == "env") {
            afterEnv = true;
            first = false;
            continue;
        }
        if (afterEnv && (word[0] == '-' || word.find('=') != std::string::npos))
            continue;
        return vague.contains(base) ? std::string() : word;
    }
    return {};
}

bool isSharedFolder(const fs::path &folder)
{
    static const std::set<std::string> shared = {"", "bin", "sbin", "lib", "lib64", "libexec", "games", "opt"};
    return shared.contains(folder.filename().string());
}

} // namespace

std::string execProgram(const std::string &exec)
{
    const std::string word = execWord(exec);
    return word.empty() ? word : baseName(word);
}

std::vector<fs::path> DesktopIndex::systemDirs()
{
    std::vector<fs::path> dirs;
    const auto add = [&](const fs::path &p) {
        if (!p.empty() && std::find(dirs.begin(), dirs.end(), p) == dirs.end())
            dirs.push_back(p);
    };
    const char *home = std::getenv("HOME");
    const char *dataHome = std::getenv("XDG_DATA_HOME");
    if (dataHome && *dataHome)
        add(dataHome);
    else if (home && *home)
        add(fs::path(home) / ".local/share");
    if (home && *home)
        add(fs::path(home) / ".local/share/flatpak/exports/share");
    const char *env = std::getenv("XDG_DATA_DIRS");
    std::istringstream in(env && *env ? env : "/usr/local/share:/usr/share");
    for (std::string dir; std::getline(in, dir, ':');)
        add(dir);
    add("/var/lib/flatpak/exports/share");
    return dirs;
}

void DesktopIndex::load(const std::vector<fs::path> &dataDirs)
{
    m_byId.clear();
    m_byProgram.clear();
    m_byFolder.clear();
    for (const fs::path &dir : dataDirs) {
        const fs::path apps = dir / "applications";
        std::vector<fs::path> files;
        std::error_code ec;
        for (fs::recursive_directory_iterator it(apps, fs::directory_options::skip_permission_denied, ec), end;
             !ec && it != end; it.increment(ec)) {
            if (it->path().extension() == ".desktop")
                files.push_back(it->path());
        }
        std::sort(files.begin(), files.end());
        for (const fs::path &file : files) {
            auto e = readDesktopFile(file);
            if (!e)
                continue;
            // A file in a subfolder has that folder in its id: kde/foo -> kde-foo
            std::string id = file.lexically_relative(apps).replace_extension().string();
            std::replace(id.begin(), id.end(), '/', '-');
            e->id = id;
            add(std::move(*e));
        }
    }
}

// Earlier folders win, so the user's own files override the system's.
void DesktopIndex::add(DesktopEntry entry)
{
    const std::string id = lower(entry.id);
    if (m_byId.contains(id))
        return;
    if (!entry.hidden && !entry.noDisplay) {
        const std::string program = execProgram(entry.exec);
        if (!program.empty()) {
            // Browsers add one file per installed web app, all starting the
            // browser. The shortest command is the browser itself.
            const auto it = m_byProgram.find(program);
            if (it == m_byProgram.end() || m_byId.at(it->second).exec.size() > entry.exec.size())
                m_byProgram[program] = id;
            // /usr/bin/some-browser is a link to where the browser really is.
            const fs::path word = execWord(entry.exec);
            std::error_code ec;
            const fs::path real = fs::canonical(word.is_absolute() ? word : fs::path("/usr/bin") / word, ec);
            const fs::path folder = real.parent_path();
            if (!ec && !isSharedFolder(folder)) {
                const auto known = m_byFolder.find(folder.string());
                if (known == m_byFolder.end() || m_byId.at(known->second).exec.size() > entry.exec.size())
                    m_byFolder[folder.string()] = id;
            }
        }
    }
    m_byId.emplace(id, std::move(entry));
}

const DesktopEntry *DesktopIndex::byId(const std::string &id) const
{
    const auto it = m_byId.find(lower(id));
    return it == m_byId.end() || it->second.hidden ? nullptr : &it->second;
}

const DesktopEntry *DesktopIndex::byProgram(const std::string &program) const
{
    const auto it = m_byProgram.find(program);
    return it == m_byProgram.end() ? nullptr : byId(it->second);
}

const DesktopEntry *DesktopIndex::byFolder(const std::string &folder) const
{
    const auto it = m_byFolder.find(folder);
    return it == m_byFolder.end() ? nullptr : byId(it->second);
}

} // namespace kizz
