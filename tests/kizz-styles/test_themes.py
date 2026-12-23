#!/usr/bin/env python3
"""Checks the theme files: text can be read, and every part Plasma and KWin look for is there with the right size."""
import configparser
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
if not (ROOT / "system_files").is_dir():
    ROOT = ROOT.parent  # after the merge: tests/kizz-styles/test_themes.py
SHARE = ROOT / "system_files/usr/share"
LOOKS = ["Bare", "Current", "Gummy", "Glass", "Aqua", "Goo"]
FRAMES = [n + v for n in ("Mix", "Gummy", "Glass", "Aqua", "Goo") for v in ("", "Light")]
NINE = ["topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"]
BUTTONS = ["close", "minimize", "maximize", "restore", "keepabove", "keepbelow", "alldesktops", "shade", "help"]
SVG = "{http://www.w3.org/2000/svg}"


def ini(path):
    c = configparser.RawConfigParser(strict=True)
    c.optionxform = str
    c.read_string(path.read_text(encoding="utf-8"))
    return c


def rgb(text):
    if text.startswith("#"):
        text = text[1:]
        text = "".join(c * 2 for c in text) if len(text) == 3 else text
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(int(x) for x in text.split(","))


def contrast(a, b):
    def luma(c):
        p = [x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * p[0] + .7152 * p[1] + .0722 * p[2]
    hi, lo = sorted((luma(a), luma(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def over(top, alpha, back):
    return tuple(t * alpha + b * (1 - alpha) for t, b in zip(top, back))


class Drawing:
    def __init__(self, path):
        self.root = ET.fromstring(path.read_text(encoding="utf-8"))
        self.ids = {e.get("id"): e for e in self.root.iter() if e.get("id")}

    def box(self, ident):
        r = self.ids[ident]
        r = r if r.tag == SVG + "rect" else r.find(SVG + "rect")
        return tuple(float(r.get(k)) for k in ("x", "y", "width", "height"))

    def color(self, fill, y):
        """Color and opacity of a fill at this height."""
        if not fill.startswith("url"):
            return rgb(fill), 1.0
        g = self.ids[fill[5:-1]]
        y1, y2 = float(g.get("y1")), float(g.get("y2"))
        at = min(max((y - y1) / (y2 - y1), 0), 1)
        stops = [(float(s.get("offset")), rgb(s.get("stop-color")), float(s.get("stop-opacity"))) for s in g]
        for (o1, c1, a1), (o2, c2, a2) in zip(stops, stops[1:]):
            if at <= o2:
                t = (at - o1) / (o2 - o1)
                return tuple(p + (q - p) * t for p, q in zip(c1, c2)), a1 + (a2 - a1) * t
        return stops[-1][1:]

    def seen(self, ident, y, back):
        """What the middle of this part looks like at one height, on top of a background."""
        for p in self.ids[ident].iter(SVG + "path"):
            tops = [float(m) for m in re.findall(r"M[-\d.]+ ([-\d.]+)", p.get("d"))]
            downs = [float(m) for m in re.findall(r"V([-\d.]+)", p.get("d"))]
            # every shape is a rectangle here; two of them make a ring
            inside = sum(min(tops[i], downs[i * 2]) <= y < max(tops[i], downs[i * 2]) for i in range(len(tops)))
            if inside % 2 == 0:
                continue
            color, alpha = self.color(p.get("fill"), y)
            back = over(color, alpha * float(p.get("fill-opacity", 1)), back)
        return back


class Colors(unittest.TestCase):
    def files(self):
        own = [SHARE / f"plasma/desktoptheme/kizz-{look.lower()}/colors" for look in LOOKS[2:]]
        return [SHARE / f"color-schemes/Kizz{look}.colors" for look in LOOKS] + own

    def test_text_in_every_scheme(self):
        worst = 99
        for path in self.files():
            c = ini(path)
            groups = [g for g in c.sections() if g.startswith("Colors:")]
            self.assertEqual(len(groups), 7, path)
            for g in groups:
                backs = [v for k, v in c[g].items() if k.startswith("Background")]
                fores = [(k, v) for k, v in c[g].items() if k.startswith("Foreground")]
                self.assertEqual((len(backs), len(fores)), (2, 8))
                for k, v in fores:
                    for b in backs:
                        worst = min(worst, contrast(rgb(v), rgb(b)))
                        self.assertGreaterEqual(contrast(rgb(v), rgb(b)), 4.5, f"{path.name} {g} {k} on {b}")
            for state in ("active", "inactive"):
                self.assertGreaterEqual(contrast(rgb(c["WM"][state + "Foreground"]), rgb(c["WM"][state + "Background"])), 4.5, path)
        print(f"lowest contrast in the color schemes: {worst:.2f}")

    def test_window_titles(self):
        """Also on glass, with a white or black window behind it."""
        worst = 99
        for name in FRAMES:
            base = SHARE / f"aurorae/themes/Kizz{name}"
            d, rc = Drawing(base / "decoration.svg"), ini(base / f"Kizz{name}rc")
            pad, layout = float(rc["Layout"]["PaddingTop"]), rc["Layout"]
            title = sum(float(layout[k]) for k in ("TitleHeight", "TitleEdgeTop", "TitleEdgeBottom"))
            for part, text in (("decoration-top", "ActiveTextColor"), ("decoration-inactive-top", "InactiveTextColor")):
                top = d.box(part)[1] + pad
                for step in range(3, 18):  # the letters are in the middle part of the bar
                    for back in ((0, 0, 0), (255, 255, 255)):
                        got = contrast(rgb(rc["General"][text]), d.seen(part, top + title * step / 20, back))
                        worst = min(worst, got)
                        self.assertGreaterEqual(got, 4.5, f"{name} {part} at {step / 20}")
            for part, text in (("decoration-maximized-center", "ActiveTextColor"), ("decoration-maximized-inactive-center", "InactiveTextColor")):
                fill = d.ids[part].find(SVG + "rect").get("fill")
                self.assertGreaterEqual(contrast(rgb(rc["General"][text]), rgb(fill)), 4.5, name)
        print(f"lowest contrast in window titles: {worst:.2f}")

    def test_panels_and_popups(self):
        worst = 99
        for look in LOOKS:
            base = SHARE / f"plasma/desktoptheme/kizz-{look.lower()}"
            own = base / "colors"
            c = ini(own if own.exists() else SHARE / f"color-schemes/Kizz{look}.colors")["Colors:Window"]
            for path in base.rglob("*.svg"):
                if path.name == "tasks.svg":
                    continue
                d = Drawing(path)
                if look in ("Bare", "Current"):
                    fills = [rgb(c["BackgroundNormal"])]  # follows the color scheme
                elif look == "Gummy":
                    fills = [rgb("#fffdf7")]
                    self.assertIn("#fffdf7", path.read_text(encoding="utf-8"))
                else:
                    fills = [over(rgb(s.get("stop-color")), float(s.get("stop-opacity")), back)
                             for s in d.ids["g"] for back in ((0, 0, 0), (255, 255, 255))]
                for key in ("ForegroundNormal", "ForegroundInactive"):
                    for fill in fills:
                        got = contrast(rgb(c[key]), fill)
                        worst = min(worst, got)
                        self.assertGreaterEqual(got, 4.5, f"{path.relative_to(base)} {look} {key} on {fill}")
        print(f"lowest contrast in panels and popups: {worst:.2f}")

    def test_button_symbols(self):
        """Symbols are shapes, not text: 3 to 1 is enough."""
        for name in FRAMES:
            for button in ("close", "minimize", "maximize", "restore", "keepabove"):
                d = Drawing(SHARE / f"aurorae/themes/Kizz{name}/{button}.svg")
                for state in ("active", "hover", "pressed", "inactive"):
                    g = d.ids[state + "-center"]
                    ink = rgb(next(e for e in g.iter() if e.get("stroke")).get("stroke"))
                    shapes = [e for e in g if e.tag != SVG + "g"][1:]
                    fill = shapes[-1].get("fill")
                    plain = [e.get("fill") for e in shapes if not e.get("fill").startswith("url") and not e.get("fill-opacity")][-1]
                    backs = [rgb(plain)]
                    if fill.startswith("url"):
                        for s in d.ids[fill[5:-1]]:
                            alpha = float(s.get("stop-opacity", 1))
                            backs.append(over(rgb(s.get("stop-color")), alpha, rgb(plain)))
                        if name.startswith("Mix"):
                            backs = backs[1:]
                    self.assertGreaterEqual(min(contrast(ink, b) for b in backs), 3, f"{name} {button} {state}")


class Files(unittest.TestCase):
    def test_encoding_and_syntax(self):
        for path in [p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts
                     and (ROOT.name == "kizz-styles" or "kizz-style" in str(p.relative_to(ROOT)))]:
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, path)
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), path)
            data.decode("utf-8")
            if path.suffix in (".svg", ".xml"):
                ET.fromstring(data.decode("utf-8"))
            if path.suffix == ".json":
                json.loads(data)

    def test_window_frames(self):
        for name in FRAMES:
            base = SHARE / f"aurorae/themes/Kizz{name}"
            d, layout = Drawing(base / "decoration.svg"), ini(base / f"Kizz{name}rc")["Layout"]
            n = lambda k: float(layout[k])
            for prefix in ("decoration", "decoration-inactive") + (("mask",) if name in ("Glass", "Aqua", "Goo") else ()):
                boxes = {p: d.box(f"{prefix}-{p}") for p in NINE}
                for p, (x, y, w, h) in boxes.items():
                    self.assertTrue(w > 0 and h > 0 and w == int(w) and h == int(h), f"{name} {prefix} {p}")
                for row in (NINE[:3], NINE[3:6], NINE[6:]):
                    self.assertEqual(len({(boxes[p][1], boxes[p][3]) for p in row}), 1)
                for col in (NINE[0::3], NINE[1::3], NINE[2::3]):
                    self.assertEqual(len({(boxes[p][0], boxes[p][2]) for p in col}), 1)
            title = n("TitleHeight") + n("TitleEdgeTop") + n("TitleEdgeBottom")
            self.assertEqual(d.box("decoration-top")[3], title + n("PaddingTop"), "the title bar and its picture have the same height")
            self.assertIn("decoration-maximized-center", d.ids)
            self.assertIn("decoration-maximized-inactive-center", d.ids)
            self.assertNotIn("mask-center" if name.endswith("Light") or name in ("Mix", "Gummy") else "", d.ids)
            if name.endswith("Light"):
                self.assertEqual({n("Padding" + s) for s in ("Left", "Top", "Right", "Bottom")}, {0})
                self.assertNotIn("Gradient id=\"s", (base / "decoration.svg").read_text(encoding="utf-8"))

    def test_window_buttons(self):
        for name in FRAMES:
            base = SHARE / f"aurorae/themes/Kizz{name}"
            layout = ini(base / f"Kizz{name}rc")["Layout"]
            size = (float(layout["ButtonWidth"]), float(layout["ButtonHeight"]))
            for edge in ("TitleEdgeTopMaximized", "TitleEdgeRightMaximized", "ButtonMarginTopMaximized"):
                self.assertEqual(int(layout[edge]), 0, f"{name}: a click in the corner of a maximized window has to hit close")
            for button in BUTTONS:
                d = Drawing(base / f"{button}.svg")
                states = ["active", "hover", "pressed", "inactive", "hover-inactive"]
                if name.startswith("Mix"):
                    states += ["pressed-inactive", "deactivated"]
                for state in states:
                    self.assertEqual(d.box(state + "-center")[2:], size, f"{name} {button} {state}")

    def test_round_buttons_of_your_mix(self):
        base = SHARE / "aurorae/themes/KizzMix"
        reddish = lambda e: any(rgb(c)[0] > 2 * max(rgb(c)[1:]) and rgb(c)[0] > 100 for c in re.findall(r"#[0-9a-f]{6}", e))
        for button in BUTTONS:
            d, text = Drawing(base / f"{button}.svg"), (base / f"{button}.svg").read_text(encoding="utf-8")
            looks = {}
            for state in ("active", "hover", "pressed", "inactive", "hover-inactive", "pressed-inactive"):
                g = d.ids[state + "-center"]
                self.assertEqual(sum(e.tag == SVG + "circle" for e in g.iter()), 4)
                grad = next(e.get("fill") for e in g if (e.get("fill") or "").startswith("url"))[5:-1]
                looks[state] = re.search(rf'<radialGradient id="{grad}".*?</radialGradient>', text)[0].split(">", 1)[1]
                red = button == "close" and state not in ("active", "inactive")
                self.assertEqual(reddish(looks[state]), red, f"{button} {state}")
            self.assertEqual(len({looks[s] for s in ("active", "hover", "pressed", "inactive")}), 4, "every state looks different")
        for size in ("ButtonWidth", "ButtonHeight", "ButtonSpacing", "TitleHeight", "TitleEdgeTop", "TitleEdgeBottom", "BorderLeft"):
            self.assertEqual(int(ini(base / "KizzMixrc")["Layout"][size]) % 4, 0, "whole pixels at 125, 150 and 175 percent")
        ring = Drawing(base / "keepabove.svg").ids["pressed-center"]
        self.assertLess(sum(rgb(next(e for e in ring.iter() if e.get("stroke")).get("stroke"))), 150, "pinned: dark symbol on a light disc")

    def test_default_look(self):
        text = (SHARE / "plasma/look-and-feel/org.kizzos.desktop/contents/defaults").read_text(encoding="utf-8")
        for line in ("library=org.kde.kwin.aurorae.v2", "theme=__aurorae__svg__KizzMix", "name=kizz-mix", "ButtonsOnLeft=M", "ButtonsOnRight=FIAX"):
            self.assertEqual(text.splitlines().count(line), 1, line)

    def test_global_themes(self):
        for look in LOOKS:
            base = SHARE / f"plasma/look-and-feel/org.kizzos.{look.lower()}"
            self.assertFalse((base / "contents/layouts").exists(), "a layout would replace the user's taskbar")
            text = (base / "contents/defaults").read_text(encoding="utf-8")
            for word in ("cursorTheme", "widgetStyle", "font", "BorderSize", "ButtonsOn"):
                self.assertNotIn(word, text)
            self.assertTrue((SHARE / f"color-schemes/Kizz{look}.colors").is_file())
            self.assertIn(f"\nname=kizz-{look.lower()}\n", text)
            self.assertTrue((SHARE / f"plasma/desktoptheme/kizz-{look.lower()}/metadata.json").is_file())
            frame = re.search(r"__aurorae__svg__(\w+)", text)
            if frame:
                self.assertTrue((SHARE / f"aurorae/themes/{frame[1]}/{frame[1]}rc").is_file())

    def test_taskbar_keeps_its_sizes(self):
        """kizzOS sets the taskbar's spacing to -1. That needs exactly these margins (see kizz-taskbar)."""
        for look in LOOKS:
            base = SHARE / f"plasma/desktoptheme/kizz-{look.lower()}/widgets"
            d = Drawing(base / "tasks.svg")
            size = lambda dr, ident, side: dr.box(ident)[2 if side in ("left", "right") else 3]
            self.assertEqual([size(d, f"normal-hint-{s}-margin", s) for s in ("top", "bottom", "left", "right")], [11, 12, 5, 5])
            for prefix in ("normal", "minimized", "focus", "attention", "hover", "launcher-hover", "normal-hover", "minimized-hover", "focus-hover", "attention-hover", "progress"):
                self.assertEqual([p for p in NINE if f"{prefix}-{p}" not in d.ids], [], look)
            p = Drawing(base / "panel-background.svg")
            self.assertEqual([size(p, f"hint-{s}-margin", s) for s in ("top", "bottom", "left", "right")], [10, 10, 2, 6])
            self.assertEqual([size(p, f"floating-hint-{s}-margin", s) for s in ("top", "bottom", "left", "right")], [10] * 4)

    def test_files_match_the_script(self):
        script = next((p for p in (ROOT / "tools/makethemes.py", ROOT / "tools/kizz-styles/makethemes.py") if p.is_file()), None)
        if not script:
            self.skipTest("makethemes.py isn't here")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-B", "-c", "import sys,pathlib; sys.path.insert(0, sys.argv[1]); import makethemes as m; m.SHARE = pathlib.Path(sys.argv[2]); m.main()",
                            str(script.parent), tmp], check=True, capture_output=True)
            for new in pathlib.Path(tmp).rglob("*"):
                if new.is_file():
                    self.assertEqual(new.read_bytes(), (SHARE / new.relative_to(tmp)).read_bytes(), new.name)


