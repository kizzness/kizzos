#!/usr/bin/env python3
"""Runs anywhere with Python 3. The window helper is tested by test_windows.js."""
import importlib.machinery, importlib.util, json, os, pathlib, re, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2] / "system_files"
SCRIPT = ROOT / "usr/share/kwin/scripts/kizzos-windows"
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("ks", str(ROOT / "usr/libexec/kizzos-shortcuts"))
ks = importlib.util.module_from_spec(importlib.util.spec_from_loader("ks", loader))
loader.exec_module(ks)

OLD = """[kwin]
Overview=Meta+W,Meta+W,Toggle Overview
Walk Through Windows=Meta+Tab\\tAlt+Tab,Meta+Tab\\tAlt+Tab,Walk Through Windows
Window Operations Menu=Meta+F9,Alt+F3,Window Menu
_k_friendly_name=KWin

[plasmashell]
stay=Meta+Q,Meta+Q,Same

[services][org.kde.krunner.desktop]
_launch=Meta+J
"""


class Shortcuts(unittest.TestCase):
    def value(self, text, header, key):
        lines = text.splitlines()
        at = ks.find(lines, header, key)[1]
        return None if at is None else lines[at].partition("=")[2]

    def test_new_user(self):
        text, _ = ks.apply("", {})
        self.assertEqual(self.value(text, "[kwin]", "Overview"), "Meta+Tab\\tMeta+W,Meta+W,Toggle Overview")
        self.assertEqual(self.value(text, "[kwin]", "Window Quick Tile Top").split(",")[0], "none")
        self.assertEqual(self.value(text, "[services][org.kde.spectacle.desktop]", "_launch"), "none")
        self.assertEqual(text.count("[kwin]"), 1)

    def test_users_choices_stay(self):
        text, _ = ks.apply(OLD, {})
        self.assertEqual(self.value(text, "[kwin]", "Window Operations Menu"), "Meta+F9,Alt+F3,Window Menu")
        self.assertEqual(self.value(text, "[services][org.kde.krunner.desktop]", "_launch"), "Meta+J")
        self.assertTrue(self.value(text, "[kwin]", "Walk Through Windows").startswith("Alt+Tab,"))
        self.assertIn("stay=Meta+Q,Meta+Q,Same", text)
        self.assertIn("_k_friendly_name=KWin", text)

    def test_keys_in_the_order_plasma_saves_them(self):
        """Plasma sorts the keys. This is what a new account on plain Fedora has"""
        saved = OLD.replace("Meta+Tab\\tAlt+Tab,Meta+Tab\\tAlt+Tab", "Alt+Tab\\tMeta+Tab,Alt+Tab\\tMeta+Tab")
        self.assertNotEqual(saved, OLD)
        text, ours = ks.apply(saved, {})
        self.assertTrue(self.value(text, "[kwin]", "Walk Through Windows").startswith("Alt+Tab,"))
        # The same for a later version: a sorted line that we wrote is still ours
        text = text.replace("Overview=Meta+Tab\\tMeta+W,", "Overview=Meta+W\\tMeta+Tab,")
        self.assertTrue(self.value(ks.apply(text, ours)[0], "[kwin]", "Overview").startswith("Meta+Tab\\tMeta+W,"))
        # One of two default keys removed is a choice, and stays
        text, _ = ks.apply(OLD.replace("=Meta+Tab\\tAlt+Tab,", "=Meta+Tab,"), {})
        self.assertTrue(self.value(text, "[kwin]", "Walk Through Windows").startswith("Meta+Tab,"))

    def test_twice_changes_nothing(self):
        once, ours = ks.apply(OLD, {})
        self.assertEqual(ks.apply(once, ours)[0], once)

    def test_later_version_respects_changes(self):
        once, ours = ks.apply("", {})
        text = once.replace("Overview=Meta+Tab\\tMeta+W,", "Overview=Meta+F8,")
        self.assertTrue(self.value(ks.apply(text, ours)[0], "[kwin]", "Overview").startswith("Meta+F8,"))

    def test_whole_run_happens_once(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ.update(XDG_CONFIG_HOME=d + "/c", XDG_STATE_HOME=d + "/s")
            ks.main()
            rc = pathlib.Path(d, "c/kglobalshortcutsrc")
            self.assertIn("[kwin]", rc.read_text())
            rc.write_text("mine")
            ks.main()
            self.assertEqual(rc.read_text(), "mine")

    def test_no_key_is_used_twice(self):
        used = [k for keys, _, _ in ks.KWIN.values() for k in keys]
        used += [k for a in ks.APPS.values() for keys in a.values() for k in keys]
        ours = list((ROOT / "usr/share/kglobalaccel").glob("*.desktop"))
        self.assertEqual(len(ours), 6)
        for f in ours:
            used += re.search(r"X-KDE-Shortcuts=(.*)", f.read_text()).group(1).split(",")
        helper = re.findall(r'registerShortcut\("[^"]+", "[^"]+", "([^"]+)"', (SCRIPT / "contents/code/main.js").read_text())
        self.assertEqual(len(helper), 9)
        used += helper
        self.assertEqual(sorted(used), sorted(set(used)))

    def test_metadata_is_valid(self):
        self.assertTrue(json.loads((SCRIPT / "metadata.json").read_text())["KPlugin"]["EnabledByDefault"])


if __name__ == "__main__":
    unittest.main()
