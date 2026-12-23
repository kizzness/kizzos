#!/usr/bin/env python3
"""Tests the parts of measure.py that don't need a desktop"""
import pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import measure

APPLETS = """[Containments][1]
plugin=org.kde.plasma.folder
wallpaperplugin=org.kizzos.flow

[Containments][2][Applets][3]
plugin=org.kizzos.start

[Containments][2][Applets][9]
plugin=org.kizzos.taskbarpop
"""
OURS = {measure.APPLETS: APPLETS, "plasmashellrc": "", measure.THEME: "[Theme]\nname=kizz-mix\n"}


class Measure(unittest.TestCase):
    def test_every_version_really_changes_the_settings(self):
        for name, (changes, unwanted) in measure.VERSIONS.items():
            new = measure.swap(OURS, changes)
            self.assertEqual(new == OURS, name == "ours", name)
            self.assertFalse([w for w in unwanted if w in new[measure.APPLETS]], name)
        self.assertNotIn("kizz", "".join(measure.swap(OURS, measure.VERSIONS["all-kde"][0]).values()))

    def test_a_missing_part_is_a_mistake(self):
        with self.assertRaises(LookupError):
            measure.swap({**OURS, measure.APPLETS: ""}, measure.VERSIONS["kde-start"][0])

    def test_split(self):
        smaps = ("7f00-7f10 rw-p 00000000 00:00 0 \nPss:                2048 kB\nSwapPss: 5 kB\n"
                 "7f10-7f20 r-xp 00000000 00:21 77   /usr/lib64/libQt6Gui.so.6\nPss:  1024 kB\n"
                 "7f20-7f30 rw-s 00000000 00:01 9    /memfd:x (deleted)\nPss:  512 kB\n"
                 "7f30-7f40 r--p 00000000 00:21 5    /usr/share/fonts/a.ttf\nPss:  1024 kB\n")
        self.assertEqual(measure.split(smaps), {"own data": 2, "libraries": 1, "pictures and shared": 0.5, "other files": 1})

    def test_table(self):
        lines = measure.table({"ours": [400, 430, 410], "all-kde": [300, 310, 350]})
        self.assertEqual(lines[2].split(), ["all-kde", "310", "100", "300", "310", "350"])


if __name__ == "__main__":
    unittest.main()
