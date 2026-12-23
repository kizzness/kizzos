#!/usr/bin/env python3
"""Draws the taskbar part of the Kizz Mix Plasma theme.

Sizes come from the "Your mix" style in Mockups/desktop-styles.html. Plasma cuts each picture into nine
pieces and stretches the middle ones, so every shape is drawn as nine pieces that meet exactly.
Usage: make_theme.py [theme folder]
"""
import pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
THEME = HERE.parent / "system_files/usr/share/plasma/desktoptheme/kizz-mix"

# KSvg replaces these colors with the ones from the color scheme in use
STYLE = """<style id="current-color-scheme" type="text/css">
.ColorScheme-Text{color:#f6f0f2;}
.ColorScheme-Background{color:#21171a;}
.ColorScheme-ButtonFocus{color:#d02031;}
.ColorScheme-NeutralText{color:#f6be5a;}
</style>"""

NAMES = [["topleft", "top", "topright"], ["left", "center", "right"], ["bottomleft", "bottom", "bottomright"]]


def n(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


def pts(points):
    return " ".join(f"{n(x)},{n(y)}" for x, y in points)


def paint(cls, opacity):
    return f'class="ColorScheme-{cls}" fill="currentColor" fill-opacity="{opacity}"'


def rect(x, y, w, h, look='fill="#000" fill-opacity="0"', name=""):
    name = f' id="{name}"' if name else ""
    return f'<rect{name} x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" {look}/>'


def svg(w, h, defs, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'<defs>{STYLE}{defs}</defs>\n' + "\n".join(body) + "\n</svg>\n")


class Frame:
    """Nine pieces with the cuts at xs and ys. Each piece gets an invisible box, which fixes its size."""

    def __init__(self, prefix, x, y, xs, ys):
        self.prefix, self.x, self.y, self.xs, self.ys = prefix, x, y, xs, ys
        self.parts = [["" for _ in range(3)] for _ in range(3)]

    def cell(self, r, c):
        return (self.x + self.xs[c], self.y + self.ys[r],
                self.xs[c + 1] - self.xs[c], self.ys[r + 1] - self.ys[r])

    def pill(self, look, gx, gy):
        """A rounded box that leaves gx and gy free at the edges. Its corners end at the cuts."""
        for r in range(3):
            for c in range(3):
                x, y, w, h = self.cell(r, c)
                left, right = x + (gx if c == 0 else 0), x + w - (gx if c == 2 else 0)
                top, bottom = y + (gy if r == 0 else 0), y + h - (gy if r == 2 else 0)
                if r == 1 or c == 1:
                    shape = rect(left, top, right - left, bottom - top, look)
                else:
                    # start at the side, go round to the top or bottom, back through the inner corner
                    ox, ix = (left, right) if c == 0 else (right, left)
                    oy, iy = (top, bottom) if r == 0 else (bottom, top)
                    turn = 1 if (r == 0) == (c == 0) else 0
                    shape = (f'<path d="M{n(ox)},{n(iy)}A{n(abs(ix - ox))},{n(abs(iy - oy))} 0 0 {turn} '
                             f'{n(ix)},{n(oy)}V{n(iy)}Z" {look}/>')
                self.parts[r][c] += shape

    def mark(self, look, width, top=47, height=4):
        """Our slanted mark, centered in the bottom row. The slant is the mockup's skewX(-20deg)."""
        mid, lean = self.xs[3] / 2, 0.364 * height / 2
        a, b = mid - width / 2, mid + width / 2
        y1, y2 = self.y + top, self.y + top + height
        cuts = self.xs[1], self.xs[2]
        x = self.x
        self.parts[2][0] += (f'<polygon points="{pts([(x + a + lean, y1), (x + cuts[0], y1), (x + cuts[0], y2), (x + a - lean, y2)])}" {look}/>')
        self.parts[2][1] += rect(x + cuts[0], y1, cuts[1] - cuts[0], height, look)
        self.parts[2][2] += (f'<polygon points="{pts([(x + cuts[1], y1), (x + b + lean, y1), (x + b - lean, y2), (x + cuts[1], y2)])}" {look}/>')

    def out(self):
        prefix = f"{self.prefix}-" if self.prefix else ""
        return [f'<g id="{prefix}{NAMES[r][c]}">{rect(*self.cell(r, c))}{self.parts[r][c]}</g>'
                for r in range(3) for c in range(3)]


def hints(prefix, x, y, **sizes):
    """Plasma reads margins from the size of these invisible boxes."""
    out = []
    for i, (side, size) in enumerate(sizes.items()):
        w, h = (size, 2) if side in ("left", "right") else (2, size)
        out.append(rect(x + i * 20, y, w, h, name=f"{prefix}hint-{side}-margin"))
    return out


# --- app buttons -------------------------------------------------------------------------------------------
# One button is 50 x 60: a 46 x 44 pill with 4 px between pills, in a 60 px bar.
# The margins leave a 40 x 37 box for the icon. In our icons that gives a disc 34 px wide.
BUTTON_X, BUTTON_Y = (0, 23, 27, 50), (0, 29, 31, 60)
BUTTON_MARGINS = dict(top=11, bottom=12, left=5, right=5)


def tasks():
    pill, running = paint("Text", .12), paint("Text", .55)
    active, asking = paint("ButtonFocus", 1), paint("NeutralText", 1)
    looks = {  # prefix: pill, mark, width of the mark
        "normal": (None, running, 6),
        "minimized": (None, paint("Text", .32), 6),
        "focus": (pill, active, 22),
        "attention": (paint("NeutralText", .22), asking, 22),
        "hover": (None, None, 0),
        "launcher-hover": (None, None, 0),
        "normal-hover": (None, running, 6),
        "minimized-hover": (None, running, 6),
        "focus-hover": (None, active, 22),
        "attention-hover": (None, asking, 22),
    }
    body = [rect(0, 0, 2, 2, name="hint-stretch-borders")]
    body += hints("normal-", 10, 0, **BUTTON_MARGINS)
    y = 20
    for prefix, (back, front, width) in looks.items():
        frame = Frame(prefix, 0, y, BUTTON_X, BUTTON_Y)
        if back:
            frame.pill(back, 2, 8)
        if front:
            frame.mark(front, width)
        body += frame.out()
        y += 70
    # Progress, such as a download: a thin line under the mark that grows to the right
    frame = Frame("progress", 0, y, (0, 6, 10, 16), BUTTON_Y)
    frame.parts[2][1] = rect(6, y + 53, 4, 3, active)
    body += frame.out()
    y += 70
    # More than one window: a second small mark next to the first. The box keeps it off the edge
    lean = 0.364 * 2
    body.append(f'<g id="group-expander-bottom">{rect(0, y, 36, 13)}'
                f'<polygon points="{pts([(32 + lean, y), (36, y), (36 - 2 * lean, y + 4), (32 - lean, y + 4)])}" {running}/></g>')
    y += 20
    for side, w, h in (("top", 4, 6), ("left", 6, 4), ("right", 6, 4)):
        body.append(f'<g id="group-expander-{side}">{rect(0, y, w, h)}{rect(w - 4 if side == "right" else 0, y, 4, 4, running)}</g>')
        y += 20
    return svg(60, y, "", body)


# --- the bar -----------------------------------------------------------------------------------------------
R = 29                    # corner, so a 60 px bar is a full pill
SIZE = (0, R, R + 2, 2 * R + 2)
END = SIZE[3]
SHADOW = 20


def bar(opacity):
    defs = (f'<linearGradient id="sheen" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{END}">'
            '<stop offset="0" stop-color="#fff" stop-opacity=".11"/><stop offset=".6" stop-color="#fff" stop-opacity=".031"/>'
            '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    frame = Frame("", 0, 0, SIZE, SIZE)
    frame.pill(paint("Background", opacity), 0, 0)
    frame.pill('fill="url(#sheen)"', 0, 0)
    line = 'fill="none" stroke="#fff" stroke-opacity=".25" stroke-width="1"'
    shine = 'fill="#fff" fill-opacity=".3"'
    e, i, a = END - .5, R - .5, SIZE[2]  # middle of the edge line, its radius, where the right corner starts
    frame.parts[0][0] += f'<path d="M.5,{R}A{i},{i} 0 0 1 {R},.5" {line}/>'
    frame.parts[0][2] += f'<path d="M{a},.5A{i},{i} 0 0 1 {e},{R}" {line}/>'
    frame.parts[2][0] += f'<path d="M.5,{a}A{i},{i} 0 0 0 {R},{e}" {line}/>'
    frame.parts[2][2] += f'<path d="M{a},{e}A{i},{i} 0 0 0 {e},{a}" {line}/>'
    edge = 'fill="#fff" fill-opacity=".25"'
    frame.parts[0][1] += rect(R, 0, 2, 1, edge) + rect(R, 1, 2, 1, shine)
    frame.parts[2][1] += rect(R, END - 1, 2, 1, edge)
    frame.parts[1][0] += rect(0, R, 1, 2, edge)
    frame.parts[1][2] += rect(END - 1, R, 1, 2, edge)
    # the bright line inside the top edge thins out around the corners
    q = R - 1
    frame.parts[0][0] += f'<path d="M1,{R}A{q},{q} 0 0 1 {R},1V2A{q},{q - 1} 0 0 0 1,{R}Z" {shine}/>'
    frame.parts[0][2] += f'<path d="M{a},1A{q},{q} 0 0 1 {END - 1},{R}A{q},{q - 1} 0 0 0 {a},2Z" {shine}/>'
    body = [rect(70, 0, 2, 2, name="hint-stretch-borders")] + frame.out()

    mask = Frame("mask", 0, 70, SIZE, SIZE)
    mask.pill('fill="#000"', 0, 0)
    body += mask.out()

    # Room inside the bar for the widgets, and 10 px of desktop around it
    body += hints("", 80, 0, top=10, bottom=10, left=2, right=6)
    body += [rect(70, 10, 2, 2, name="floating-center")]
    body += hints("floating-", 80, 20, top=10, bottom=10, left=10, right=10)

    # Shadow: a ring around the bar. KWin draws it, once
    s, y0, full = SHADOW, 140, SHADOW + R
    stops = '<stop offset="{}" stop-color="#000" stop-opacity=".42"/><stop offset="{}" stop-color="#000" stop-opacity=".16"/><stop offset="1" stop-color="#000" stop-opacity="0"/>'
    far = full + 2
    total = far + full
    for name, cx, cy in (("tl", full, full), ("tr", far, full), ("bl", full, far), ("br", far, far)):
        defs += (f'<radialGradient id="s{name}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{y0 + cy}" r="{full}">'
                 + stops.format(n(R / full), n((R + s * .45) / full)) + '</radialGradient>')
    for name, x1, y1, x2, y2 in (("t", 0, s, 0, 0), ("b", 0, total - s, 0, total), ("l", s, 0, 0, 0), ("r", total - s, 0, total, 0)):
        defs += (f'<linearGradient id="s{name}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y0 + y1}" x2="{x2}" y2="{y0 + y2}">'
                 + stops.format("0", ".45") + '</linearGradient>')

    def ring(cx, cy, dx, dy):
        """Quarter of a ring around the corner's center, towards dx, dy."""
        turn = 1 if dx * dy > 0 else 0
        cy += y0
        return (f"M{cx + dx * full},{cy}A{full},{full} 0 0 {turn} {cx},{cy + dy * full}V{cy + dy * R}"
                f"A{R},{R} 0 0 {1 - turn} {cx + dx * R},{cy}Z")

    pieces = {
        "topleft": (0, 0, full, full, f'<path d="{ring(full, full, -1, -1)}" fill="url(#stl)"/>'),
        "topright": (far, 0, full, full, f'<path d="{ring(far, full, 1, -1)}" fill="url(#str)"/>'),
        "bottomleft": (0, far, full, full, f'<path d="{ring(full, far, -1, 1)}" fill="url(#sbl)"/>'),
        "bottomright": (far, far, full, full, f'<path d="{ring(far, far, 1, 1)}" fill="url(#sbr)"/>'),
        "top": (full, 0, 2, full, rect(full, y0, 2, s, 'fill="url(#st)"')),
        "bottom": (full, far, 2, full, rect(full, y0 + total - s, 2, s, 'fill="url(#sb)"')),
        "left": (0, full, full, 2, rect(0, y0 + full, s, 2, 'fill="url(#sl)"')),
        "right": (far, full, full, 2, rect(total - s, y0 + full, s, 2, 'fill="url(#sr)"')),
    }
    for name, (x, y, w, h, shape) in pieces.items():
        body.append(f'<g id="shadow-{name}">{rect(x, y0 + y, w, h)}{shape}</g>')
    body += hints("shadow-", 80, 45, top=s, bottom=s, left=s, right=s)
    return svg(170, 250, defs, body)


FILES = {
    "widgets/tasks.svg": tasks,
    "widgets/panel-background.svg": lambda: bar(".85"),
    "solid/widgets/panel-background.svg": lambda: bar("1"),
}

if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else THEME
    for name, draw in FILES.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(draw(), encoding="utf-8", newline="\n")
        print(path)
