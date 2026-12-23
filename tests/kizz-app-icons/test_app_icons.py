#!/usr/bin/env python3
"""Makes the real Kizz icons in a pretend system and puts pretend apps on their disc"""
import base64, os, pathlib, re, subprocess, sys, tempfile, unittest
import xml.dom.minidom

REPO = pathlib.Path(__file__).resolve().parents[2]
TOOL = REPO / "system_files/usr/libexec/kizzos-app-icons"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


class Icons(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        icons = self.root / "usr/share/icons"
        subprocess.run([sys.executable, REPO / "build_files/makeicons.py", icons / "Kizz"], check=True, capture_output=True)
        # A second look with other colors
        for file in (icons / "Kizz").rglob("*.svg"):
            to = icons / "KizzAqua" / file.relative_to(icons / "Kizz")
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_text(file.read_text().replace("#3a2d31", "#1277bb"))
        self.flatpak = self.root / "var/lib/flatpak/exports/share"

    def tearDown(self):
        self.tmp.cleanup()

    def app(self, name, icon=None, share=None, sizes=(64, 128, 512), extra=""):
        share = share or self.flatpak
        (share / "applications").mkdir(parents=True, exist_ok=True)
        (share / f"applications/{name}.desktop").write_text(f"[Desktop Entry]\nType=Application\nName=x\nIcon={icon or name}\n{extra}\n[Desktop Action a]\nIcon=wrong\n")
        for s in sizes:
            file = share / f"icons/hicolor/{s}x{s}/apps/{icon or name}.png"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(PNG + bytes([s % 251]))

    def run_tool(self, *args):
        done = subprocess.run([sys.executable, TOOL, *args], env={**os.environ, "KIZZ_ROOT": str(self.root)}, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def made(self, theme="Kizz"):
        return {p.stem: p.read_text() for p in (self.root / f"usr/local/share/icons/{theme}/others/scalable").glob("*.svg")}

    def test_installed_app_gets_the_disc_of_every_look(self):
        self.app("com.valvesoftware.Steam")
        self.run_tool()
        for theme, color in (("Kizz", "#3a2d31"), ("KizzAqua", "#1277bb")):
            svg = self.made(theme)["com.valvesoftware.Steam"]
            self.assertIn(color, svg)
            xml.dom.minidom.parseString(svg)
            data = base64.b64decode(re.search(r"base64,([^\"]+)", svg)[1])
            self.assertEqual(data[-1], 128)  # big enough, but not the huge one
        self.assertIn("0 files changed", self.run_tool())

    def test_a_link_to_somewhere_else_is_not_read(self):
        self.app("a.b.C", sizes=(128,)); self.app("d.e.F", sizes=(128,))
        secret = self.root / "etc/secret"
        secret.parent.mkdir(); secret.write_bytes(b"secret")
        real = self.root / "var/lib/flatpak/app/d.e.F/logo.png"
        real.parent.mkdir(parents=True); real.write_bytes(PNG)
        for name, target in (("a.b.C", secret), ("d.e.F", real)):
            file = self.flatpak / f"icons/hicolor/128x128/apps/{name}.png"
            file.unlink()
            try:
                file.symlink_to(target)
            except OSError:
                self.skipTest("links need admin rights on Windows")
        self.run_tool()
        self.assertEqual(set(self.made()), {"d.e.F"})

    def test_removed_app_loses_its_icon(self):
        self.app("a.b.C"); self.app("d.e.F")
        self.run_tool()
        (self.flatpak / "applications/a.b.C.desktop").unlink()
        self.run_tool()
        self.assertEqual(set(self.made()), {"d.e.F"})

    def test_left_alone(self):
        self.app("hidden.App", extra="NoDisplay=true")
        self.app("our.App", icon="org.kde.dolphin")
        self.app("path.App", icon="../../../etc/x", sizes=())
        self.app("no.Logo", sizes=())
        self.assertIn("no logo found: no.Logo", self.run_tool())
        self.assertEqual(self.made(), {})

    def test_no_flatpak_at_all(self):
        self.assertIn("0 apps", self.run_tool())

    def test_while_building(self):
        self.app("system.App", share=self.root / "usr/share")
        self.run_tool("--build")
        self.assertTrue((self.root / "usr/share/icons/KizzAqua/apps/scalable/system.App.svg").is_file())
        self.assertFalse((self.root / "usr/local").exists())

    def test_the_theme_knows_the_folder(self):
        index = (self.root / "usr/share/icons/Kizz/index.theme").read_text()
        self.assertIn("others/scalable", re.search("Directories=(.*)", index)[1].split(","))
        self.assertIn("[others/scalable]", index)


if __name__ == "__main__":
    unittest.main()
