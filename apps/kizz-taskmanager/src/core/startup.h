// Apps that start with the PC. Turning one off only writes a small file in the
// user's own settings; nothing is uninstalled and system files stay as they are.
#pragma once

#include "desktop.h"

namespace kizz {

struct StartupItem {
    std::string id; // file name, with .desktop
    std::string name;
    std::string icon;
    std::string comment;
    bool enabled = true;
    bool fromSystem = false; // installed for everyone
    bool locked = false;     // the desktop needs it
};

class Startup
{
public:
    // desktop: the running desktop's name, for OnlyShowIn / NotShowIn.
    Startup(std::filesystem::path userDir, std::vector<std::filesystem::path> systemDirs, std::string desktop = "KDE");

    static std::filesystem::path defaultUserDir();
    static std::vector<std::filesystem::path> defaultSystemDirs();

    std::vector<StartupItem> list() const;
    bool setEnabled(const std::string &id, bool enabled, std::string *error = nullptr) const;

private:
    std::optional<std::filesystem::path> systemFile(const std::string &id) const;

    std::filesystem::path m_user;
    std::vector<std::filesystem::path> m_system;
    std::string m_desktop;
};

} // namespace kizz
