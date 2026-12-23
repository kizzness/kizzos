#!/usr/bin/env python3
"""Writes the theme files for every look into system_files. Run it again after changing a color here.

The shapes and colors come from Mockups/desktop-styles.html. Everything is drawn by this script.
"""
import json
import pathlib

HERE = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "system_files").is_dir())
SHARE = HERE / "system_files/usr/share"

# ink: text, dim: quieter text, hi: links, ac: highlight. Each background is (normal, alternate)
LOOKS = {
    "bare": dict(name="Bare", note="Flat and plain. The lightest one", dark=True,
                 window=("#121212", "#1c1c1c"), view=("#121212", "#1c1c1c"), button=("#262626", "#383838"), header=("#121212", "#121212"),
                 ink="#f3f0f2", dim="#b3adb2", hi="#ff7a85", ac="#c81f30", hover="#e64655"),
    "current": dict(name="Current", note="Dark charcoal with red", dark=True,
                    window=("#1b1a1c", "#262427"), view=("#201e21", "#262427"), button=("#343136", "#454147"), header=("#1b1a1c", "#1b1a1c"),
                    ink="#f3f0f2", dim="#b3adb2", hi="#ff7a85", ac="#c81f30", hover="#e64655"),
    "gummy": dict(name="Gummy", note="Thick outlines and bright colors", dark=False,
                  window=("#fff3d6", "#ffe9b8"), view=("#fffdf7", "#fff3d6"), button=("#ffe07a", "#ffd24a"), header=("#ffcf33", "#8fd8ff"),
                  ink="#21143a", dim="#4f4169", hi="#a01060", ac="#c41f75", hover="#21143a"),
    "glass": dict(name="Glass", note="Tinted see-through glass", dark=False,
                  window=("#f1f5f8", "#e3ebf1"), view=("#ffffff", "#eef4f8"), button=("#d6e4ee", "#c3d8e6"), header=("#f1f5f8", "#e3ebf1"),
                  ink="#10243a", dim="#425870", hi="#a3101c", ac="#c81f30", hover="#d02031"),
    "aqua": dict(name="Aqua", note="Sky, water and shiny buttons", dark=False,
                 window=("#eaf6fd", "#dceefa"), view=("#ffffff", "#eaf4fb"), button=("#cfe8f7", "#b5d8ef"), header=("#c8f1ff", "#d3eef8"),
                 ink="#10243a", dim="#3f566e", hi="#075a90", ac="#0a6cab", hover="#2a9be0"),
    "goo": dict(name="Goo", note="Aqua turned up, with a smiling sun", dark=False,
                window=("#ffe9f8", "#ffd9f2"), view=("#ffffff", "#fff0fa"), button=("#ffd0ef", "#ffb8e6"), header=("#ffc2ea", "#f0d3f4"),
                ink="#2a0b45", dim="#5b3777", hi="#970c58", ac="#c41f75", hover="#ff4fb8"),
}


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexa(c):
    return "#" + "".join(f"{round(x):02x}" for x in c)


def luma(c):
    parts = [x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]


def contrast(a, b):
    a, b = sorted((luma(a), luma(b)), reverse=True)
    return (a + .05) / (b + .05)


def readable(color, backs, dark):
    """Moves a color toward white or black until it can be read on every background."""
    c = rgb(color)
    end = (255, 255, 255) if dark else (0, 0, 0)
    for step in range(101):
        out = tuple(x + (e - x) * step / 100 for x, e in zip(c, end))
        if all(contrast(tuple(round(x) for x in out), rgb(b)) >= 4.6 for b in backs):
            return hexa(out)
    raise ValueError(color)


def write(path, text):
    path = SHARE / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


# Color schemes

