#!/usr/bin/env python3
"""Tests the comparison, the helper and the order of the stages, with a pretend laptop instead of a virtual machine"""
import argparse, contextlib, copy, io, json, pathlib, re, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import compare, guest, upgrade

OLD, NEW = "sha256:" + "a" * 64, "sha256:" + "b" * 64
VERSIONS = json.loads((upgrade.HERE / "versions.json").read_text(encoding="utf-8"))
PINS = ["applications:org.kde.dolphin.desktop", "preferred://browser", "applications:org.kde.plasma-systemmonitor.desktop",
        "applications:systemsettings.desktop"]
BAR = ["kickoff", "icontasks", "marginsseparator", "systemtray", "digitalclock", "showdesktop"]


class Laptop:
    """Answers the commands of upgrade.py. 'fault' names what goes wrong"""

    def __init__(self, fault="", route="released"):
        self.route, self.bar, self.frame, self.kept, self.account = route, None, "Breeze", False, "tester 1000 wheel"
        self.fault, self.time, self.boot, self.pid, self.login_time = fault, 0, 1, 0, 0
        self.booted, self.staged, self.back, self.tag, self.user, self.started = OLD, None, None, OLD, False, 0
        self.look, self.theme, self.colours, self.note, self.keys, self.number = None, "default", "KizzMix", None, {}, 0
        self.shots, self.desktop, self.deadline = [], {"panels": [], "desktops": []}, 10 ** 6
        self.updated, self.broken, self.tries, self.kept_mode, self.editor = False, False, 0, None, None
        self.fresh()

    def now(self):
        return self.time

    def sleep(self, seconds):
        self.time += seconds

    def nudge(self):
        pass

    def shot(self, label):
        self.shots.append(label)

    def offer(self):
        self.tag = OLD if self.fault == "tag" else NEW

    def widget(self, kind, **more):
        self.number += 1
        return {"id": self.number, "type": kind if kind.startswith("org.kizzos") else "org.kde.plasma." + kind, **more}

    def fresh(self):
        widgets = [self.widget(k) for k in BAR]
        widgets[1].update(pins=list(PINS), iconSpacing=None, groupedTaskVisualization=None)
        self.desktop = {"panels": [{"id": 1, "location": "bottom", "height": 52, "hiding": "autohide", "widgets": widgets}],
                        "desktops": [{"id": 2, "plugin": "org.kizzos.flow", "image": None}]}

    def log_in(self):
        self.pid, self.login_time = self.pid + 100, self.time
        new = self.booted == NEW
        if not new and self.route == "fedora":
            return
        self.kept = self.fault != "nothing kept"
        want = "3" if new and self.fault == "look version 3" else "2"
        if self.look == "2" and want == "3":
            self.look = "3"
        if self.look != want:  # what 0.3 really does: anything but 2 rebuilds everything
            if self.fault == "no look update":
                return
            self.fresh()
            self.look, self.bar, self.colours, self.theme, self.frame = want, None, "KizzMix", "kizz-mix", "__aurorae__svg__KizzMix"
            self.keys = {} if self.fault == "no shortcuts" else {"Overview": [0x11000001, 0x10000057], "Walk Through Windows": 0x09000001}
        bar = self.desktop["panels"][0]
        tasks = bar["widgets"][1]
        if self.bar not in ("3", "4"):
            tasks.update(iconSpacing=-1, groupedTaskVisualization=1)
            bar["height"], self.bar = 60, "3"
            bar["widgets"].append(self.widget("org.kizzos.taskbarpop"))
        ours = new or VERSIONS["from"][self.route].get("look") == "4"  # since 0.4
        if ours and bar["widgets"][0]["type"] == "org.kde.plasma.kickoff":
            bar["widgets"][0] = self.widget("org.kizzos.start")
        if ours:
            self.bar = "4"
        if new and not self.updated:
            self.updated = True
            if self.fault == "lost pin":
                tasks["pins"].pop()
            if self.fault == "order":
                tasks["pins"].reverse()
            if self.fault == "colours":
                self.colours = "KizzMix"
            if self.fault == "shortcut":
                self.keys["Overview"] = 1
            if self.fault == "taskbar part twice":
                bar["widgets"].append(self.widget("org.kizzos.taskbarpop"))
        elif new and self.fault == "second time":
            bar["widgets"].append(self.widget("org.kizzos.taskbarpop"))

    def missing(self):
        """The old system doesn't have the look the desktop uses"""
        if self.booted == NEW:
            return False
        return self.fault == "look only in the new version" if self.route == "released" else self.bar is not None and not self.kept

    def run(self, command, user=None, limit=60):
        out = self.reply(command)
        return (0, out + "\n", "") if isinstance(out, str) else (1 if out is None else out, "", "pretend error")

    def reply(self, c):
        running = self.pid and self.login_time is not None
        if "PowerProfiles" in c:
            if self.fault == "power" and self.booted == NEW or self.fault == "power back" and self.booted == OLD and self.kept_mode or self.fault == "power never" and self.booted == OLD:
                return None
            first = "balanced" if self.booted == NEW else self.kept_mode or "balanced"
            if c.startswith("set -- any leave"):
                self.kept_mode = "performance"
            return f"power: mode at the start: {first}\npower: ok, now {self.kept_mode if c.startswith('set -- any leave') else first}"
        if c.startswith("xdg-mime default"):
            self.editor = c.split()[2]
            return ""
        if c.startswith("xdg-mime query"):
            return "org.kde.kwrite.desktop" if self.booted == NEW and self.fault == "editor" else self.editor or "org.kde.kate.desktop"
        if "boot_id" in c:
            return f"boot-{self.boot}"
        if c.startswith("systemd-run"):
            self.boot += 1
            if self.staged and self.fault != "old system starts":
                self.booted, self.back, self.staged = self.staged, self.booted, None
            elif self.back == "queued":
                self.booted, self.back = (OLD, NEW) if self.booted == NEW else (NEW, OLD)
                if self.fault == "account lost" and self.booted == OLD:
                    self.account = None
            if self.broken:
                self.tries += self.fault != "not counted"
                if self.tries > 3 and self.fault != "stays broken":
                    self.booted, self.broken = OLD, False
            if self.user and not self.broken:
                self.log_in()
                if self.booted == NEW and self.fault == "no desktop":
                    self.login_time = None
            return ""
        if "getent passwd" in c:
            return self.account
        if "ksycoca6_" in c:
            return {"old names": "names 1 0", "one old list": "names 1 1\nnames 1 0", "odd list": "names 0 1", "no list": ""}.get(self.fault, "names 1 1")
        if "Konsole" in c or "systemd-run --user" in c or "loadScript" in c or "unloadScript" in c:
            return ""
        if "kizz-title-bar" in c:
            return "kizz-title-bar " + ("0" if self.missing() else "30")
        if "error when loading applet" in c:
            return "error when loading applet" if self.missing() else ""
        if "plasma-setup.service" in c and "systemctl show" in c:
            return "success" if self.fault == "setup screen" else "exec-condition"
        if "plasma-setup-done" in c and "useradd" not in c:
            return ""
        if c == "bootc rollback":
            self.back = "queued"
            return ""
        if c.startswith("bootc switch"):
            self.staged = self.tag
            return ""
        if c.startswith("kizz-style set"):
            self.colours, self.theme, self.frame = "KizzAqua", "kizz-aqua", "__aurorae__svg__KizzAqua"
            return ""
        if "useradd" in c:
            self.user = True
            return ""
        if c.startswith("pgrep -o"):
            return str(self.pid) if running else None
        if c.startswith("pgrep"):
            return None
        if c.startswith("ps "):
            return str(self.time - self.login_time)
        if "Shutdown.logout" in c:
            self.login_time = None
            return ""
        if "restart display-manager" in c:
            self.log_in()
            return ""
        if "os-release" in c:
            return VERSIONS["to"]["name"] if self.booted == NEW else "Fedora Linux 45.20261220.0 (Kinoite)" if self.route == "fedora" else VERSIONS["from"]["released"]["name"]
        if c == "bootc status --json":
            image = lambda d: {"image": {"image": {"image": VERSIONS["tag"]}, "imageDigest": d}, "ostree": {"checksum": "sum of " + d}} if d else None
            other = OLD if self.booted == NEW else NEW
            return json.dumps({"status": {"booted": image(self.booted), "staged": image(self.staged), "rollback": image(other)}})
        if c == "cat /run/kizzos-version":
            return "sum of " + (OLD if self.fault == "wrong version noted" else self.booted)
        if c.startswith("cat") and "starts.json" in c:
            if self.fault == "nothing remembered" and not self.broken:
                return None
            return json.dumps({"good": ["sum of " + OLD], "tries": {"sum of " + NEW: self.tries}} if self.broken else {"good": ["sum of " + NEW], "tries": {}})
        if "mask plasma-plasmashell" in c:
            self.broken = True
            return ""
        if c.startswith("test -e") and "updates-paused" in c:
            return None if self.fault == "comes back again" else ""
        if "kizzos-look-version" in c:
            return self.look
        if "kizzos-taskbar-version" in c:
            return self.bar
        if "apps-version" in c:
            return None if self.fault == "no apps" else ""
        if "print(1)" in c:
            return "1"
        if "writeConfig(" in c:
            bar = self.desktop["panels"][0]
            bar["widgets"][1]["pins"] = json.loads(re.search(r'"launchers", (\[.*\])\)', c)[1])
            if self.fault != "widget not added":
                bar["widgets"].append(self.widget("trash"))
            return ""
        if "JSON.stringify" in c:
            return "Error: broken" if self.fault == "unreadable" and self.booted == NEW else json.dumps(self.desktop)
        if "my-note" in c and "mkdir" in c:
            self.note = "my own note"
            return ""
        if c.startswith("cat") and "my-note" in c:
            return self.note
        if "wallpaperimage" in c:
            self.desktop["desktops"][0].update(plugin="org.kde.image", image="file://" + upgrade.WALLPAPER)
            return ""
        if "apply-colorscheme" in c:
            self.colours = c.split()[-1]
            return ""
        if "--key ColorScheme" in c:
            return self.colours
        if "--key theme" in c:
            return self.frame
        if "--key name" in c:
            return self.theme
        if "setForeignShortcutKeys" in c:
            name = next(n for n in upgrade.SHORTCUTS if n in c)
            self.keys[name] = int(c.split()[-4])
            return ""
        if "shortcutKeys" in c:
            name = next(n for n in (*upgrade.SHORTCUTS, "Walk Through Windows") if n in c)
            keys = self.keys.get(name, 7)
            return json.dumps({"type": "a(ai)", "data": [[[[k, 0, 0, 0]] for k in (keys if isinstance(keys, list) else [keys])]]})
        if "flatpak list" in c:
            return "md.obsidian.Obsidian\ncom.dec05eba.gpu_screen_recorder"
        if "is-failed" in c:
            return "" if ("--user" in c) != ("mcelog" in c) else None
        if "ExecMainStatus" in c:
            return "Result=exit-code\nExecMainStatus=1"
        if c.startswith("findmnt"):
            return "/dev/vda2" if self.fault == "vm, own /boot" and "/boot" in c else "/dev/vda3"
        if "journalctl" in c and "-u " in c:
            if self.fault == "vm, other reason" or "guard" in c:
                return "no such device\nFailed with result 'exit-code'."
            return ("CPU is unsupported" if "mcelog" in c else "Creating tmpfile failed: Read-only file system") + "\nFailed with result 'exit-code'."
        if "--failed" in c and self.fault.startswith("vm"):
            return ("grub-boot-success" if "--user" in c else "mcelog") + ".service loaded failed failed x"
        if "--failed" in c:
            return "kizz-guard.service loaded failed failed x" if self.fault == "service" and "--user" in c and self.booted == NEW else ""
        if "skopeo inspect" in c:
            return self.tag
        if "kizz-test-keep.target" in c:
            return ""
        if c.startswith("systemctl start kizzos-update.service &&"):
            return "0" if self.fault == "update forgotten" else "123456"
        if c.startswith("systemctl start --no-block"):
            self.started += 1
            if self.fault not in ("download", "paused"):
                self.staged = self.tag
            return ""
        if c.startswith("systemctl show"):
            result = "exit-code" if self.fault == "download" else "success"
            condition = "no" if self.fault == "paused" or not self.started else "yes"
            return f"ConditionTimestampMonotonic={self.started}\nConditionResult={condition}\nActiveState=inactive\nResult={result}"
        if "kizz-control-helper undo" in c:
            self.back = "queued"
            return ""
        if "journalctl" in c or c == "bootc status" or "registries.conf.d" in c:
            return ""
        raise AssertionError(f"unknown command: {c}")


