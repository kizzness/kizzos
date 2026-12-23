#!/usr/bin/env python3
"""Tests for Kizz Scan. They use a harmless made-up threat, never a real one.

With no ClamAV around, a stand-in engine is used. In the built image, run with
KIZZ_TEST_REAL=1 to use the real clamscan and a one-line threat list.
"""
import importlib.machinery, importlib.util, json, os, pathlib, sys, tempfile, time, unittest

HERE = pathlib.Path(__file__).resolve().parent
MARK = b"KIZZ-HARMLESS-TEST-THREAT"
REAL = os.environ.get("KIZZ_TEST_REAL") == "1"
SCRIPT = os.environ.get("KIZZ_SCAN_SCRIPT") or str(HERE.parent / "system_files/usr/bin/kizz-scan")
sys.dont_write_bytecode = True


class Scan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name).resolve()
        self.home, lists = self.root / "home", self.root / "lists"
        self.down = self.home / "Downloads"
        self.down.mkdir(parents=True)
        lists.mkdir()
        (lists / "test.ndb").write_text(f"Kizz.Test:0:*:{MARK.hex()}\n")
        os.environ.update(KIZZ_SCAN_DATA=str(self.root / "data"), KIZZ_SCAN_DB=str(lists),
                          KIZZ_SCAN_ENGINE=json.dumps(["clamscan"] if REAL else [sys.executable, str(HERE / "fake_clamscan.py")]))
        loader = importlib.machinery.SourceFileLoader("kizz_scan", SCRIPT)
        spec = importlib.util.spec_from_loader("kizz_scan", loader)
        self.k = importlib.util.module_from_spec(spec)
        loader.exec_module(self.k)
        self.k.HOME = self.home
        self.k.downloads = lambda: self.down
        self.db = self.k.open_state()

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def put(self, name, data=b"hello"):
        p = self.home / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def test_clean(self):
        self.put("Downloads/a.txt")
        self.put("Downloads/empty.txt", b"")
        self.put("Downloads/odd: name FOUND.txt" if os.name != "nt" else "Downloads/odd name FOUND.txt")
        r = self.k.scan(self.db, [self.down])
        self.assertEqual((r["count"]["clean"], r["found"], r["done"]), (3, [], True))
        self.assertIn("Looks clean", self.k.summary(r))

    def test_bad_download_is_set_aside_and_restored(self):
        bad = self.put("Downloads/bad.bin", b"x" * 50 + MARK)
        r = self.k.scan(self.db, [self.down])
        self.assertEqual(r["count"]["danger"], 1)
        self.assertFalse(bad.exists())
        item, = self.k.list_aside()
        self.k.restore(self.db, item["id"])
        self.assertEqual(bad.read_bytes(), b"x" * 50 + MARK)
        self.assertEqual(self.k.list_aside(), [])
        # The user's choice sticks
        r = self.k.scan(self.db, [self.down])
        self.assertTrue(bad.exists())
        self.assertEqual((r["count"]["danger"], r["count"]["careful"]), (0, 1))

    def test_restore_never_overwrites(self):
        bad = self.put("Downloads/bad.bin", MARK)
        self.k.scan(self.db, [self.down])
        bad.write_bytes(b"new file")
        with self.assertRaises(self.k.Problem):
            self.k.restore(self.db, self.k.list_aside()[0]["id"])
        self.assertEqual(bad.read_bytes(), b"new file")
        self.assertEqual(len(self.k.list_aside()), 1)

    def test_projects_are_reported_not_moved(self):
        p = self.put("Projects/Distinction/thing.bin", MARK)
        r = self.k.scan(self.db, [self.home])
        self.assertEqual(r["count"]["danger"], 1)
        self.assertTrue(p.exists())
        self.assertEqual(self.k.list_aside(), [])

    def test_old_finds_stay_visible(self):
        p = self.put("Projects/thing.bin", MARK)
        for _ in range(2):
            self.k.scan(self.db, [self.home], automatic=True)
        self.assertIn("thing.bin", self.k.status_text(self.db))
        p.unlink()
        self.assertNotIn("thing.bin", self.k.status_text(self.db))

    def test_marks_for_files(self):
        self.put("Downloads/my file.txt")
        self.put("Documents/private.txt")
        self.put("Projects/thing.bin", MARK)
        self.put("Downloads/bad.bin", MARK)
        self.k.scan(self.db, [self.home], automatic=True)
        lines = (self.root / "data/marks/list").read_text().splitlines()
        # Not listed: clean files outside Downloads, and the file that was set aside
        self.assertEqual(sorted((l.split()[0], l.split()[3].rpartition("/")[2].rpartition("%5C")[2]) for l in lines),
                         [("clean", "my%20file.txt"), ("danger", "thing.bin")])
        self.assertTrue(all(len(l.split(" ")) == 4 for l in lines))

    def test_auto_only_checks_new_and_changed(self):
        a = self.put("a.txt")
        self.put("b.txt")
        self.put(".cache/junk")
        go = lambda: self.k.scan(self.db, [self.down, self.home], automatic=True)["files"]
        self.assertEqual(go(), 2)
        self.assertEqual(go(), 0)
        a.write_bytes(b"changed and longer")
        self.assertEqual(go(), 1)
        self.db.execute("UPDATE files SET at = at - ?", (self.k.AGAIN_AFTER + 1,))
        self.assertEqual(go(), 2)

    def test_too_big_is_never_called_clean(self):
        self.k.BIGGEST = 10
        self.put("Downloads/big.bin", b"x" * 11)
        r = self.k.scan(self.db, [self.down])
        self.assertEqual((r["count"]["unchecked"], r["count"]["clean"]), (1, 0))
        self.assertNotIn("Looks clean. Nothing bad found in 1", self.k.summary(r))

    def test_only_unchecked_does_not_sound_clean(self):
        self.k.BIGGEST = 10
        self.put("Downloads/big.bin", b"x" * 11)
        self.assertNotIn("Looks clean", self.k.summary(self.k.scan(self.db, [self.down])))

    def test_broken_engine_is_a_problem(self):
        self.put("Downloads/a.txt")
        self.k.CLAMSCAN = [sys.executable, "-c", "raise SystemExit(9)"]
        with self.assertRaises(self.k.Problem):
            self.k.scan(self.db, [self.down])
        self.assertFalse(self.k.read_note(self.db, "last")["done"])

    def test_interrupt_keeps_progress(self):
        for i in range(5):
            self.put(f"Downloads/{i}.txt")

        def stop(done, total):
            if done == 2:
                raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.k.scan(self.db, [self.home], automatic=True, progress=stop)
        self.assertEqual(self.k.scan(self.db, [self.home], automatic=True)["files"], 3)

    def test_judge(self):
        j = lambda v: self.k.judge(v)[0]
        self.assertEqual([j("OK"), j("Win.Test-1 FOUND"), j("Heuristics.Phishing.X FOUND"),
                          j("Heuristics.Limits.Exceeded.MaxFileSize FOUND"), j("Can't open file ERROR")],
                         ["clean", "danger", "careful", "unchecked", "unchecked"])

    def test_auto_skips_politely(self):
        self.put("a.txt")
        for name, value in (("on_battery", True), ("busy_app", True)):
            before = getattr(self.k, name)
            setattr(self.k, name, lambda value=value: value)
            self.k.auto(self.db)
            self.assertIsNone(self.k.read_note(self.db, "last"))
            setattr(self.k, name, before)
        self.k.on_battery = self.k.busy_app = lambda: False
        self.k.free_memory_mb = lambda: 100
        self.k.auto(self.db)
        self.assertIn("memory", self.k.read_note(self.db, "skipped")["why"])
        self.assertIn("skipped", self.k.status_text(self.db))

    def test_battery(self):
        def supply(name, **files):
            d = self.root / "power" / name
            d.mkdir(parents=True, exist_ok=True)
            for k, v in files.items():
                (d / k).write_text(v)
        check = lambda: self.k.on_battery(str(self.root / "power"))
        self.assertFalse(check())
        supply("mouse", type="Battery", scope="Device")
        self.assertFalse(check())
        supply("BAT0", type="Battery")
        supply("AC", type="Mains", online="0")
        self.assertTrue(check())
        supply("AC", type="Mains", online="1")
        self.assertFalse(check())

    @unittest.skipIf(os.name == "nt", "needs Linux links")
    def test_links_are_not_followed(self):
        outside = self.root / "outside.bin"
        outside.write_bytes(MARK)
        (self.down / "link").symlink_to(outside)
        self.assertEqual(self.k.scan(self.db, [self.down])["files"], 0)
        self.assertTrue(outside.exists())

    @unittest.skipIf(os.name == "nt", "needs Linux names")
    def test_line_break_in_name(self):
        self.put("Downloads/a\nb.txt", MARK)
        r = self.k.scan(self.db, [self.down])
        self.assertEqual(r["count"]["unchecked"], 1)


if __name__ == "__main__":
    unittest.main()