def scheme(key, p, panel=False):
    ident = "Kizz" + p["name"]
    tuples = lambda h: ",".join(str(x) for x in rgb(h))
    out = [f"[General]\nColorScheme={ident}\nName=Kizz {p['name']}\n", "[KDE]\ncontrast=4\n"]
    states = dict(Negative="#ff7070", Neutral="#f6be5a", Positive="#78d28c", Visited="#d6a0be") if p["dark"] else \
        dict(Negative="#b3121f", Neutral="#8a4b00", Positive="#1c6b2a", Visited="#7a3e9d")

    def group(name, backs, ink, dim, hi, dark):
        both = list(backs)
        fore = dict(Normal=ink, Inactive=dim, Active=hi, Link=hi, **states)
        lines = [f"[Colors:{name}]", f"BackgroundNormal={tuples(backs[0])}", f"BackgroundAlternate={tuples(backs[1])}"]
        lines += [f"Foreground{k}={tuples(readable(v, both, dark))}" for k, v in
                  ((k, fore[k]) for k in ("Normal", "Inactive", "Active", "Link", "Visited", "Negative", "Neutral", "Positive"))]
        lines += [f"DecorationFocus={tuples(p['ac'])}", f"DecorationHover={tuples(p['hover'])}"]
        out.append("\n".join(lines) + "\n")

    ink, dim, hi = p["ink"], p["dim"], p["hi"]
    group("Window", p["window"], ink, dim, hi, p["dark"])
    group("View", p["view"], ink, dim, hi, p["dark"])
    group("Button", p["button"], ink, dim, hi, p["dark"])
    deep = hexa(x * .82 for x in rgb(p["ac"]))
    keep = dict(states)
    states.update(Negative="#ffdcdc", Neutral="#ffebbe", Positive="#d7ffe1", Visited="#f5d7eb")
    group("Selection", (p["ac"], deep), "#ffffff", "#ffe9ec", "#ffffff", True)
    states.update(keep)
    group("Tooltip", p["window"], ink, dim, hi, p["dark"])
    states.update(Negative="#ff7070", Neutral="#f6be5a", Positive="#78d28c", Visited="#d6a0be")
    night = ("#1b1a1c", "#262427")
    group("Complementary", night, "#f3f0f2", "#b3adb2", "#ff8f98", True)
    states.update(keep)
    group("Header", p["header"], ink, dim, hi, p["dark"])
    out.append("[ColorEffects:Disabled]\nColor=112,111,110\nColorAmount=0\nColorEffect=0\nContrastAmount=0.65\nContrastEffect=1\n"
               "IntensityAmount=0.1\nIntensityEffect=2\n")
    out.append("[ColorEffects:Inactive]\nChangeSelectionColor=true\nColor=112,111,110\nColorAmount=0.025\nColorEffect=2\n"
               "ContrastAmount=0.1\nContrastEffect=2\nEnable=false\nIntensityAmount=0\nIntensityEffect=0\n")
    act, ina = p["header"]
    wm = [("activeBackground", act), ("activeForeground", ink), ("activeBlend", ink),
          ("inactiveBackground", ina), ("inactiveForeground", readable(dim, [ina], p["dark"])), ("inactiveBlend", dim)]
    out.append("[WM]\n" + "\n".join(f"{k}={tuples(v)}" for k, v in wm) + "\n")
    return "\n".join(out)


# Frames. A frame is cut into nine parts: corners keep their size, sides and middle stretch.

