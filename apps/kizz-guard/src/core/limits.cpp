#include "limits.h"

#include "protect.h" // the task manager's
#include "text.h"

#include <algorithm>
#include <array>
#include <sstream>

namespace kizz::guard {

namespace {

struct Text {
    const char *code, *text;
};

constexpr std::array texts = {
    // Never closed because of what it is
    Text{"system", "It's part of the system."},
    Text{"studio", "Roblox Studio, Vinegar and Wine are never closed."},
    Text{"roblox", "Roblox is never closed."},
    Text{"steam", "Steam may be running or updating a game."},
    Text{"game", "Games and game launchers are never closed."},
    Text{"terminal", "A terminal may be running something."},
    Text{"work", "It may have unsaved work."},
    Text{"files", "It may be copying, downloading or installing files."},
    Text{"recorder", "It can record the screen or sound."},
    Text{"sound-tool", "It changes how your PC sounds."},
    Text{"vpn", "Closing it could turn off your VPN."},
    // Not now
    Text{"downloading", "It's downloading a file."},
    Text{"playing", "It's playing sound."},
    Text{"recording", "It's recording, or using the microphone, camera or screen."},
    Text{"awake", "It asked the PC to stay awake, so it's probably busy."},
    Text{"sound-unknown", "Something is playing or recording, and it isn't clear which app it is."},
    Text{"unknown", "Not everything could be checked, so it was left alone."},
    Text{"windows-unknown", "Open windows can't be seen right now."},
    // Not sure
    Text{"unclear", "It isn't clear which windows belong to it, so it's only watched."},
    Text{"mixed", "Another app runs inside it, so it's only watched."},
    Text{"unknown-app", "It isn't an installed app Guard knows, so it's only watched."},
    // The user's choice
    Text{"no-rule", "There is no rule for it, so it's only watched."},
    Text{"next-time", "Your choice counts from the next time its last window closes."},
    Text{"allowed", "You allowed it to stay in the background."},
    Text{"rules-broken", "The rules file can't be read, so nothing is closed."},
    Text{"kept", "You chose to keep it."},
    Text{"never-had-window", "It hasn't had a window since Guard started watching."},
    Text{"asked", "It was asked to quit."},
    Text{"still-running", "It was asked to quit but is still running. Guard never forces it."},
    Text{"not-closed", "It couldn't be asked to quit."},
};

struct Known {
    const char *start; // of the app ID, in lower case
    const char *code;
    bool whole = false; // the ID has to be exactly this
};

constexpr std::array known = {
    Known{"org.vinegarhq.sober", "roblox"},
    Known{"sober", "roblox", true},
    Known{"org.vinegarhq.", "studio"},
    Known{"vinegar", "studio"},
    Known{"roblox", "studio"},
    Known{"wine", "studio"},
    Known{"org.winehq.", "studio"},
    Known{"com.usebottles.", "studio"},
    Known{"protontricks", "studio"},
    Known{"com.github.matoking.protontricks", "studio"},
    Known{"steam", "steam"},
    Known{"com.valvesoftware.", "steam"},
    Known{"lutris", "game"},
    Known{"net.lutris.", "game"},
    Known{"heroic", "game"},
    Known{"com.heroicgameslauncher.", "game"},
    Known{"org.prismlauncher.", "game"},
    Known{"minecraft", "game"},
    Known{"com.mojang.", "game"},
    Known{"gamescope", "game"},

    Known{"org.kizzos.", "system"},
    Known{"kizz-", "system"},
    Known{"kizzos-", "system"},
    Known{"plasma", "system"},
    Known{"kwin", "system"},
    Known{"kde-", "system"},
    Known{"systemsettings", "system"},
    Known{"org.kde.plasma", "system"},
    Known{"org.kde.kwin", "system"},
    Known{"org.kde.kded", "system"},
    Known{"org.kde.krunner", "system"},
    Known{"org.kde.kdeconnect", "system"},
    Known{"org.kde.polkit", "system"},
    Known{"org.kde.kwallet", "system"},
    Known{"org.kde.ksecret", "system"},
    Known{"org.kde.powerdevil", "system"},
    Known{"org.kde.xwaylandvideobridge", "system"},
    Known{"org.kde.akonadi", "system"},
    Known{"org.kde.discover", "files"},
    Known{"org.freedesktop.", "system"},
    Known{"org.fcitx.", "system"},
    Known{"ibus", "system"},
    Known{"xdg-", "system"},

    Known{"konsole", "terminal"},
    Known{"org.kde.konsole", "terminal"},
    Known{"org.kde.yakuake", "terminal"},
    Known{"kitty", "terminal"},
    Known{"alacritty", "terminal"},
    Known{"foot", "terminal", true},
    Known{"xterm", "terminal"},
    Known{"org.gnome.ptyxis", "terminal"},
    Known{"org.gnome.console", "terminal"},
    Known{"org.gnome.terminal", "terminal"},
    Known{"org.wezfurlong.", "terminal"},
    Known{"com.mitchellh.ghostty", "terminal"},

    Known{"org.kde.kate", "work"},
    Known{"org.kde.kwrite", "work"},
    Known{"org.kde.krita", "work"},
    Known{"org.kde.kdenlive", "work"},
    Known{"code", "work"},
    Known{"com.visualstudio.", "work"},
    Known{"com.vscodium.", "work"},
    Known{"codium", "work"},
    Known{"com.jetbrains.", "work"},
    Known{"jetbrains", "work"},
    Known{"org.libreoffice.", "work"},
    Known{"libreoffice", "work"},
    Known{"org.blender.", "work"},
    Known{"blender", "work"},
    Known{"org.gimp.", "work"},
    Known{"gimp", "work"},
    Known{"org.inkscape.", "work"},
    Known{"org.audacityteam.", "work"},
    Known{"md.obsidian.", "work"},
    Known{"org.mozilla.thunderbird", "work"},

    Known{"org.kde.dolphin", "files"},
    Known{"org.kde.ark", "files"},
    Known{"org.qbittorrent.", "files"},
    Known{"com.transmissionbt.", "files"},

    Known{"com.obsproject.", "recorder"},
    Known{"com.dec05eba.", "recorder"},
    Known{"gpu-screen-recorder", "recorder"},
    Known{"org.kde.spectacle", "recorder"},
    Known{"com.github.wwmm.easyeffects", "sound-tool"},

    Known{"proton.vpn", "vpn"},
    Known{"proton-vpn", "vpn"},
    Known{"protonvpn", "vpn"},
    Known{"com.protonvpn.", "vpn"},
};

// Words from the freedesktop.org menu specification that apps put in their own .desktop file
constexpr std::array categories = {
    Text{"Game", "game"},
    Text{"Emulator", "game"},
    Text{"TerminalEmulator", "terminal"},
    Text{"FileManager", "files"},
    Text{"FileTransfer", "files"},
    Text{"P2P", "files"},
    Text{"Archiving", "files"},
    Text{"Compression", "files"},
    Text{"DiscBurning", "files"},
    Text{"PackageManager", "files"},
    Text{"Development", "work"},
    Text{"IDE", "work"},
    Text{"TextEditor", "work"},
    Text{"Office", "work"},
    Text{"WordProcessor", "work"},
    Text{"Spreadsheet", "work"},
    Text{"Presentation", "work"},
    Text{"Graphics", "work"},
    Text{"AudioVideoEditing", "work"},
    Text{"Sequencer", "work"},
    Text{"Email", "work"},
    Text{"Recorder", "recorder"},
    Text{"Mixer", "sound-tool"},
    Text{"System", "system"},
    Text{"Settings", "system"},
};

std::string programOf(const RawProc &p)
{
    return lower(baseName(!p.exe.empty() ? p.exe : p.args.empty() ? p.comm : p.args[0]));
}

} // namespace

Why why(const char *code)
{
    for (const Text &t : texts)
        if (std::string_view(t.code) == code)
            return {code, QString::fromUtf8(t.text)};
    return {code, QString::fromLatin1(code)};
}

Why protectedApp(const std::string &key, const DesktopEntry *entry)
{
    // "system", "self" and "steam-game:123" are the task manager's own words
    if (key.starts_with("steam-game:"))
        return why("game");
    if (!key.starts_with("app:"))
        return why("system");
    const std::string id = lower(idOf(key));
    if (isCriticalProgram(id))
        return why("system");
    for (const Known &k : known)
        if (k.whole ? id == k.start : id.starts_with(k.start))
            return why(k.code);
    if (!entry)
        return {};

    const auto value = [&](const char *name) {
        const auto it = entry->keys.find(name);
        return it == entry->keys.end() ? std::string() : it->second;
    };
    std::istringstream in(value("Categories"));
    std::vector<std::string> words;
    for (std::string word; std::getline(in, word, ';');)
        words.push_back(word);
    for (const Text &c : categories)
        if (std::find(words.begin(), words.end(), c.code) != words.end())
            return why(c.text);
    if (lower(value("Terminal")) == "true")
        return why("terminal");
    const std::string exec = lower(entry->exec);
    if (contains(exec, "vinegar") || contains(exec, ".exe") || exec.starts_with("wine") || contains(exec, "/wine") || contains(exec, " wine"))
        return why("studio");
    if (contains(exec, "steam"))
        return why("steam");
    return {};
}

Why protectedProcess(const Proc &proc, const Peek &peek)
{
    const RawProc &p = proc.raw;
    const std::string program = programOf(p), comm = lower(p.comm);
    if (program == "sober")
        return why("roblox");
    if (program.starts_with("wine") || comm.starts_with("wine") || program == "vinegar" || program.ends_with(".exe"))
        return why("studio");
    if (program == "steam" || program == "steamwebhelper")
        return why("steam");
    if (program == "gamescope" || program == "pv-adverb" || program.starts_with("pressure-vessel"))
        return why("game");
    for (const std::string &arg : p.args) {
        const std::string low = lower(arg);
        // Only the program itself, not every file an app was asked to open
        if (&arg == &p.args.front() && low.ends_with(".exe"))
            return why("studio");
        if (arg == "SteamLaunch" || contains(low, "steamapps/common/") || contains(low, "steamapps\\common\\"))
            return why("game");
    }
    if (program.starts_with("gpu-screen-recorder") || program == "obs" || program == "wf-recorder")
        return why("recording");
    if (peek.terminal)
        return why("terminal");
    if (peek.downloading)
        return why("downloading");
    if (peek.recording)
        return why("recording");
    if (peek.playing)
        return why("playing");
    return {};
}

} // namespace kizz::guard
