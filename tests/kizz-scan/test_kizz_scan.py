#!/usr/bin/env python3
"""Tests for Kizz Scan. They use a harmless made-up threat, never a real one.

With no ClamAV around, a stand-in engine is used. In the built image, run with
KIZZ_TEST_REAL=1 to use the real clamscan and a one-line threat list.
"""
import contextlib, importlib.machinery, importlib.util, io, json, os, pathlib, sys, tempfile, time, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
MARK = b"KIZZ-HARMLESS-TEST-THREAT"
REAL = os.environ.get("KIZZ_TEST_REAL") == "1"
SCRIPT = os.environ.get("KIZZ_SCAN_SCRIPT") or str(HERE.parents[1] / "system_files/usr/bin/kizz-scan")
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

    # ---------- what the window asks ----------

    def ask(self, *args):
        """The lines the window gets"""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(self.k, "stop_auto"), \
                mock.patch.object(self.k, "free_memory_mb", lambda: None):
            self.k.for_window(self.db, args[0], list(args[1:]))
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def outside(self):
        """Everything except the folder for files that were set aside, to see that nothing else is touched"""
        return {p: p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and "aside" not in p.parts and "state.sqlite" not in p.name}

    def test_window_scan_and_page(self):
        page, = self.ask("page")
        self.assertEqual((page["heading"], page["items"]), ("Nothing has been scanned yet", []))
        self.put("Downloads/bad.bin", MARK)
        self.put("Projects/<b>thing<b>.bin" if os.name != "nt" else "Projects/thing.bin", MARK)
        self.put("ok.txt")
        first, *_, last = self.ask("scan", "home")
        self.assertEqual(first, {"done": 0, "total": 3})
        self.assertTrue(last["trouble"])
        page, = self.ask("page")
        self.assertIn("2 dangerous", page["text"])
        aside, left = page["items"]
        self.assertEqual((aside["name"], aside["place"], bool(aside["id"]), aside["file"]), ("bad.bin", "Home/Downloads", True, ""))
        self.assertEqual((left["place"], left["id"], left["askDelete"], left["askRestore"]), ("Home/Projects", "", "", ""))
        self.assertEqual(self.k.unquoted(left["file"]), str(next((self.home / "Projects").iterdir())))
        self.assertEqual(page["heading"], "A dangerous file is still here")
        # The second step names the file, its folder, and that there is no way back
        for word in ("bad.bin", "Home/Downloads", "can't be brought back"):
            self.assertIn(word, aside["askDelete"])
        self.assertIn("found dangerous", aside["askRestore"])

    def test_window_restores(self):
        bad = self.put("Downloads/bad.bin", MARK)
        self.ask("scan", "downloads")
        key = self.k.list_aside()[0]["id"]
        bad.write_bytes(b"new file")
        self.assertIn("already a file", self.ask("restore", key)[0]["error"])
        self.assertEqual((bad.read_bytes(), len(self.k.list_aside())), (b"new file", 1))
        bad.unlink()
        self.assertIn("found dangerous", self.ask("restore", key)[0]["text"])
        self.assertEqual(bad.read_bytes(), MARK)
        page, = self.ask("page")
        self.assertEqual((page["heading"], page["items"][0]["name"]), ("1 file to be careful with", "bad.bin"))
        # The automatic scan leaves it there, and the list says why
        self.k.scan(self.db, [self.home], automatic=True)
        self.assertTrue(bad.exists())
        self.assertIn("You put this one back yourself", self.ask("page")[0]["items"][0]["why"])

    def test_status_says_what_is_true_now(self):
        for name in ("one.bin", "two.bin"):
            self.put("Downloads/" + name, MARK + name.encode())
        self.ask("scan", "downloads")
        status = self.k.status_text(self.db)
        self.assertEqual([status.count(w) for w in ("one.bin", "two.bin", "Set aside, so")], [1, 1, 2])
        one, two = (i["id"] for i in sorted(self.k.list_aside(), key=lambda i: i["path"]))
        self.ask("delete", one)
        self.ask("restore", two)
        status = self.k.status_text(self.db)
        self.assertNotIn("one.bin", status)
        self.assertNotIn("et aside", status)
        self.assertNotIn("Dangerous", status)
        self.assertIn("Be careful: two.bin (in Home/Downloads)", status)
        # Control Center: the heading and the line of the window, and no files
        short, page = self.k.status_text(self.db, short=True), self.ask("page")[0]
        self.assertEqual(short.splitlines(), [page["heading"], page["text"], *page["notes"]])
        self.assertNotIn(".bin", short)

    def test_status_before_the_first_scan(self):
        self.assertEqual(self.k.status_text(self.db, short=True).splitlines()[0], "Nothing has been scanned yet")
        self.assertNotIn("\n\n\n", self.k.status_text(self.db))

    def test_restore_copies_without_links(self):
        bad = self.put("Downloads/bad.bin", MARK)
        self.ask("scan", "downloads")
        with mock.patch.object(self.k.os, "link", side_effect=OSError(18, "other drive")):
            self.ask("restore", self.k.list_aside()[0]["id"])
        self.assertEqual((bad.read_bytes(), self.k.look_aside()), (MARK, ([], [])))

    def test_window_deletes_only_what_was_set_aside(self):
        self.put("Downloads/one.bin", MARK)
        self.put("Downloads/two.bin", MARK + b"2")
        keep = self.put("keep.txt")
        self.ask("scan", "downloads")
        before = self.outside()
        one, two = sorted(self.k.list_aside(), key=lambda i: i["path"])
        for key in ("00000000", "../" + one["id"], "../../state.sqlite", "..", ".", "", str(keep), self.k.quoted(keep), one["id"] + "/file",
                    one["id"].upper() + " ", one["id"] + "\n"):
            self.assertIn("error", self.ask("delete", key)[0], key)
        self.assertEqual(len(self.k.list_aside()), 2)
        self.assertIn("is deleted", self.ask("delete", one["id"])[0]["text"])
        self.assertIn("error", self.ask("delete", one["id"])[0])  # a second time
        self.assertEqual([i["id"] for i in self.k.list_aside()], [two["id"]])
        self.assertIn("text", self.ask("delete", two["id"])[0])
        self.assertEqual(self.ask("page")[0]["heading"], "What was found is gone")
        self.assertFalse((self.k.ASIDE / one["id"]).exists())
        self.assertEqual(self.outside(), before)

    def test_two_deletes_at_once(self):
        self.put("Downloads/bad.bin", MARK)
        self.ask("scan", "downloads")
        before, seen = self.outside(), self.k.look_aside()
        key = seen[0][0]["id"]
        self.assertIn("text", self.ask("delete", key)[0])
        with mock.patch.object(self.k, "look_aside", lambda: seen):  # the other one looked just before
            self.assertIn("already gone", self.ask("delete", key)[0]["error"])
        self.assertEqual(self.outside(), before)

    def test_missing_halves_keep_the_list_usable(self):
        for name in ("a.bin", "b.bin", "c.bin"):
            self.put("Downloads/" + name, MARK + name.encode())
        self.ask("scan", "downloads")
        a, b, c = (i["id"] for i in sorted(self.k.list_aside(), key=lambda i: i["path"]))
        (self.k.ASIDE / a / "file").unlink()
        (self.k.ASIDE / b / "info.json").write_text("{broken")
        (self.k.ASIDE / "not ours").mkdir()
        good, *rest = self.ask("page")[0]["items"]
        self.assertEqual(good["id"], c)
        items = {i["id"]: i for i in rest}
        self.assertEqual(set(items), {a, b})
        self.assertIn("isn't there any more", items[a]["why"])
        self.assertIn("can't be read", items[b]["why"])
        self.assertEqual((items[a]["askRestore"], items[b]["askRestore"]), ("", ""))
        self.assertIn("error", self.ask("restore", a)[0])
        self.assertIn("already gone", self.ask("delete", a)[0]["text"])
        self.assertIn("is deleted", self.ask("delete", b)[0]["text"])
        self.assertEqual([i["id"] for i in self.ask("page")[0]["items"]], [c])

    @unittest.skipIf(os.name == "nt", "needs Linux links")
    def test_links_among_the_set_aside(self):
        keep = self.put("keep.txt", b"mine")
        self.put("Downloads/a.bin", MARK)
        self.ask("scan", "downloads")
        key = self.k.list_aside()[0]["id"]
        file = self.k.ASIDE / key / "file"
        file.unlink()
        file.symlink_to(keep)
        other = self.home / "other"
        other.mkdir()
        (other / "file").write_bytes(b"mine too")
        (self.k.ASIDE / "abcdef01").symlink_to(other)
        item, = self.ask("page")[0]["items"]
        self.assertEqual((item["id"], item["askDelete"], item["askRestore"]), (key, "", ""))
        for what in ("delete", "restore"):
            for wrong in (key, "abcdef01"):
                self.assertIn("error", self.ask(what, wrong)[0])
        self.assertEqual((keep.read_bytes(), (other / "file").read_bytes()), (b"mine", b"mine too"))

    def test_stopped_never_sounds_finished(self):
        self.put("a.txt")
        self.k.scan(self.db, [self.home])
        for i in range(3):
            self.put(f"Downloads/{i}.txt")

        def stop_in(function):
            real = getattr(self.k, function)
            self.k.note(self.db, "last", None)  # two stops within a second look the same

            def stopped(*args):
                yield from ()
                raise KeyboardInterrupt
            with mock.patch.object(self.k, function, stopped if function == "find_files" else lambda *a: next(stopped())):
                answer = self.ask("scan", "downloads")[-1]
            self.assertEqual(getattr(self.k, function), real)
            page, = self.ask("page")
            self.assertIn("stopped before it finished", page["text"])
            self.assertNotIn("stopped", answer["text"])  # not twice
            self.assertEqual(page["heading"], "The last scan didn't finish")
            self.assertNotIn("Looks clean", page["text"])
        stop_in("find_files")
        stop_in("run_engine")
        # Before the scan has begun, the page still shows the one before. Then the message has to say it
        with mock.patch.object(self.k, "take_lock", side_effect=KeyboardInterrupt):
            self.assertIn("stopped before it finished", self.ask("scan", "downloads")[-1]["text"])
        # In the middle: some files were checked
        def some(paths, on_result):
            on_result(paths[0], "clean", "")
            raise KeyboardInterrupt
        with mock.patch.object(self.k, "run_engine", some):
            self.assertEqual(self.ask("scan", "downloads")[-1]["text"], "What it already checked is remembered.")
        self.assertNotIn("Looks clean", self.k.in_short({"done": False, "files": 2, "count": {"clean": 2, "careful": 0, "danger": 0, "unchecked": 0}})[1])

    def test_a_stopped_automatic_scan_keeps_the_last_results(self):
        self.put("Projects/thing.bin", MARK)
        self.k.scan(self.db, [self.home])
        before = self.k.read_note(self.db, "last")
        self.put("new.txt")
        with mock.patch.object(self.k, "run_engine", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.k.scan(self.db, [self.home], automatic=True)
        self.assertEqual(self.k.read_note(self.db, "last"), before)

    def test_window_questions_that_make_no_sense(self):
        for args in (("nonsense",), ("scan",), ("scan", "nonsense"), ("scan", "home", "/etc"), ("scan", "paths"), ("page", "x"), ("delete",)):
            answer, = self.ask(*args)
            self.assertIn("error", answer, args)
        self.assertIn("Can't find", self.ask("scan", "paths", self.k.quoted(self.home / "gone"))[0]["error"])
        self.assertIn("isn't there", self.ask("show", self.k.quoted(self.home / "gone"))[0]["error"])

    def test_show_gives_one_safe_address(self):
        odd = self.put("a b;$(x) %.txt")
        with mock.patch.object(self.k.subprocess, "run") as run:
            run.return_value.returncode = 0
            self.assertEqual(self.ask("show", self.k.quoted(odd)), [{"text": ""}])
        command = run.call_args.args[0]
        self.assertTrue(command[-2].startswith("file://") and command[-2].endswith("a%20b%3B%24%28x%29%20%25.txt"), command)
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_plain_windows_without_ours(self):
        self.k.WINDOW = str(self.root / "missing")
        self.assertFalse(self.k.own_window([]))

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
