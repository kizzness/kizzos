#!/usr/bin/env python3
"""Turns off programs that start with the desktop but aren't needed by default. Runs while the image is built.

Nothing is uninstalled, and every change can be turned back on in the normal settings. See README.md.
It stops the build if a program is there but its switch isn't where we expect it, so nothing comes back unnoticed.
Usage: trim.py [folder to treat as /]
"""
import json, pathlib, re, sys

# Startup entry -> the program it starts
STARTUP = {
    "org.kde.xwaylandvideobridge.desktop": "usr/bin/xwaylandvideobridge",
    "org.kde.discover.notifier.desktop": "usr/libexec/DiscoverNotifier",
    "org.kde.kdeconnect.daemon.desktop": "usr/bin/kdeconnectd",
    "vmware-user.desktop": "usr/bin/vmware-user",
}
PHONE_TRAY = "usr/share/plasma/plasmoids/org.kde.kdeconnect/metadata.json"
PHONE_MENU = "kdeconnectfileitemaction"  # the right-click plugin's file name


def hide(text):
    """Off, but as an entry the user can turn on: Kizz Task Manager locks the ones with an early start phase."""
    out, inside = [], False
    for line in text.splitlines():
        if line.startswith("["):
            inside = line.strip() == "[Desktop Entry]"
            out.append(line)
            if inside:
                out += ["Hidden=true", "X-KDE-autostart-phase=2"]
        elif not (inside and re.match(r"(Hidden|X-KDE-autostart-phase)\s*=", line)):
            out.append(line)
    return "\n".join(out) + "\n"


def set_key(text, group, key, value, add=True):
    """Sets a key in a KDE settings file. With add=False it only changes a key that is already there."""
    out, inside, done, head = [], False, False, None
    for line in text.splitlines():
        if line.startswith("["):
            inside = line.strip() == f"[{group}]"
            if inside and head is None:
                head = len(out) + 1
        elif inside and re.match(re.escape(key) + r"(\[\$\w+\])?\s*=", line):
            if not done:
                out.append(f"{key}={value}")
            done = True
            continue
        out.append(line)
    if not done and add:
        if head is None:
            out += ([""] if out else []) + [f"[{group}]"]
            head = len(out)
        out.insert(head, f"{key}={value}")
    return "\n".join(out) + "\n"


def edit(path, change):
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    new = change(old)
    if new != old:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8", newline="\n")


def trim(root):
    problems = []
    for entry, program in STARTUP.items():
        path = root / "etc/xdg/autostart" / entry
        if path.is_file():
            edit(path, hide)
            print(f"off at startup: {entry}")
        elif (root / program).exists():
            problems.append(f"{program} is installed, but {path} isn't there")
        else:
            print(f"not in this image: {entry}")

    # The phone link is also woken by its tray icon and by Dolphin's right-click menu
    if (root / "usr/bin/kdeconnectd").exists():
        tray = root / PHONE_TRAY
        if tray.is_file():
            data = json.loads(tray.read_text(encoding="utf-8"))
            data["KPlugin"]["EnabledByDefault"] = False
            tray.write_text(json.dumps(data, ensure_ascii=False, indent=4) + "\n", encoding="utf-8", newline="\n")
        else:
            problems.append(f"the phone link is installed, but {tray} isn't there")
        if not list(root.glob(f"usr/lib*/qt6/plugins/kf6/kfileitemaction/{PHONE_MENU}.so")):
            problems.append(f"the phone link's right-click plugin isn't called {PHONE_MENU} any more")
        edit(root / "etc/xdg/kservicemenurc", lambda t: set_key(t, "Show", PHONE_MENU, "false"))

    # On-screen keyboard: KWin starts whatever this names. Empty is KDE's own way to say none
    main = root / "etc/xdg/kwinrc"
    for path in sorted((root / "usr/share/kde-settings").rglob("kwinrc")):
        edit(path, lambda t: set_key(t, "Wayland", "InputMethod", "", add=False))
    edit(main, lambda t: set_key(t, "Wayland", "InputMethod", ""))
    return problems


if __name__ == "__main__":
    found = trim(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/"))
    for problem in found:
        print(f"trim: {problem}", file=sys.stderr)
    sys.exit(1 if found else 0)
