#!/usr/bin/env python3
"""Runs anywhere with Python 3, on a pretend system folder."""
import contextlib, importlib.util, io, json, pathlib, sys, tempfile, unittest

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("trim", pathlib.Path(__file__).resolve().parents[2] / "build_files/trim.py")
trim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trim)

PHONE = "[Desktop Entry]\nType=Application\nExec=/usr/bin/kdeconnectd\nX-KDE-autostart-phase=1\nName=KDE Connect\n\n[Other]\nHidden=odd\n"


class Trim(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        for entry, program in trim.STARTUP.items():
            self.put("etc/xdg/autostart/" + entry, PHONE)
            self.put(program, "")
        self.put(trim.PHONE_TRAY, json.dumps({"KPlugin": {"Id": "org.kde.kdeconnect", "Name": "é", "EnabledByDefault": True}}))
        self.put("usr/lib64/qt6/plugins/kf6/kfileitemaction/kdeconnectfileitemaction.so", "")
        self.put("etc/xdg/kwinrc", "[Plugins]\nblurEnabled=false\n")
        self.profile = "usr/share/kde-settings/kde-profile/default/xdg/kwinrc"
        self.put(self.profile, "[Wayland]\nInputMethod[$e]=/usr/share/applications/org.kde.plasma.keyboard.desktop\nOther=1\n")

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def get(self, name):
        return (self.root / name).read_text(encoding="utf-8")

    def run_trim(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return trim.trim(self.root)

    def test_everything_is_off(self):
        self.assertEqual(self.run_trim(), [])
        for entry in trim.STARTUP:
            text = self.get("etc/xdg/autostart/" + entry)
            self.assertTrue(text.startswith("[Desktop Entry]\nHidden=true\nX-KDE-autostart-phase=2\nType=Application\n"))
            self.assertNotIn("phase=1", text)
            self.assertIn("[Other]\nHidden=odd", text)
        tray = json.loads(self.get(trim.PHONE_TRAY))["KPlugin"]
        self.assertEqual((tray["EnabledByDefault"], tray["Name"]), (False, "é"))
        self.assertEqual(self.get("etc/xdg/kservicemenurc"), "[Show]\nkdeconnectfileitemaction=false\n")
        self.assertEqual(self.get("etc/xdg/kwinrc"), "[Plugins]\nblurEnabled=false\n\n[Wayland]\nInputMethod=\n")
        self.assertEqual(self.get(self.profile), "[Wayland]\nInputMethod=\nOther=1\n")

    def test_twice_changes_nothing(self):
        self.run_trim()
        files = [p for p in self.root.rglob("*") if p.is_file()]
        before = {p: p.read_bytes() for p in files}
        self.run_trim()
        self.assertEqual(before, {p: p.read_bytes() for p in files})

    def test_moved_switch_stops_the_build(self):
        (self.root / "etc/xdg/autostart/org.kde.discover.notifier.desktop").unlink()
        (self.root / trim.PHONE_TRAY).unlink()
        self.assertEqual(len(self.run_trim()), 2)

    def test_missing_programs_are_fine(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(trim.trim(pathlib.Path(d)), [])


if __name__ == "__main__":
    unittest.main()
