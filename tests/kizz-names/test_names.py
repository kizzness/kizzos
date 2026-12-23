#!/usr/bin/env python3
"""The plain names and the files that belong to them. Runs anywhere with Python 3, on a pretend system folder.

With a folder of real .desktop files as argument, it also changes copies of those: test_names.py /usr/share/applications
"""
import contextlib, importlib.util, io, os, pathlib, re, shutil, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("names", ROOT / "build_files/names.py")
names = importlib.util.module_from_spec(spec)
spec.loader.exec_module(names)
REAL = pathlib.Path(sys.argv.pop(1)) if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else None

# Shaped like KDE's own files
DOLPHIN = """# comment
[Desktop Entry]
Name=Dolphin
Name[de]=Dolphin
Name[en_GB]=Dolphin
Name[ar]=دولفين
Exec=dolphin %u
GenericName=File Manager
GenericName[de]=Dateiverwaltung
GenericName[en_GB]=File Manager
Comment=Manage your files
Comment[de]=Dateien verwalten
Keywords=files;Explorer;
Keywords[de]=Dateien;Explorer

[Desktop Action new]
Name=New Window
Name[de]=Neues Fenster
Exec=dolphin --new-window
"""
SETTINGS = """[Desktop Entry]
Name=System Settings
Name[de]=Systemeinstellungen
Name[nl]=System Settings
Name[en_GB]=System Settings
GenericName=System Settings
GenericName[de]=Systemeinstellungen
Exec=systemsettings
"""


def entry(text):
    return names.values(names.split(text)[1])


