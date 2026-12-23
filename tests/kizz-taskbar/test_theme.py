#!/usr/bin/env python3
"""Checks the theme's drawings: files up to date, every piece there, and sizes that add up to the mockup's."""
import json, pathlib, re, sys, tempfile, unittest
import xml.etree.ElementTree as ET

# Works here and, after merging, in the main folder with the script in build_files
ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "system_files").is_dir())
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "build_files")]
import make_theme  # noqa: E402

THEME = make_theme.THEME
SVG = "{http://www.w3.org/2000/svg}"
PIECES = [p for row in make_theme.NAMES for p in row]


def boxes(path):
    """id -> size, read from each piece's first box, which covers the whole piece."""
    found = {}
    for e in ET.parse(path).iter():
        name = e.get("id")
        if not name or e.tag not in (SVG + "g", SVG + "rect"):
            continue
        assert name not in found, f"{name} is there twice"
        box = e if e.tag == SVG + "rect" else e[0]
        found[name] = tuple(float(box.get(k)) for k in ("x", "y", "width", "height"))
    return found


class Theme(unittest.TestCase):
    def setUp(self):
        self.tasks = boxes(THEME / "widgets/tasks.svg")
        self.bar = boxes(THEME / "widgets/panel-background.svg")

    def margin(self, svg, name):
        x, y, w, h = svg[f"{name}-margin"]
        return w if name.endswith(("left", "right")) else h

    def test_files_match_the_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, draw in make_theme.FILES.items():
                self.assertEqual((THEME / name).read_bytes(), draw().encode(), name)

    def test_only_simple_svg(self):
        # Qt draws a small part of SVG only
        allowed = {SVG + t for t in ("svg", "defs", "style", "g", "rect", "path", "polygon", "linearGradient", "radialGradient", "stop")}
        for name in make_theme.FILES:
            used = {e.tag for e in ET.parse(THEME / name).iter()}
            self.assertLessEqual(used, allowed, name)

    def test_every_state_has_nine_pieces(self):
        for state in ("normal", "minimized", "focus", "attention", "hover", "launcher-hover", "normal-hover",
                      "minimized-hover", "focus-hover", "attention-hover", "progress"):
            for piece in PIECES:
                self.assertIn(f"{state}-{piece}", self.tasks)
        for piece in PIECES:
            self.assertIn(piece, self.bar)
            self.assertIn(f"mask-{piece}", self.bar)
            if piece != "center":
                self.assertIn(f"shadow-{piece}", self.bar)
        for side in ("top", "left", "right", "bottom"):
            self.assertIn(f"group-expander-{side}", self.tasks)
            self.assertIn(f"shadow-hint-{side}-margin", self.bar)
        self.assertIn("floating-center", self.bar)

    def test_shapes_stay_in_their_piece(self):
        # Plasma sizes a piece by everything in it, so one point outside would shift it
        for name in make_theme.FILES:
            for g in ET.parse(THEME / name).iter(SVG + "g"):
                x, y, w, h = (float(g[0].get(k)) for k in ("x", "y", "width", "height"))
                for e in list(g)[1:]:
                    if e.tag == SVG + "rect":
                        a, b, c, d = (float(e.get(k)) for k in ("x", "y", "width", "height"))
                        points = [(a, b), (a + c, b + d)]
                    elif e.tag == SVG + "polygon":
                        points = [tuple(map(float, p.split(","))) for p in e.get("points").split()]
                    else:
                        path = e.get("d")
                        points = [tuple(map(float, p)) for p in re.findall(r"[M\s](-?[\d.]+),(-?[\d.]+)", path)]
                        points += [(points[0][0], float(v)) for v in re.findall(r"V(-?[\d.]+)", path)]
                    for px, py in points:
                        self.assertTrue(x - .001 <= px <= x + w + .001 and y - .001 <= py <= y + h + .001,
                                        f"{name} {g.get('id')}: {px},{py} is outside")

    def test_sizes_match_the_mockup(self):
        # The same sums as LayoutMetrics.js and Task.qml in Plasma 6.8, with iconSpacing -1 and a 60 px bar
        bar = 60
        m = {s: self.margin(self.tasks, f"normal-hint-{s}") for s in ("top", "bottom", "left", "right")}
        width = bar + (m["left"] + m["right"]) * -1
        self.assertEqual(width, 50)                               # 46 px button + 4 px gap
        icon = min(width - m["left"] - m["right"], bar - m["top"] - m["bottom"])
        self.assertAlmostEqual(icon * 59 / 64, 34, delta=.2)      # the disc in our icons
        # A popped icon, spring included, stays inside the panel's window: 10 px above the bar
        self.assertLess(icon * 1.42 * 1.1 + m["bottom"], bar + self.margin(self.bar, "floating-hint-top"))
        # The Start button does too
        self.assertLess(30 + 5 + 58 / 2 * 1.16, bar + 10)
        for state in ("normal", "focus"):
            self.assertEqual(sum(self.tasks[f"{state}-{p}"][2] for p in ("left", "center", "right")), width)
            self.assertEqual(sum(self.tasks[f"{state}-{p}"][3] for p in ("top", "center", "bottom")), bar)
        self.assertEqual(self.bar["top"][3] + self.bar["bottom"][3] + self.bar["center"][3], bar)

    def test_text_files(self):
        share = ROOT / "system_files/usr/share"
        ours = [ROOT / "system_files/usr/libexec/kizzos-look"]
        for folder in ("kizzos", "plasma/desktoptheme/kizz-mix", "plasma/plasmoids/org.kizzos.taskbarpop",
                       "plasma/look-and-feel/org.kizzos.desktop"):
            ours += [p for p in (share / folder).rglob("*") if p.suffix != ".png"]
        self.assertGreater(len(ours), 10)
        for path in ours:
            if path.is_file():
                raw = path.read_bytes()
                self.assertNotIn(b"\r", raw, path)
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), path)
                if path.suffix == ".json":
                    data = json.loads(raw)
                    if "desktoptheme" in path.parts or "plasmoids" in path.parts:
                        self.assertEqual(data["KPlugin"]["Id"], path.parent.name)


if __name__ == "__main__":
    unittest.main()
