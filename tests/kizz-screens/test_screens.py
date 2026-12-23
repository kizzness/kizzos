#!/usr/bin/env python3
"""Tests for our lock and sign-in screens: how they are put in, and that KDE's comes up if ours fails. No Linux needed.

What they look like is tested by tst_screens.qml inside the finished image, real passwords by drive.py in the test machine."""
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
TOP = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOP / "build_files/screens"))
import makescreens as ms  # noqa: E402

BASH = next((b for b in ("C:/Program Files/Git/bin/bash.exe",) if pathlib.Path(b).is_file()), "bash")
GREETER = """#!/usr/bin/env bash
if [ -n "$QML_IMPORT_PATH" ]; then echo "started ours" >> "$LOG"; {ours}
else echo "started stock" >> "$LOG"; fi
"""


class Install(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.root = pathlib.Path(box.name)
        for name, uses in dict(LockScreenUi=1, MainBlock=1, NoPasswordUnlock=1, LockOsd=0, config=0).items():
            self.put(f"{ms.LOCK}/{name}.qml", "import QtQuick\n" + ms.IMPORT * uses + "Item {}\n")
        self.put(f"{ms.LOCK}/LockScreen.qml", "import QtQuick\nItem {\n" + ms.FACE + "}\n")
        self.put(f"{ms.LOCK}/MediaControls.qml", "Item {\n" + ms.MEDIA + "}\n")
        self.put(f"{ms.LOCK}/qmldir", "singleton PasswordSync 1.0 PasswordSync.qml\n")
        self.put(ms.UNIT, "[Service]\nExecStart=/usr/libexec/plasma-login-greeter\n")
        self.put("usr/libexec/plasma-login-greeter", "x")
        (self.root / "usr/libexec/plasma-login-greeter").chmod(0o755)
        self.version = "6.8.4"
        fake = lambda *a, **k: subprocess.CompletedProcess(a, 0, self.version, "")
        patch = mock.patch.object(ms.subprocess, "run", side_effect=fake)
        patch.start()
        self.addCleanup(patch.stop)

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def refused(self, part):
        before = self.files()
        self.assertEqual(ms.main([part, str(self.root)]), 1)
        self.assertEqual(self.files(), before)

    def test_lock(self):
        before = self.files()
        self.assertEqual(ms.main(["lock", str(self.root)]), 0)
        files = self.files()
        for name in ("LockScreenUi", "MainBlock", "NoPasswordUnlock"):
            self.assertEqual(files[f"{ms.LOCK}/kizz/{name}.qml"], b"import QtQuick\nItem {}\n")
        self.assertIn(b"instantiator.count === 0 ? 0 : Kirigami", files[f"{ms.LOCK}/kizz/MediaControls.qml"])
        self.assertIn(b'source: "kizz/LockScreenUi.qml"', files[f"{ms.LOCK}/LockScreen.qml"])
        # Everything else of KDE's is untouched, because it's what comes up if ours fails
        self.assertEqual([f for f in before if files[f] != before[f]], [f"{ms.LOCK}/LockScreen.qml"])
        self.assertEqual(sum("/kizz/" in f for f in files), 9 + 6)
        self.assertNotIn(f"{ms.LOCK}/kizz/config.qml", files)
        self.refused("lock")  # a second time

    def test_signin(self):
        self.assertEqual(ms.main(["signin", str(self.root)]), 0)
        files = self.files()
        self.assertEqual(files[ms.UNIT + ".d/50-kizzos.conf"], b"[Service]\nExecStart=\nExecStart=/usr/libexec/kizzos-signin\n")
        self.assertIn("usr/share/kizzos/signin/org/kde/breeze/components/qmldir", files)
        self.assertEqual(files[ms.UNIT], b"[Service]\nExecStart=/usr/libexec/plasma-login-greeter\n")

    def test_kde_changed(self):
        self.version = "6.9.0"
        self.refused("lock"); self.refused("signin")
        self.version = "6.8.5"
        self.put(f"{ms.LOCK}/LockOsd.qml", ms.IMPORT)
        self.refused("lock")
        self.put(f"{ms.LOCK}/LockOsd.qml", "")
        self.put(f"{ms.LOCK}/MainBlock.qml", "import org.kde.breeze.components as B\n")
        self.refused("lock")
        self.put(f"{ms.LOCK}/MainBlock.qml", ms.IMPORT)
        self.put(f"{ms.LOCK}/LockScreen.qml", "Item { LockScreenUi {} }\n")
        self.refused("lock")
        self.put(ms.UNIT, "[Service]\nExecStart=/usr/bin/other\n")
        self.refused("signin")

    def test_files(self):
        """What KDE's two screens use has to be there under the same name."""
        text = (ms.QML / "SessionManagementScreen.qml").read_text(encoding="utf-8")
        for name in ("notificationMessage", "actionItems", "actionItemsVisible", "userListModel", "userListCurrentIndex", "userListCurrentItem",
                     "showUserList", "userList", "fontSize", "authenticationTypeItem"):
            self.assertRegex(text, rf"(?m)^    property \w+ {name}:")
        self.assertIn("signal userSelected()", text)
        self.assertIn("function playHighlightAnimation()", text)
        self.assertIn("kizzos-screens: ready", text)
        for path in ms.QML.glob("*.qml"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("SPDX-License-Identifier", text)
            bare = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|/[^/\n]+/g?', "", text, flags=re.S)
            for a, b in ("{}", "()", "[]"):
                self.assertEqual(bare.count(a), bare.count(b), f"{path.name}: {a}{b}")


class Fallback(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.dir = pathlib.Path(box.name)
        self.module = self.dir / "ours/org/kde/breeze/components"
        self.module.mkdir(parents=True)
        (self.module / "qmldir").write_text("module x\n")

    def go(self, ours, wait=20):
        greeter, log = self.dir / "greeter", self.dir / "log"
        greeter.write_text(GREETER.replace("{ours}", ours), encoding="utf-8", newline="\n")
        greeter.chmod(0o755)
        log.write_text("")
        env = dict(os.environ, KIZZ_GREETER=greeter.as_posix(), KIZZ_SCREENS=(self.dir / "ours").as_posix(), LOG=log.as_posix(),
                   KIZZ_STATE=(self.dir / "state").as_posix(), KIZZ_WAIT=str(wait))
        env.pop("QML_IMPORT_PATH", None)
        begin = time.time()
        out = subprocess.run([BASH, (TOP / "build_files/screens/kizzos-signin").as_posix()], env=env, capture_output=True, text=True, timeout=60)
        self.took = time.time() - begin
        self.code, self.said = out.returncode, out.stdout + out.stderr
        return log.read_text().replace("started ", "").split()

    READY = 'echo "qml: kizzos-screens: ready" >&2; '

    def test_works(self):
        self.assertEqual(self.go(self.READY + "sleep 1; echo later; exit 0"), ["ours"])
        self.assertIn("later", self.said)
        self.assertEqual(self.code, 0)
        self.assertFalse((self.dir / "state").exists())

    def test_slow_after_ready(self):
        self.assertEqual(self.go(self.READY + "sleep 4; exit 0", wait=2), ["ours"])

    def test_mistake(self):
        error = 'echo "qrc:/qt/qml/org/kde/plasma/login/Main.qml:126:26: Type Login unavailable" >&2; exec sleep 30'
        self.assertEqual(self.go(error), ["ours", "stock"])
        self.assertLess(self.took, 15)
        self.assertEqual(self.go(error), ["ours", "stock"])
        self.assertEqual(self.go(error), ["stock"])  # not again with the same files
        (self.module / "qmldir").write_text("module y\n")
        self.assertEqual(self.go(self.READY + "exit 0"), ["ours"])  # an update brought others

    def test_never_ready(self):
        self.assertEqual(self.go("exec sleep 30", wait=2), ["ours", "stock"])
        self.assertLess(self.took, 15)

    def test_crash(self):
        self.assertEqual(self.go("exit 1"), ["ours", "stock"])
        self.assertEqual(self.go(self.READY + "kill -SEGV $$"), ["ours", "stock"])

    def test_ready_forgets_one_failure(self):
        self.go("exit 1")
        self.assertEqual(self.go(self.READY + "exit 0"), ["ours"])
        self.go("exit 1")
        self.assertEqual(self.go(self.READY + "exit 0"), ["ours"])

    def test_ended_from_outside(self):
        """After signing in, KDE ends the program. That is no failure, and nothing may come up again."""
        self.assertEqual(self.go(self.READY + "kill -TERM $$"), ["ours"])
        self.assertEqual(self.go(self.READY + "exit 1"), ["ours"])  # the screen's own server went first

    def test_ours_missing(self):
        (self.module / "qmldir").unlink()
        self.assertEqual(self.go("exit 0"), ["stock"])


if __name__ == "__main__":
    unittest.main()
