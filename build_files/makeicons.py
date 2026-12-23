#!/usr/bin/env python3
"""Draws the Kizz icon theme: one dark disc, one white symbol. No icon gets its own color."""
import base64, pathlib, re, sys

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/icons/Kizz")

P = {
    "k": "M7 4v16M17 4l-9 8 9 8",
    "folder": "M3 6h7l2 3h9v11H3z",
    "globe": "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18",
    "pulse": "M2 12h5l3-8 4 16 3-8h5",
    "brush": "M4 20c0-4 2-6 5-6l2 2c0 3-3 4-7 4zM11 14L20 4M12 15l8-11",
    "bag": "M4 8h16v12H4zM8 8c0-6 8-6 8 0",
    "cam": "M3 7h5l2-3h4l2 3h5v12H3zM12 9.5a3.5 3.5 0 100 7 3.5 3.5 0 000-7z",
    "pic": "M3 4h18v16H3zM3 17l6-6 5 5 3-3 4 4",
    "snip": "M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 12h8",
    "sound": "M3 9h4l5-5v16l-5-5H3zM16 9c2 2 2 4 0 6M19 6c4 4 4 8 0 12",
    "gear": "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v4M12 18v4M2 12h4M18 12h4M5 5l3 3M16 16l3 3M19 5l-3 3M8 16l-3 3",
    "bin": "M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14",
    "net": "M4 5h16v11H4zM12 16v4M8 20h8",
    "doc": "M6 3h9l4 4v14H6zM9 12h7M9 16h7",
    "play": "M4 5h16v14H4zM10 9l5 3-5 3z",
    "term": "M4 6l6 6-6 6M12 18h8",
    "calc": "M6 3h12v18H6zM9 7h6M9 12h.1M12 12h.1M15 12h.1M9 16h.1M12 16h.1M15 16h.1",
    "box": "M4 4h16v5H4zM5 9v11h14V9M10 13h4",
    "down": "M12 4v11M6 10l6 6 6-6M5 20h14",
    "note": "M9 18V5l10-2v13M9 18a3 3 0 11-6 0 3 3 0 016 0zM19 16a3 3 0 11-6 0 3 3 0 016 0z",
    "home": "M3 11l9-8 9 8M6 9v11h12V9",
    "info": "M12 3a9 9 0 100 18 9 9 0 000-18zM12 11v6M12 7h.1",
    "print": "M7 9V3h10v6M4 9h16v8h-3M7 17H4V9M7 14h10v7H7z",
    "game": "M7 8h10a5 5 0 015 5c0 6-4 6-6 3H8c-2 3-6 3-6-3a5 5 0 015-5zM8 11v3M6.500 12.500h3M16 11.500h.1M18 13.500h.1",
    "sliders": "M4 7h9M17 7h3M15 5v4M4 17h3M11 17h9M9 15v4M4 12h16",
    "shield": "M12 3l8 3c0 8-3 13-8 15-5-2-8-7-8-15z",
    "stick": "M9 8V3h6v5M7 8h10v13H7zM12 11v6M9.500 14.500l2.500 2.500 2.500-2.500",
    "find": "M10 4a6 6 0 100 12 6 6 0 000-12zM15 15l6 6",
}