class Frame:
    def __init__(self, prefix, left, top, right, bottom, x=0, y=0, middle=32):
        self.prefix = prefix
        self.xs = [x, x + left, x + left + middle, x + left + middle + right]
        self.ys = [y, y + top, y + top + middle, y + top + middle + bottom]
        self.layers = []

    def box(self, inset=(0, 0, 0, 0)):
        l, t, r, b = inset
        return (self.xs[0] + l, self.ys[0] + t, self.xs[3] - r, self.ys[3] - b)

    def fill(self, box, radius, paint):
        self.layers.append(([(box, radius)], paint))

    def ring(self, outer, radius, inner, inner_radius, paint):
        self.layers.append(([(outer, radius), (inner, inner_radius)], paint))

    def path(self, box, radius, col, row):
        """The part of one rounded box that falls inside one of the nine cells."""
        x0, y0 = max(box[0], self.xs[col]), max(box[1], self.ys[row])
        x1, y1 = min(box[2], self.xs[col + 1]), min(box[3], self.ys[row + 1])
        if x1 <= x0 or y1 <= y0:
            return ""
        r = radius
        tl = r if col == 0 and row == 0 else 0
        tr = r if col == 2 and row == 0 else 0
        br = r if col == 2 and row == 2 else 0
        bl = r if col == 0 and row == 2 else 0
        d = f"M{x0 + tl:g} {y0:g}H{x1 - tr:g}"
        d += f"A{tr:g} {tr:g} 0 0 1 {x1:g} {y0 + tr:g}" if tr else ""
        d += f"V{y1 - br:g}" + (f"A{br:g} {br:g} 0 0 1 {x1 - br:g} {y1:g}" if br else "")
        d += f"H{x0 + bl:g}" + (f"A{bl:g} {bl:g} 0 0 1 {x0:g} {y1 - bl:g}" if bl else "")
        d += f"V{y0 + tl:g}" + (f"A{tl:g} {tl:g} 0 0 1 {x0 + tl:g} {y0:g}" if tl else "")
        return d + "z"

    def svg(self, extra=None):
        names = [["topleft", "top", "topright"], ["left", "center", "right"], ["bottomleft", "bottom", "bottomright"]]
        out = []
        for row in range(3):
            for col in range(3):
                x, y = self.xs[col], self.ys[row]
                w, h = self.xs[col + 1] - x, self.ys[row + 1] - y
                if not w or not h:
                    continue
                # The clear box gives every part its exact size, whatever is drawn in it
                parts = [f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="#000" fill-opacity="0"/>']
                if extra:
                    parts += extra(self, col, row)
                for shapes, paint in self.layers:
                    d = "".join(self.path(b, r, col, row) for b, r in shapes)
                    if d:
                        parts.append(f'<path fill-rule="evenodd" d="{d}" {paint}/>')
                name = f"{self.prefix}-{names[row][col]}" if self.prefix else names[row][col]
                out.append(f'<g id="{name}">{"".join(parts)}</g>')
        return "\n".join(out)


def soft_shadow(pad, radius, strength, ident):
    """A soft edge around the window, only outside it. pad: left, top, right, bottom."""
    size = pad[0]
    stops = [(1 - k / 6, strength * (k / 6) ** 2) for k in range(7)]  # 1 = far edge, 0 = at the window

    def defs(f):
        x0, y0, x1, y1 = f.box((size,) * 4)
        far = size + radius
        line = "".join(f'<stop offset="{o:.3f}" stop-color="#000" stop-opacity="{a:.3f}"/>' for o, a in reversed(stops))
        ring = f'<stop offset="{radius / far:.3f}" stop-color="#000" stop-opacity="0"/>' + "".join(
            f'<stop offset="{(radius + o * size) / far:.3f}" stop-color="#000" stop-opacity="{a:.3f}"/>' for o, a in reversed(stops))
        out = []
        for name, a, b, c, d in (("l", x0, 0, x0 - size, 0), ("r", x1, 0, x1 + size, 0), ("t", 0, y0, 0, y0 - size), ("b", 0, y1, 0, y1 + size)):
            out.append(f'<linearGradient id="{ident}{name}" gradientUnits="userSpaceOnUse" x1="{a:g}" y1="{b:g}" x2="{c:g}" y2="{d:g}">{line}</linearGradient>')
        for name, cx, cy in (("tl", x0 + radius, y0 + radius), ("tr", x1 - radius, y0 + radius), ("bl", x0 + radius, y1 - radius), ("br", x1 - radius, y1 - radius)):
            out.append(f'<radialGradient id="{ident}{name}" gradientUnits="userSpaceOnUse" cx="{cx:g}" cy="{cy:g}" r="{far:g}">{ring}</radialGradient>')
        return "".join(out)

    def cell(f, col, row):
        X, Y = f.xs, f.ys
        x0, y0, x1, y1 = f.box((size,) * 4)
        box = lambda name, a, b, c, d: f'<rect x="{a:g}" y="{b:g}" width="{c - a:g}" height="{d - b:g}" fill="url(#{ident}{name})"/>'
        far = size + radius
        if (col, row) == (1, 0):
            return [box("t", X[1], Y[0], X[2], y0)]
        if (col, row) == (1, 2):
            return [box("b", X[1], y1, X[2], Y[3])]
        if (col, row) == (0, 1):
            return [box("l", X[0], Y[1], x0, Y[2])]
        if (col, row) == (2, 1):
            return [box("r", x1, Y[1], X[3], Y[2])]
        if (col, row) == (0, 0):
            return [box("tl", X[0], Y[0], X[0] + far, Y[0] + far)] + ([box("l", X[0], Y[0] + far, x0, Y[1])] if Y[1] > Y[0] + far else [])
        if (col, row) == (2, 0):
            return [box("tr", X[3] - far, Y[0], X[3], Y[0] + far)] + ([box("r", x1, Y[0] + far, X[3], Y[1])] if Y[1] > Y[0] + far else [])
        if (col, row) == (0, 2):
            return [box("bl", X[0], Y[3] - far, X[0] + far, Y[3])]
        if (col, row) == (2, 2):
            return [box("br", X[3] - far, Y[3] - far, X[3], Y[3])]
        return []
    return defs, cell


def down(ident, y0, y1, stops):
    inner = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    return f'<linearGradient id="{ident}" gradientUnits="userSpaceOnUse" x1="0" y1="{y0:g}" x2="0" y2="{y1:g}">{inner}</linearGradient>'


def picture(w, h, body, defs="", style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}">\n{style}'
            + (f"<defs>{defs}</defs>\n" if defs else "") + body + "\n</svg>\n")


# Panel and popup backgrounds. solid: no blur (also Light). clear: used by Plasma only while blur is on
PANELS = {
    "glass": dict(radius=8, edge="#ffffff", edge_a=.45, text="#ffffff",
                  solid=[(0, "#7d333e", 1), (.48, "#5c1a22", 1), (.5, "#4a121a", 1), (1, "#46101a", 1)],
                  clear=[(0, "#742c37", .9), (.48, "#541720", .86), (.5, "#2e0a10", .84), (1, "#46101a", .84)]),
    "aqua": dict(radius=20, edge="#ffffff", edge_a=1, text="#10243a",
                 solid=[(0, "#ffffff", 1), (.46, "#c8f1ff", 1), (.5, "#8edaf7", 1), (1, "#b9f0ff", 1)],
                 clear=[(0, "#ffffff", .92), (.46, "#c8f1ff", .88), (.5, "#8edaf7", .88), (1, "#b9f0ff", .9)]),
    "goo": dict(radius=22, edge="#ffffff", edge_a=1, text="#2a0b45",
                solid=[(0, "#ffffff", 1), (.4, "#d6ff7a", 1), (.52, "#9aec1c", 1), (1, "#d9ff66", 1)],
                clear=[(0, "#ffffff", .92), (.4, "#d6ff7a", .86), (.52, "#9aec1c", .84), (1, "#d9ff66", .88)]),
}
POPUPS = {
    "glass": dict(PANELS["glass"], radius=9,
                  solid=[(0, "#5e2830", 1), (1, "#2c0b11", 1)], clear=[(0, "#5e2830", .88), (1, "#2c0b11", .86)]),
    "aqua": dict(PANELS["aqua"], radius=20,
                 solid=[(0, "#ffffff", 1), (.6, "#e6f8ff", 1), (1, "#c9eefd", 1)], clear=[(0, "#ffffff", .94), (.6, "#dff6ff", .9), (1, "#c2ecfd", .88)]),
    "goo": dict(PANELS["goo"], radius=24,
                solid=[(0, "#ffffff", 1), (.55, "#ffe6f7", 1), (1, "#dcf6ff", 1)], clear=[(0, "#ffffff", .94), (.55, "#ffe0f5", .92), (1, "#d4f4ff", .9)]),
}
# Only colors named by class follow the user's color scheme; Plasma swaps this style block itself
FOLLOW = ('<style type="text/css" id="current-color-scheme">.ColorScheme-Text{color:%s;}.ColorScheme-Background{color:%s;}</style>\n')


