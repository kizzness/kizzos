#!/usr/bin/env python3
"""Plays starts of a pretend computer: a good version, a broken update, a login screen nobody uses"""
import importlib.machinery, importlib.util, json, pathlib, tempfile, unittest
from unittest import mock

FILE = pathlib.Path(__file__).resolve().parents[2] / "system_files/usr/libexec/kizzos-startcheck"


class Computer:
    def __init__(self, folder):
        loader = importlib.machinery.SourceFileLoader("startcheck", str(FILE))
        self.m = importlib.util.module_from_spec(importlib.util.spec_from_loader("startcheck", loader))
        loader.exec_module(self.m)
        self.m.FOLDER = folder
        self.m.STATE, self.m.PAUSED, self.m.NOTE = folder / "starts.json", folder / "updates-paused", folder / "went-back"
        self.m.HOMES = folder / "home"
        self.m.SINCE, self.m.BOOT, self.starts = folder / "last-update", folder / "boot_id", 0
        self.m.os.sync = lambda: None
        self.m.run = self.run
        self.booted, self.before, self.reboots, self.rollback_works, self.status_works, self.t = "fedora", None, 0, True, True, 0
        self.queued, self.rollbacks = False, 0
        self.asked, self.link_works, self.rollback_lies, self.stuck_on, self.reboot_works = 0, True, False, None, True
        self.m.RUNNING = folder / "running"
        self.m.started_version = lambda: self.booted if self.link_works else None

    def run(self, *cmd, timeout=60):
        if cmd[:2] == ("bootc", "status"):
            self.asked += 1
            part = lambda c: {"ostree": {"checksum": c}} if c else None
            return (0, json.dumps({"status": {"booted": part(self.booted), "rollback": part(self.before), "rollbackQueued": self.queued}})) if self.status_works else (1, "")
        if cmd == ("bootc", "rollback"):
            self.rollbacks += 1
            if self.rollback_works or self.rollback_lies:
                self.queued = not self.queued
            return (0 if self.rollback_works else 1), ""
        if cmd[:2] == ("systemctl", "reboot"):
            if not self.reboot_works:
                return 1, ""
            self.reboots += 1
            self.next_start()
            return 0, ""
        raise AssertionError(cmd)

    def next_start(self):
        """Which version the startup menu picks. stuck_on: it always takes that one, whatever was asked"""
        if self.queued and self.stuck_on != self.booted:
            self.booted, self.before, self.queued = self.before, self.booted, False

    def update(self, version):
        self.booted, self.before, self.queued = version, self.booted, False

    def start(self, desktop=True, off_after=300, greeter=False, login_at=0):
        """One start. desktop: does it stay up. off_after: seconds until the power goes"""
        class Off(Exception):
            pass
        begin = self.t
        reboots = self.reboots
        self.starts += 1
        with open(self.m.BOOT, "w") as f:  # the kernel's, so a full disk doesn't matter
            f.write(f"0000-{self.starts}\n")
        self.m.RUNNING.unlink(missing_ok=True)
        try:
            self.m.count()
        except OSError:
            pass  # the service fails, the start goes on
        if self.reboots > reboots:
            return

        def running():
            s = self.t - begin
            if greeter and (not login_at or s < login_at):
                return set(), {"50"}
            return ({"100"} if desktop else {str(1000 + s)}), set()

        def sleep(n):
            self.t += n
            if self.t - begin > off_after:
                raise Off
        self.m.running = running
        try:
            self.m.watch(clock=lambda: self.t, sleep=sleep)
        except Off:
            pass
        self.t += 1000
        self.next_start()


