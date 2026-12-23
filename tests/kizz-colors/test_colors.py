#!/usr/bin/env python3
"""Checks that text in our apps can be read in every look, with the colors Plasma puts in the system palette"""
import colorsys, configparser, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMES = sorted((ROOT / "system_files/usr/share/color-schemes").glob("Kizz*.colors"))
APPS = ("kizz-control", "kizz-audio", "kizz-gamemode")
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


if __name__ == "__main__":
    unittest.main()