def panel(key, p, kind, clear):
    spec = {"panel": PANELS, "popup": POPUPS}[kind].get(key)
    if key == "bare":
        radius, edge = 0, 1
    elif key == "current":
        radius, edge = (17 if kind == "panel" else 18), 1
    elif key == "gummy":
        radius, edge = 22, 3
    else:
        radius, edge = spec["radius"], 1
    part = max(radius, 6)
    f = Frame("", *(part,) * 4)
    whole, inside = f.box(), f.box((edge,) * 4)
    style = defs = ""
    if key in ("bare", "current"):
        style = FOLLOW % (p["ink"], p["window"][0])
        back = 'class="ColorScheme-Background" fill="currentColor"'
        f.fill(whole, radius, back)
        f.fill(whole, radius, f'class="ColorScheme-Text" fill="currentColor" fill-opacity="{.28 if key == "bare" else .18}"')
        f.fill(inside, max(radius - edge, 0), back)
    elif key == "gummy":
        f.fill(whole, radius, 'fill="#21143a"')
        f.fill(inside, radius - edge, 'fill="#fffdf7"')
    else:
        defs = down("g", whole[1], whole[3], spec["clear" if clear else "solid"])
        f.fill(whole, radius, 'fill="url(#g)"')
        f.ring(whole, radius, inside, radius - edge, f'fill="{spec["edge"]}" fill-opacity="{spec["edge_a"]}"')
    mask = Frame("mask", *(part,) * 4, x=f.xs[3] + 20)
    mask.fill(mask.box(), radius, 'fill="#000"')
    body = [f.svg(), mask.svg()]
    x = mask.xs[3] + 20
    hint = lambda name, w, h: f'<rect id="{name}" x="{x:g}" y="0" width="{w}" height="{h}" fill="#f0f"/>'
    if kind == "panel":  # the same room in and around the bar as in kizz-mix, so changing the look never moves anything
        body += [hint(f"hint-{s}-margin", *size) for s, size in dict(top=(2, 10), bottom=(2, 10), left=(2, 2), right=(6, 2)).items()]
        body += [hint(f"floating-hint-{s}-margin", *size) for s, size in dict(top=(2, 10), bottom=(2, 10), left=(10, 2), right=(10, 2)).items()]
        body.append(f'<rect id="floating-center" x="{x:g}" y="0" width="2" height="2" fill="#000" fill-opacity="0"/>')
    else:
        body += [hint(f"hint-{s}-margin", 8, 8) for s in ("top", "bottom", "left", "right")]
    body.append(hint("hint-stretch-borders", 4, 4))
    return picture(x + 10, f.ys[3], "\n".join(body), defs, style)


# App buttons. Their margins are the ones of kizz-mix, because kizzOS sets the taskbar's spacing to -1,
# which is only right with exactly these. That way nothing in the panel has to be changed for a look
TASK_MARGINS = dict(top=11, bottom=12, left=5, right=5)