APPS = {
    "folder": "org.kde.dolphin system-file-manager",
    "pulse": "utilities-system-monitor org.kde.plasma-systemmonitor org.kizzos.TaskManager",
    "gear": "systemsettings preferences-system",
    "bag": "plasmadiscover org.kde.discover system-software-install",
    "snip": "spectacle org.kde.spectacle",
    "cam": "kamoso org.kde.kamoso",
    "pic": "gwenview org.kde.gwenview",
    "play": "haruna org.kde.haruna",
    "term": "utilities-terminal org.kde.konsole",
    "doc": "kate org.kde.kate kwrite org.kde.kwrite accessories-text-editor okular org.kde.okular",
    "calc": "accessories-calculator org.kde.kcalc kcalc",
    "box": "ark org.kde.ark",
    "info": "hwinfo org.kde.kinfocenter khelpcenter help-browser",
    "print": "printer system-config-printer",
    "game": "applications-games org.kizzos.GameMode",
    "sliders": "org.kizzos.Control",
    "sound": "org.kizzos.Audio",
    "shield": "security-high org.kizzos.scan",
    "stick": "org.kizzos.backup",
    "find": "kfind org.kde.kfind",
    "globe": "internet-web-browser",
}
PLACES = {
    "folder": "folder folder-open inode-directory folder-publicshare",
    "doc": "folder-documents folder-text",
    "down": "folder-download folder-downloads",
    "pic": "folder-pictures folder-images",
    "note": "folder-music folder-sound",
    "play": "folder-videos folder-video",
    "home": "user-home folder-home",
    "net": "user-desktop desktop",
    "bin": "user-trash user-trash-full",
}

DEFS = """<defs>
<radialGradient id="d" cx=".5" cy="0" r="1"><stop offset="0" stop-color="#6d5a60"/><stop offset=".55" stop-color="#3a2d31"/><stop offset="1" stop-color="#281e21"/></radialGradient>
<radialGradient id="r" cx=".5" cy="0" r="1"><stop offset="0" stop-color="#ee6b77"/><stop offset=".6" stop-color="#d02031"/><stop offset="1" stop-color="#a81525"/></radialGradient>
<linearGradient id="e" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity=".1"/></linearGradient>
</defs>"""


def spaced(path):
    # "0 100 18" is legal shorthand for two arc flags, but not every SVG reader takes it
    return re.sub(r"(a[\d.]+ [\d.]+ [\d.]+) ([01])([01])", r"\1 \2 \3 ", path)


def disc(inner, fill="d"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="64" height="64" viewBox="0 0 64 64">{DEFS}'
            f'<circle cx="32" cy="33.2" r="29.5" fill="#000" fill-opacity=".28"/>'
            f'<circle cx="32" cy="32" r="29.5" fill="url(#{fill})"/>'
            f'<circle cx="32" cy="32" r="28.9" fill="none" stroke="url(#e)" stroke-width="1.2"/>{inner}</svg>\n')


def glyph(name):
    return (f'<g transform="translate(16.4 16.4) scale(1.3)" fill="none" stroke="#fff" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"><path d="{spaced(P[name])}"/></g>')


def logo(png):
    data = base64.b64encode(pathlib.Path(png).read_bytes()).decode()
    return f'<image x="14" y="14" width="36" height="36" xlink:href="data:image/png;base64,{data}"/>'


def write(kind, names, svg):
    folder = OUT / kind / "scalable"
    folder.mkdir(parents=True, exist_ok=True)
    for n in names.split():
        (folder / f"{n}.svg").write_text(svg, encoding="utf-8")


for g, names in APPS.items():
    write("apps", names, disc(glyph(g)))
for g, names in PLACES.items():
    write("places", names, disc(glyph(g)))
write("apps", "kizz-start", disc(glyph("k"), "r"))

# Apps that aren't ours keep their own logo, placed on the same disc: name=path/to/logo.png
for pair in sys.argv[2:]:
    name, png = pair.split("=", 1)
    write("apps", name, disc(logo(png)))

(OUT / "index.theme").write_text("""[Icon Theme]
Name=Kizz
Comment=One dark disc, one white symbol
Inherits=breeze-dark,breeze,hicolor
FollowsColorScheme=false
Directories=apps/scalable,places/scalable,others/scalable

[apps/scalable]
Size=48
MinSize=16
MaxSize=512
Type=Scalable
Context=Applications

[places/scalable]
Size=48
MinSize=16
MaxSize=512
Type=Scalable
Context=Places

[others/scalable]
Size=48
MinSize=16
MaxSize=512
Type=Scalable
Context=Applications
""", encoding="utf-8")
print("icons:", sum(1 for _ in OUT.rglob("*.svg")))
