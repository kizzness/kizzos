#!/usr/bin/env python3
"""The Windows program helper. Runs anywhere with Python 3. The programs are tiny fakes made here."""
import importlib.machinery, importlib.util, io, os, pathlib, random, re, shutil, struct, subprocess, sys, tempfile, unittest
import xml.etree.ElementTree as ET
from unittest import mock

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL = ROOT / "system_files/usr/libexec/kizzos-windows-program"
ENTRY = ROOT / "system_files/usr/share/applications/org.kizzos.windows-program.desktop"
loader = importlib.machinery.SourceFileLoader("helper", str(TOOL))
helper = importlib.util.module_from_spec(importlib.util.spec_from_loader("helper", loader))
loader.exec_module(helper)


def version_info(product):
    def record(name, value):
        head = name.encode("utf-16-le") + b"\0\0"
        head += b"\0" * (-(6 + len(head)) % 4)
        body = value.encode("utf-16-le") + b"\0\0"
        data = struct.pack("<3H", 6 + len(head) + len(body), len(body) // 2, 1) + head + body
        return data + b"\0" * (-len(data) % 4)
    return b"\0" * 40 + record("CompanyName", "Somebody") + record("ProductName", product) + record("ProductVersion", "1.0")


def program(product="Test", wide=True, resources=None, kind=16):
    """The smallest thing with a version resource: one section, three folders, one entry."""
    info = version_info(product)
    start, at = 0x1000, 0x200
    if resources is None:
        folder = struct.pack("<IIHHHH", 0, 0, 0, 0, 0, 1)
        resources = (folder + struct.pack("<II", kind, 0x80000018) + folder + struct.pack("<II", 1, 0x80000030)
                     + folder + struct.pack("<II", 1033, 0x48) + struct.pack("<4I", start + 0x58, len(info), 0, 0) + info)
    size = 240 if wide else 224
    header = bytearray(size)
    struct.pack_into("<H", header, 0, 0x20B if wide else 0x10B)
    table = 112 if wide else 96
    struct.pack_into("<I", header, table - 4, 16)
    struct.pack_into("<II", header, table + 16, start, len(resources))
    data = b"MZ" + b"\0" * 58 + struct.pack("<I", 64)
    data += struct.pack("<4sHHIIIHH", b"PE\0\0", 0x8664, 1, 0, 0, 0, size, 2) + header
    data += b".rsrc\0\0\0" + struct.pack("<4I", len(resources), start, len(resources), at) + b"\0" * 16
    return data.ljust(at, b"\0") + resources


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def file(self, name, data=b""):
        path = self.dir / name
        path.write_bytes(data)
        return str(path)


class Reading(Base):
    def product(self, data):
        return helper.product_name(self.file("x.exe", data))

    def in_memory(self, data):
        try:
            return helper.find_product(io.BytesIO(data))
        except helper.ODD:
            return ""

    def test_finds_the_name(self):
        for wide in (True, False):
            self.assertEqual(self.product(program("Roblox Studio", wide)), "Roblox Studio")
        for name in ("A", "Ab", "Abc", "Zähler 日本"):
            self.assertEqual(self.product(program(name)), name)

    def test_nothing_to_find(self):
        for data in (b"", b"M", b"MZ", b"hello", b"\x7fELF" + b"\0" * 100, program("X", kind=3), program("")):
            self.assertEqual(self.product(data), "")
        self.assertEqual(helper.product_name(str(self.dir)), "")
        self.assertEqual(helper.product_name(str(self.dir / "gone.exe")), "")

    def test_every_cut_and_many_broken_bytes(self):
        good = program("Some Program")
        for end in range(len(good)):
            self.in_memory(good[:end])  # must not raise
        dice = random.Random(1)
        for _ in range(3000):
            bad = bytearray(good)
            for _ in range(dice.randint(1, 6)):
                bad[dice.randrange(len(bad))] = dice.choice((0, 1, 127, 128, 255, dice.randrange(256)))
            self.assertLessEqual(len(self.in_memory(bytes(bad))), 60)

    def test_folders_that_point_at_themselves(self):
        loop = struct.pack("<IIHHHH", 0, 0, 0, 0, 0, 1) + struct.pack("<II", 16, 0x80000000)
        self.assertEqual(self.product(program(resources=loop + b"\0" * 64)), "")

    def test_reads_only_small_pieces(self):
        path = self.file("big.exe", program("Big") + b"\0" * 5_000_000)
        read = []
        real = helper.piece
        with mock.patch.object(helper, "piece", lambda f, at, size: read.append(size) or real(f, at, size)):
            self.assertEqual(helper.product_name(path), "Big")
        self.assertLess(sum(read), 10_000)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs Linux")
    def test_a_pipe_does_not_hang(self):
        os.mkfifo(self.dir / "pipe.exe")
        self.assertEqual(helper.product_name(str(self.dir / "pipe.exe")), "")

    def test_text_from_strangers(self):
        nasty = 'A<b>x</b>&amp;\\n"\u202egpj\x00\x1b[31m\r\n' + "y" * 300
        shown = helper.clean(nasty)
        self.assertNotRegex(shown, r'[<>&\\"\x00-\x1f\u202e]')
        self.assertLessEqual(len(shown), 60)
        self.assertEqual(self.product(program("<img src=/etc/passwd>")), "img src=/etc/passwd")


class Recognizing(Base):
    def test_file_names(self):
        for name, want in {
            "RobloxStudioInstaller.exe": "Roblox Studio", "RobloxPlayerInstaller.exe": "Roblox",
            "RobloxPlayerLauncher (1).exe": "Roblox", "SteamSetup.exe": "Steam", "steam - Copy.exe": "Steam",
            "DiscordSetup.exe": "Discord", "ChromeSetup.exe": "Google Chrome", "GoogleChromeStandaloneEnterprise64.msi": "Google Chrome",
            "Firefox Setup 132.0.exe": "Firefox", "SpotifySetup.exe": "Spotify", "OBS-Studio-30.2.3-Windows-Installer.exe": "OBS Studio",
            "vlc-3.0.21-win64.exe": "VLC", "7z2409-x64.exe": "7-Zip", "winrar-x64-701.exe": "WinRAR",
            "EpicInstaller-17.2.0.msi": "Epic Games", "MinecraftInstaller.exe": "Minecraft", "blender-4.2.3-windows-x64.msi": "Blender",
            "Obsidian-1.7.7.exe": "Obsidian", "VSCodeUserSetup-x64-1.95.3.exe": "Visual Studio Code", "Claude Setup.exe": "Claude",
            "WhatsAppSetup.exe": "WhatsApp", "CapCut_7376_capcutpc_0_creatortool.exe": "CapCut", "MedalSetup.exe": "Medal",
            "npp.8.7.1.Installer.x64.exe": "Notepad++", "tsetup-x64.5.7.exe": "Telegram", "OfficeSetup.exe": "Microsoft Office",
        }.items():
            app, _ = helper.recognize(name, "")
            self.assertEqual(app and app[0], want, name)

    def test_product_names(self):
        for product, want in {"Roblox Studio": "Roblox Studio", "Roblox": "Roblox", "Visual Studio Code": "Visual Studio Code",
                              "Notepad++": "Notepad++", "Google Chrome": "Google Chrome",
                              "Microsoft Visual C++ 2015-2022 Redistributable (x64) - 14.40": "this"}.items():
            app, _ = helper.recognize("setup.exe", product)
            self.assertEqual(app and app[0], want, product)

    def test_not_too_eager(self):
        for name in ("MinecraftDungeons.exe", "SteamWorldDig.exe", "Discordia.exe", "Edgecam.exe", "setup.exe", "123.exe", ".exe", ""):
            self.assertIsNone(helper.recognize(name, "")[0], name)

    def test_search_words(self):
        self.assertEqual(helper.recognize("SuperTuxKart-1.4-installer-x86_64.exe", "")[1], "SuperTuxKart")
        self.assertEqual(helper.recognize("x.exe", "Paint.NET")[1], "Paint NET")
        self.assertEqual(helper.recognize("setup.exe", "")[1], "")
        self.assertEqual(helper.recognize("--mode=evil.exe", "")[1], "mode evil")
        self.assertFalse(helper.recognize("--- -x.exe", "")[1].startswith("-"))
        # Tools that wrap other programs leave their own name
        self.assertEqual(helper.recognize("CoolGame.exe", "7-Zip"), (None, "CoolGame"))

    def test_the_list_itself(self):
        seen = {}
        for name, kind, target, sentence, aliases in helper.KNOWN:
            self.assertIn(kind, ("store", "web", "studio", "have"))
            self.assertEqual(sentence, helper.clean(sentence, 200))  # no formatting signs
            self.assertNotIn("\u2014", sentence)
            if kind == "store":
                self.assertRegex(target, r"^[\w-]+(\.[\w-]+){2,}$")
            if kind == "web":
                self.assertRegex(target, r"^https://[\w.]+$")
            for alias in aliases.split():
                self.assertNotIn(alias, seen, f"{name} and {seen.get(alias)}")
                seen[alias] = name


class Windows(Base):
    """What is shown and what is started."""
    def click(self, name, *buttons, data=b"", bottles=False):
        self.shown, self.started = [], []
        answers = iter(buttons)

        def run(command, **_):
            if command[0] == "flatpak":
                self.assertEqual(command, ["flatpak", "info", helper.BOTTLES])
                return mock.Mock(returncode=0 if bottles else 1)
            self.assertEqual(command[:3], ["kdialog", "--title", "Windows program"])
            self.shown.append(command[3:])
            return mock.Mock(returncode=next(answers))
        with mock.patch.object(helper.subprocess, "run", run), \
             mock.patch.object(helper.subprocess, "Popen", lambda command, **_: self.started.append(list(command))), \
             mock.patch.object(sys, "argv", ["x", self.file(name, data)]):
            helper.main()
        self.assertRaises(StopIteration, next, answers)  # every answer was asked for
        for command in self.started:  # never the file
            self.assertFalse([part for part in command if str(self.dir) in part])

    def test_known(self):
        self.click("SteamSetup.exe", 0)
        self.assertEqual(self.started, [["xdg-open", "appstream://com.valvesoftware.Steam"]])
        self.assertIn("SteamSetup.exe is a Windows program", self.shown[0][1])
        self.click("RobloxStudioInstaller.exe", 0)
        self.assertEqual(self.started, [["konsole", "-e", "/usr/bin/kizz-studio"]])
        self.click("Claude Setup.exe", 0)
        self.assertEqual(self.started, [["xdg-open", "https://claude.ai"]])

    def test_closing_starts_nothing(self):
        for code in (2, -15, 255):
            self.click("SteamSetup.exe", code)
            self.assertEqual(self.started, [])
        self.click("winrar-x64-701.exe", 0)
        self.assertEqual((self.shown[0][0], self.started), ("--msgbox", []))

    def test_unknown_is_searched(self):
        self.click("setup.exe", 0, data=program("Paint.NET"))
        self.assertEqual(self.started, [["plasma-discover", "--search", "Paint NET"]])
        self.click("setup.exe", 0)
        self.assertEqual(self.started, [["plasma-discover"]])

    def test_bottles_only_after_two_clicks(self):
        self.click("game.exe", 1, 1)
        self.assertEqual(self.started, [])
        self.assertIn("may not work", self.shown[1][1])
        self.click("game.exe", 1, 0)
        self.assertEqual(self.started, [["xdg-open", "appstream://com.usebottles.bottles"]])
        self.click("game.exe", 1, 0, bottles=True)
        self.assertEqual(self.started, [["flatpak", "run", "com.usebottles.bottles"]])

    def test_parts_and_no_file(self):
        self.click("d3d9.dll", 0)
        self.assertIn("part of a Windows program", self.shown[0][1])
        with mock.patch.object(helper, "dialog") as dialog, mock.patch.object(sys, "argv", ["x"]):
            helper.main()
        dialog.assert_called_once()

    def test_without_kdialog(self):
        with mock.patch.object(helper.subprocess, "run", side_effect=FileNotFoundError("kdialog")), \
             mock.patch.object(helper.subprocess, "Popen") as popen, mock.patch.object(sys, "argv", ["x", "a.exe"]), \
             mock.patch.object(sys, "stderr"):
            helper.main()
        popen.assert_not_called()


def bash():
    return shutil.which("bash") if os.name != "nt" else next(
        (b for b in (r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")) if b and os.path.exists(b)), None)


class Defaults(Base):
    LIST = "etc/xdg/mimeapps.list"

    def setUp(self):
        super().setUp()
        for part in ("usr/share/applications/org.kizzos.windows-program.desktop", "usr/libexec/kizzos-windows-program"):
            (self.dir / part).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / "system_files" / part, self.dir / part)
        (self.dir / self.LIST).parent.mkdir(parents=True)

    def script(self):
        subprocess.run([bash(), str(ROOT / "build_files/windows.sh"), self.dir.as_posix()], check=True)
        return (self.dir / self.LIST).read_bytes().decode()

    def kinds(self):
        return re.search(r"^MimeType=(.*);$", ENTRY.read_text(encoding="utf-8"), re.M)[1].split(";")

    def test_added_to_the_browser_list(self):
        browser = "[Default Applications]\n" + "".join(f"{k}=brave-origin.desktop\n" for k in ("text/html", "x-scheme-handler/https"))
        (self.dir / self.LIST).write_bytes((browser + "\n[Added Associations]\ntext/html=a.desktop\n").encode())
        text = self.script()
        for kind in self.kinds():
            self.assertEqual(text.count(f"\n{kind}=org.kizzos.windows-program.desktop\n"), 1)
        self.assertIn("\ntext/html=brave-origin.desktop\nx-scheme-handler/https=brave-origin.desktop\n", text)
        self.assertLess(text.index("application/x-msi="), text.index("[Added Associations]"))
        self.assertEqual(self.script(), text)  # twice changes nothing

    def test_someone_elses_choice_stays(self):
        (self.dir / self.LIST).write_bytes(b"[Default Applications]\napplication/x-msi=other.desktop\n")
        self.assertEqual(self.script().count("application/x-msi="), 1)

    def test_no_list_yet(self):
        self.assertTrue(self.script().startswith("[Default Applications]\napplication/x-kizzos-windows-program="))

    def test_our_file_type(self):
        space = "{http://www.freedesktop.org/standards/shared-mime-info}"
        kind = ET.parse(ROOT / "system_files/usr/share/mime/packages/kizzos-windows.xml").getroot().find(space + "mime-type")
        self.assertEqual(kind.get("type"), self.kinds()[0])
        self.assertGreater(int(kind.find(space + "magic").get("priority")), 90)
        self.assertEqual((kind.find(space + "glob").get("pattern"), kind.find(space + "glob").get("weight")), ("*.exe", "100"))


if __name__ == "__main__":
    unittest.main()