def tasks(key, p):
    text, accent = p["ink"], p["ac"]
    asking = "#f6be5a" if p["dark"] else "#c25a00"
    if key == "glass":
        text, accent, asking = "#ffffff", "#ffffff", "#ffd36b"
    follow = key in ("bare", "current")
    own = 'class="ColorScheme-Text" fill="currentColor"' if follow else f'fill="{text}"'
    radius = {"bare": 0, "current": 9, "gummy": 14}.get(key, 20)
    pale = "#ffffff" if key in ("aqua", "goo") else None
    pill = f'fill="{pale}" fill-opacity=".6"' if pale else f'{own} fill-opacity=".14"'
    running, thick = f'{own} fill-opacity=".6"', 6 if key == "gummy" else 4
    active, wants = f'fill="{accent}"', f'fill="{asking}"'
    looks = {
        "normal": (None, running, 6), "minimized": (None, f'{own} fill-opacity=".35"', 6), "focus": (pill, active, 22),
        "attention": (f'fill="{asking}" fill-opacity=".25"', wants, 22), "hover": (pill, None, 0), "launcher-hover": (pill, None, 0),
        "normal-hover": (pill, running, 6), "minimized-hover": (pill, running, 6), "focus-hover": (pill, active, 22), "attention-hover": (pill, wants, 22)}
    body, y = [], 20
    for prefix, (back, mark, width) in looks.items():
        f = Frame(prefix, 23, 29, 23, 29, y=y, middle=4)
        x0, y0, x1, y1 = f.box()
        if back:
            f.fill((x0, y0, x1, y1) if key == "bare" else (x0 + 2, y0 + 8, x1 - 2, y1 - 8), radius, back)
        if mark:
            f.fill((25 - width / 2, y1 - 13, 25 + width / 2, y1 - 13 + thick), 0, mark)
        body.append(f.svg())
        y += 70
    f = Frame("progress", 6, 29, 6, 29, y=y, middle=4)
    f.fill((6, f.ys[3] - 7, 10, f.ys[3] - 4), 0, active)
    body.append(f.svg())
    y += 70
    for side, w, h, x in (("bottom", 36, 13, 32), ("top", 4, 6, 0), ("left", 6, 4, 0), ("right", 6, 4, 2)):
        body.append(f'<g id="group-expander-{side}"><rect x="0" y="{y}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>'
                    f'<rect x="{x}" y="{y}" width="4" height="4" {running}/></g>')
        y += 20
    for i, (side, m) in enumerate(TASK_MARGINS.items()):
        w, h = (m, 2) if side in ("left", "right") else (2, m)
        body.append(f'<rect id="normal-hint-{side}-margin" x="{10 + i * 12}" y="0" width="{w}" height="{h}" fill="#f0f"/>')
    body.append('<rect id="hint-stretch-borders" x="0" y="0" width="4" height="4" fill="#f0f"/>')
    return picture(60, y, "\n".join(body), "", FOLLOW % (p["ink"], p["window"][0]) if follow else "")


def desktop_theme(key, p):
    ident = f"kizz-{key}"
    base = f"plasma/desktoptheme/{ident}"
    write(f"{base}/metadata.json", json.dumps({
        "KPlugin": {"Id": ident, "Name": f"Kizz {p['name']}", "Description": p["note"], "Version": "1.0", "License": "GPL-2.0-or-later"},
        "X-Plasma-API": "5.0"}, indent=4) + "\n")
    write(f"{base}/plasmarc", "[Settings]\nFallbackTheme=default\n\n[Wallpaper]\ndefaultWallpaperTheme=Kizz%s\n"
          "defaultFileSuffix=.png\ndefaultWidth=1920\ndefaultHeight=1080\n\n[AdaptiveTransparency]\nenabled=true\n" % p["name"])
    write(f"{base}/widgets/tasks.svg", tasks(key, p))
    files = [("widgets/panel-background", "panel"), ("dialogs/background", "popup"), ("widgets/tooltip", "popup")]
    for name, kind in files:
        write(f"{base}/{name}.svg", panel(key, p, kind, False))
        write(f"{base}/solid/{name}.svg", panel(key, p, kind, False))
        if key in PANELS:
            write(f"{base}/translucent/{name}.svg", panel(key, p, kind, True))
    if key == "glass":  # light windows, but white text on the dark red panel
        dark = dict(LOOKS["current"], name="Glass", window=("#46101a", "#5c1a22"), view=("#3a0d15", "#4a121a"), button=("#6a2630", "#7d3540"),
                    header=("#46101a", "#5c1a22"), hi="#ffb3ba", dim="#e6cfd3")
        write(f"{base}/colors", scheme(key, dark))
    elif not p["dark"]:
        # Quieter text on the panel has to work on the darkest part of it
        write(f"{base}/colors", scheme(key, dict(p, dim={"aqua": "#283d52", "goo": "#45245f"}.get(key, p["dim"]))))


# Window frames. Bare and Current use Breeze. "mix" is the frame of the default look.
# Its sizes are all multiples of 4, so they stay whole pixels at 125, 150 and 175 percent
DECOS = {
    "mix": dict(title=40, radius=12, border=4, button=(24, 24), gap=8, text="#f6f0f2", quiet="#c4b8bc",
                active="#2b1c20", inactive="#211719", outline=("#0a0506", .85, 1), rim=.3, gloss=.17, smooth=True),
    "gummy": dict(title=44, radius=14, border=5, button=(26, 26), gap=5, text="#21143a", quiet="#21143a",
                  active="#ffcf33", inactive="#8fd8ff", outline=("#21143a", 1, 3)),
    "glass": dict(title=32, radius=8, border=6, button=(28, 20), gap=1, text="#ffffff", quiet="#2b1418",
                  active="#8f2430", inactive="#dccdd0", clear=.86, outline=("#0b1d2c", .75, 1), rim=.6, gloss=.16),
    "aqua": dict(title=38, radius=18, border=6, button=(22, 22), gap=5, text="#0a1b2e", quiet="#2c4258",
                 active="#8edaf7", inactive="#d3eaf3", clear=.86, outline=("#0b1d2c", .6, 1), rim=.75, gloss=.55),
    "goo": dict(title=44, radius=22, border=6, button=(26, 26), gap=5, text="#2a0b45", quiet="#4d2b69",
                active="#ff9ad6", inactive="#f0d9f3", clear=.9, outline=("#5a1a72", .7, 1), rim=.8, gloss=.5),
}
SHADOW = 18


