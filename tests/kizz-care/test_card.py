#!/usr/bin/env python3
"""Checks the Control Center card's files without Qt: names, colors, sample data and file format"""
import json, os, pathlib, re, unittest

HERE = pathlib.Path(__file__).resolve().parents[2]
REPO = pathlib.Path(os.environ.get("KIZZ_REPO") or HERE)  # the files that didn't change
APP = HERE / "apps/kizz-control"
FINAL = {"left", "right", "top", "bottom", "baseline", "horizontalCenter", "verticalCenter"}  # of Item. Declaring one again breaks the file


def text(path):
    return path.read_text(encoding="utf-8")


class Card(unittest.TestCase):
    def test_names_and_colors(self):
        qml = text(APP / "qml/CareCard.qml")
        names = set(re.findall(r"property color (\w+)", text(REPO / "apps/kizz-control/qml/Theme.qml")))
        self.assertEqual(set(re.findall(r"Theme\.(\w+)", qml)) - names, set())
        self.assertEqual(re.findall(r'"#[0-9a-fA-F]{3,8}"', qml), [])
        self.assertEqual(set(re.findall(r"property \w+ (\w+)", qml)) & FINAL, set())
        for opened, closed in ("{}", "()", "[]"):
            self.assertEqual(qml.count(opened), qml.count(closed))

    def test_everything_the_card_calls_exists(self):
        qml, header, source = text(APP / "qml/CareCard.qml"), text(APP / "src/ui/backend.h"), text(APP / "src/ui/backend.cpp")
        for name in set(re.findall(r"Backend\.(\w+)\(", qml)):
            self.assertRegex(header, rf"Q_INVOKABLE void {name}\(")
        for name in set(re.findall(r"Backend\.(\w+)\b(?!\()", qml)):
            self.assertRegex(header, rf"Q_PROPERTY\(\w+ {name} READ")
        for name in re.findall(r'Backend\.open\("(\w+)"\)', qml):
            self.assertIn(f'{{u"{name}"_s, {{', source)
        self.assertIn("CareCard {", text(APP / "qml/Main.qml"))
        self.assertIn("qml/CareCard.qml", text(APP / "CMakeLists.txt"))

    def test_sample_data_is_like_the_real_answers(self):
        core, tool = text(APP / "src/core/care.cpp"), text(HERE / "system_files/usr/bin/kizz-care")
        storage, health = (json.loads("".join(re.findall(r'R"\((.*)\)"', part))) for part in re.split(r"QByteArray demo\w+\(\)", core)[1:])
        self.assertEqual(set(storage), {"measuredAt", "free", "total", "history", "items", "downloads"})
        for item in storage["items"]:
            self.assertEqual(set(item), {"id", "name", "note", "bytes", "ready", "why"})
            self.assertIn(f'"{item["id"]}": ("{item["name"]}"', tool)
        for check in health["checks"]:
            self.assertIn(f'("{check["id"]}", ', tool)
            self.assertEqual(set(check), {"id", "status", "text", "detail", "action"})

    def test_moc_and_file_format(self):
        for path in [p for p in HERE.glob("apps/kizz-control/**/*") if p.is_file()]:
            data = path.read_bytes()
            self.assertFalse(b"\r" in data or data.startswith(b"\xef\xbb\xbf"), path)
        for path in (APP / "tests/test_care.cpp", APP / "src/core/care.cpp"):
            for line in text(path).splitlines():  # moc loses the class after a raw string over several lines
                self.assertEqual(line.count('R"('), line.count(')"') if 'R"(' in line else 0, line)


if __name__ == "__main__":
    unittest.main()
