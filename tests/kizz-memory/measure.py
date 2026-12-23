#!/usr/bin/env python3
"""Runs as root in a test machine: how much of the desktop's memory comes from our own parts?

Swaps one part at a time for KDE's own in the settings of the test user, starts the desktop again and measures it.
Every version is measured once per round, in a different order, because single numbers differ by tens of MB.
"""
import pathlib, re, shutil, statistics, subprocess, sys, time

USER = "tester"
ROUNDS, SETTLE = 3, 45
FILES = ("plasma-org.kde.plasma.desktop-appletsrc", "plasmashellrc", "plasmarc")
APPLETS, THEME = FILES[0], FILES[2]
KDE_START = (APPLETS, r"^plugin=org\.kizzos\.start$", "plugin=org.kde.plasma.kickoff")
KDE_PICTURE = (APPLETS, r"^wallpaperplugin=org\.kizzos\.\w+$", "wallpaperplugin=org.kde.image")
PLAIN_COLOUR = (APPLETS, r"^wallpaperplugin=org\.kizzos\.\w+$", "wallpaperplugin=org.kde.color")
# A copy without any pictures, made by the Containerfile: shows what the rest of our background needs
NO_PICTURES = (APPLETS, r"^wallpaperplugin=org\.kizzos\.\w+$", "wallpaperplugin=org.kizzos.flowtest")
NO_POP = (APPLETS, r"^plugin=org\.kizzos\.taskbarpop$", "plugin=org.kde.plasma.marginsseparator")
# Ours can be in this file or in KDE's own defaults. This file wins, so the whole of it is written
KDE_THEME = (THEME, r"(?s)\A.*\Z", "[Theme]\nname=default\n")
# What is swapped, and the words that must not be in use afterwards
VERSIONS = {
    "ours": ([], []),
    "kde-start": ([KDE_START], ["org.kizzos.start"]),
    "kde-picture": ([KDE_PICTURE], ["org.kizzos.flow", "org.kizzos.scene"]),
    "plain-colour": ([PLAIN_COLOUR], ["org.kizzos.flow", "org.kizzos.scene"]),
    "flow-no-pictures": ([NO_PICTURES], ["org.kizzos.scene"]),
    "no-taskbar-pop": ([NO_POP], ["org.kizzos.taskbarpop"]),
    "kde-theme": ([KDE_THEME], ["theme:kizz"]),
    "all-kde": ([KDE_START, KDE_PICTURE, NO_POP, KDE_THEME], ["org.kizzos", "theme:kizz"]),
}
IN_USE = ('var all = desktops().map(function (d) { return d.wallpaperPlugin; });'
          'panels().forEach(function (p) { p.widgets().forEach(function (w) { all.push(w.type); }); });'
          'if (typeof theme !== "undefined") { all.push("theme:" + theme); } print(all.join(" "));')


def swap(texts, changes):
    """New settings. A part that isn't there is a mistake, not a saving of nothing"""
    texts = dict(texts)
    for name, old, new in changes:
        texts[name], count = re.subn(old, new, texts[name], flags=re.M)
        if not count:
            raise LookupError(f"{old} isn't in {name}")
    return texts


def kind(path):
    if not path or path.startswith(("[heap", "[anon", "[stack")):
        return "own data"
    if ".so" in path:
        return "libraries"
    if path.startswith(("/dev/dri", "/dev/shm", "/memfd:", "/dev/zero", "anon_inode")):
        return "pictures and shared"
    return "other files"


def split(smaps):
    """MB per kind, shared parts split between the programs that use them"""
    found, now = {}, None
    for line in smaps.splitlines():
        head = re.match(r"[0-9a-f]+-[0-9a-f]+ \S+ \S+ \S+ \S+\s*(.*)", line)
        if head:
            now = kind(head[1])
        elif line.startswith("Pss:"):
            found[now] = found.get(now, 0) + int(line.split()[1]) / 1024
    return found


def table(results):
    """results: version -> list of MB"""
    base = statistics.median(results["ours"])
    lines = [f"{'version':16}{'middle':>8}{'saves':>7}   each round"]
    for name, all_mb in results.items():
        middle = statistics.median(all_mb)
        lines.append(f"{name:16}{middle:8.0f}{base - middle:7.0f}   {' '.join(f'{mb:.0f}' for mb in all_mb)}")
    return lines


def say(text):
    print(f"memory: {text}", flush=True)


def as_user(*command):
    run = f"/run/user/{pathlib.Path('/home', USER).stat().st_uid}"
    return subprocess.run(["runuser", "-u", USER, "--", "env", f"XDG_RUNTIME_DIR={run}", f"DBUS_SESSION_BUS_ADDRESS=unix:path={run}/bus",
                           *command], capture_output=True, text=True, timeout=90)


def pid_of(program):
    return subprocess.run(["pgrep", "-o", "-x", "-u", USER, program], capture_output=True, text=True).stdout.strip()


def stop_desktop():
    as_user("systemctl", "--user", "stop", "plasma-plasmashell.service")
    if pid_of("plasmashell"):
        raise RuntimeError("the desktop didn't stop, so its settings can't be changed")


def memory(program):
    return split(pathlib.Path(f"/proc/{pid_of(program)}/smaps").read_text())


def main():
    home = pathlib.Path("/home", USER)
    end = time.monotonic() + 420
    while not (home / ".config/kizzos-taskbar-version").exists() or not pid_of("plasmashell"):
        if time.monotonic() > end:
            sys.exit("memory: FAIL the desktop or its look never got ready")
        time.sleep(5)
    time.sleep(90)  # the look asks our Start menu for up to a minute if it loaded
    # Stopped first, because KDE writes some settings only when it closes
    stop_desktop()
    ours = {name: (home / ".config" / name).read_text() if (home / ".config" / name).exists() else "" for name in FILES}
    results, names = {name: [] for name in VERSIONS}, list(VERSIONS)
    for turn in range(ROUNDS):
        for name in names[turn * 2:] + names[:turn * 2]:
            changes, unwanted = VERSIONS[name]
            stop_desktop()
            for file, text in swap(ours, changes).items():
                path = home / ".config" / file
                path.write_text(text)
                shutil.chown(path, USER, USER)
            as_user("systemctl", "--user", "start", "plasma-plasmashell.service")
            time.sleep(SETTLE)
            used = as_user("qdbus-qt6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", IN_USE).stdout.strip()
            wrong = [word for word in unwanted if word in used]
            wrong += [new for file, _, new in changes if file == APPLETS and new.partition("=")[2] not in used.split()]
            if not used or wrong or (name == "ours" and "org.kizzos.start" not in used):
                sys.exit(f"memory: FAIL {name} isn't what is running: {used or 'no answer'}")
            shell, kwin = memory("plasmashell"), memory("kwin_wayland")
            results[name].append(sum(shell.values()))
            parts = ", ".join(f"{k} {mb:.0f}" for k, mb in sorted(shell.items(), key=lambda x: -x[1]))
            say(f"round {turn + 1} {name}: plasmashell {sum(shell.values()):.0f} ({parts}), kwin {sum(kwin.values()):.0f}")
            if turn == 0:
                say(f"in use for {name}: {used}")
                say(f"picture {name}")
                time.sleep(12)
    for line in table(results):
        say(line)
    say("done")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit(f"memory: FAIL {type(e).__name__}: {e}")
