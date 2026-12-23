#!/usr/bin/env python3
"""Tests for the screens from power button to desktop. Plain Python, no Linux needed.

rsvg-convert is a stand-in that makes an empty picture of the right size, and the startup image is a small made-up one.
The real tools run in check_image.sh, inside the finished image.
"""
import hashlib
import importlib.machinery
import importlib.util
import os
import pathlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib
from unittest import mock

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
TOP = next(p for p in HERE.parents if (p / "build_files/boot").is_dir())
# Before the merge the looks are in the repository next to this folder
REPO = pathlib.Path(os.environ.get("KIZZ_REPO") or (TOP if (TOP / "build_files/build.sh").is_file() else TOP.parent / "kizzos"))
sys.path.insert(0, str(TOP / "build_files/boot"))
import initrd  # noqa: E402
import makeboot as mb  # noqa: E402

real_run, real_popen = subprocess.run, subprocess.Popen


def png(w, h, color=b"\0\0\0\0"):
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + part(b"IDAT", zlib.compress((b"\0" + color * w) * h, 1)) + part(b"IEND", b""))


class Kernel:
    """Unpacks a startup image the way Linux's init/initramfs.c does, following links and going on after a bad archive."""

    def __init__(self, data):
        self.files, self.folders, self.problem = {}, set(), None
        at = 0
        while at < len(data):
            if data[at:at + 1] == b"0" and at % 4 == 0:
                done = self.unpack(data[at:])
                if self.problem:
                    return
                at += done
            elif data[at:at + 1] == b"\0":
                at += 1
            else:
                box = zlib.decompressobj(31)
                try:
                    raw = box.decompress(data[at:])
                    if not box.eof:
                        raise zlib.error("cut off")
                except zlib.error as e:
                    self.problem = str(e)
                    return
                self.unpack(raw)
                if self.problem:
                    return
                at = len(data) - len(box.unused_data)

    def unpack(self, raw):
        at = 0
        while at < len(raw):
            if raw[at:at + 1] == b"\0":
                at += 1
                continue
            if raw[at:at + 1] != b"0" and at:
                return at
            if raw[at:at + 6] != b"070701":
                self.problem = "no cpio magic"
                return at
            f = [int(raw[at + 6 + 8 * i:at + 14 + 8 * i], 16) for i in range(13)]
            name = raw[at + 110:at + 109 + f[11]].decode()
            at += 110 + f[11]
            at += -at % 4
            content = raw[at:at + f[6]]
            at += f[6]
            at += -at % 4
            if name == "TRAILER!!!":
                while raw[at:at + 1] == b"\0":
                    at += 1
                if raw[at:at + 6] != b"070701":
                    return at
                continue
            parent = name.rpartition("/")[0]
            if stat.S_ISDIR(f[1]):
                self.folders.add(name)
            elif stat.S_ISREG(f[1]) and (not parent or parent in self.folders):  # without its folder a file is dropped
                self.files[name] = content
        return at


BASE = {
    "init": b"#!/bin/sh\n", "usr/bin/plymouthd": b"program", "usr/lib64/plymouth/two-step.so": b"two", "usr/lib64/plymouth/text.so": b"text",
    "usr/share/plymouth/plymouthd.defaults": b"[Daemon]\nTheme=bgrt\nShowDelay=0\n",
    "usr/share/plymouth/themes/bgrt/bgrt.plymouth": b"[Plymouth Theme]\n", "usr/share/plymouth/themes/text/text.plymouth": b"[Plymouth Theme]\n",
    "usr/share/plymouth/themes/spinner/watermark.png": png(8, 8), "etc/plymouth/plymouthd.conf": b"# old\n", "big": bytes(range(256)) * 400,
}
FOLDERS = {"/".join(n.split("/")[:i]) for n in BASE for i in range(1, n.count("/") + 1)}


def startup_image(files=BASE, folders=FOLDERS, early=True):
    pack = lambda raw: (lambda c: c.compress(raw) + c.flush())(zlib.compressobj(6, zlib.DEFLATED, 31))
    out = initrd.archive({"kernel/x86/microcode/AuthenticAMD.bin": b"amd!!"}, {"kernel", "kernel/x86", "kernel/x86/microcode"}) + b"\0" * 300 if early else b""
    return out + pack(initrd.archive(files, folders) + b"\0" * 512)


