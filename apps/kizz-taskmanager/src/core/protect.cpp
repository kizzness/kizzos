#include "protect.h"

#include "text.h"

#include <array>

namespace kizz {

namespace {

constexpr std::array exact = {
    "systemd", "(sd-pam)", "init", "login", "agetty", "seatd", "elogind",
    "dbus-daemon", "dbus-broker", "dbus-broker-launch",
    "plasmashell", "plasma_session", "plasma-session", "ksmserver", "ksplashqml", "startplasma-wayland",
    "startplasma-x11", "startplasma-waylandsession", "plasma-dbus-run-session-if-needed", "krunner", "Xwayland", "Xorg",
    "kded5", "kded6", "kglobalaccel5", "kglobalaccel6", "kglobalacceld", "kactivitymanagerd", "org_kde_powerdevil",
    "polkitd", "xembedsniproxy", "gmenudbusmenuproxy", "kaccess", "kcminit", "kcminit_startup",
    "pipewire", "pipewire-pulse", "pipewire-media-session", "wireplumber", "pulseaudio",
    "sddm", "sddm-helper", "sddm-greeter", "sddm-greeter-qt6", "plasmalogin", "gdm", "lightdm", "greetd",
    "kwalletd5", "kwalletd6", "ksecretd", "gnome-keyring-daemon", "ssh-agent", "gpg-agent",
    "flatpak-session-helper", "flatpak-portal", "flatpak-system-helper",
    "fcitx5", "ibus-daemon", "maliit-keyboard", "plasma-keyboard",
    "kizz-taskmanager",
};

constexpr std::array prefixes = {
    "systemd-", "kwin_", "xdg-desktop-portal", "xdg-document-portal", "xdg-permission-store",
    "polkit-", "at-spi", "kscreenlocker", "kscreen_", "plasma-login", "sddm-",
};

} // namespace

bool isCriticalProgram(const std::string &program)
{
    if (program.empty())
        return false;
    for (const std::string name : exact) {
        // The kernel cuts names off after 15 characters.
        if (program == name || (name.size() > 15 && program == name.substr(0, 15)))
            return true;
    }
    for (const std::string prefix : prefixes) {
        if (program.starts_with(prefix) || (prefix.size() > 15 && program == prefix.substr(0, 15)))
            return true;
    }
    return false;
}

bool isCritical(const RawProc &p)
{
    if (p.kernel || p.id.pid <= 1)
        return true;
    if (isCriticalProgram(p.comm) || isCriticalProgram(baseName(p.exe)))
        return true;
    if (!p.args.empty() && isCriticalProgram(baseName(p.args[0])))
        return true;
    // Whatever the desktop itself placed in the session or system slice.
    return p.cgroup.starts_with("/system.slice/") || p.cgroup == "/init.scope" || contains(p.cgroup, "/session.slice/")
        || p.cgroup.ends_with("/init.scope");
}

} // namespace kizz
