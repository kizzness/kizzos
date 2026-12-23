#!/usr/bin/env python3
"""Tests kizz-style against a stand-in for Plasma that copies what the real 6.8 tools do to the settings files.
It can't show that the real desktop reacts; tests/check_image.sh runs the real tools on Fedora."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import pathlib
import sys
import tempfile
import types
import unittest

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent
if not (ROOT / "system_files").is_dir():
    ROOT = ROOT.parent  # after the merge: tests/kizz-styles/test_style.py
SHARE = ROOT / "system_files/usr/share"
loader = importlib.machinery.SourceFileLoader("kizz_style", str(ROOT / "system_files/usr/bin/kizz-style"))
ks = importlib.util.module_from_spec(importlib.util.spec_from_loader("kizz_style", loader))
loader.exec_module(ks)

FLOW, SCENE, IMAGE = ks.FLOW, ks.SCENE, ks.IMAGE
LAYOUT = ("[Containments][2][Applets][5]\nplugin=org.kde.plasma.icontasks\n[Containments][2][Applets][5][Configuration][General]\n"
          "iconSpacing=-1\nlaunchers=applications:my.app.desktop\n[Containments][2][Applets][6]\nplugin=org.kizzos.taskbarpop\n")
KEYS = "[kwin]\nWindow Close=Meta+Q,Alt+F4,Close Window\n"


class Killed(BaseException):
    pass


class FakePlasma:
    def __init__(self, base):
        self.home, self.etc = base / "config", base / "etc"
        self.home.mkdir()
        self.etc.mkdir()
        self.desks = {"1": self.desk(FLOW), "7": self.desk(FLOW)}
        self.calls, self.count = [], 0
        self.fail_at = self.kill_at = self.fail_from = None
        self.partial, self.answers = False, True
        self.broken, self.log = None, []  # broken: a scene that doesn't load

    @staticmethod
    def desk(plugin, **values):
        return dict(plugin=plugin, config={plugin: values})

    # Settings files, with the same oddities as KConfig
    def put(self, path, group, key, value, deleted=False):
        path.parent.mkdir(exist_ok=True)
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        head = f"[{group}]"
        if head not in lines:
            lines += [head]
        start = lines.index(head)
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
        body = [l for l in lines[start + 1:end] if l.partition("=")[0] not in (key, key + "[$d]")]
        if value is not None:
            body.append(f"{key}={value}")
        elif deleted:
            body.append(f"{key}[$d]")
        path.write_text("\n".join(lines[:start + 1] + body + lines[end:]) + "\n", encoding="utf-8")

    def user(self, file, group, key, value):
        self.put(self.home / file, group, key, value)

    def run(self, cmd, timeout=40):
        self.calls.append(cmd)
        if not (cmd[0] == "busctl" and cmd[-1] == ks.READ_DESKTOPS):
            self.count += 1
            if self.kill_at == self.count:
                raise Killed
            if self.fail_at == self.count:
                return 1, ""
        if self.fail_from and self.count >= self.fail_from:
            return 1, ""
        return getattr(self, "do_" + pathlib.PurePosixPath(cmd[0]).name.replace("-", "_"))(cmd[1:])

    def do_plasma_apply_lookandfeel(self, args):
        assert args[0] == "-a" and len(args) == 2, "only -a: --resetLayout would delete the taskbar"
        for (group, key), value in ks.parse(SHARE / "plasma/look-and-feel" / args[1] / "contents/defaults").items():
            file, _, group = group.partition("][")
            if file == "Wallpaper" or key.startswith("ButtonsOn") or (self.partial and file == "plasmarc"):
                continue
            self.put(self.home / "kdedefaults" / file, group, key, value)
            self.put(self.home / file, group, key, None)
        self.put(self.home / "ksplashrc", "KSplash", "Theme", None)
        self.put(self.home / "ksplashrc", "KSplash", "Engine", None)
        self.user("kdeglobals", "KDE", "LookAndFeelPackage", args[1])
        self.user("kdeglobals", "KDE", "AutomaticLookAndFeel", "false")
        return 0, ""

    def do_kwriteconfig6(self, args):
        value = lambda name: args[args.index(name) + 1]
        path = self.home / value("--file")  # an absolute path wins here, as it does in KConfig
        gone = args[-1] == "--delete"
        self.put(path, value("--group"), value("--key"), None if gone else args[-1], deleted=gone)
        return 0, ""

    def do_plasma_apply_colorscheme(self, args):
        self.user("kdeglobals", "General", "ColorScheme", args[0])
        return 0, ""

    def do_plasma_apply_desktoptheme(self, args):
        self.user("plasmarc", "Theme", "name", args[0])
        return 0, ""

    def do_plasma_apply_cursortheme(self, args):
        self.user("kcminputrc", "Mouse", "cursorTheme", args[0])
        return 0, ""

    def do_plasma_changeicons(self, args):
        self.user("kdeglobals", "Icons", "Theme", args[0])
        return 0, ""

    def do_journalctl(self, args):
        return 0, "\n".join(self.log)

    def do_busctl(self, args):
        if "evaluateScript" not in args:
            return 0, ""
        if not self.answers:
            return 1, ""
        script, text = args[-1], "ok"
        if script == ks.READ_DESKTOPS:
            rows = []
            for ident, d in self.desks.items():
                c = d["config"].get(d["plugin"], {})
                rows.append(dict(id=ident, plugin=d["plugin"], scene=c.get("Scene", ""), image=c.get("Image", ""), animate=str(c.get("Animate", True)).lower()))
            text = json.dumps(rows)
        else:
            jobs = json.loads(script.split("var jobs = ", 1)[1].split(", all = desktops();", 1)[0])
            for ident, job in jobs.items():
                d = self.desks[ident]
                d["plugin"] = job["plugin"]
                self.log = ["Error loading the wallpaper file:///main.qml: Cannot override FINAL property"] if job["scene"] and job["scene"] == self.broken else []
                if job["animate"] is None:
                    continue
                c = d["config"].setdefault(job["plugin"], {})
                if job["scene"]:
                    c["Scene"] = job["scene"]
                c["Animate"] = job["animate"]
        return 0, json.dumps(dict(type="s", data=[text]))


class Styles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name)
        self.p = FakePlasma(base)
        old = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        os.environ.update(XDG_CONFIG_HOME=str(self.p.home), XDG_CONFIG_DIRS=str(self.p.etc), XDG_STATE_HOME=str(base / "state"), XDG_DATA_DIRS=str(SHARE))
        real = ks.run
        self.addCleanup(lambda: setattr(ks, "run", real))
        ks.run = self.p.run
        ks.time = types.SimpleNamespace(time=lambda: 1000.5, sleep=lambda seconds: None)
        (self.p.etc / "kwinrc").write_bytes((ROOT / "system_files/etc/xdg/kwinrc").read_bytes())
        (self.p.etc / "kdeglobals").write_text("[KDE]\nLookAndFeelPackage=org.kizzos.desktop\nAnimationDurationFactor=0.5\n[General]\nColorScheme=KizzMix\n[Icons]\nTheme=Kizz\n", encoding="utf-8")
        self.p.do_plasma_apply_lookandfeel(["-a", "org.kizzos.desktop"])
        self.layout, self.keys = self.p.home / "plasma-org.kde.plasma.desktop-appletsrc", self.p.home / "kglobalshortcutsrc"
        self.layout.write_text(LAYOUT, encoding="utf-8")
        self.keys.write_text(KEYS, encoding="utf-8")

    def tearDown(self):
        self.assertEqual(self.layout.read_text(encoding="utf-8"), LAYOUT)
        self.assertEqual(self.keys.read_text(encoding="utf-8"), KEYS)
        for call in self.p.calls:
            self.assertNotIn("--resetLayout", call)
            self.assertNotIn("plasma-apply-wallpaperimage", call[0])
            self.assertFalse("evaluateScript" in call and "panels()" in call[-1])

    def go(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            got = ks.main(list(args))
        self.assertEqual(got, code, err.getvalue())
        return out.getvalue() + err.getvalue()

    def test_kwin_rereads_its_settings_before_the_icons(self):
        for command in (["set", "aqua"], ["undo"]):
            self.p.calls.clear()
            self.go(*command)
            said = [next((w for w in ("plasma-apply-lookandfeel", "notifyChange", "iconChanged") if w in call), "") for call in self.p.calls]
            self.assertEqual([w for w in said if w], ["plasma-apply-lookandfeel", "notifyChange"] + ["iconChanged"] * 6, command)

    def picture(self):
        """Everything a switch may change, as programs see it."""
        names = set(ks.REMEMBERED + (ks.PACKAGE, ks.BLUR, ks.MOTION, ks.SHADOWS, ks.CORNERS)) - {ks.DAY_NIGHT, ks.SPLASH}
        config = lambda d: d["config"].get(d["plugin"], {})
        return ({s: ks.effective(s) for s in names},
                {i: (d["plugin"], config(d).get("Scene", ""), config(d).get("Animate", True)) for i, d in self.p.desks.items()})

    def walls(self):
        return [(d["plugin"], d["config"].get(d["plugin"], {}).get("Scene", "")) for d in self.p.desks.values()]

    def test_every_look(self):
        for key, look in ks.LOOKS.items():
            self.go("set", key)
            info = json.loads(self.go("current", "--json"))
            self.assertEqual((info["current"], info["wallpaper"], info["unfinished"]), (key, "look", False))
            self.assertEqual(self.walls(), [look["wall"]] * 2)
            self.assertEqual(ks.effective(ks.BLUR), "true" if look["blur"] else "false")
            self.assertEqual(ks.effective(ks.CORNERS), "false" if look["square"] else None)
            if look["frame"]:
                self.assertEqual(ks.effective(ks.FRAME_THEME), "__aurorae__svg__" + look["frame"])

    def test_list_json(self):
        info = json.loads(self.go("list", "--json"))
        self.assertEqual([l["id"] for l in info["looks"]], ["mix", "bare", "current", "gummy", "glass", "aqua", "goo"])
        self.assertEqual([l["id"] for l in info["looks"] if l["current"]], ["mix"])
        self.assertEqual(set(info), {"current", "name", "effects", "wallpaper", "canUndo", "unfinished", "looks"})
        self.assertEqual(set(info["looks"][0]), {"id", "name", "note", "dark", "moves", "preview", "current"})

    def test_own_wallpaper_stays(self):
        self.p.desks["1"] = self.p.desk(IMAGE, Image="file:///home/me/cat.jpg")
        before = json.dumps(self.p.desks["1"])
        self.assertIn("Your own wallpaper stayed", self.go("set", "aqua"))
        self.assertEqual(self.walls()[1], (SCENE, "aqua"))
        self.assertEqual(json.loads(self.go("current", "--json"))["wallpaper"], "mixed")
        self.go("effects", "light")
        self.go("undo")
        self.assertEqual(json.dumps(self.p.desks["1"]), before)

    def test_picture_of_another_look_is_a_choice_too(self):
        self.go("set", "aqua")
        self.p.desks["1"]["config"][SCENE]["Scene"] = "goo"
        self.go("set", "bare")
        self.assertEqual(self.walls(), [(SCENE, "goo"), (SCENE, "bare")])

    def test_wallpaper_flag_replaces_and_undo_returns(self):
        self.p.desks["1"] = self.p.desk(IMAGE, Image="file:///cat.jpg")
        self.go("set", "goo", "--wallpaper")
        self.assertEqual(self.walls(), [(SCENE, "goo")] * 2)
        self.go("undo")
        self.assertEqual(self.p.desks["1"]["plugin"], IMAGE)
        self.assertEqual(self.p.desks["1"]["config"][IMAGE], dict(Image="file:///cat.jpg"))
        self.go("set", "bare")
        self.assertEqual(self.p.desks["1"]["plugin"], IMAGE)

    def test_never_picked_plasma_wallpaper_counts_as_ours(self):
        self.p.desks["1"] = self.p.desk(IMAGE)
        self.go("set", "gummy")
        self.assertEqual(self.walls()[0], (SCENE, "gummy"))

    def test_own_cursor_and_app_style_stay(self):
        self.p.user("kcminputrc", "Mouse", "cursorTheme", "MyCursor")
        self.p.user("kdeglobals", "KDE", "widgetStyle", "Fusion")
        self.p.user("ksplashrc", "KSplash", "Theme", "None")
        for key in ks.LOOKS:
            self.go("set", key)
            self.assertEqual((ks.effective(ks.CURSOR), ks.effective(ks.WIDGETS), ks.effective(ks.SPLASH)), ("MyCursor", "Fusion", "None"))

    def test_undo_brings_own_colors_back(self):
        self.p.user("kdeglobals", "General", "ColorScheme", "MyColors")
        self.p.user("kwinrc", "org.kde.kdecoration2", "theme", "__aurorae__svg__Mine")
        before = self.picture()
        self.go("set", "aqua")
        self.assertEqual(ks.effective(ks.COLORS), "KizzAqua")
        self.go("undo")
        self.assertEqual(self.picture(), before)
        self.go("undo")  # and forward again
        self.assertEqual(ks.effective(ks.COLORS), "KizzAqua")
        self.assertEqual(self.walls(), [(SCENE, "aqua")] * 2)

    def test_light_and_back(self):
        for key, look in ks.LOOKS.items():
            self.go("set", key)
            before = self.picture()
            self.go("effects", "light")
            self.assertEqual((ks.effective(ks.BLUR), ks.effective(ks.MOTION), ks.effective(ks.SHADOWS)), ("false", "0", "ShadowNone"))
            self.assertTrue(all(d["config"][d["plugin"]].get("Animate") is False for d in self.p.desks.values()))
            self.assertEqual(ks.effective(ks.COLORS), before[0][ks.COLORS])
            if look["frame"]:
                self.assertEqual(ks.effective(ks.FRAME_THEME), "__aurorae__svg__" + look["frame"] + "Light")
            self.go("effects", "full")
            self.assertEqual(self.picture(), before)

    def test_light_survives_a_switch(self):
        self.go("effects", "light")
        self.go("set", "goo")
        self.assertEqual(ks.effective(ks.FRAME_THEME), "__aurorae__svg__KizzGooLight")
        self.assertEqual(ks.effective(ks.BLUR), "false")
        self.go("effects", "full")
        self.assertTrue(all(d["config"][SCENE]["Animate"] for d in self.p.desks.values()))
        self.assertEqual((ks.effective(ks.BLUR), ks.effective(ks.MOTION)), ("true", "0.5"))

    def test_own_still_wallpaper_never_starts_moving(self):
        self.p.desks["1"]["config"][FLOW]["Animate"] = False
        for step in (("effects", "light"), ("effects", "full"), ("set", "aqua")):
            self.go(*step)
        self.assertIs(self.p.desks["1"]["config"][SCENE]["Animate"], False)
        self.assertIs(self.p.desks["7"]["config"][SCENE]["Animate"], True)

    def test_own_animation_speed_returns(self):
        self.p.user("kdeglobals", "KDE", "AnimationDurationFactor", "2")
        self.go("effects", "light")
        self.go("effects", "full")
        self.assertEqual(ks.users_own(ks.MOTION), "2")
        self.go("effects", "light")
        self.p.user("kdeglobals", "KDE", "AnimationDurationFactor", "1")  # changed while on Light
        self.go("effects", "full")
        self.assertEqual(ks.users_own(ks.MOTION), "1")

    def test_failure_at_every_step_goes_back(self):
        self.p.user("kdeglobals", "General", "ColorScheme", "MyColors")
        self.p.user("kcminputrc", "Mouse", "cursorTheme", "MyCursor")
        self.p.count = 0
        self.go("set", "aqua")
        steps = self.p.count
        self.go("undo")
        before, failures = self.picture(), 0
        for step in range(1, steps + 1):
            self.p.count, self.p.fail_at = 0, step
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                code = ks.main(["set", "aqua"])
            self.p.fail_at = None
            if code:
                failures += 1
                self.assertEqual(code, 1)
                self.assertIn("Your old look is back", err.getvalue())
            else:  # a step that has a second way, or a signal nobody needs
                self.go("undo")
            self.assertEqual(self.picture(), before, f"step {step}")
        self.assertGreaterEqual(failures, 3)

    def test_half_applied_theme_is_noticed(self):
        before, seen, real = self.picture(), [], self.p.run

        def run(cmd, timeout=40):
            if cmd[0] == "plasma-apply-lookandfeel":
                seen.append(cmd)
                self.p.partial = len(seen) == 1
            return real(cmd, timeout)
        ks.run = run
        self.assertIn("part of that look", self.go("set", "goo", code=1))
        self.assertEqual(self.picture(), before)

    def test_killed_at_every_step_then_undo(self):
        self.p.count = 0
        self.go("set", "goo")
        steps = self.p.count
        self.go("undo")
        before = self.picture()
        for step in range(1, steps + 1):
            self.p.count, self.p.kill_at = 0, step
            with self.assertRaises(Killed):
                ks.main(["set", "goo"])
            self.p.kill_at = None
            self.assertTrue(json.loads(self.go("current", "--json"))["unfinished"])
            self.go("undo")
            self.assertEqual(self.picture(), before, f"step {step}")

    def test_switching_on_after_being_killed_keeps_the_way_back(self):
        self.p.user("kdeglobals", "General", "ColorScheme", "MyColors")
        before = self.picture()
        self.p.count, self.p.kill_at = 0, 2
        with self.assertRaises(Killed):
            ks.main(["set", "goo"])
        self.p.kill_at = None
        self.go("set", "bare")
        self.go("undo")
        self.assertEqual(self.picture(), before)

    def test_going_back_fails_too(self):
        before = self.picture()
        self.p.count, self.p.fail_from = 0, 3
        self.assertIn("Use undo", self.go("set", "aqua", code=3))
        self.p.fail_from = None
        self.go("undo")
        self.assertEqual(self.picture(), before)

    def test_desktop_not_answering_changes_nothing(self):
        files = lambda: {f: f.read_bytes() for f in self.p.home.rglob("*") if f.is_file()}
        before, self.p.answers = files(), False
        self.go("set", "aqua", code=1)
        self.go("effects", "light", code=1)
        self.assertEqual(files(), before)
        self.assertEqual(json.loads(self.go("list", "--json"))["wallpaper"], "unknown")

    def test_wallpaper_that_does_not_load(self):
        self.go("set", "gummy")
        self.p.broken = "aqua"
        text = self.go("set", "aqua", code=1)
        self.assertIn("couldn't be loaded. Your old look is back", text)
        self.assertEqual(self.p.desks["1"]["config"][SCENE]["Scene"], "gummy")
        self.assertEqual(ks.effective(ks.COLORS), "KizzGummy")

    def test_nothing_to_undo(self):
        self.go("undo", code=1)

    def test_broken_notes_are_ignored(self):
        ks.state_path().parent.mkdir(parents=True)
        for text in ("", "[]", "{\"effects\": 3}", "nonsense"):
            ks.state_path().write_text(text, encoding="utf-8")
            self.assertEqual(json.loads(self.go("current", "--json"))["effects"], "full")

    def test_theme_from_elsewhere(self):
        self.p.user("kdeglobals", "KDE", "LookAndFeelPackage", "org.example.other")
        info = json.loads(self.go("current", "--json"))
        self.assertEqual((info["current"], info["name"]), (None, "Another theme"))

    # The window frame reaching people who already run kizzOS

    def older_version(self):
        for key, value in (("library", "org.kde.breeze"), ("theme", "Breeze")):
            self.p.put(self.p.home / "kdedefaults/kwinrc", "org.kde.kdecoration2", key, value)

    def test_update_brings_the_round_buttons(self):
        self.older_version()
        self.p.user("kdeglobals", "General", "ColorScheme", "MyColors")
        self.p.desks["1"] = self.p.desk(IMAGE, Image="file:///cat.jpg")
        rest = lambda: {f: f.read_bytes() for f in self.p.home.rglob("*") if f.is_file() and f.name not in ("kwinrc", "kscreenlockerrc")}
        before = rest()
        self.go("refresh")
        self.assertEqual((ks.effective(ks.FRAME_LIBRARY), ks.effective(ks.FRAME_THEME)), (ks.AURORAE, "__aurorae__svg__KizzMix"))
        self.assertEqual(rest(), before)
        self.assertEqual(self.p.desks["1"]["config"][IMAGE], dict(Image="file:///cat.jpg"))
        calls = len(self.p.calls)
        self.go("refresh")
        self.assertEqual(len(self.p.calls), calls, "the second time there is nothing to do")

    def test_update_respects_an_own_frame(self):
        self.older_version()
        self.p.user("kwinrc", "org.kde.kdecoration2", "library", "org.kde.oxygen")
        self.assertIn("so it stays", self.go("refresh"))
        self.assertEqual(ks.effective(ks.FRAME_LIBRARY), "org.kde.oxygen")

    def test_update_while_on_light(self):
        self.older_version()
        self.go("effects", "light")
        self.go("refresh")
        self.assertEqual(ks.effective(ks.FRAME_THEME), "__aurorae__svg__KizzMixLight")
        self.go("effects", "full")
        self.assertEqual(ks.effective(ks.FRAME_THEME), "__aurorae__svg__KizzMix")


if __name__ == "__main__":
    unittest.main()