def deco_frame(d, prefix, color, light, y):
    hard = d["outline"][2] == 3  # Gummy
    pad = (0, 0, 0, 0) if light else ((0, 0, 6, 6) if hard else (SHADOW,) * 4)
    part = d["radius"] + (6 if hard else 0)
    f = Frame(prefix, pad[0] + part, pad[1] + d["title"], pad[2] + part, pad[3] + part, y=y)
    body = f.box(pad)
    r = d["radius"]
    alpha = 1 if light or "clear" not in d else d["clear"]
    defs, extra = "", None
    if hard:
        if not light:
            f.fill(f.box((6, 6, 0, 0)), r, 'fill="#21143a"')
        f.fill(body, r, 'fill="#21143a"')
        f.fill(f.box(tuple(x + 3 for x in pad)), r - 3, f'fill="{color}"')
        # The line under the title bar
        line = f.ys[1]
        f.fill((body[0], line - 3, body[2], line), 0, 'fill="#21143a"')
        return f, defs, extra, pad
    if not light:
        make, extra = soft_shadow(pad, r, .42 if prefix == "decoration" else .24, f"s{y:g}")
        defs = make(f)
    one, two = f.box(tuple(x + 1 for x in pad)), f.box(tuple(x + 2 for x in pad))
    f.fill(one, r - 1, f'fill="{color}" fill-opacity="{alpha}"')
    mid = body[1] + d["title"] * (.95 if d.get("smooth") else .48)
    defs += down(f"g{y:g}", body[1], mid, [(0, "#ffffff", d["gloss"]), (1, "#ffffff", 0 if d.get("smooth") else round(d["gloss"] * .25, 3))])
    f.fill((one[0], one[1], one[2], mid), r - 1, f'fill="url(#g{y:g})"')
    f.ring(body, r, one, r - 1, f'fill="{d["outline"][0]}" fill-opacity="{d["outline"][1]}"')
    f.ring(one, r - 1, two, r - 2, f'fill="#ffffff" fill-opacity="{d["rim"]}"')
    return f, defs, extra, pad


GLYPH = {
    "close": "M7 7l10 10M17 7L7 17", "minimize": "M6.500 16h11", "maximize": "M7 7h10v10H7z", "restore": "M10 6h8v8M6 10h8v8H6z",
    "keepabove": "M8 5.500h8M12 6v7M6.500 13h11M12 13v6.500", "keepbelow": "M12 6v9M8 12l4 4 4-4M7 19h10",
    "alldesktops": "M12 6v12M6 12h12", "shade": "M7 7h10M8 16l4-4 4 4", "help": "M9 9.500c0-4 6-4 6-.5 0 2.500-3 2.500-3 5M12 17.500v.1",
}
FACE = {
    "gummy": dict(close="#ff8080", keepabove="#7be38a", other="#ffffff", pinned="#ff8cc4", ink="#21143a"),
    "glass": dict(close="#c02a22", keepabove="#6b3038", other="#6b3038", pinned="#d02031", ink="#ffffff"),
    "aqua": dict(close="#ff7a68", keepabove="#5fc3ee", other="#5fc3ee", minimize="#ffc62e", maximize="#5fd44a", restore="#5fd44a", pinned="#ff9d2e", ink="#0a2036"),
    "goo": dict(close="#ff8098", keepabove="#54d62c", other="#36c8ff", minimize="#ffd42e", maximize="#36c8ff", restore="#36c8ff", pinned="#ffb03a", ink="#2a0b45"),
}


def blend(a, b, t):
    return hexa(x + (y - x) * t for x, y in zip(rgb(a), rgb(b)))


