#!/usr/bin/env python3
"""Checks that text in our apps can be read in every look, with the colors Plasma puts in the system palette"""
import colorsys, configparser, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMES = sorted((ROOT / "system_files/usr/share/color-schemes").glob("Kizz*.colors"))
APPS = ("kizz-control", "kizz-audio", "kizz-gamemode", "kizz-history", "kizz-scan")
# Where KColorScheme::createApplicationPalette takes each color from
ROLES = {"window": ("Window", "BackgroundNormal"), "base": ("View", "BackgroundNormal"), "button": ("Button", "BackgroundNormal"),
         "windowText": ("Window", "ForegroundNormal"), "placeholderText": ("View", "ForegroundInactive"),
         "accent": ("Selection", "BackgroundNormal"), "highlightedText": ("Selection", "ForegroundNormal")}


def lighter(color, factor):
    """Qt.lighter: brightness times factor. What doesn't fit is taken off the saturation"""
    h, s, v = colorsys.rgb_to_hsv(*color)
    v *= factor
    if v > 1:
        s, v = max(0, s - (v - 1)), 1
    return colorsys.hsv_to_rgb(h, s, v)


def contrast(a, b):
    def light(color):
        r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in color)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = sorted((light(a), light(b)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def theme(scheme):
    """The colors of Theme.qml in this look"""
    read = configparser.ConfigParser(strict=False, interpolation=None)
    read.optionxform = str
    read.read(scheme, encoding="utf-8")
    text = (ROOT / "apps/kizz-control/qml/Theme.qml").read_text(encoding="utf-8")
    names = dict(re.findall(r"color (\w+): system\.(\w+)", text))
    return {name: tuple(int(x) / 255 for x in read["Colors:" + ROLES[role][0]][ROLES[role][1]].split(",")) for name, role in names.items()}


def shine(name):
    text = (ROOT / f"apps/kizz-control/qml/{name}.qml").read_text(encoding="utf-8")
    found = {back: (float(a), float(b)) for back, a, b in re.findall(r"Qt\.lighter\(Theme\.(\w+), \w+\.hovered \? ([\d.]+) : ([\d.]+)\)", text)}
    assert set(found) == {"accent", "button"}, name
    return found


class Colors(unittest.TestCase):
    def test_all_apps_have_the_same_shared_files(self):
        for name, apps in (("Theme", APPS), ("PushButton", APPS), ("Tile", ("kizz-control", "kizz-gamemode"))):
            self.assertEqual(len({(ROOT / f"apps/{a}/qml/{name}.qml").read_bytes() for a in apps}), 1, name)

    def test_text_can_be_read_in_every_look(self):
        self.assertEqual(len(SCHEMES), 7)
        for scheme in SCHEMES:
            c = theme(scheme)
            pairs = [("text", "window", 1), ("text", "panel", 1), ("muted", "window", 1), ("muted", "panel", 1)]
            pairs += [("text", "button", 1), ("muted", "button", 1), ("accentText", "accent", 1)]
            for name in ("PushButton", "Tile"):  # they get lighter towards the top and under the mouse
                for back, factors in shine(name).items():
                    fronts = ("accentText",) if back == "accent" else ("text", "muted")
                    pairs += [(front, back, factor) for front in fronts for factor in factors]
            for front, back, factor in pairs:
                with self.subTest(look=scheme.stem, text=front, on=back, lighter=factor):
                    self.assertGreaterEqual(round(contrast(c[front], lighter(c[back], factor)), 2), 4.5)


class TaskManager(unittest.TestCase):
    QML = ROOT / "apps/kizz-taskmanager/src/ui/qml"

    def test_every_color_name_exists_and_none_is_fixed(self):
        theme_file = (self.QML / "Theme.qml").read_text(encoding="utf-8")
        known = set(re.findall(r"(?:property \w+|function) (\w+)", theme_file))
        for path in self.QML.glob("*.qml"):
            text = path.read_text(encoding="utf-8")
            self.assertEqual(set(re.findall(r"\bTheme\.(\w+)", text)) - known, set(), path.name)
            if path.name != "Theme.qml":
                self.assertEqual(set(re.findall(r'"#[0-9a-fA-F]{6,8}"', text)) - {'"#a0000000"', '"#00ffffff"'}, set(), path.name)

    def test_mixed_colors_can_be_read_in_every_look(self):
        """The same sums as in Theme.qml"""
        mix = lambda a, b, part: tuple(x + (y - x) * part for x, y in zip(a, b))
        light = lambda c: contrast(c, (0, 0, 0)) * 0.05 - 0.05
        white, black = (1, 1, 1), (0, 0, 0)
        for scheme in SCHEMES:
            c = theme(scheme)
            dark = light(c["window"]) < 0.18
            loud = mix(c["accent"], white, 0.5) if dark else mix(c["accent"], black, 0.2)
            hover, picked = (mix(c["panel"], c["text"], part) for part in (0.07, 0.12))
            button = mix(c["button"], c["text"], 0.08)
            pairs = [(c[f], b, 4.5) for f in ("text", "muted") for b in (hover, mix(c["window"], c["text"], 0.12), mix(c["window"], c["text"], 0.04))]
            pairs += [(c["text"], picked, 4.5), (c["muted"], picked, 4.5), (loud, c["panel"], 4.5), (loud, picked, 4.5)]
            pairs += [(c["text"], lighter(button, 1.12), 4.5), (c["accentText"], lighter(c["accent"], 1.1), 4.5),
                      (c["muted"], c["button"], 4.5), (c["muted"], mix(c["panel"], c["button"], 0.6), 4.5)]
            for part in range(6):
                back = mix(c["accent"], c["button"], part * 0.16)
                pairs.append((black if light(back) > 0.179 else white, back, 4.5))
            notice, good = (tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) for h in (("e0a34a", "6fae7d") if dark else ("a86a10", "3c8050")))
            pairs += [(notice, c["panel"], 3), (good, c["panel"], 3)]
            for number, (front, back, least) in enumerate(pairs):
                with self.subTest(look=scheme.stem, pair=number):
                    self.assertGreaterEqual(round(contrast(front, back), 2), least)


class HelpPage(unittest.TestCase):
    def test_text_can_be_read_in_light_and_dark(self):
        text = (ROOT / "system_files/usr/share/kizzos/help/windows.html").read_text(encoding="utf-8")
        sets = [dict(re.findall(r"--([\w-]+): #([0-9a-f]{6});", part)) for part in re.findall(r":root \{(.*?)\}", text, re.S)]
        self.assertEqual(len(sets), 2)
        for number, named in enumerate(sets):
            c = {name: tuple(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4)) for name, v in named.items()}
            for front, back in (("text", "back"), ("text", "card"), ("text", "key"), ("soft", "back"), ("soft", "card")):
                with self.subTest(colors=("light", "dark")[number], text=front, on=back):
                    self.assertGreaterEqual(round(contrast(c[front], c[back]), 2), 4.5)


if __name__ == "__main__":
    unittest.main()
