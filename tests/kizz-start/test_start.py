#!/usr/bin/env python3
"""Checks the Start menu without Qt: its files, every name used in them, and the scripts on pretend taskbars.

Usage: test_start.py            needs only Python. The scripts run in node, or in Edge or Chrome if there is no node
"""
import json, pathlib, re, shutil, subprocess, sys, tempfile, xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).resolve().parent
ROOT = next(p for p in (HERE.parent, HERE.parent.parent) if (p / "system_files").is_dir())
SHARE = ROOT / "system_files/usr/share"
APPLET = SHARE / "plasma/plasmoids/org.kizzos.start"
UI = APPLET / "contents/ui"

# Redeclaring one of these makes the whole file fail in Qt 6.8 and later
FINAL = {"left", "right", "top", "bottom", "baseline", "horizontalCenter", "verticalCenter"}
# Names from Qt and JavaScript, and properties of the KDE and Qt types the files are built from. Anything else that is
# used but not declared is a typing mistake, or has to be looked up in Qt's documentation and added here
KNOWN = set("""
Accessible Array Component Easing Flickable GridView Image Item Keys Layout ListView Math Qt String Text TextInput Window
Binding Connections DropArea FocusScope Instantiator Loader MouseArea NumberAnimation Rectangle Repeater Timer
RowLayout ColumnLayout Plasmoid PlasmoidItem Kirigami PC3 PlasmaExtras PlasmaCore Kicker KCoreAddons KCM KirigamiComponents
true false null undefined this
parent width height implicitWidth implicitHeight x y visible activeFocus count currentIndex cellHeight cellWidth scale active hovered visualFocus clicked
containsMouse event compactRepresentation activationTogglesExpanded section cursorPosition
""".split())
WORDS = set("""import property readonly alias required signal function return if else for while do switch case break default const let
var of in new typeof on as pragma component continue int real string bool size point void default enum""".split())