class Icons(unittest.TestCase):
    def test_recolored_icons(self):
        maker = next((p for p in (ROOT / "build_files/makeicons.py", ROOT.parent / "kizzos/build_files/makeicons.py") if p.is_file()), None)
        if not maker:
            self.skipTest("makeicons.py isn't here")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(maker), tmp + "/icons/Kizz"], check=True, capture_output=True)
            subprocess.run([sys.executable, str(ROOT / "build_files/makestyles.py"), tmp, "--icons-only"], check=True, capture_output=True)
            count = lambda name: len(list(pathlib.Path(tmp, "icons", name).rglob("*.svg")))
            for look in ("Gummy", "Glass", "Aqua", "Goo"):
                self.assertEqual(count("Kizz" + look), count("Kizz"))
                self.assertIn("FollowsColorScheme=true", pathlib.Path(tmp, "icons/Kizz" + look, "index.theme").read_text(encoding="utf-8"))
                folder = pathlib.Path(tmp, "icons/Kizz" + look, "places/scalable/folder.svg").read_text(encoding="utf-8")
                middle = re.search(r'offset="\.55" stop-color="(#\w+)"', folder)[1]
                self.assertNotEqual(middle, "#3a2d31")
                self.assertGreaterEqual(contrast(rgb(middle), (255, 255, 255)), 3)


if __name__ == "__main__":
    unittest.main()