def fake_run(cmd, **kw):
    if cmd[0] == "rsvg-convert":
        ET.fromstring(kw["input"])  # it has to be sound XML
        for name in re.findall(rb"url\(#([\w-]+)\)", kw["input"]):
            assert b'id="' + name + b'"' in kw["input"], f"{name} is used but not drawn"
        value = lambda x: cmd[cmd.index(x) + 1]
        pathlib.Path(value("-o")).write_bytes(png(int(value("-w")), int(value("-h"))))
        return subprocess.CompletedProcess(cmd, 0)
    return real_run(cmd, **kw)


class Places(unittest.TestCase):
    """A folder that looks like the system does at that point of the build."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.share = self.root / "usr/share"
        source = REPO / "system_files/usr/share"
        for part in ("color-schemes", "plasma/look-and-feel"):
            shutil.copytree(source / part, self.share / part)
        real_run([sys.executable, "-B", str(REPO / "build_files/makeicons.py"), str(self.share / "icons/Kizz")], check=True, stdout=subprocess.DEVNULL)
        for name in ("Gummy", "Glass", "Aqua", "Goo"):
            shutil.copytree(self.share / "icons/Kizz", self.share / f"icons/Kizz{name}")
        self.put("usr/lib/os-release", b'NAME="kizzOS"\nID=fedora\nPRETTY_NAME="kizzOS 0.4"\nLOGO=fedora-logo-icon\n')
        for name, size in (("1920x1080.png", (1920, 1080)), ("2560x1440.png", (2560, 1440))):
            self.put(f"usr/share/{mb.WALL}/{name}", png(*size))
        self.put("usr/share/pixmaps/fedora-logo.png", png(279, 85, b"\1\2\3\4"))
        self.put("usr/share/pixmaps/system-logo-white.png", png(60, 60, b"\1\2\3\4"))
        self.put("usr/share/pixmaps/other-app.png", png(9, 9))
        self.put("usr/share/icons/hicolor/48x48/apps/fedora-logo-icon.png", png(48, 48, b"\1\2\3\4"))
        self.put("usr/share/icons/hicolor/48x48/apps/firefox.png", png(48, 48, b"\1\2\3\4"))
        self.put("usr/share/icons/hicolor/scalable/apps/start-here.svg", b"<svg/>")
        self.put("usr/lib/plasmalogin/defaults.conf", b"[Greeter]\n")
        self.put("etc/plymouth/plymouthd.conf", b"# Administrator customizations go in this file\n#[Daemon]\n#Theme=fade-in\n")
        for name in ("capslock.png", "keyboard.png", "keymap-render.png", "watermark.png"):
            self.put(f"usr/share/plymouth/themes/spinner/{name}", png(20, 20, b"\1\2\3\4"))
        self.image = self.put("usr/lib/modules/7.3.9-300.fc45.x86_64/initramfs.img", startup_image())
        for patch in (mock.patch.object(mb.subprocess, "run", fake_run),):
            patch.start()
            self.addCleanup(patch.stop)

    def put(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def all(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def go(self, part, works=True):
        with mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            self.assertEqual(mb.main([part, str(self.root)]), 0 if works else 1)

    def read(self, name):
        return (self.root / name).read_text(encoding="utf-8")


class Startup(Places):
    def test_the_old_image_stays_and_the_theme_arrives(self):
        before = self.image.read_bytes()
        self.go("startup")
        after = self.image.read_bytes()
        self.assertTrue(after.startswith(before))
        k = Kernel(after)
        self.assertIsNone(k.problem)
        theme = {n[len(initrd.THEME):]: c for n, c in k.files.items() if n.startswith(initrd.THEME)}
        for name in ("kizz.plymouth", "watermark.png", "entry.png", "bullet.png", "lock.png", "capslock.png", "throbber-0001.png", "throbber-0060.png"):
            self.assertIn(name, theme)
        self.assertEqual({p.name: p.read_bytes() for p in (self.share / "plymouth/themes/kizz").iterdir()}, theme, "shutdown shows the same")
        self.assertIn(b"\nTheme=kizz\n", k.files[initrd.CONF])
        # Everything Fedora's screen needs is untouched, so Plymouth can go back to it
        for name, content in BASE.items():
            if name != initrd.CONF:
                self.assertEqual(k.files[name], content)

    def test_a_damaged_addition_leaves_a_system_that_starts(self):
        before = self.image.read_bytes()
        self.go("startup")
        after = self.image.read_bytes()
        ours = len(after) - len(before)
        for cut in (1, 5, 20, ours // 2, ours - 1):
            k = Kernel(after[:len(before) + cut])
            self.assertIsNotNone(k.problem)
            self.assertEqual({n: k.files.get(n) for n in BASE if n != initrd.CONF}, {n: c for n, c in BASE.items() if n != initrd.CONF})
        broken = bytearray(after)
        broken[len(before) + ours // 2] ^= 255
        k = Kernel(bytes(broken))
        self.assertEqual(k.files["init"], BASE["init"])

    def test_always_the_same_bytes(self):
        clean = self.image.read_bytes()
        self.go("startup")
        first = self.image.read_bytes()
        self.image.write_bytes(clean)
        self.go("startup")
        self.assertEqual(self.image.read_bytes(), first)

    def refused(self):
        before = self.all()
        self.go("startup", works=False)
        self.assertEqual(self.all(), before, "nothing may change")

    def test_not_twice(self):
        self.go("startup")
        self.refused()

    def test_refuses_an_image_without_a_part_it_needs(self):
        for gone in ("usr/share/plymouth/themes/bgrt/bgrt.plymouth", "usr/lib64/plymouth/two-step.so", "usr/bin/plymouthd"):
            with self.subTest(gone):
                self.image.write_bytes(startup_image({n: c for n, c in BASE.items() if n != gone}))
                self.refused()

    def test_refuses_damaged_or_unknown_images(self):
        good = startup_image()
        for name, data in dict(cut=good[:-40], empty=b"", xz=b"\xfd7zXZ\0" + b"x" * 99, plain=initrd.archive(BASE, FOLDERS)).items():
            with self.subTest(name):
                self.image.write_bytes(data)
                self.refused()

    def test_refuses_two_kernels(self):
        self.put("usr/lib/modules/7.4.0/initramfs.img", startup_image())
        self.refused()

    def test_refuses_a_linked_folder(self):
        raw = bytearray(initrd.archive({**BASE, "etc2": b""}, FOLDERS))
        at = raw.index(b"etc/plymouth\0") - 110
        raw[at + 14:at + 22] = b"%08X" % (stat.S_IFLNK | 0o777)
        c = zlib.compressobj(6, zlib.DEFLATED, 31)
        self.image.write_bytes(c.compress(bytes(raw)) + c.flush())
        self.refused()

    def test_refuses_a_file_that_shares_its_content(self):
        raw = bytearray(initrd.archive(BASE, FOLDERS))
        at = raw.index(initrd.CONF.encode() + b"\0") - 110
        raw[at + 38:at + 46] = b"%08X" % 2
        c = zlib.compressobj(6, zlib.DEFLATED, 31)
        self.image.write_bytes(c.compress(bytes(raw)) + c.flush())
        self.refused()

    def test_only_theme_files_can_be_added(self):
        for name in ("init", "etc/passwd", initrd.THEME + "../../../../init"):
            with self.assertRaises(initrd.Refused):
                initrd.add(self.image, {name: b"x"})

    def test_a_failed_write_leaves_the_old_image(self):
        with mock.patch.object(initrd.os, "replace", side_effect=OSError("disk full")):
            self.refused()

    def test_works_without_microcode(self):
        self.image.write_bytes(startup_image(early=False))
        self.go("startup")
        self.assertIsNone(Kernel(self.image.read_bytes()).problem)

    @unittest.skipUnless(shutil.which("zstd"), "zstd isn't on this computer. check_image.sh covers it")
    def test_zstd(self):
        raw = initrd.archive(BASE, FOLDERS)
        packed = real_run(["zstd", "-q", "-15", "-c"], input=raw, stdout=subprocess.PIPE, check=True).stdout
        self.image.write_bytes(packed)
        self.go("startup")
        found, kind = initrd.contents(self.image)
        self.assertEqual((len(found), kind), (2, "zstd"))

    def test_settings_of_others_stay(self):
        self.put("etc/plymouth/plymouthd.conf", b"[Daemon]\nTheme=spinner\nDeviceTimeout=15\n")
        self.go("startup")
        self.assertEqual(self.read("etc/plymouth/plymouthd.conf"), "[Daemon]\nTheme=kizz\nDeviceTimeout=15\n")

    def test_theme_file(self):
        self.go("startup")
        text = self.read("usr/share/plymouth/themes/kizz/kizz.plymouth")
        self.assertRegex(text, r"BackgroundStartColor=0x[0-9a-f]{6}\n")
        self.assertIn("ModuleName=two-step", text)  # the only module that is surely in the startup image
        self.assertEqual(mb.SIZE % 2 + (2 * mb.RING + 12) % 2, 0, "odd sizes would shift the ring against the logo")

    def test_ring_goes_round_evenly(self):
        turns = [float(re.search(r"rotate\((\S+)", mb.ring((1, 2, 3), 360 * i / mb.FRAMES))[1]) for i in range(mb.FRAMES)]
        self.assertEqual(len(set(turns)), mb.FRAMES)
        self.assertAlmostEqual(turns[-1] + turns[1], 360, places=2)


class Loading(Places):
    def test_every_look_gets_its_own(self):
        self.go("splash")
        files = set()
        for look, (_, scheme, _) in mb.LOOKS.items():
            package = f"usr/share/plasma/look-and-feel/org.kizzos.{look}/contents"
            qml = self.read(f"{package}/splash/Splash.qml")
            files.add(re.sub(r"#[0-9a-f]{6}", "", qml))
            self.assertIn(f'color: "#{mb.backdrop(mb.accent(self.share, scheme))}"', qml)
            for source in re.findall(r'source: "(.*?)"', qml):
                mb.png_size(self.root / package / "splash" / source)
            self.assertEqual(mb.png_size(self.root / package / "previews/splash.png"), (600, 338))
            defaults = self.read(f"{package}/defaults")
            self.assertEqual(re.findall(r"\[ksplashrc\]\[KSplash\]\nTheme=(.*)", defaults), [f"org.kizzos.{look}"])
        self.assertEqual(len(files), 1, "one design for all")
        self.go("splash")  # a second time changes nothing and doesn't fail

    def test_the_rest_of_the_defaults_stays(self):
        old = {k: self.read(f"usr/share/plasma/look-and-feel/org.kizzos.{k}/contents/defaults") for k in mb.LOOKS}
        self.go("splash")
        cut = lambda t: re.sub(r"\n*\[ksplashrc\]\[KSplash\]\nTheme=.*\n", "", t).strip()
        for k, text in old.items():
            self.assertEqual(cut(self.read(f"usr/share/plasma/look-and-feel/org.kizzos.{k}/contents/defaults")), cut(text))

    def test_one_missing_look_leaves_all_as_they_were(self):
        (self.share / "color-schemes/KizzGoo.colors").unlink()
        before = self.all()
        self.go("splash", works=False)
        self.assertEqual(self.all(), before)

    def test_qml(self):
        text = (TOP / "build_files/boot/Splash.qml").read_text(encoding="utf-8")
        final = "left right top bottom baseline horizontalCenter verticalCenter".split()
        for name in re.findall(r"property\s+\w+\s+(\w+)", text):
            self.assertNotIn(name, final, "Qt doesn't allow this name")
        self.assertEqual(text.count("{"), text.count("}"))
        self.assertIn("property int stage", text)


class Pictures(Places):
    def test_lock_and_login(self):
        self.go("lock")
        self.go("login")
        for name in ("etc/xdg/kscreenlockerrc", "usr/lib/plasmalogin/plasmalogin.conf.d/50-kizzos.conf"):
            text = self.read(name)
            self.assertIn("[Greeter][Wallpaper][org.kde.image][General]\nImage=file:///usr/share/wallpapers/KizzFlow/\n", text)
        self.assertIn("WallpaperPluginId=org.kde.image", text)
        self.assertEqual(self.read("usr/lib/plasmalogin/defaults.conf"), "[Greeter]\n")

    def test_no_wallpaper_no_change(self):
        (self.share / mb.WALL / "1920x1080.png").write_bytes(b"")
        before = self.all()
        self.go("lock", works=False)
        self.go("login", works=False)
        self.assertEqual(self.all(), before)

    def test_other_settings_are_not_overwritten(self):
        self.put("etc/xdg/kscreenlockerrc", b"[Daemon]\nTimeout=9\n")
        self.go("lock", works=False)
        self.assertEqual(self.read("etc/xdg/kscreenlockerrc"), "[Daemon]\nTimeout=9\n")


class Names(Places):
    def test_about_page(self):
        release = self.read("usr/lib/os-release")
        self.go("names")
        about = self.read("etc/xdg/kcm-about-distrorc")
        self.assertIn("\nName=kizzOS\nVersion=0.4\n", about)
        self.assertNotIn("Fedora", about)
        logo = re.search(r"LogoPath=/(.*)", about)[1]
        ET.fromstring(self.read(logo))
        self.assertEqual(self.read("usr/lib/os-release"), release)

    def test_pictures_keep_their_size_and_others_are_left_alone(self):
        old = self.all()
        self.go("names")
        for name, size in {"pixmaps/fedora-logo.png": (279, 85), "pixmaps/system-logo-white.png": (60, 60), "icons/hicolor/48x48/apps/fedora-logo-icon.png": (48, 48)}.items():
            self.assertEqual(mb.png_size(self.share / name), size)
            self.assertNotEqual((self.share / name).read_bytes(), old[str(pathlib.Path("usr/share") / name)])
        for name in ("pixmaps/other-app.png", "icons/hicolor/48x48/apps/firefox.png"):
            self.assertEqual((self.share / name).read_bytes(), old[str(pathlib.Path("usr/share") / name)])

    def test_shared_files(self):
        # fedora-logos links equal files to each other, and one of them is Plymouth's watermark
        mark, logo = self.share / "plymouth/themes/spinner/watermark.png", self.share / "pixmaps/fedora-gdm-logo.png"
        os.link(mark, logo)
        before = mark.read_bytes()
        self.go("names")
        self.assertEqual(mark.read_bytes(), before)
        self.assertNotEqual(logo.read_bytes(), before)

    def test_before_the_name_step(self):
        self.put("usr/lib/os-release", b'NAME="Fedora Linux"\nPRETTY_NAME="Fedora Linux 45 (Kinoite)"\n')
        before = self.all()
        self.go("names", works=False)
        self.assertEqual(self.all(), before)


class Style(unittest.TestCase):
    """The additions to kizz-style: the lock screen's picture and the loading screen after an update."""

    def setUp(self):
        script = TOP / "system_files/usr/bin/kizz-style"
        if "def lock_screen" not in script.read_text(encoding="utf-8"):
            self.skipTest("kizz-style.patch isn't merged")
        loader = importlib.machinery.SourceFileLoader("kizz_style", str(script))
        self.ks = importlib.util.module_from_spec(importlib.util.spec_from_loader("kizz_style", loader))
        loader.exec_module(self.ks)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name)
        env = mock.patch.dict(os.environ, XDG_CONFIG_HOME=str(self.home), XDG_DATA_DIRS=str(REPO / "system_files/usr/share"), XDG_CONFIG_DIRS=str(self.home / "none"))
        env.start()
        self.addCleanup(env.stop)
        self.file = self.home / "kdedefaults/kscreenlockerrc"

    def test_each_look_has_its_picture(self):
        for look in self.ks.LOOKS.values():
            self.ks.lock_screen(look["package"])
            name = re.search(r"\nImage=file:///usr/share/wallpapers/(\w+)/\n", self.file.read_text(encoding="utf-8"))[1]
            self.assertTrue((REPO / "system_files/usr/share/wallpapers" / name / "metadata.json").is_file(), name)
        self.ks.lock_screen("org.kde.breeze.desktop")
        self.assertFalse(self.file.exists())

    def test_the_users_own_file_is_not_touched(self):
        own = self.home / "kscreenlockerrc"
        own.write_text("[Greeter][Wallpaper][org.kde.image][General]\nImage=file:///cat.jpg\n", encoding="utf-8")
        self.ks.lock_screen("org.kizzos.aqua")
        self.assertIn("cat.jpg", own.read_text(encoding="utf-8"))

    def test_an_update_brings_the_loading_screen(self):
        ks, calls = self.ks, []
        share = self.home / "share"
        shutil.copytree(REPO / "system_files/usr/share/plasma/look-and-feel", share / "plasma/look-and-feel")
        defaults = share / "plasma/look-and-feel/org.kizzos.aqua/contents/defaults"
        defaults.write_text(re.sub(r"(\[KSplash\]\nTheme=).*", r"\1org.kizzos.aqua", defaults.read_text(encoding="utf-8")), encoding="utf-8")
        saved = self.home / "kdedefaults/ksplashrc"
        saved.parent.mkdir()
        saved.write_text("[KSplash]\nTheme=org.kde.breeze.desktop\n", encoding="utf-8")
        with mock.patch.dict(os.environ, XDG_DATA_DIRS=str(share)), mock.patch.object(ks, "need", lambda cmd, *a: calls.append(cmd)), \
                mock.patch.object(ks, "current_look", lambda: "aqua"):
            ks.do_refresh()
        self.assertIn(["kwriteconfig6", "--file", str(saved), "--group", "KSplash", "--key", "Theme", "org.kizzos.aqua"], calls)
        self.assertIn("KizzAqua", self.file.read_text(encoding="utf-8"))

    def test_trouble_is_not_passed_on(self):
        (self.home / "kdedefaults").write_text("a file where the folder should be", encoding="utf-8")
        self.ks.lock_screen("org.kizzos.aqua")


class Files(unittest.TestCase):
    def test_line_ends(self):
        for path in (*TOP.glob("build_files/boot/*"), *HERE.glob("*.*")):
            if path.is_file():
                data = path.read_bytes()
                self.assertFalse(b"\r" in data or data.startswith(b"\xef\xbb\xbf"), path)


if __name__ == "__main__":
    unittest.main()