class Text(unittest.TestCase):
    def test_brand(self):
        new = names.rename(DOLPHIN, "org.kde.dolphin")
        have = entry(new)
        self.assertEqual(have["Name"], {"": "Files", "de": "Dateiverwaltung"})  # Arabic falls back to English
        self.assertEqual(have["GenericName"], {"": "Files", "de": "Dateiverwaltung"})
        self.assertEqual(have["Comment"]["de"], "Dateien verwalten")
        for lang in ("", "de"):
            self.assertIn("Dolphin", names.words(have["Keywords"][lang]))
        self.assertEqual(names.words(have["Keywords"][""]).count("Explorer"), 1)
        self.assertTrue(new.startswith("# comment\n[Desktop Entry]\nName=Files\n"))
        self.assertIn("\n\n[Desktop Action new]\nName=New Window\nName[de]=Neues Fenster\nExec=dolphin --new-window\n", new)
        self.assertEqual(names.rename(new, "org.kde.dolphin"), new)  # twice changes nothing

    def test_translated(self):
        have = entry(names.rename(SETTINGS, "systemsettings"))
        self.assertEqual(have["Name"], {"": "Settings", "de": "Systemeinstellungen"})
        self.assertIn("System Settings", names.words(have["Keywords"][""]))

    def test_description(self):
        have = entry(names.rename("[Desktop Entry]\nName=KWrite\nComment=KDE Text Editor\nComment[en_GB]=x\nComment[de]=y\n", "org.kde.kwrite"))
        self.assertEqual(have["Comment"], {"": "Write and read plain text", "de": "y"})

    def test_renamed_upstream(self):
        have = entry(names.rename("[Desktop Entry]\nName=Porpoise\n", "org.kde.dolphin"))
        self.assertEqual(have["Name"], {"": "Files"})
        self.assertLessEqual({"Porpoise", "Dolphin"}, set(names.words(have["Keywords"][""])))

    def test_hide(self):
        text = "[Desktop Entry]\nName=Htop\nNoDisplay=false\nExec=htop\n\n[Desktop Action a]\nName=b\n"
        self.assertEqual(names.hide(text), text.replace("false", "true"))
        self.assertEqual(names.hide("[Desktop Entry]\nName=Htop\n\n"), "[Desktop Entry]\nName=Htop\nNoDisplay=true\n\n")

    def test_the_lists(self):
        self.assertFalse(set(names.APPS) & set(names.HIDE))
        self.assertLessEqual(names.TRANSLATED, set(names.APPS))
        self.assertLessEqual(set(names.SAME_AS.values()), set(names.APPS))
        shown = [app[0] for app in names.APPS.values()]
        ours = [re.search(r"^Name=(.*)", p.read_text(encoding="utf-8"), re.M)[1] for p in (ROOT / "system_files" / names.FOLDER).glob("*.desktop")]
        self.assertEqual(len(shown + ours), len(set(shown + ours)))
        for name, old, extra, about in names.APPS.values():
            self.assertNotRegex(name + old + extra + (about or ""), "[\u2014\n]")


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.apps = self.root / names.FOLDER
        self.apps.mkdir(parents=True)

    def run_names(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return names.run(self.root)

    def test_missing_and_strange_files(self):
        (self.apps / "org.kde.dolphin.desktop").write_bytes(DOLPHIN.encode())
        broken = {"org.kde.ark": b"\xff\xfe\0", "org.kde.kate": b"", "systemsettings": b"[Desktop Entry]\nExec=x\n",
                  "htop": b"[Desktop Entry]\nName=a\n[Desktop Entry]\nName=b\n"}
        for app, data in broken.items():
            (self.apps / f"{app}.desktop").write_bytes(data)
        problems = self.run_names()
        self.assertEqual(len(problems), len(names.APPS) + len(names.SAME_AS) + len(names.HIDE) - 1)
        for app, data in broken.items():
            self.assertEqual((self.apps / f"{app}.desktop").read_bytes(), data)
        self.assertEqual(sorted(p.name for p in self.apps.iterdir()), sorted(f"{a}.desktop" for a in [*broken, "org.kde.dolphin"]))

    def test_never_fails_the_build(self):
        done = subprocess.run([sys.executable, str(ROOT / "build_files/names.py"), str(self.root / "nothing")], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn("::warning::names: org.kde.dolphin.desktop isn't there", done.stdout)

    @unittest.skipUnless(REAL, "no folder of real files given")
    def test_real_files(self):
        for path in REAL.glob("*.desktop*"):
            shutil.copy(path, self.apps / re.sub(r"\.desktop.*", ".desktop", path.name))
        before = {p: p.read_text(encoding="utf-8") for p in self.apps.iterdir()}
        print("\n" + "\n".join(self.run_names()))
        after = {p: p.read_text(encoding="utf-8") for p in before}
        ours = set(names.APPS) | set(names.SAME_AS) | set(names.HIDE)
        for path, old in before.items():
            if path.stem not in ours:
                self.assertEqual(old, after[path], path.name)
                continue
            was, now = entry(old), entry(after[path])
            keep = [k for k in was if k not in ("Name", "GenericName", "Keywords", "Comment", "NoDisplay")]
            self.assertEqual([was[k] for k in keep], [now[k] for k in keep], path.name)
            self.assertEqual(names.split(old)[2], names.split(after[path])[2], path.name)
            print(f"{path.stem}: {now['Name']['']} | de: {now['Name'].get('de')} | {now.get('Keywords', {}).get('')}")
        self.run_names()
        self.assertEqual(after, {p: p.read_text(encoding="utf-8") for p in before})


class Files(unittest.TestCase):
    def test_every_file_is_clean(self):
        files = """build_files/names.py build_files/windows.sh tests/kizz-names/check_image.sh
            system_files/usr/libexec/kizzos-windows-program system_files/usr/share/kizzos/help/windows.html
            system_files/usr/share/mime/packages/kizzos-windows.xml system_files/etc/xdg/plasma-workspace/env/kizzos-app-list.sh
            system_files/usr/share/applications/org.kizzos.help.desktop
            system_files/usr/share/applications/org.kizzos.windows-program.desktop"""
        for path in files.split():
            data = (ROOT / path).read_bytes()
            self.assertNotIn(b"\r", data, path)
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), path)
            data.decode("utf-8")

    def test_help_page(self):
        page = (ROOT / "system_files/usr/share/kizzos/help/windows.html").read_text(encoding="utf-8")
        self.assertNotRegex(page, r"(?i)<script|<link|<iframe|<img|\son\w+=|https?:|url\(|@import|src=|\u2014|\u2013")
        self.assertIn("prefers-color-scheme", page)
        for target in re.findall(r'href="([^"]*)"', page):
            self.assertIn(f'id="{target[1:]}"', page)
        # Names in the page are the names in Start
        for name in re.findall(r'<b class="app">([^<]*)</b>', page):
            known = {app[0] for app in names.APPS.values()} | {
                "Control Center", "Task Manager", "Kizz Scan", "Kizz Audio", "Game Mode", "Brave", "Set up Roblox Studio",
                "Restart to BIOS", "Proton VPN", "Obsidian", "Help", "Backup"}
            self.assertIn(name, known)

    def test_app_list_script(self):
        text = (ROOT / "system_files/etc/xdg/plasma-workspace/env/kizzos-app-list.sh").read_text(encoding="utf-8")
        self.assertNotRegex(text, r"rm -[a-z]*r")


if __name__ == "__main__":
    unittest.main()