def play(fault="", rollback=True, allow=(), route="released"):
    laptop = Laptop(fault, route)
    with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
        args = argparse.Namespace(out=pathlib.Path(out), old=OLD, new=NEW, registry="10.0.2.2:5000/kizzos", route=route,
                                  rollback=rollback, allow_failed=list(allow))
        report = upgrade.run(laptop, args, copy.deepcopy(VERSIONS))
        files = {p.name: p.read_text(encoding="utf-8") for p in pathlib.Path(out).iterdir()}
    return report, files, laptop


def names(report, status):
    return [n for s, n, _ in report.lines if s == status]


class Flow(unittest.TestCase):
    def test_good_update(self):
        report, files, laptop = play()
        self.assertEqual(report.verdict(), "PASSED: everything was checked", report.text())
        self.assertIn("1. applications:systemsettings.desktop", files["upgrade-4-after-settings.txt"])
        self.assertIn("5-second-login", laptop.shots)

    def test_going_back_loses_the_pins_if_the_look_version_is_raised(self):
        report, _, _ = play("look version 3")
        self.assertIn("Pinned apps and their order", names(report, "FAILED"))
        self.assertTrue(report.verdict().startswith("FAILED"))

    def test_going_back_without_kept_looks(self):
        for fault, route, where in (("look only in the new version", "released", "after going back"),
                                    ("look only in the new version", "released", "with aqua in the old version"),
                                    ("nothing kept", "fedora", "in plain Fedora")):
            report, _, _ = play(fault, route=route)
            self.assertIn(f"Windows have title bars {where}", names(report, "FAILED"), report.text())
            self.assertIn(f"No broken parts on the desktop {where}", names(report, "FAILED"), report.text())

    def test_from_plain_fedora(self):
        report, _, laptop = play(route="fedora")
        self.assertEqual(report.verdict(), "PASSED: everything was checked", report.text())
        self.assertEqual(laptop.booted, NEW)

    def test_faults_from_plain_fedora(self):
        for fault, check in {
            "tag": "kizzOS waits for the restart", "old system starts": "It runs exactly the new image", "no desktop": "The test had to stop",
            "no look update": "The look was set up", "setup screen": "No first setup screen for someone with an account",
            "no shortcuts": "Shortcut Alt+Tab", "service": "No failed services", "account lost": "The account and its file",
            "old names": "Start shows the new app names",
        }.items():
            with self.subTest(fault):
                report, _, _ = play(fault, route="fedora")
                self.assertIn(check, names(report, "FAILED"), report.text())
                self.assertTrue(report.verdict().startswith("FAILED"))

    def test_without_rollback_is_never_a_full_pass(self):
        report, _, _ = play(rollback=False)
        self.assertTrue(report.verdict().startswith("PASSED, BUT INCOMPLETE"), report.text())

    def test_faults(self):
        for fault, check in {
            "lost pin": "Pinned apps and their order", "order": "Pinned apps and their order", "colours": "Chosen colour scheme",
            "shortcut": "Own keyboard shortcuts", "editor": "Chosen app for text files", "unreadable": "Pinned apps and their order", "service": "No failed services",
            "taskbar part twice": "Taskbar part org.kizzos.taskbarpop", "second time": "Widgets the second time",
            "update forgotten": "It remembers its last update check", "download": "kizzos-update.service", "paused": "The test had to stop", "tag": "The tag now gives the new image",
            "old system starts": "It runs exactly the new image", "no desktop": "The test had to stop",
            "widget not added": "Own widget on the taskbar",
            "old names": "Start shows the new app names", "one old list": "Start shows the new app names",
            "odd list": "Start shows the new app names", "no list": "Start shows the new app names",
        }.items():
            with self.subTest(fault):
                report, _, _ = play(fault, rollback=False)
                self.assertIn(check, names(report, "FAILED"), report.text())
                self.assertTrue(report.verdict().startswith("FAILED"))

    def test_power_modes(self):
        for route, places in (("released", ("after the update", "after returning", "after going back")),
                              ("fedora", ("in kizzOS", "in kizzOS again", "in plain Fedora again"))):
            with self.subTest(route):
                report, _, _ = play(route=route)
                self.assertIn("was performance and is balanced", report.text())
                report, _, _ = play("power", route=route)
                self.assertEqual(names(report, "FAILED"), [f"Power modes {p}" for p in places[:2]], report.text())
                report, _, _ = play("power back", route=route)
                self.assertEqual(names(report, "FAILED"), [f"Power modes {places[2]}"], report.text())
                report, _, _ = play("power never", route=route)  # a gap in the test machine, not our fault
                self.assertEqual(names(report, "FAILED"), [], report.text())
                self.assertEqual(len(names(report, "NOT CHECKED")), 2, report.text())

    def test_parts_after_a_stop_are_not_checked(self):
        report, _, _ = play("download")
        self.assertEqual(names(report, "NOT CHECKED").count("This whole part"), 5)

    def test_missing_starter_apps_are_not_a_pass(self):
        report, _, _ = play("no apps", rollback=False)
        self.assertIn("Starter apps", names(report, "NOT CHECKED"))
        self.assertIn("Installed apps", names(report, "NOT CHECKED"))

    def test_a_version_that_keeps_failing(self):
        for fault, check in {"nothing remembered": "It remembered that the new version works here",
                             "not counted": "Failed start 1 is counted, and nothing else happens",
                             "stays broken": "The version before comes back by itself",
                             "comes back again": "The broken version isn't downloaded again"}.items():
            report, _, _ = play(fault)
            self.assertEqual(names(report, "FAILED"), [check], report.text())

    def test_reason_of_a_failed_service_is_in_the_result(self):
        for route in ("released", "fedora"):
            report, _, _ = play("service", rollback=False, route=route)
            self.assertIn("Why kizz-guard.service failed\n  Result=exit-code\n  ExecMainStatus=1\n  no such device\n  Failed with result", report.text())
            self.assertEqual(report.text().count("Why kizz-guard.service failed"), 1)

    def test_failures_of_the_test_machine_are_accepted_with_their_reason(self):
        for route, times in (("released", 6), ("fedora", 4)):
            report, _, _ = play("vm", route=route)
            self.assertTrue(report.verdict().startswith("PASSED: everything was checked, "), report.text())
            self.assertIn("accepted: Service mcelog.service failed: mcelog doesn't support the processor", report.text())
            self.assertEqual(names(report, "accepted").count("Service grub-boot-success.service failed"), times)
            self.assertNotIn("No failed services", names(report, "passed"))

    def test_other_reasons_for_the_same_services_fail(self):
        for route in ("released", "fedora"):
            report, _, _ = play("vm, other reason", route=route)
            self.assertIn("No failed services", names(report, "FAILED"))
            self.assertEqual(names(report, "accepted"), [])
            report, _, _ = play("vm, own /boot", route=route)
            failed = [detail for status, name, detail in report.lines if status == "FAILED"]
            self.assertTrue(failed and all("grub-boot-success" in d and "mcelog" not in d for d in failed), failed)

    def test_accepted_service_is_reported_as_not_checked(self):
        report, _, _ = play("service", rollback=False, allow=["kizz-guard.service"])
        self.assertIn("Service kizz-guard.service", names(report, "NOT CHECKED"))
        self.assertNotIn("No failed services", names(report, "FAILED"))

    def test_time_limit_for_everything(self):
        laptop = Laptop()
        laptop.deadline = 0
        with self.assertRaisesRegex(upgrade.Stop, "whole test ran out"):
            upgrade.wait(laptop, "Something", lambda: False, 60)