def strip(text):
    """Without comments, and with every text emptied. ${...} doesn't occur in these files"""
    out, i = [], 0
    for m in re.finditer(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', text, re.S):
        out.append(text[i:m.start()])
        out.append('""' if m[0][0] in "\"'" else "\n" * m[0].count("\n"))
        i = m.end()
    return "".join(out) + text[i:]


def own_types():
    return {p.stem for p in UI.glob("*.qml")}


def names(code):
    """What a file declares: ids, properties, signals, functions, their parameters and local variables"""
    found = set(re.findall(r"\bid:\s*(\w+)", code))
    found |= set(re.findall(r"\bproperty\s+(?:alias|[\w.<>]+)\s+(\w+)", code))
    for name, parameters in re.findall(r"\b(?:signal|function)\s+(\w+)\s*\(([^)]*)\)", code):
        found.add(name)
        for part in filter(None, (p.strip() for p in parameters.split(","))):
            found |= {part.split(":")[0].strip(), part.split()[-1]}
    found |= set(re.findall(r"\b(?:const|let|var)\s+(\w+)", code))
    for line in re.findall(r"\bconst\s+([^;]+);", code):
        found |= set(re.findall(r"(?:^|,)\s*(\w+)\s*=", line))
    for one, many in re.findall(r"(?:\b(\w+)|\(([\w\s,]*)\))\s*=>", code):
        found |= {one} | {p.strip() for p in many.split(",")}
    return found


def inherited(file):
    """What the root element has from another of our files"""
    code = strip(file.read_text(encoding="utf-8"))
    root = re.search(r"^([\w.]+) \{", code, re.M)[1]
    base = UI / (root + ".qml")
    return names(strip(base.read_text(encoding="utf-8"))) if base.exists() else set()


def qml(file):
    raw = file.read_text(encoding="utf-8")
    code, bad = strip(raw), []
    for a, b in ("{}", "()", "[]"):
        if code.count(a) != code.count(b):
            bad.append(f"{code.count(a)} {a} but {code.count(b)} {b}")
    ids = re.findall(r"\bid:\s*(\w+)", code)
    # The entries of the right-click menu are objects with an "id" too, written on one line
    ids = [i for i in re.findall(r"^\s*id:\s*(\w+)\s*$", code, re.M)]
    bad += [f"id {i} is there twice" for i in set(ids) if ids.count(i) > 1]
    bad += [f"id {i} starts with a capital" for i in ids if i[0].isupper()]
    declared = re.findall(r"^\s*(?:(?:default|readonly|required)\s+)*property\s+(?:alias|[\w.<>]+)\s+(\w+)", code, re.M)
    bad += [f"property {n} can't be redeclared" for n in declared if n in FINAL]

    modules = dict((a, m) for m, a in re.findall(r"^import\s+([\w.]+)\s+as\s+(\w+)", code, re.M))
    for alias, module in modules.items():
        if not re.search(rf"\b{alias}\.", re.sub(r"^import.*", "", code, flags=re.M)):
            bad.append(f"{module} is imported for nothing")
    for alias in set(re.findall(r"\b(Kirigami|PC3|PlasmaExtras|PlasmaCore|Kicker|KCoreAddons|KCM|KirigamiComponents)\.", code)):
        if alias not in modules:
            bad.append(f"{alias} isn't imported")
    if re.search(r"\b(Row|Column|Grid)Layout\b|\bLayout\.", code) and "import QtQuick.Layouts" not in code:
        bad.append("QtQuick.Layouts isn't imported")
    if re.search(r"\bPlasmoid(Item)?\b", code) and "import org.kde.plasma.plasmoid" not in code:
        bad.append("org.kde.plasma.plasmoid isn't imported")

    # Colours come from the look
    bad += [f"fixed colour {c}" for c in re.findall(r'"(#[0-9a-fA-F]{3,8})"', raw)]
    bad += [f"fixed colour {c}" for c in re.findall(r'[cC]olor:\s*"(\w+)"', raw) if c != "transparent"]
    bad += ["fixed colour made from numbers"] if re.search(r"Qt\.(rgba|hsla|hsva)\(", raw) else []

    body = re.sub(r"^import.*$", "", code, flags=re.M)
    known = KNOWN | WORDS | own_types() | names(code) | inherited(file)
    for m in re.finditer(r"(?<![\w.])(?<!\?\.)([A-Za-z_]\w*)", body):
        after = body[m.end():m.end() + 3].lstrip()
        if m[1] in known or (after.startswith(":") and not body[:m.start()].rstrip().endswith("?")):
            continue
        if re.match(r"\s*\.\w+(\.\w+)*\s*:|\s*\{", body[m.end():]) and m[1] in ("anchors", "font", "icon", "border", "easing"):
            continue
        if re.fullmatch(r"on[A-Z]\w*", m[1]):
            continue
        bad.append(f"line {body.count(chr(10), 0, m.start()) + 1}: {m[1]} isn't declared")
    return bad


def package():
    bad = []
    data = json.loads((APPLET / "metadata.json").read_text(encoding="utf-8"))
    plugin = data["KPlugin"]
    if plugin["Id"] != APPLET.name:
        bad.append("the Id isn't the folder's name")
    if data["KPackageStructure"] != "Plasma/Applet" or not plugin["EnabledByDefault"]:
        bad.append("not a widget that is switched on")
    if data.get("X-Plasma-Provides") != ["org.kde.plasma.launchermenu"]:
        bad.append("the Meta key wouldn't find it")
    space = {"k": "http://www.kde.org/standards/kcfg/1.0"}
    entries = {e.get("name"): e for e in ET.parse(APPLET / "contents/config/main.xml").getroot().iterfind(".//k:entry", space)}
    for name, entry in entries.items():
        if entry.get("type") not in ("String", "StringList", "Bool", "Int") or entry.find("k:default", space) is None:
            bad.append(f"setting {name} has a wrong type or no default")
    used = set()
    for file in UI.glob("*.qml"):
        used |= set(re.findall(r"Plasmoid\.configuration\.(\w+)", strip(file.read_text(encoding="utf-8")))) - {"writeConfig"}
    script = (SHARE / "kizzos/taskbar-start.js").read_text(encoding="utf-8")
    used |= set(re.findall(r'menu\.writeConfig\("(\w+)"', script))
    bad += [f"setting {n} is used but not in main.xml" for n in sorted(used - set(entries))]
    bad += [f"setting {n} is never used" for n in sorted(set(entries) - used)]
    for app in entries["favorites"].find("k:default", space).text.split(","):
        if not re.fullmatch(r"preferred://browser|[\w.-]+\.desktop", app):
            bad.append(f"pinned app {app!r}")
    return bad


def enter():
    """Qt moves the marked line when results come in above it, so what Enter opens can't come from currentIndex"""
    menu, rows = (strip((UI / f).read_text(encoding="utf-8")) for f in ("StartMenu.qml", "AppList.qml"))
    bad = ["StartMenu.qml reads results.currentIndex"] if re.search(r"results\.currentIndex(?!\s*=[^=])", menu) else []
    if menu.count("launch(results.model, results.row)") != 2:
        bad.append("Enter doesn't open results.row")
    if "line.index === scroll.row" not in rows:
        bad.append("the marked line isn't the one Enter opens")
    if "results.chosen = false" not in menu:
        bad.append("a new search keeps the line chosen before")
    return bad


def pins():
    """Fedora's own list would replace ours. An earlier folder wins setting by setting, so each one has to be there"""
    lines = (ROOT / "system_files/etc/xdg/kicker-extra-favoritesrc").read_text(encoding="utf-8").splitlines()
    rest = [line for line in lines if line and not line.startswith("#")]
    return [] if rest == ["[General]", "Prepend=", "Append=", "IgnoreDefaults=false"] else [f"unexpected: {rest}"]


def plain(file):
    data = file.read_bytes()
    bad = ["has Windows line ends"] if b"\r" in data else []
    if data.startswith(b"\xef\xbb\xbf"):
        bad.append("starts with a BOM")
    if not data.endswith(b"\n"):
        bad.append("doesn't end with a new line")
    data.decode("utf-8")
    return bad


def scripts():
    """The Plasma scripts on pretend taskbars: tests/kizz-taskbar/test_layout.js"""
    test = ROOT / "tests/kizz-taskbar/test_layout.js"
    node = shutil.which("node")
    if node:
        done = subprocess.run([node, str(test)], capture_output=True, text=True, encoding="utf-8")
        return done.stdout + done.stderr, done.returncode == 0
    places = [shutil.which(n) for n in ("msedge", "google-chrome", "chromium", "chrome")]
    places += [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
    browser = next((p for p in places if p and pathlib.Path(p).exists()), None)
    if not browser:
        return "NOT RUN: neither node nor a browser is here", False
    files = ["plasma/look-and-feel/org.kizzos.desktop/contents/layouts/org.kde.plasma.desktop-layout.js",
             "kizzos/taskbar-keep-pins.js", "kizzos/taskbar-update.js", "kizzos/taskbar-start.js"]
    texts = json.dumps([(SHARE / f).read_text(encoding="utf-8") for f in files]).replace("</", "<\\/")
    page = ('<!DOCTYPE html><meta charset="utf-8"><pre id="out">did not run</pre><script>' + test.read_text(encoding="utf-8")
            + f"\nconst r = tests(...{texts}); document.getElementById('out').textContent = r.text + '\\nbad: ' + r.bad;</script>")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        file = pathlib.Path(folder) / "test.html"
        file.write_text(page, encoding="utf-8")
        done = subprocess.run([browser, "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={folder}/profile", "--dump-dom",
                               file.as_uri()], capture_output=True, text=True, encoding="utf-8", timeout=90)
    out = re.search(r'<pre id="out">(.*?)</pre>', done.stdout, re.S)
    text = out[1].replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&") if out else "the browser gave nothing"
    return text, text.endswith("\nbad: 0")


def main():
    results = [("the package", package()), ("what Enter opens", enter()), ("a new user's pinned apps", pins())]
    for file in sorted(p for p in APPLET.rglob("*") if p.is_file()):
        results.append((file.relative_to(APPLET).as_posix(), plain(file) + (qml(file) if file.suffix == ".qml" else [])))
    for name in ("libexec/kizzos-look", "share/kizzos/taskbar-start.js", "share/kizzos/taskbar-keep-pins.js"):
        results.append((name, plain(ROOT / "system_files/usr" / name)))
    for name, bad in results:
        print(f"FAILED: {name}: " + "; ".join(bad) if bad else f"ok: {name}")
    text, fine = scripts()
    print(text)
    return 1 if any(bad for _, bad in results) or not fine else 0


if __name__ == "__main__":
    sys.exit(main())
