#!/usr/bin/env python3
"""Plain names for the apps that come with the system. Runs while the image is built.

Only the shown name changes. File ids, programs and pinned apps stay the same, and the old name stays as a search word,
so "dolphin" still finds Files. Hidden entries can still be started. See README.md.
A missing or strange file is a warning, never a failed build: the app then keeps its old name.
Usage: names.py [folder to treat as /]
"""
import pathlib, re, sys

FOLDER = "usr/share/applications"

# File id -> (name, old name, more search words, new description or None).
# "brand" is a name like Dolphin that no language translates. There, other languages get their own word for the kind of
# app if the file has one ("Dateiverwaltung"), and English if not. A name that is already translated is left alone.
APPS = {
    "org.kde.dolphin": ("Files", "Dolphin", "file explorer;my computer;this pc;folders", None),
    "org.kde.discover": ("App Store", "Discover", "microsoft store;download;shop", None),
    "org.kde.konsole": ("Terminal", "Konsole", "powershell", None),
    "systemsettings": ("Settings", "System Settings", "control panel;options;preferences", None),
    "org.kde.spectacle": ("Snipping Tool", "Spectacle", "screen recorder;print screen", None),
    "org.kde.gwenview": ("Photos", "Gwenview", "picture;image;viewer", "Look at your pictures"),
    "org.kde.haruna": ("Video Player", "Haruna", "movies;films;music;media player;vlc", "Play videos and music"),
    "org.kde.kamoso": ("Camera", "Kamoso", "webcam;photo;video", None),
    "org.kde.kwrite": ("Notepad", "KWrite", "wordpad", "Write and read plain text"),
    "org.kde.ark": ("Zip Files", "Ark", "zip;rar;7z;7-zip;winrar;unzip;extract;archive", "Open and make zip files"),
    "org.kde.kate": ("Code Editor", "Kate", "notepad++;script", "Write code and long text files"),
    "org.kde.filelight": ("Disk Space", "Filelight", "full;big files;treesize;windirstat", None),
    "org.kde.kcharselect": ("Character Map", "KCharSelect", "special characters;symbols", "Find and copy special characters"),
    "org.kde.plasma.emojier": ("Emoji", "Emoji Selector", "smiley", None),
    "org.kde.kfind": ("Find Files", "KFind", "lost file", None),
    "org.kde.partitionmanager": ("Disk Management", "KDE Partition Manager", "format;drive;usb stick;diskpart", None),
    "org.kde.kinfocenter": ("About this PC", "Info Center", "specs;system information;msinfo;dxdiag", None),
    "org.kde.kdeconnect.app": ("Phone Link", "KDE Connect", "android;iphone;your phone", "Connect your phone to this PC"),
    "org.freedesktop.IBus.Setup": ("Typing in Other Languages", "IBus Preferences", "chinese;japanese;korean;ime", None),
}
TRANSLATED = {"systemsettings", "org.kde.plasma.emojier", "org.kde.partitionmanager", "org.kde.kinfocenter",
              "org.freedesktop.IBus.Setup"}
# Invisible helpers that show up under "Open with" and in messages. They get the same name, nothing else
SAME_AS = {
    "org.kde.discover.urlhandler": "org.kde.discover",
    "org.kde.discover.flatpak": "org.kde.discover",
    "org.kde.discover.notifier": "org.kde.discover",
    "org.kde.discover.appstreampreview": "org.kde.discover",
    "org.kde.kdeconnect.handler": "org.kde.kdeconnect.app",
}
# Not shown in Start and search. Still installed, and Win+R with the command still starts them
HIDE = {
    "org.kde.kdebugsettings": "only for people who write KDE apps",
    "org.kde.kjournaldbrowser": "raw system log",
    "org.kde.drkonqi.coredump.gui": "crash data for programmers",
    "htop": "a second task manager, in a text window",
    "nvtop": "a second task manager, in a text window",
    "org.kde.plasma-systemmonitor": "a second task manager, ours is Task Manager",
    "org.kde.khelpcenter": "KDE's manuals. Would sit next to our own Help. Help menus inside apps still open it",
    "org.kde.kmenuedit": "opens from a right-click on the Start button",
    "org.kde.kdeconnect.sms": "opens from inside Phone Link",
    "org.kde.kwalletmanager": "holds keys for other apps, and deleting them signs you out",
}

LINE = re.compile(r"([A-Za-z0-9-]+)(?:\[([^\]]+)\])?\s*=\s*(.*)")


