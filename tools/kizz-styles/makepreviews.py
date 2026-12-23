#!/usr/bin/env python3
"""Builds the small pictures of each look out of the real theme files, so they can't drift apart.

Writes build_files/previews/LOOK.svg: a window and a taskbar on nothing. The wallpaper is put behind it
when the image is built (build_files/makestyles.py).
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import makethemes as m

SHARE = m.SHARE
count = 0


def piece(text, ident):
    """The size and contents of one named part."""
    at = text.index(f'<g id="{ident}">')
    end = text.index("\n", at)
    inner = text[at:end]
    x, y, w, h = map(float, re.search(r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([-\d.]+)" height="([-\d.]+)"', inner).groups())
    return (x, y, w, h), inner.replace(f' id="{ident}"', "")


def frame(path, prefix, X, Y, W, H, borders=True):
    """Puts a nine-part frame together the way Plasma does: corners as they are, the rest stretched."""
    global count
    count += 1
    text = path.read_text(encoding="utf-8")
    tag = f"f{count}"
    defs = "".join(re.findall(r"<defs>.*?</defs>", text, re.S))
    dash = prefix + "-" if prefix else ""
    parts = {}
    for name in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"):
        if f'<g id="{dash}{name}">' in text:
            parts[name] = piece(text, dash + name)
    if not borders or "topleft" not in parts:
        cells = [("center", X, Y, W, H)]
    else:
        l, t = parts["topleft"][0][2:]
        r, b = parts["bottomright"][0][2:]
        cells = [("topleft", X, Y, l, t), ("top", X + l, Y, W - l - r, t), ("topright", X + W - r, Y, r, t),
                 ("left", X, Y + t, l, H - t - b), ("center", X + l, Y + t, W - l - r, H - t - b), ("right", X + W - r, Y + t, r, H - t - b),
                 ("bottomleft", X, Y + H - b, l, b), ("bottom", X + l, Y + H - b, W - l - r, b), ("bottomright", X + W - r, Y + H - b, r, b)]
    out = [defs]
    for name, x, y, w, h in cells:
        (px, py, pw, ph), inner = parts[name]
        out.append(f'<svg x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" viewBox="{px:g} {py:g} {pw:g} {ph:g}" preserveAspectRatio="none" shape-rendering="crispEdges">{inner}</svg>'
                   if name in ("top", "left", "center", "right", "bottom") else
                   f'<svg x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" viewBox="{px:g} {py:g} {pw:g} {ph:g}">{inner}</svg>')
    text = "".join(out)
    text = re.sub(r'id="(\w+)"', rf'id="{tag}\1"', text)
    text = re.sub(r"url\(#(\w+)\)", rf"url(#{tag}\1)", text)
    style = re.search(r"\.ColorScheme-Text\{color:(#\w+);\}\.ColorScheme-Background\{color:(#\w+);\}", path.read_text(encoding="utf-8"))
    if style:
        text = text.replace('class="ColorScheme-Text" fill="currentColor"', f'fill="{style[1]}"').replace(
            'class="ColorScheme-Background" fill="currentColor"', f'fill="{style[2]}"')
    return text


def window(key, p, X, Y, W, H, active=True, light=False):
    rows = []
    d = m.DECOS.get(key)
    if d:
        base = SHARE / f"aurorae/themes/Kizz{p['name']}{'Light' if light else ''}"
        rc = dict(re.findall(r"^(\w+)=(.*)$", (base / f"{base.name}rc").read_text(encoding="utf-8"), re.M))
        n = lambda k: int(rc[k])
        pad = [n("Padding" + s) for s in ("Left", "Top", "Right", "Bottom")]
        rows.append(frame(base / "decoration.svg", "decoration" if active else "decoration-inactive",
                          X - pad[0], Y - pad[1], W + pad[0] + pad[2], H + pad[1] + pad[3]))
        side, title = n("BorderLeft"), n("TitleHeight") + n("TitleEdgeTop") + n("TitleEdgeBottom")
        x = X + W - n("TitleEdgeRight")
        for name in ("close", "maximize", "minimize", "keepabove"):
            x -= n("ButtonWidth")
            rows.append(frame(base / f"{name}.svg", "active" if active else "inactive", x, Y + n("TitleEdgeTop"), n("ButtonWidth"), n("ButtonHeight"), False))
            x -= n("ButtonSpacing")
        ink = d["text"] if active else d["quiet"]
    else:
        side, title = 1, 32
        r = 0 if key == "bare" else 8
        edge = p["ink"] if key == "bare" else "#5a555b"
        rows.append(f'<rect x="{X}" y="{Y}" width="{W}" height="{H}" rx="{r}" fill="{edge}"/><rect x="{X + 1}" y="{Y + 1}" width="{W - 2}" height="{H - 2}" rx="{max(r - 1, 0)}" fill="{p["header"][0 if active else 1]}"/>')
        ink = p["ink"]
        for i, g in enumerate(("close", "maximize", "minimize", "keepabove")):
            rows.append(f'<g transform="translate({X + W - 32 - i * 30} {Y + 5}) scale(.9)" fill="none" stroke="{ink}" stroke-width="1.6" stroke-linecap="round"><path d="{m.GLYPH[g]}"/></g>')
    rows.append(f'<text x="{X + 18}" y="{Y + title / 2 + 5}" font-family="sans-serif" font-size="15" fill="{ink}">Files</text>')
    x, y, w, h = X + side, Y + title, W - side * 2, H - title - side
    rows.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{p["view"][0]}"/><rect x="{x}" y="{y}" width="{w * .28:g}" height="{h}" fill="{p["window"][0]}"/>')
    rows.append(f'<rect x="{x + 10}" y="{y + 14}" width="{w * .28 - 20:g}" height="26" rx="{0 if key == "bare" else 6}" fill="{p["ac"]}"/>')
    for i in range(4):
        rows.append(f'<rect x="{x + 20}" y="{y + 58 + i * 28}" width="{w * .16:g}" height="7" rx="3" fill="{p["dim"]}"/>')
    for i in range(6):
        cx, cy = x + w * .28 + 60 + i % 3 * w * .22, y + 56 + i // 3 * 92
        rows.append(f'<rect x="{cx - 24:g}" y="{cy - 20}" width="48" height="40" rx="{0 if key == "bare" else 8}" fill="{p["button"][1]}"/><rect x="{cx - 26:g}" y="{cy + 32}" width="52" height="7" rx="3" fill="{p["dim"]}"/>')
    return "\n".join(rows)


def bar(key, p, X, Y, W, H, clear=False):
    base = SHARE / f"plasma/desktoptheme/kizz-{key}"
    path = base / f"translucent/widgets/panel-background.svg" if clear else base / "widgets/panel-background.svg"
    ink = m.PANELS[key]["text"] if key in m.PANELS else p["ink"]
    rows = [frame(path, "", X, Y, W, H)]
    icon = {"gummy": "#7a5cc0", "aqua": "#1f8fd0", "goo": "#d6409a", "glass": "#3a2d31"}.get(key, "#3a2d31")
    rows.append(f'<circle cx="{X + 34}" cy="{Y + H / 2}" r="19" fill="{p["ac"]}"/><path d="M{X + 28} {Y + H / 2 - 9}v18M{X + 41} {Y + H / 2 - 9}l-9 9 9 9" fill="none" stroke="#fff" stroke-width="3"/>')
    for i in range(4):
        rows.append(f'<circle cx="{X + 86 + i * 48}" cy="{Y + H / 2}" r="16" fill="{icon}"/><circle cx="{X + 86 + i * 48}" cy="{Y + H / 2}" r="6" fill="#fff"/>')
    rows.append(f'<text x="{X + W - 22}" y="{Y + H / 2 + 6}" text-anchor="end" font-family="sans-serif" font-size="17" fill="{ink}">12:30</text>')
    return "\n".join(rows)


def overlay(key, clear=False, light=False):
    p = m.LOOKS[key]
    return "\n".join([window(key, p, 760, 130, 620, 380, False, light), window(key, p, 200, 230, 720, 460, True, light), bar(key, p, 24, 820, 1552, 56, clear)])


def mix():
    p = dict(m.LOOKS["current"], name="Mix", window=("#211719", "#2b1f23"), view=("#1b181a", "#221d20"), button=("#3a3336", "#4d4448"), header=("#281a1d", "#211719"))
    rows = [window("mix", p, 760, 130, 620, 380, False), window("mix", p, 200, 230, 720, 460)]
    rows.append(bar("current", p, 24, 820, 1552, 56))
    return "\n".join(rows)


def main():
    out = m.HERE / "build_files/previews"
    out.mkdir(parents=True, exist_ok=True)
    for key in ["mix", *m.LOOKS]:
        body = mix() if key == "mix" else overlay(key)
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900">\n{body}\n</svg>\n'
        (out / f"{key}.svg").write_bytes(svg.encode("utf-8"))
    print("previews:", len(list(out.glob("*.svg"))))


if __name__ == "__main__":
    main()
