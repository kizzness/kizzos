// Installed apps, read from .desktop files: where names and icons come from.
#pragma once

#include <filesystem>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace kizz {

struct DesktopEntry {
    std::string id; // file name without .desktop
    std::string name;
    std::string icon;
    std::string comment;
    std::string exec;
    bool noDisplay = false;
    bool hidden = false;
    std::map<std::string, std::string> keys; // everything in [Desktop Entry]
};

std::optional<DesktopEntry> readDesktopFile(const std::filesystem::path &path);
// The program an Exec line really starts: skips env, variables and options.
// Empty for shells and interpreters, which say nothing about the app.
std::string execProgram(const std::string &exec);

class DesktopIndex
{
public:
    static std::vector<std::filesystem::path> systemDirs();

    void load(const std::vector<std::filesystem::path> &dataDirs);
    void add(DesktopEntry entry);

    const DesktopEntry *byId(const std::string &id) const;
    const DesktopEntry *byProgram(const std::string &program) const;
    // The app whose program lives in this folder. Nothing for folders many apps share, like /usr/bin.
    const DesktopEntry *byFolder(const std::string &folder) const;
    size_t size() const { return m_byId.size(); }

private:
    std::map<std::string, DesktopEntry> m_byId;     // lower case id
    std::map<std::string, std::string> m_byProgram; // program -> lower case id
    std::map<std::string, std::string> m_byFolder;  // folder of the real program -> lower case id
};

} // namespace kizz