def satin(name):
    """Round dark satin button with a white symbol, for "Your mix". Red only while pointing at close.
    A window that is kept above others has its pin the other way round: light disc, dark symbol."""
    red = name == "close"
    # disc from top to bottom, symbol, how strong the outer ring is
    states = {
        "active": ("#75636a", "#40333a", "#2a2024", "#ffffff", .16),
        "hover": ("#f0626f", "#d02031", "#a41626", "#ffffff", .5) if red else ("#94838a", "#5f4f56", "#44373c", "#ffffff", .5),
        "pressed": ("#8c1422", "#a81828", "#b81c2e", "#ffffff", .3) if red else ("#2a2024", "#33282c", "#40333a", "#ffffff", .3),
        "inactive": ("#43363b", "#30262a", "#261d20", "#b8aab0", .08),
    }
    states["hover-inactive"] = states["hover"]
    if name in ("keepabove", "keepbelow", "alldesktops", "shade"):
        states["pressed"] = ("#ffffff", "#ebe3e6", "#cfc4c8", "#2a1a1e", .9)
        states["pressed-inactive"] = ("#cdc3c7", "#b5a9ae", "#9f9297", "#2a1a1e", .4)
    else:
        states["pressed-inactive"] = states["pressed"]
    states["deactivated"] = ("#30262a", "#2a2124", "#261d20", "#7d7075", .05)
    out, defs = [], ""
    for i, (state, (top, middle, low, ink, ring)) in enumerate(states.items()):
        x = i * 30
        defs += (f'<radialGradient id="b{i}" gradientUnits="userSpaceOnUse" cx="{x + 12}" cy="-1" r="24"><stop offset="0" stop-color="{top}"/>'
                 f'<stop offset=".6" stop-color="{middle}"/><stop offset="1" stop-color="{low}"/></radialGradient>')
        out.append(f'<g id="{state}-center"><rect x="{x}" y="0" width="24" height="24" fill="#000" fill-opacity="0"/>'
                   f'<circle cx="{x + 12}" cy="12" r="11.800" fill="#0a0506" fill-opacity=".8"/><circle cx="{x + 12}" cy="12" r="10.900" fill="{top}"/>'
                   f'<circle cx="{x + 12}" cy="12" r="10.900" fill="#ffffff" fill-opacity="{ring}"/><circle cx="{x + 12}" cy="12" r="9.900" fill="url(#b{i})"/>'
                   f'<g transform="translate({x + 12} 12) scale(.66) translate(-12 -12)" fill="none" stroke="{ink}" stroke-width="2.9" stroke-linecap="round" stroke-linejoin="round">'
                   f'<path d="{GLYPH[name]}"/></g></g>')
    return picture(len(states) * 30, 24, "\n".join(out), defs)


def button(key, d, name):
    if key == "mix":
        return satin(name)
    w, h = d["button"]
    face = FACE[key]
    color = face.get(name, face["other"])
    ink = face["ink"]
    states = {"active": color, "hover": blend(color, "#ffffff", .3 if ink != "#ffffff" else .08),
              "pressed": face["pinned"] if name == "keepabove" else blend(color, "#000000", .12),
              "inactive": blend(color, "#dddddd", .55) if ink != "#ffffff" else blend(color, "#5a4a4d", .5)}
    states["hover-inactive"] = states["hover"]
    out, defs = [], ""
    for i, (state, c) in enumerate(states.items()):
        x = i * (w + 6)
        parts = [f'<rect x="{x}" y="0" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>']
        cx, cy = x + w / 2, h / 2
        if key == "gummy":
            parts += [f'<circle cx="{cx}" cy="{cy}" r="12.500" fill="#21143a"/>', f'<circle cx="{cx}" cy="{cy}" r="9.700" fill="{c}"/>']
            scale, stroke = .62, 3.6
        else:
            defs += down(f"b{i}", 0, h, [(0, "#ffffff", .75 if key != "glass" else .3), (.47, "#ffffff", .22 if key != "glass" else .06), (.5, "#ffffff", 0), (1, "#ffffff", .25 if key != "glass" else .1)])
            if key == "glass":
                shape = f'<rect x="{x + .5}" y=".5" width="{w - 1}" height="{h - 1}" rx="4" '
                parts += [shape + f'fill="#1a0508" fill-opacity=".7"/>', f'<rect x="{x + 1.5}" y="1.500" width="{w - 3}" height="{h - 3}" rx="3" fill="{c}"/>',
                          f'<rect x="{x + 1.5}" y="1.500" width="{w - 3}" height="{h - 3}" rx="3" fill="url(#b{i})"/>']
                scale, stroke = .72, 2.4
            else:
                r = min(w, h) / 2
                parts += [f'<circle cx="{cx}" cy="{cy}" r="{r - .3:g}" fill="#06243a" fill-opacity=".45"/>',
                          f'<circle cx="{cx}" cy="{cy}" r="{r - 1.3:g}" fill="{c}"/>', f'<circle cx="{cx}" cy="{cy}" r="{r - 1.3:g}" fill="url(#b{i})"/>']
                scale, stroke = r / 14.5, 3
        look = f'fill="none" stroke="{ink}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round"'
        parts.append(f'<g transform="translate({cx:g} {cy:g}) scale({scale:.3f}) translate(-12 -12)" {look}><path d="{GLYPH[name]}"/></g>')
        out.append(f'<g id="{state}-center">{"".join(parts)}</g>')
    return picture(len(states) * (w + 6), h, "\n".join(out), defs)


