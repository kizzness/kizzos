#!/usr/bin/env python3
"""Tests for damage.py and the plan in breaking.py. They need no virtual machine"""
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import breaking  # noqa: E402
import damage  # noqa: E402


class Damage(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.store = box.name

    def put(self, data):
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        path = damage.blob(self.store, digest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return digest

    def image(self, *parts):
        return self.put(json.dumps({"layers": [{"digest": self.put(p)} for p in parts]}).encode())

    def test_only_new_parts_and_back(self):
        shared, small, big = b"shared" * 5000, b"x", bytes(range(256)) * 100
        old, new = self.image(shared), self.image(shared, small, big)
        now = lambda data: damage.blob(self.store, "sha256:" + hashlib.sha256(data).hexdigest()).read_bytes()
        damage.main(self.store, old, new)
        self.assertEqual(now(shared), shared)
        for part in (small, big):
            self.assertNotEqual(now(part), part)
            self.assertEqual(len(now(part)), len(part))
        damage.main(self.store, old, new)
        self.assertEqual((now(small), now(big)), (small, big))

    def test_list_of_images(self):
        old, one = self.image(b"a"), self.image(b"a", b"new")
        both = self.put(json.dumps({"manifests": [{"digest": one}, {"digest": "sha256:" + "0" * 64}]}).encode())
        self.assertEqual(damage.layers(self.store, both), damage.layers(self.store, one))
        damage.main(self.store, old, both)

    def test_nothing_new(self):
        same = self.image(b"a")
        with self.assertRaises(SystemExit):
            damage.main(self.store, same, same)


class Screen:
    def __init__(self, machine):
        self.machine = machine

    def cmd(self, what):
        assert what == "system_reset"
        self.machine.cuts += 1
        self.machine.boot += 1
        self.machine.on_cut()


class Machine:
    """Answers just enough for the parts under test"""
    def __init__(self):
        self.boot, self.cuts, self.slept, self.screen = 1, 0, [], Screen(self)
        self.deadline, self.on_cut = 1e9, lambda: None

    def now(self):
        return sum(self.slept)

    def sleep(self, seconds):
        self.slept.append(seconds)

    def nudge(self):
        pass

    def run(self, command, user=None, limit=60):
        return (0, f"boot-{self.boot}", "") if "boot_id" in command else (0, "", "")


class Plan(unittest.TestCase):
    class args:
        old, new, allow_failed = "OLD", "NEW", []

    def setUp(self):
        self.m, self.report = Machine(), breaking.compare.Report()
        self.versions = {"booted": "OLD", "staged": None}
        self.result = "success"

        def started(m):
            if self.result == "success":
                self.versions["staged"] = "NEW"
            return lambda: self.result
        self.swap(breaking, "system", lambda m: dict(self.versions))
        self.swap(breaking.upgrade, "wait_desktop", lambda m: None)
        self.swap(breaking.upgrade, "start_update", started)

    def swap(self, where, name, new):
        old = getattr(where, name)
        setattr(where, name, new)
        self.addCleanup(setattr, where, name, old)

    def failed(self):
        return self.report.count(breaking.compare.FAILED)

    def test_refused(self):
        self.result = "exit-code"
        breaking.refused(self.m, self.report, self.args, "x")
        self.assertEqual(self.failed(), 0)

    def test_refused_but_it_went_through(self):
        with self.assertRaises(breaking.Stop):
            breaking.refused(self.m, self.report, self.args, "x")

    def test_failed_with_something_waiting(self):
        self.result, self.versions["staged"] = "exit-code", "OTHER"
        breaking.refused(self.m, self.report, self.args, "x")
        self.assertEqual(self.failed(), 1)

    def test_every_cut_when_it_stays_old(self):
        self.m.on_cut = lambda: self.versions.update(staged=None)
        breaking.during_restart(self.m, self.report, self.args, {}, {})
        self.assertEqual((self.m.cuts, self.failed()), (len(breaking.RESTART_CUTS), 0))

    def test_no_more_cuts_once_it_is_new(self):
        self.m.on_cut = lambda: self.versions.update(staged=None, booted="NEW")
        breaking.during_restart(self.m, self.report, self.args, {}, {})
        self.assertEqual((self.m.cuts, self.failed()), (1, 0))

    def test_unknown_version_after_a_cut(self):
        self.m.on_cut = lambda: self.versions.update(staged=None, booted=None)
        breaking.during_restart(self.m, self.report, self.args, {}, {})
        self.assertEqual(self.failed(), len(breaking.RESTART_CUTS))

    def test_download_over_before_the_cut(self):
        self.swap(breaking, "received", lambda m: 5)
        with self.assertRaises(breaking.Stop):
            breaking.during_download(self.m, self.report, self.args, {}, {})
        self.assertEqual(self.m.cuts, 0)

    def rounds(self, grows):
        size = [5000]

        def run(command, user=None, limit=60):
            if command == "bootc rollback":
                self.versions.update(staged=None, booted="OLD")
            size[0] += grows
            return 0, f"{size[0]}M\n", ""
        self.m.run = run
        self.swap(breaking.upgrade, "restart", lambda m: self.versions["staged"] and self.versions.update(staged=None, booted="NEW"))
        breaking.ten_rounds(self.m, self.report, self.args, {}, {})
        return self.failed()

    def test_ten_rounds(self):
        self.assertEqual(self.rounds(0), 0)
        self.assertEqual(self.report.count(breaking.compare.PASSED), 5 * breaking.ROUNDS + 1)

    def test_ten_rounds_that_fill_the_drive(self):
        self.assertEqual(self.rounds(100), 1)

    def test_every_step_is_in_a_part_and_has_a_title(self):
        used = {step for part in breaking.PARTS.values() for step in part}
        self.assertEqual(used, set(breaking.TITLES))
        for part in breaking.PARTS.values():
            self.assertEqual((part[0], part[-1]), (breaking.start, breaking.in_the_end))


if __name__ == "__main__":
    unittest.main()