class Starts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Computer(pathlib.Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def good_then(self, version):
        self.c.update("A")
        self.c.start()
        self.assertEqual(self.c.m.load()["good"], ["A"])
        self.c.update(version)

    def test_broken_update_goes_back_on_the_fourth_start(self):
        self.good_then("B")
        for _ in range(3):
            self.c.start(desktop=False)
            self.assertEqual((self.c.booted, self.c.reboots), ("B", 0))
        self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))
        self.assertTrue(self.c.m.PAUSED.exists())
        self.assertEqual(json.loads(self.c.m.NOTE.read_text())["broken"], "B")
        for _ in range(10):  # and it stays there, whatever happens next
            self.c.start(desktop=False, off_after=20)
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))

    def since(self):
        return json.loads(self.c.m.SINCE.read_text()) if self.c.m.SINCE.exists() else None

    def test_first_start_of_an_update_is_noted_once(self):
        self.c.start()
        self.assertIsNone(self.since())  # installed, not updated
        self.c.update("B")
        for _ in range(3):
            self.c.start(greeter=True)  # doesn't count as a try, but it is the first start
        self.assertEqual(self.since(), {"version": "B", "boot": "00002"})
        self.c.start(); self.c.start()
        self.assertEqual(self.since()["boot"], "00002")
        self.c.update("C")
        self.c.start()
        self.assertEqual(self.since(), {"version": "C", "boot": "00007"})

    def test_going_back_works_without_that_note(self):
        self.good_then("B")
        self.c.m.SINCE.unlink(missing_ok=True)
        self.c.m.SINCE.mkdir()  # can't be written
        for _ in range(4):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))

    def test_good_update_stays(self):
        self.good_then("B")
        self.c.start(desktop=False)
        self.c.start()
        for _ in range(10):
            self.c.start(desktop=False, off_after=10)
        self.assertEqual((self.c.booted, self.c.reboots), ("B", 0))

    def test_login_screen_nobody_uses_does_not_count(self):
        self.good_then("B")
        for _ in range(10):
            self.c.start(greeter=True)
        self.assertEqual((self.c.booted, self.c.reboots), ("B", 0))

    def test_login_with_a_broken_desktop_counts(self):
        self.good_then("B")
        for _ in range(4):
            self.c.start(desktop=False, greeter=True, login_at=120, off_after=600)
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))

    def test_never_goes_back_to_something_unproven(self):
        self.c.update("A")  # straight from Fedora, which this never saw working
        for _ in range(8):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots, self.c.m.PAUSED.exists()), ("A", 0, False))

    def used_version_without_notes(self, version):
        """0.3 has no notes, but its desktop ran"""
        self.c.booted = version
        file = self.c.m.HOMES / "someone/.config/kizzos-taskbar-version"
        file.parent.mkdir(parents=True)
        file.write_text("3")

    def test_first_update_from_a_version_without_notes(self):
        self.used_version_without_notes("0.3")
        self.c.update("0.4")
        for _ in range(4):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("0.3", 1))

    def test_old_notes_are_not_guessed_again(self):
        """Only the very first start may take the version before for good"""
        self.used_version_without_notes("0.3")
        self.c.start()  # makes the notes, with 0.3 as good
        self.c.update("B")
        self.c.start(desktop=False)
        self.c.update("C")
        for _ in range(6):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("C", 0))

    def test_broken_version_picked_in_the_startup_menu(self):
        self.good_then("B")
        self.c.m.save(dict(good=["A"], tries={"B": 4}))
        self.c.queued = True  # A is next already
        self.c.m.count()
        self.assertEqual((self.c.rollbacks, self.c.reboots), (0, 1))
        self.assertEqual(self.c.booted, "A")

    def full(self):
        """No file can be written or made, as on a full disk"""
        no = mock.Mock(side_effect=OSError(28, "No space left on device"))
        return mock.patch.multiple(self.c.m, save=no), mock.patch.object(pathlib.Path, "write_text", no), mock.patch.object(pathlib.Path, "touch", no)

    def test_never_restarts_in_a_loop(self):
        """The startup menu keeps taking the broken version, although the other one is next"""
        self.good_then("B")
        self.c.stuck_on = "B"
        for _ in range(30):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("B", 2))

    def test_a_steady_desktop_forgets_the_restarts(self):
        self.good_then("B")
        for round in (1, 2, 3, 4):
            for _ in range(4):
                self.c.start(desktop=False)
            self.assertEqual((self.c.booted, self.c.reboots), ("A", round))
            self.c.start()  # going back worked
            self.c.update("B")  # the person turned updates on again, and there is no fixed version yet

    def test_full_disk_never_restarts(self):
        self.good_then("B")
        self.c.m.save(dict(good=["A"], tries={"B": 3}, back={}))
        a, b, c = self.full()
        with a, b, c:
            for _ in range(5):
                self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots, self.c.rollbacks), ("B", 0, 0))
        self.c.start(desktop=False)  # there is room again
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))

    def test_disk_fills_up_before_the_note_or_the_restart(self):
        for part in ("write_text", "save"):
            with self.subTest(part=part):
                self.tmp.cleanup(); self.setUp()
                self.good_then("B")
                self.c.m.save(dict(good=["A"], tries={"B": 3}, back={}))
                real, calls = self.c.m.save, []
                def save(state):
                    calls.append(1)
                    if part == "save" and len(calls) > 1:
                        raise OSError(28, "No space left on device")
                    real(state)
                no = mock.Mock(side_effect=OSError(28, "No space left on device"))
                with mock.patch.object(self.c.m, "save", save), mock.patch.object(pathlib.Path, "write_text", no if part == "write_text" else pathlib.Path.write_text):
                    self.c.m.count()
                self.assertTrue(self.c.m.PAUSED.exists())
                # Without a way to remember the restart there is none, but the good version is next
                self.assertEqual(self.c.reboots, 0 if part == "save" else 1)
                self.c.next_start()
                self.assertEqual(self.c.booted, "A")

    def test_disk_is_full_for_a_while_when_the_desktop_works(self):
        """Else a working version could collect three tries and be replaced"""
        self.good_then("B")
        real, calls = self.c.m.save, []
        def save(state):
            calls.append(1)
            if 1 < len(calls) < 5:
                raise OSError(28, "No space left on device")
            real(state)
        with mock.patch.object(self.c.m, "save", save):
            self.c.start(off_after=3600)
        self.assertEqual(self.c.m.load()["good"], ["A", "B"])

    def test_rollback_reports_an_error_but_did_it(self):
        """bootc still cleans up after the switch. Turning updates on again would bring the broken version back"""
        self.good_then("B")
        self.c.rollback_works, self.c.rollback_lies = False, True
        for _ in range(4):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots, self.c.m.PAUSED.exists()), ("A", 1, True))

    def test_unclear_rollback_keeps_updates_paused(self):
        self.good_then("B")
        self.c.m.save(dict(good=["A"], tries={"B": 3}, back={}))
        real, answers = self.c.run, []
        def run(*cmd, timeout=60):
            answers.append(cmd)
            return (-1, "") if ("bootc", "rollback") in answers else real(*cmd)
        self.c.m.run = run
        self.c.m.count()
        self.assertEqual((self.c.reboots, self.c.m.PAUSED.exists()), (0, True))

    def test_power_cut_before_and_after_the_switch(self):
        class Cut(BaseException):
            pass
        for after in (False, True):
            with self.subTest(after=after):
                self.tmp.cleanup(); self.setUp()
                self.good_then("B")
                self.c.m.save(dict(good=["A"], tries={"B": 3}, back={}))
                real = self.c.run
                def run(*cmd, timeout=60):
                    if cmd == ("bootc", "rollback"):
                        if after:
                            real(*cmd)
                        raise Cut
                    return real(*cmd)
                self.c.m.run = run
                with self.assertRaises(Cut):
                    self.c.m.count()
                self.c.m.run = real
                self.c.next_start()
                self.c.start(desktop=self.c.booted == "A")
                self.assertEqual((self.c.booted, self.c.m.PAUSED.exists()), ("A", True))
                self.assertEqual(json.loads(self.c.m.NOTE.read_text())["broken"], "B")

    def test_power_cut_then_a_rollback_that_fails(self):
        """The pause left from the first try is ours, so it goes away again"""
        self.good_then("B")
        self.c.m.save(dict(good=["A"], tries={"B": 4}, back={}))
        self.c.m.PAUSED.touch(); self.c.m.NOTE.write_text('{"broken": "B"}')
        self.c.rollback_works = False
        self.c.start(desktop=False)
        self.assertEqual((self.c.reboots, self.c.m.PAUSED.exists(), self.c.m.NOTE.exists()), (0, False, False))
        self.c.m.PAUSED.touch()  # paused by the person
        self.c.start(desktop=False)
        self.assertTrue(self.c.m.PAUSED.exists())

    def test_restart_command_fails(self):
        self.good_then("B")
        self.c.reboot_works = False
        for _ in range(4):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots, self.c.rollbacks), ("A", 0, 1))

    def test_a_working_version_never_waits_for_bootc(self):
        self.good_then("B")
        self.c.start()
        asked = self.c.asked
        self.c.start()
        self.assertEqual(self.c.asked, asked)

    def test_starts_count_while_bootc_hangs(self):
        self.good_then("B")
        self.c.status_works = False
        for _ in range(3):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("B", 0))
        self.c.status_works = True
        self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))

    def test_working_desktop_counts_while_bootc_hangs(self):
        self.good_then("B")
        self.c.status_works = False
        self.c.start()
        self.assertIn("B", self.c.m.load()["good"])

    def test_first_start_with_a_hanging_bootc_does_not_lose_the_old_version(self):
        self.used_version_without_notes("0.3")
        self.c.update("0.4")
        self.c.status_works = False
        self.c.start(desktop=False)
        self.c.status_works = True
        for _ in range(4):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("0.3", 1))

    def test_without_the_start_link(self):
        self.good_then("B")
        self.c.link_works = False
        for _ in range(4):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))

    def test_broken_notes_never_restart(self):
        good = json.dumps(dict(good=["A"], tries={"B": 3}, back={}))
        for data in ("", good[:20], "[]", "5", "null", "[" * 100000, '{"good": [], "tries": {}, "back": 5}', '{"good": ["A"], "tries": {"B": "x"}}'):
            with self.subTest(data=data[:30]):
                self.tmp.cleanup(); self.setUp()
                self.good_then("B")
                self.c.m.STATE.write_text(data)
                for _ in range(6):
                    self.c.start(desktop=False)
                self.assertEqual((self.c.booted, self.c.reboots), ("B", 0))
                self.c.start()  # and it still learns that a version works
                self.assertIn("B", self.c.m.load()["good"])

    def test_notes_from_before_restarts_were_counted(self):
        self.good_then("B")
        self.c.m.STATE.write_text('{"good": ["A"], "tries": {"B": 3}}')
        self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots), ("A", 1))

    def test_failed_rollback_leaves_updates_on(self):
        self.good_then("B")
        self.c.rollback_works = False
        for _ in range(5):
            self.c.start(desktop=False)
        self.assertEqual((self.c.booted, self.c.reboots, self.c.m.PAUSED.exists()), ("B", 0, False))

    def test_unreadable_things_change_nothing(self):
        self.good_then("B")
        self.c.m.STATE.write_text("{broken")
        for _ in range(6):
            self.c.start(desktop=False)
        self.assertEqual(self.c.reboots, 0)
        self.c.status_works = self.c.link_works = False
        self.c.m.RUNNING.unlink(missing_ok=True)
        self.c.m.count(); self.c.m.watch(sleep=lambda n: None)
        self.assertEqual(self.c.reboots, 0)