def decoration(key, p):
    d = DECOS[key]
    for light in (False, True):
        ident = f"Kizz{p['name']}" + ("Light" if light else "")
        base = f"aurorae/themes/{ident}"
        body, defs, y = [], "", 0
        for prefix, color in (("decoration", d["active"]), ("decoration-inactive", d["inactive"])):
            f, more, extra, pad = deco_frame(d, prefix, color, light, y)
            body.append(f.svg(extra))
            defs += more
            y = f.ys[3] + 20
        for prefix, color in (("decoration-maximized", d["active"]), ("decoration-maximized-inactive", d["inactive"])):
            body.append(f'<g id="{prefix}-center"><rect x="0" y="{y:g}" width="32" height="32" fill="{color}"/></g>')
            y += 40
        if not light and "clear" in d:
            # Blur reaches exactly as far as the window's own shape. KWin gives the mask one pixel less on each side
            part = d["radius"]
            m = Frame("mask", SHADOW + part - 1, SHADOW + d["title"] - 1, SHADOW + part - 1, SHADOW + part - 1, y=y)
            m.fill(m.box((SHADOW - 1,) * 4), d["radius"], 'fill="#000"')
            body.append(m.svg())
            y = m.ys[3] + 20
        body.append(f'<rect id="hint-stretch-borders" x="0" y="{y:g}" width="4" height="4" fill="#f0f"/>')
        write(f"{base}/decoration.svg", picture(140, y + 10, "\n".join(body), defs))
        for name in GLYPH:
            write(f"{base}/{name}.svg", button(key, d, name))
        w, h = d["button"]
        edge = (d["title"] - h) // 2
        rows = {
            "BorderLeft": d["border"], "BorderRight": d["border"], "BorderBottom": d["border"], "BorderTop": 0,
            "TitleHeight": h, "TitleEdgeTop": edge, "TitleEdgeBottom": d["title"] - h - edge, "TitleEdgeLeft": 12, "TitleEdgeRight": 12,
            # Nothing above or right of the close button, so a click in the very corner of the screen closes the window
            "TitleEdgeTopMaximized": 0, "TitleEdgeBottomMaximized": 4, "TitleEdgeLeftMaximized": 8, "TitleEdgeRightMaximized": 0,
            "TitleBorderLeft": 8, "TitleBorderRight": 8, "ButtonWidth": w, "ButtonHeight": h, "ButtonWidthMenu": 20, "ButtonSpacing": d["gap"],
            "ButtonMarginTop": 0, "ButtonMarginTopMaximized": 0, "ExplicitButtonSpacer": 8,
            "PaddingLeft": pad[0], "PaddingTop": pad[1], "PaddingRight": pad[2], "PaddingBottom": pad[3]}
        tuples = lambda c: ",".join(str(x) for x in rgb(c))
        write(f"{base}/{ident}rc", f"[General]\nActiveTextColor={tuples(d['text'])}\nInactiveTextColor={tuples(d['quiet'])}\n"
              f"TitleAlignment=Left\nTitleVerticalAlignment=Center\nAnimation=0\n\n[Layout]\n" + "\n".join(f"{k}={v}" for k, v in rows.items()) + "\n")
        write(f"{base}/metadata.desktop", f"[Desktop Entry]\nName=Kizz {p['name']}{' (light)' if light else ''}\nComment={p['note']}\n"
              f"X-KDE-PluginInfo-Name={ident}\nX-KDE-PluginInfo-Version=1.0\nX-KDE-PluginInfo-License=GPL-2.0-or-later\n")


def global_theme(key, p):
    ident = f"org.kizzos.{key}"
    base = f"plasma/look-and-feel/{ident}"
    write(f"{base}/metadata.json", json.dumps({
        "KPackageStructure": "Plasma/LookAndFeel",
        "KPlugin": {"Id": ident, "Name": f"Kizz {p['name']}", "Description": p["note"], "Version": "1.0", "License": "GPL-2.0-or-later"},
        "X-Plasma-APIVersion": "2"}, indent=4) + "\n")
    library, theme = ("org.kde.kwin.aurorae.v2", f"__aurorae__svg__Kizz{p['name']}") if key in DECOS else ("org.kde.breeze", "Breeze")
    icons = "Kizz" if p["dark"] else f"Kizz{p['name']}"
    write(f"{base}/contents/defaults", f"""[kdeglobals][General]
ColorScheme=Kizz{p['name']}

[kdeglobals][Icons]
Theme={icons}

[plasmarc][Theme]
name=kizz-{key}

[Wallpaper]
Image=Kizz{p['name']}

[kwinrc][org.kde.kdecoration2]
library={library}
theme={theme}

[ksplashrc][KSplash]
Theme=org.kde.breeze.desktop
""")
    write(f"wallpapers/Kizz{p['name']}/metadata.json", json.dumps(
        {"KPlugin": {"Id": f"Kizz{p['name']}", "Name": f"Kizz {p['name']}", "License": "CC0-1.0"}}, indent=4) + "\n")


def main():
    for key, p in LOOKS.items():
        write(f"color-schemes/Kizz{p['name']}.colors", scheme(key, p))
        desktop_theme(key, p)
        if key in DECOS:
            decoration(key, p)
        global_theme(key, p)
    decoration("mix", dict(name="Mix", note="Dark satin with round buttons"))
    print("files:", sum(1 for f in SHARE.rglob("*") if f.is_file()))


if __name__ == "__main__":
    main()