class Odd(Exception):
    """A file that doesn't look the way we expect."""


def split(text):
    """The [Desktop Entry] part as lines, with what is before and after it."""
    lines = text.splitlines()
    heads = [i for i, line in enumerate(lines) if line.strip() == "[Desktop Entry]"]
    if len(heads) != 1:
        raise Odd("no single [Desktop Entry] part")
    start = heads[0] + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("[")), len(lines))
    return lines[:start], lines[start:end], lines[end:]


def join(before, entry, after):
    return "\n".join(before + entry + after) + "\n"


def values(entry):
    """{key: {language or "": value}}"""
    found = {}
    for line in entry:
        m = LINE.fullmatch(line)
        if m:
            found.setdefault(m[1], {})[m[2] or ""] = m[3]
    return found


def is_english(lang):
    return re.fullmatch(r"en([_@.].*)?", lang) is not None


def words(text):
    # \; is a semicolon inside one word
    return [w.strip() for w in re.split(r"(?<!\\);", text) if w.strip()]


def put(entry, key, new):
    """Replaces every line of a key with new ({language: value}), where the first one was."""
    out, at = [], None
    for line in entry:
        m = LINE.fullmatch(line)
        if m and m[1] == key:
            at = len(out) if at is None else at
        else:
            out.append(line)
    if at is None:  # after the last real line, not after the empty ones
        at = len(out)
        while at and not out[at - 1].strip():
            at -= 1
    lines = [f"{key}[{lang}]={value}" if lang else f"{key}={value}" for lang, value in sorted(new.items())]
    return out[:at] + lines + out[at:]


def rename(text, app, search=True):
    name, old, extra, about = APPS[app]
    before, entry, after = split(text)
    have = values(entry)
    if "" not in have.get("Name", {}):
        raise Odd("no Name")
    kinds = have.get("GenericName", {})
    if app in TRANSLATED:
        names = {lang: v for lang, v in have["Name"].items() if lang and not is_english(lang) and v != have["Name"][""]}
    else:
        names = {lang: kinds[lang] for lang in have["Name"] if lang and not is_english(lang) and kinds.get(lang)}
    if have["Name"][""] not in (old, name):
        old += ";" + have["Name"][""]  # renamed by its makers since we looked
    entry = put(entry, "Name", {**names, "": name})
    if kinds:
        entry = put(entry, "GenericName", {**{lang: v for lang, v in kinds.items() if lang and not is_english(lang)}, "": name})
    if about:
        others = {lang: v for lang, v in have.get("Comment", {}).items() if lang and not is_english(lang)}
        entry = put(entry, "Comment", {**others, "": about})
    if search:
        # A language with its own search words doesn't see the English ones, so the old name goes into each
        lists = have.get("Keywords") or {"": ""}
        lists.setdefault("", "")
        new = {}
        for lang, known in lists.items():
            add = words(old + ";" + (name + ";" + extra if not lang or is_english(lang) else name))
            all_words = words(known)
            seen = {w.lower() for w in all_words}
            for word in add:
                if word.lower() not in seen:
                    seen.add(word.lower())
                    all_words.append(word)
            new[lang] = ";".join(all_words) + ";"
        entry = put(entry, "Keywords", new)
    return join(before, entry, after)


def hide(text):
    before, entry, after = split(text)
    if "Name" not in values(entry):
        raise Odd("no Name")
    return join(before, put(entry, "NoDisplay", {"": "true"}), after)


def change(root, app, work):
    """None, or what went wrong."""
    path = root / FOLDER / f"{app}.desktop"
    try:
        if not path.is_file():
            return "isn't there"
        old = path.read_bytes()
        new = work(old.decode("utf-8")).encode("utf-8")
        if new != old:
            path.write_bytes(new)
    except (Odd, OSError, UnicodeDecodeError) as e:
        return f"left as it was: {e}"
    return None


def run(root):
    problems = []
    jobs = [(app, lambda text, app=app: rename(text, app), f'"{APPS[app][0]}"') for app in APPS]
    jobs += [(app, lambda text, like=like: rename(text, like, search=False), f'"{APPS[like][0]}"')
             for app, like in SAME_AS.items()]
    jobs += [(app, hide, "hidden") for app in HIDE]
    for app, work, done in jobs:
        problem = change(root, app, work)
        if problem:
            problems.append(f"{app}.desktop {problem}")
        else:
            print(f"names: {app} is now {done}")
    return problems


if __name__ == "__main__":
    for line in run(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/")):
        print(f"::warning::names: {line}")