class AppNames(unittest.TestCase):
    def test_reading_the_list(self):
        import os, struct, subprocess
        text = lambda t: struct.pack(">I", 2 * len(t)) + t.encode("utf-16-be")
        with tempfile.TemporaryDirectory() as home:
            cache = pathlib.Path(home, ".cache")
            cache.mkdir()
            ask = lambda: subprocess.run([sys.executable, "-c", upgrade.APP_NAMES, "Kizz Scan", "App Store"], capture_output=True, text=True,
                                         check=True, env={**os.environ, "HOME": home, "USERPROFILE": home}).stdout.split("\n")[:-1]
            self.assertEqual(ask(), [])
            (cache / "ksycoca6_en_x").write_bytes(b"\1\0" + text("Kizz Scan") + text("My App Store"))
            self.assertEqual(ask(), ["names 1 0"])
            (cache / "ksycoca6_en_x").write_bytes(b"\1" + text("App Store") + text("Kizz Scan"))
            self.assertEqual(ask(), ["names 1 1"])


class Comparison(unittest.TestCase):
    def snap(self, **more):
        laptop = Laptop()
        return {"desktop": copy.deepcopy(laptop.desktop), "colours": "BreezeDark", **more}

    def test_same_is_fine(self):
        self.assertEqual(compare.pins_problem(["a", "b"], ["a", "b"]), "")
        self.assertEqual(compare.widgets_problem(self.snap(), self.snap()), "")

    def test_pins(self):
        self.assertIn("lost b", compare.pins_problem(["a", "b"], ["a"]))
        self.assertIn("unexpected c", compare.pins_problem(["a"], ["a", "c"]))
        self.assertIn("order", compare.pins_problem(["a", "b"], ["b", "a"]))
        self.assertIn("order or the number", compare.pins_problem(["a", "b"], ["a", "b", "b"]))

    def test_unreadable_never_passes(self):
        for before, after in ((None, None), (None, ["a"]), (["a"], None)):
            self.assertIn("couldn't be read", compare.pins_problem(before, after))
            self.assertIn("couldn't be read", compare.value_problem(before, after))
            self.assertIn("couldn't be read", compare.apps_problem(before, after))
        for broken in (None, {}, {"panels": None}, {"panels": []}, {"panels": [{}]}, "text"):
            snapshot = {"desktop": broken}
            self.assertIsNone(compare.pins(snapshot))
            self.assertIn("couldn't be read", compare.widgets_problem(snapshot, snapshot))
            self.assertIn("COULD NOT BE READ", compare.readable(snapshot))

    def test_pins_that_were_never_set_or_have_the_wrong_kind(self):
        for wrong in (None, "a,b", [1]):
            snapshot = self.snap()
            snapshot["desktop"]["panels"][0]["widgets"][1]["pins"] = wrong
            self.assertIsNone(compare.pins(snapshot))

    def test_reset_colour(self):
        self.assertIn("now 'KizzMix'", compare.value_problem("BreezeDark", "KizzMix"))

    def test_widgets(self):
        gone, fresh, moved, more = (self.snap() for _ in range(4))
        gone["desktop"]["panels"][0]["widgets"].pop()
        self.assertIn("showdesktop was removed", compare.widgets_problem(self.snap(), gone))
        fresh["desktop"]["panels"][0]["widgets"][0]["id"] = 99
        self.assertIn("replaced by a fresh one", compare.widgets_problem(self.snap(), fresh))
        moved["desktop"]["panels"][0]["widgets"].reverse()
        self.assertIn("order", compare.widgets_problem(self.snap(), moved))
        more["desktop"]["panels"][0]["widgets"].append({"id": 50, "type": "new"})
        self.assertIn("unexpected new", compare.widgets_problem(self.snap(), more))
        self.assertEqual(compare.widgets_problem(self.snap(), more, ["new"]), "")

    def test_a_widget_that_takes_over_from_another(self):
        swap = {"org.kizzos.start": "org.kde.plasma.kickoff"}
        good = self.snap()
        bar = good["desktop"]["panels"][0]["widgets"]
        bar[0] = {"id": 50, "type": "org.kizzos.start"}
        self.assertEqual(compare.widgets_problem(self.snap(), good, swap), "")
        self.assertEqual(compare.widgets_problem(good, good, swap), "")
        self.assertIn("kickoff was removed", compare.widgets_problem(self.snap(), good))
        self.assertIn("kickoff was removed", compare.widgets_problem(self.snap(), good, ["org.kizzos.start"]))
        self.assertEqual(compare.widgets_problem(self.snap(), self.snap(), swap), "")  # KDE's stays when ours fails
        elsewhere, gone, other = copy.deepcopy(good), copy.deepcopy(good), copy.deepcopy(good)
        elsewhere["desktop"]["panels"][0]["widgets"].append(elsewhere["desktop"]["panels"][0]["widgets"].pop(0))
        self.assertIn("kickoff was removed", compare.widgets_problem(self.snap(), elsewhere, swap))
        gone["desktop"]["panels"][0]["widgets"].pop(0)
        self.assertIn("kickoff was removed", compare.widgets_problem(self.snap(), gone, swap))
        other["desktop"]["panels"][0]["widgets"][3]["id"] = 60
        self.assertIn("systemtray was replaced", compare.widgets_problem(self.snap(), other, swap))

    def test_accepted_reasons_are_narrow(self):
        ro, cpu, end = "Creating tmpfile failed: Read-only file system\n", "CPU is unsupported\n", "Failed with result 'exit-code'.\n"
        reason = lambda name, log, boot="/dev/vda3": compare.vm_reason(name + ".service", log, boot, "/dev/vda3")
        # From the log of everything only what was said between the start and the failure counts
        grub = "grub-boot-success.service"
        begin, fail = f"Starting {grub} - Mark boot as successful...\n", f"{grub}: Failed with result 'exit-code'.\n"
        whole = lambda log: reason("grub-boot-success", compare.own_part(grub, log))
        self.assertTrue(whole("other\n" + begin + "other\n" + ro + fail + "other\n"))
        for wrong in ("", ro + begin + fail, begin + fail + ro, begin + ro + fail + begin + fail, ro + fail, begin + ro,
                      begin + ro + fail.replace("grub-boot-success", "other")):
            self.assertEqual(whole(wrong), "", wrong)
        self.assertTrue(reason("grub-boot-success", ro + end))
        self.assertTrue(reason("mcelog", cpu + end + cpu + end))
        for wrong in (reason("grub-boot-success", ro + end, "/dev/vda2"), reason("grub-boot-success", ro + end, ""),
                      reason("grub-boot-success", ro + end + "other\n" + end), reason("grub-boot-success", cpu + end),
                      reason("mcelog", ro + end), reason("mcelog", ""), reason("mcelog", None),
                      reason("bootloader-update", ro + end), reason("kizz-guard", cpu + end)):
            self.assertEqual(wrong, "")
        self.assertEqual(compare.vm_reason("grub-boot-success.service", ro + end, "", ""), "")

    def test_empty_report_is_not_a_pass(self):
        self.assertTrue(compare.Report().verdict().startswith("FAILED"))


