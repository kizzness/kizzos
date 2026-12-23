#!/usr/bin/env python3
"""The waves of the moving background are cut out of a bigger drawing. Is all of each wave inside, and does the
background put them back in the same place?"""
import ast, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MAKER = (ROOT / "build_files/makewallpaper.py").read_text(encoding="utf-8")
QML = (ROOT / "system_files/usr/share/plasma/wallpapers/org.kizzos.flow/contents/ui/main.qml").read_text(encoding="utf-8")
WAVES = ast.literal_eval(re.search(r"^WAVES = (.*)$", MAKER, re.M)[1])


def reach(path):
    """Lowest and highest line that a path of curves touches on the drawing. Parts left and right of it don't count"""
    d, wide = re.search(r' d="([^"]*)"', path)[1], re.search(r'stroke-width="([\d.]+)"', path)
    x = y = 0.0
    last, seen = None, []
    for letter, rest in re.findall(r"([MCcSsVvz])([^MCcSsVvz]*)", d):
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", rest)]
        if letter == "z":
            continue
        if letter in "Vv":
            y = n[0] + (y if letter == "v" else 0)
            seen.append((x, y))
            continue
        if letter == "M":
            x, y = n
            seen.append((x, y))
            continue
        size = 6 if letter in "Cc" else 4
        assert n and len(n) % size == 0, path
        for i in range(0, len(n), size):
            part = [v + ((x, y)[j % 2] if letter.islower() else 0) for j, v in enumerate(n[i:i + size])]
            if size == 4:
                part = [*(last and (2 * x - last[0], 2 * y - last[1]) or (x, y)), *part]
            points = [(x, y), *zip(part[::2], part[1::2])]
            for t in (k / 200 for k in range(201)):
                share = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3)
                seen.append(tuple(sum(s * p[axis] for s, p in zip(share, points)) for axis in (0, 1)))
            last, x, y = (part[2], part[3]), part[4], part[5]
    edge = float(wide[1]) / 2 if wide else 0
    lines = [y for x, y in seen if -10 <= x <= 1610]
    return min(lines) - edge, max(lines) + edge


class Flow(unittest.TestCase):
    def test_every_wave_is_inside_its_picture(self):
        drawing = (ROOT / "build_files/flow.svg").read_text(encoding="utf-8")
        paths = re.search(r'<g fill="none">\s*(.*?)\s*</g>\s*<use', drawing, re.S)[1].split("\n")
        for i, (name, (top, high)) in enumerate(WAVES.items()):
            for path in paths[2 * i:2 * i + 2]:
                low, far = reach(path)
                self.assertGreater(low, top + 2, name)  # a few empty lines at the edge, so it stays soft
                self.assertLess(far, top + high - 2, name)
            self.assertEqual((top % 5, high % 5), (0, 0), "has to be whole pixels at 1920 across")

    def test_same_numbers_in_the_background(self):
        found = {name: (int(top), int(high)) for top, high, name in
                 re.findall(r'Wave \{\s*top900: (\d+)\s*high900: (\d+)[^}]*?images/(\S+)"', QML)}
        self.assertEqual(found, WAVES)


if __name__ == "__main__":
    unittest.main()