class StartLink(unittest.TestCase):
    def test_running_version_from_the_start_link(self):
        m = Computer(pathlib.Path("nowhere")).m
        importlib.machinery.SourceFileLoader("startcheck", str(FILE)).exec_module(m)
        one = "ab12" * 16
        for line, link, answer in (
                (f"quiet ostree=/ostree/boot.1/default/{'c' * 64}/0 rw", f"../../../deploy/default/deploy/{one}.0", one),
                (f"ostree=/ostree/boot.0/default/{'c' * 64}/1", f"../../../deploy/default/deploy/{one}.12", one),
                ("quiet rw", f"../../../deploy/default/deploy/{one}.0", None),
                ("quiet notostree=/x", f"../../../deploy/default/deploy/{one}.0", None),
                ("ostree=/x", "../somewhere", None), ("ostree=/x", OSError(), None)):
            with self.subTest(line=line, link=link), tempfile.TemporaryDirectory() as t:
                m.CMDLINE = pathlib.Path(t) / "cmdline"
                m.CMDLINE.write_text(line + "\n")
                with mock.patch.object(m.os, "readlink", side_effect=[link]) as asked:
                    self.assertEqual(m.started_version(), answer)
                if answer:
                    self.assertTrue(str(asked.call_args[0][0]).replace("\\", "/").startswith("/sysroot/ostree/boot."))
        m.CMDLINE = pathlib.Path("nowhere")
        self.assertIsNone(m.started_version())


if __name__ == "__main__":
    unittest.main()