class Port:
    """Stands in for the socket: hands each request to guest.answer and gives the answer back in small pieces"""

    def __init__(self, junk=b""):
        self.back = junk

    def settimeout(self, seconds):
        pass

    def sendall(self, data):
        self.back += guest.answer(data)

    def recv(self, size):
        piece, self.back = self.back[:7], self.back[7:]
        if not piece:
            raise TimeoutError
        return piece


class Helper(unittest.TestCase):
    def machine(self, port):
        m = object.__new__(upgrade.Machine)
        m.line, m.waiting, m.number = port, b"", 0
        return m

    def test_round_trip(self):
        m = self.machine(Port(b'half a line\n{"id": 77, "code": 0, "out": "old", "err": ""}\n'))
        self.assertEqual(m.run("echo 'hällo \"you\"'; exit 3"), (3, 'hällo "you"\n', ""))

    def test_no_answer(self):
        port = Port()
        port.sendall = lambda data: None
        self.assertEqual(self.machine(port).run("true")[0], None)

    def test_machine_gone(self):
        port = Port()
        port.recv = lambda size: b""
        port.sendall = lambda data: None
        with self.assertRaisesRegex(upgrade.Stop, "stopped"):
            self.machine(port).run("true")

    def test_too_slow_command_and_junk(self):
        self.assertEqual(json.loads(guest.answer(b'{"id": 1, "run": "sleep 5", "limit": 1}'))["code"], -1)
        self.assertIsNone(guest.answer(b"junk"))
        self.assertIsNone(guest.answer(b"[]"))


if __name__ == "__main__":
    unittest.main()
