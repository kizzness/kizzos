#!/usr/bin/env python3
"""Plays starts of a pretend computer: a good version, a broken update, a login screen nobody uses"""
import importlib.machinery, importlib.util, json, pathlib, tempfile, unittest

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

    def run(self, *cmd, timeout=60):
        if cmd[:2] == ("bootc", "status"):
            part = lambda c: {"ostree": {"checksum": c}} if c else None
            return (0, json.dumps({"status": {"booted": part(self.booted), "rollback": part(self.before), "rollbackQueued": self.queued}})) if self.status_works else (1, "")
        if cmd == ("bootc", "rollback"):
            self.rollbacks += 1
            if self.rollback_works:
                self.booted, self.before = self.before, self.booted
            return (0 if self.rollback_works else 1), ""
        if cmd[:2] == ("systemctl", "reboot"):
            self.reboots += 1
            return 0, ""
        raise AssertionError(cmd)

    def update(self, version):
        self.booted, self.before = version, self.booted

    def start(self, desktop=True, off_after=300, greeter=False, login_at=0):
        """One start. desktop: does it stay up. off_after: seconds until the power goes"""
        class Off(Exception):
            pass
        begin = self.t
        reboots = self.reboots
        self.starts += 1
        self.m.BOOT.write_text(f"0000-{self.starts}\n")
        self.m.count()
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
        self.c.status_works = False
        self.c.m.count(); self.c.m.watch()
        self.assertEqual(self.c.reboots, 0)


if __name__ == "__main__":
    unittest.main()
