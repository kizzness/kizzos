#!/usr/bin/env python3
"""Tests for kizz-care, with a pretend home folder. They try hard to make it delete the wrong thing."""
import contextlib, importlib.machinery, importlib.util, io, json, os, pathlib, subprocess, sys, tempfile, time, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = os.environ.get("KIZZ_CARE_SCRIPT") or str(HERE.parents[1] / "system_files/usr/bin/kizz-care")
WINDOWS = os.name == "nt"
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
DAY = 86400


def load():
    loader = importlib.machinery.SourceFileLoader("kizz_care", SCRIPT)
    k = importlib.util.module_from_spec(importlib.util.spec_from_loader("kizz_care", loader))
    loader.exec_module(k)
    return k


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name).resolve()
        self.home, self.k = self.root / "home", load()
        self.home.mkdir()
        if WINDOWS:
            from pretend_linux import PretendLinux
            self.k.os = self.os = PretendLinux()
        else:
            self.os = os
            if os.geteuid() == 0:
                self.skipTest("run as a normal user")
        self.k.home = lambda: str(self.home)
        # Files made just now can't get an old "changed" time on Linux, so the clock runs ahead instead
        self.k.now = lambda: time.time() + 3 * DAY
        self.k.PROC = str(self.root / "proc")
        self.program(1, "init")
        # Never the real ones, whatever goes wrong in a test
        self.asked = []
        self.answers = {}
        self.k.run = self.run_pretend
        self.k.SYSTEM_CACHE = str(self.root / "system")
        self.k.HISTORY = str(self.root / "history.json")
        self.k.PAUSED, self.k.WENT_BACK = str(self.root / "paused"), str(self.root / "went-back")
        self.k.WAITING = str(self.root / "waiting")
        self.k.SINCE = str(self.root / "last-update")

    def run_pretend(self, cmd, timeout=20):
        self.asked.append(cmd)
        for start, answer in self.answers.items():
            if " ".join(cmd).startswith(start):
                return answer
        return -1, ""

    def program(self, number, name):
        p = self.root / "proc" / str(number)
        (p / "fd").mkdir(parents=True)
        (p / "comm").write_text(name + "\n")

    def put(self, name, data=b"x" * 1000, top=None):
        p = (top or self.home) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def fresh(self, path):
        later = self.k.now() - 3600
        os.utime(path, (later, later))

    def link(self, target, name):
        name = pathlib.Path(name)
        name.parent.mkdir(parents=True, exist_ok=True)
        if WINDOWS:
            try:
                self.os.link(target, name)
            except NotImplementedError:
                self.skipTest("links to files need Linux")
        else:
            os.symlink(target, name)

    def move(self, old, new):
        os.rename(old, new)
        if WINDOWS:
            self.os.moved(str(old), str(new))

    def clean(self, *items, before=None):
        return self.k.clean(list(items), self.k.now() if before is None else before)

    def item(self, name):
        return next(i for i in self.k.storage()["items"] if i["id"] == name)


class Caches(Base):
    CACHE = ".cache/BraveSoftware/Brave-Origin/Default/Cache/Cache_Data"

    def test_browser_only_loses_its_cache(self):
        gone = [self.put(f"{self.CACHE}/abc_0"), self.put(".cache/BraveSoftware/Brave-Origin/Profile 2/Code Cache/js/x")]
        stays = [self.put(".config/BraveSoftware/Brave-Origin/Default/Cookies"), self.put(".cache/BraveSoftware/Brave-Origin/Default/Other/x"),
                 self.put(".cache/BraveSoftware/Brave-Origin/My Things/Cache/x"), self.put(".cache/some-app/unsaved.txt"),
                 self.put(".cache/spotify/song"), self.put("Documents/Cache/letter.txt")]
        self.assertGreaterEqual(self.item("browser")["bytes"], 2000)
        r = self.clean("browser")
        self.assertTrue(r["ok"], r)
        self.assertFalse([p for p in gone if p.exists()])
        self.assertFalse([p for p in stays if not p.exists()])
        self.assertTrue((self.home / self.CACHE).is_dir())

    def test_measuring_changes_nothing(self):
        self.put(f"{self.CACHE}/a"); self.put(".cache/thumbnails/large/a.png"); self.put(".cache/mesa_shader_cache/ab/c")
        self.trash("old.txt")
        before = sorted((str(p), p.stat().st_mtime) for p in self.home.rglob("*"))
        self.k.storage()
        self.assertEqual(before, sorted((str(p), p.stat().st_mtime) for p in self.home.rglob("*")))
        self.assertFalse(any("--noninteractive" in c or "cleanup" in c for c in self.asked))

    trash = lambda self, name: (self.put(f".local/share/Trash/files/{name}"),
                                self.put(f".local/share/Trash/info/{name}.trashinfo", b"[Trash Info]\nPath=/x\nDeletionDate=2026-01-01T00:00:00\n"))

    def test_recent_files_stay_and_are_not_counted(self):
        new, old = self.put(f"{self.CACHE}/new"), self.put(f"{self.CACHE}/old")
        self.fresh(new)
        size = self.item("browser")["bytes"]
        r = self.clean("browser")
        self.assertTrue(new.exists() and not old.exists())
        self.assertEqual(r["bytes"], size)

    def test_open_files_stay(self):
        busy, loaded, old = self.put(f"{self.CACHE}/busy"), self.put(f"{self.CACHE}/loaded"), self.put(f"{self.CACHE}/old")
        st = os.stat(busy)
        self.k.in_use = lambda: ({(st.st_dev, st.st_ino)}, {os.stat(loaded).st_ino})
        self.clean("browser")
        self.assertTrue(busy.exists() and loaded.exists() and not old.exists())

    @unittest.skipIf(WINDOWS, "needs a real /proc")
    def test_open_files_are_found(self):
        import mmap
        self.k.PROC = "/proc"
        a, b, c = (self.put(f".cache/mesa_shader_cache/{n}") for n in "abc")
        with open(b, "rb") as f:
            loaded = mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ)
        with open(a, "rb"):
            self.clean("apps")
        loaded.close()
        self.assertTrue(a.exists() and b.exists() and not c.exists())

    def test_open_browser_is_left_alone(self):
        p = self.put(f"{self.CACHE}/a")
        self.program(77, "brave")
        self.assertFalse(self.item("browser")["ready"])
        r = self.clean("browser")
        self.assertFalse(r["ok"])
        self.assertTrue(p.exists())

    def test_without_a_list_of_programs_nothing_goes(self):
        p, q = self.put(f"{self.CACHE}/a"), self.put(".cache/thumbnails/large/a.png")
        self.k.PROC = str(self.root / "nothing")
        self.assertFalse(self.clean("browser", "thumbnails", "apps")["ok"])
        self.assertTrue(p.exists() and q.exists())

    def test_links_never_lead_out(self):
        mine = self.put("Documents/project/save.rbxl")
        for place in (".cache/thumbnails", ".cache/mesa_shader_cache/deep/er", ".cache/BraveSoftware/Brave-Origin/Default/Cache",
                      ".cache/plasmashell"):
            self.link(mine.parent, self.home / place)
        # The path of a cleaned folder continues below the last link
        self.put("Documents/project/qmlcache/x")
        r = self.clean("thumbnails", "apps", "browser")
        self.assertTrue(mine.exists() and (mine.parent / "qmlcache/x").exists())
        self.assertEqual(r["bytes"], 0)

    def test_the_cache_folder_itself_is_a_link(self):
        mine = self.put("Other/thumbnails/photo.jpg")
        self.link(self.home / "Other", self.home / ".cache")
        self.assertFalse(self.clean("thumbnails")["ok"])
        self.assertTrue(mine.exists())
        self.assertFalse(self.item("thumbnails")["ready"])

    def test_link_to_a_file(self):
        mine = self.put("Documents/a.txt")
        self.link(mine, self.home / ".cache/thumbnails/large/a.png")
        self.clean("thumbnails")
        self.assertTrue(mine.exists())

    def swap_when(self, reached, action):
        """Runs action once, at the moment kizz-care looks at that name"""
        real, done = self.k.where, []

        def where(fd):
            if not done and any(p.name == reached for p in pathlib.Path(real(fd)).glob("*")):
                done.append(1)
                action()
            return real(fd)
        self.k.where = where
        return done

    def test_folder_replaced_by_a_link_while_cleaning(self):
        mine = self.put("Documents/project/a_0")
        inside = self.put(".cache/mesa_shader_cache/ab/a_0")

        def swap():
            self.move(inside.parent, self.root / "aside")
            self.link(mine.parent, inside.parent)
        done = self.swap_when("a_0", swap)
        self.clean("apps")
        self.assertTrue(done)
        self.assertTrue(mine.exists())
        # The folder left the cache, so what is in it is left alone too
        self.assertTrue((self.root / "aside/a_0").exists())

    def test_file_changed_at_the_last_moment_stays(self):
        p = self.put(".cache/mesa_shader_cache/ab/a_0")
        real = self.k.may_go
        self.k.may_go = lambda *a: (real(*a), self.fresh(p))[0]
        self.assertEqual(self.clean("apps")["bytes"], 0)
        self.assertTrue(p.exists())

    def test_odd_names(self):
        names = ["-rf", "a b", "ü", "$(id)", "%2e%2e", "..x", "'q'"] + ([] if WINDOWS else ["a\nb", '"', "*", "x\\y", os.fsdecode(b"\xff\xfe")])
        files = [self.put(f".cache/thumbnails/normal/{n}") for n in names]
        self.assertTrue(self.clean("thumbnails")["ok"])
        self.assertFalse([p for p in files if p.exists()])

    def test_missing_folders(self):
        s = self.k.storage()
        self.assertEqual({i["id"]: i["bytes"] for i in s["items"] if i["id"] in ("trash", "thumbnails", "browser", "apps", "system")},
                         dict(trash=0, thumbnails=0, browser=0, apps=0, system=0))
        self.assertEqual(self.clean("trash", "thumbnails", "browser", "apps", "system"), {"ok": True, "bytes": 0, "text": "Nothing was deleted."})
        self.assertEqual(list(self.home.iterdir()), [])

    def test_a_file_where_a_folder_should_be(self):
        p = self.put(".cache/thumbnails")
        self.assertFalse(self.clean("thumbnails")["ok"])
        self.assertTrue(p.exists())

    @unittest.skipUnless(WINDOWS, "needs pretend owners and drives")
    def test_other_drives_and_owners_are_left_alone(self):
        other, theirs, mine = self.put(".cache/thumbnails/disk/a"), self.put(".cache/thumbnails/x/theirs"), self.put(".cache/thumbnails/x/mine")
        self.os.drives[str(other.parent)] = 99
        self.os.owners[str(theirs)] = 0
        self.clean("thumbnails")
        self.assertTrue(other.exists() and theirs.exists() and not mine.exists())

    def test_only_the_cache_folder_is_accepted(self):
        for parts in ((".cache",), ("Documents", "x"), (".local", "share")):
            with self.assertRaises(self.k.Refused):
                self.k.cache_job([parts], True)
        for parts in self.k.THUMBNAILS + self.k.APPS + [self.k.BRAVE]:
            self.assertTrue(parts[0] == ".cache" and len(parts) > 1 and ".." not in parts)

    def test_fixed_list_of_items(self):
        for bad in (["clean"], ["clean", "downloads"], ["clean", "trash", "../x"], ["clean", "all"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
                self.k.main(bad)
            self.assertEqual(e.exception.code, 2)


class Bin(Base):
    def setUp(self):
        super().setUp()
        self.bin = self.home / ".local/share/Trash"

    def trash(self, name, data=b"x" * 1000, record=b"[Trash Info]\nPath=/home/me/thing\nDeletionDate=2026-01-01T00:00:00\n"):
        p = self.put(f".local/share/Trash/files/{name}", data)
        top = name.split("/")[0]
        return p, self.put(f".local/share/Trash/info/{top}.trashinfo", record)

    def left(self):
        return sorted(p.relative_to(self.bin).as_posix() for p in self.bin.rglob("*") if p.is_file() or p.is_symlink())

    def test_empties_files_and_records(self):
        self.trash("a.txt"); self.trash("folder/deep/b.txt"); self.trash(".hidden"); self.trash("x.trashinfo")
        size = self.item("trash")["bytes"]
        self.assertGreaterEqual(size, 4000)
        r = self.clean("trash")
        self.assertEqual((r["ok"], self.left()), (True, []))
        self.assertEqual(r["bytes"], size)
        self.assertEqual([p.name for p in (self.bin / "files").iterdir()] + [p.name for p in (self.bin / "expunged").iterdir()], [])

    def test_only_what_was_there_when_measured(self):
        self.trash("old")
        measured = self.k.now()
        new = self.trash("new")
        os.utime(new[1], (measured + 60, measured + 60))
        self.clean("trash", before=measured)
        self.assertEqual(self.left(), ["files/new", "info/new.trashinfo"])

    def test_things_without_a_valid_record_stay(self):
        self.put(".local/share/Trash/files/lost.txt")
        self.trash("broken", record=b"nonsense")
        self.assertIn("2 things without a record", self.item("trash")["note"])
        self.clean("trash")
        self.assertEqual(self.left(), ["files/broken", "files/lost.txt", "info/broken.trashinfo"])

    def test_records_with_tricky_names(self):
        keep = [self.put(".local/share/Trash/keep.txt"), self.put(".local/share/keep.txt"), self.put("Documents/keep.txt")]
        for name in (".trashinfo", "..trashinfo") + (() if WINDOWS else ("...trashinfo",)):
            self.put(f".local/share/Trash/info/{name}", b"[Trash Info]\nPath=../../../Documents\n")
        self.put(".local/share/Trash/files/x")
        self.clean("trash")
        self.assertTrue(all(p.exists() for p in keep))
        self.assertTrue((self.bin / "files/x").exists() and (self.bin / "info").exists())

    def test_links_in_the_bin_are_removed_not_followed(self):
        mine = self.put("Documents/project/save.rbxl")
        self.trash("folder/a")
        self.link(mine.parent, self.bin / "files/link")
        self.link(mine.parent, self.bin / "files/folder/link")
        self.put(".local/share/Trash/info/link.trashinfo", b"[Trash Info]\nPath=/x\n")
        self.clean("trash")
        self.assertTrue(mine.exists())
        self.assertEqual(list((self.bin / "files").iterdir()), [])

    def test_the_bin_or_its_parts_are_links(self):
        for part in ("", "files", "info", "expunged"):
            with self.subTest(part=part or "Trash"):
                self.setUp()
                mine = [self.put("Documents/files/a"), self.put("Documents/a"),
                        self.put("Documents/info/a.trashinfo", b"[Trash Info]\nPath=/x\n"), self.put("Documents/a.trashinfo", b"[Trash Info]\nPath=/x\n")]
                if part:
                    self.trash("a")
                    if (self.bin / part).exists():
                        os.rename(self.bin / part, self.root / part)
                    self.link(self.home / "Documents", self.bin / part)
                else:
                    self.link(self.home / "Documents", self.bin)
                self.assertFalse(self.clean("trash")["ok"])
                self.assertTrue(all(p.exists() for p in mine))

    def test_put_back_while_emptying(self):
        first, _ = self.trash("folder/a_0")
        real, done = self.k.erase, []

        def erase(at, name):
            if not done:  # it was moved aside, so a restore in the file manager finds nothing, instead of half a folder
                done.append((self.bin / "files/folder").exists() or (self.bin / "info/folder.trashinfo").exists())
            return real(at, name)
        self.k.erase = erase
        self.clean("trash")
        self.assertEqual(done, [False])
        self.assertEqual(self.left(), [])

    def test_moved_out_while_deleting(self):
        self.trash("folder/sub/a_0")
        real, done = self.k.where, []

        def where(fd):
            place = pathlib.Path(real(fd))
            if not done and place.name == "sub":
                done.append(1)
                self.move(place, self.home / "rescued")
            return real(fd)
        self.k.where = where
        self.assertFalse(self.clean("trash")["ok"])
        self.assertTrue((self.home / "rescued/a_0").exists())

    def test_read_only_folder(self):
        p, _ = self.trash("folder/inner/a")
        for f in (p.parent, p.parent.parent):
            (self.os if WINDOWS else os).chmod(str(f), 0o500)
        r = self.clean("trash")
        self.assertEqual((r["ok"], self.left()), (True, []))

    @unittest.skipUnless(WINDOWS, "needs pretend owners and drives")
    def test_what_cannot_go_completely_stays_whole(self):
        a, _ = self.trash("folder/theirs/a")
        b, _ = self.trash("folder/b")
        c, _ = self.trash("disk/part/c")
        d, _ = self.trash("fine")
        self.os.owners[str(a.parent)] = 0
        self.os.drives[str(c.parent)] = 99
        r = self.clean("trash")
        self.assertIn("2 things from the bin couldn't be deleted", r["text"])
        self.assertTrue(a.exists() and b.exists() and c.exists() and not d.exists())
        self.assertEqual(len(list((self.bin / "info").iterdir())), 2)

    @unittest.skipUnless(WINDOWS, "needs a file that can't be deleted")
    def test_stuck_file_is_reported_and_tried_again(self):
        self.trash("folder/a"); self.trash("folder/b")
        self.k.uuid = mock.Mock(uuid4=lambda: mock.Mock(hex="aside"))
        self.os.stuck.add(str(self.bin / "expunged/aside/a"))
        self.assertFalse(self.clean("trash")["ok"])
        self.assertEqual(self.left(), ["expunged/aside/a"])
        self.os.stuck.clear()
        self.assertTrue(self.clean("trash")["ok"])
        self.assertEqual(self.left(), [])

    def test_slow_copy_keeps_its_record(self):
        (self.bin / "files").mkdir(parents=True)
        old = self.put(".local/share/Trash/info/gone.trashinfo", b"[Trash Info]\nPath=/x\n")
        new = self.put(".local/share/Trash/info/coming.trashinfo", b"[Trash Info]\nPath=/x\n")
        self.fresh(new)
        self.clean("trash")
        self.assertTrue(new.exists() and not old.exists())

    def test_list_of_sizes(self):
        self.trash("a b/x")
        self.put(".local/share/Trash/files/stays/x")
        self.put(".local/share/Trash/directorysizes", b"5 1 a%20b\n6 1 stays\nnonsense\n")
        self.clean("trash")
        self.assertEqual((self.bin / "directorysizes").read_bytes(), b"6 1 stays\n")
        self.assertEqual([p.name for p in self.bin.iterdir() if p.name.startswith("directorysizes.")], [])

    def test_swapped_for_something_else(self):
        """A new thing takes the place of an old one between looking and deleting"""
        p, record = self.trash("a")
        real = self.k.item_size

        def item_size(at, name, *more, **kinds):
            size = real(at, name, *more, **kinds)
            os.unlink(p)
            (self.root / "other").write_bytes(b"new")
            os.replace(self.root / "other", p)
            return size
        self.k.item_size = item_size
        self.assertFalse(self.clean("trash")["ok"])
        self.assertEqual((p.read_bytes(), record.exists()), (b"new", True))

    def test_very_deep_folder(self):
        self.k.DEEPEST = 10
        p, _ = self.trash("deep/" + "d/" * 15 + "x")
        self.assertFalse(self.clean("trash")["ok"])
        self.assertTrue(p.exists())


class Commands(Base):
    DRY = ("Looking for matches…\n\n\n   \t   \tID\tBranch\tOp\n 1.\t   \torg.kde.Platform\t6.8\tr\n 2.\t   \torg.kde.Platform.Locale\t6.8\tr\n\n"
           "Proceed with these changes to the system installation? [Y/n]: n\n")
    LIST = "org.kde.Platform/x86_64/6.8\t1.1\u00a0GB\norg.kde.Platform.Locale/x86_64/6.8\t400.5\u00a0MB\norg.used.Runtime/x86_64/1\t9\u00a0GB\n"

    def flatpak(self, listing):
        self.answers = {"flatpak uninstall --system --unused --noninteractive": (0, ""), "flatpak uninstall --system --unused": (1, self.DRY),
                        "flatpak uninstall --user --unused": (0, "Nothing unused to uninstall\n"), "flatpak list --system": (0, listing)}

    def test_unused_runtimes(self):
        self.flatpak(self.LIST)
        self.assertEqual(self.item("runtimes")["bytes"], 1_500_500_000)
        self.assertFalse(any("--noninteractive" in c for c in self.asked))
        self.assertEqual(self.clean("runtimes"), {"ok": True, "bytes": 1_500_500_000, "text": "Deleted 1.5 GB."})
        self.assertEqual([c for c in self.asked if "--noninteractive" in c], [["flatpak", "uninstall", "--system", "--unused", "--noninteractive"]])

    def test_unknown_size_is_said(self):
        self.flatpak(self.LIST.replace("1.1", "?"))
        i = self.item("runtimes")
        self.assertEqual((i["bytes"], i["ready"]), (None, True))
        self.assertEqual(self.clean("runtimes")["text"], "Cleaned up.")

    def test_flatpak_does_not_answer(self):
        i = self.item("runtimes")
        self.assertEqual((i["bytes"], i["ready"]), (None, False))
        self.assertIn("Couldn't check", i["why"])
        self.assertFalse(self.clean("runtimes")["ok"])
        self.assertFalse(any("--noninteractive" in c for c in self.asked))

    def test_system_downloads_never_touch_versions(self):
        self.put("repomd/list", top=self.root / "system")
        self.answers = {"rpm-ostree cleanup": (0, "")}
        self.assertTrue(self.clean("system")["ok"])
        self.assertEqual(self.asked, [["rpm-ostree", "cleanup", "--repomd"]])
        self.answers = {}
        self.assertFalse(self.clean("system")["ok"])

    def test_earlier_versions(self):
        self.assertEqual(self.item("history")["bytes"], 0)
        self.assertEqual([c for c in self.asked if c[0] == "kizz-history"], [])
        (self.root / "history.json").write_text(json.dumps({"available": True, "versions": 3, "used_bytes": 5}), encoding="utf-8")
        self.answers = {"kizz-history space --json": (0, json.dumps({"used_bytes": 40_000_000_000})), "kizz-history clear": (0, "")}
        self.assertEqual((self.item("history")["bytes"], self.item("history")["ready"]), (40_000_000_000, True))
        self.assertNotIn(["kizz-history", "clear"], self.asked)
        self.assertEqual(self.clean("history"), {"ok": True, "bytes": 40_000_000_000, "text": "Deleted 40.0 GB."})
        self.answers["kizz-history clear"] = (3, "")  # the password was cancelled
        self.assertEqual(self.clean("history"), {"ok": False, "bytes": 0, "text": "Nothing was deleted. The earlier versions are still there."})
        self.answers, self.asked[:] = {}, []
        self.assertFalse(self.item("history")["ready"])
        self.assertFalse(self.clean("history")["ok"])
        self.assertNotIn(["kizz-history", "clear"], self.asked)

    def test_one_problem_does_not_stop_the_rest(self):
        self.put(".cache/thumbnails/x/a.png")
        r = self.clean("runtimes", "thumbnails")
        self.assertGreater(r["bytes"], 0)
        self.assertIn("Deleted less than 1 MB. Unused app parts: Couldn't check", r["text"])


class Downloads(Base):
    def test_biggest_files_are_shown_and_never_offered(self):
        self.k.MB = 1
        for i in range(5):
            self.put(f"Downloads/{i}\u202e.iso" if i == 4 else f"Downloads/{i}.iso", b"x" * 8192 * (i + 1))
        d = self.k.storage()["downloads"]
        self.assertEqual([f["name"] for f in d["files"]], ["4 .iso", "3.iso", "2.iso"])
        self.clean(*self.k.ITEMS)
        self.assertEqual(len(list((self.home / "Downloads").iterdir())), 5)

    def test_other_place_and_no_place(self):
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.home / ".config")}):
            (self.home / "Stuff").mkdir()
            self.put(".config/user-dirs.dirs", b'XDG_DOWNLOAD_DIR="$HOME/Stuff"\n')
            self.assertEqual(self.k.downloads_folder(), str(self.home / "Stuff"))
            self.put(".config/user-dirs.dirs", b'XDG_DOWNLOAD_DIR="$HOME/"\n')
            self.assertIsNone(self.k.downloads_folder())


def boxed(values):
    return {k: {"type": "x", "data": v} for k, v in values.items()}


class Health(Base):
    def setUp(self):
        super().setUp()
        self.k.POWER, self.k.HWMON = self.root / "power", self.root / "hwmon"
        self.k.PRESSURE, self.k.MEMINFO = self.root / "pressure", self.root / "meminfo"

    def drive(self, face, smart, **drive):
        data = {"/a": {"org.freedesktop.UDisks2.Drive": boxed({"Model": "SSD 1", "Removable": False, "ConnectionBus": "", **drive}), face: boxed(smart)},
                "/b": {"org.freedesktop.UDisks2.Drive": boxed({"Model": "Stick", "ConnectionBus": "usb"})}, "/c": {}}
        self.answers["busctl"] = 0, json.dumps({"type": "a{oa{sa{sv}}}", "data": [data]})
        return self.k.check_drive()

    def test_nothing_readable_is_never_ok(self):
        self.k.drive_space = mock.Mock(side_effect=OSError)
        self.k.os.statvfs = mock.Mock(side_effect=OSError) if WINDOWS else self.k.os.statvfs
        h = self.k.health()
        self.assertEqual({c["status"] for c in h["checks"] if c["id"] != "backup"}, {"unknown"}, h)
        self.assertTrue(all(c["text"].startswith("Couldn't check") for c in h["checks"] if c["id"] != "backup"))
        self.assertEqual((h["status"], h["summary"]), ("unknown", "Couldn't check anything."))

    def test_nonsense_is_never_ok(self):
        self.k.drive_space = lambda: (0, 0)
        for name in ("pressure", "meminfo"):
            self.put(name, b"\xff\x00nonsense", top=self.root)
        self.put("power/BAT0/type", b"Battery\n", top=self.root)
        self.put("hwmon/hwmon0/name", b"coretemp\n", top=self.root)
        self.put("hwmon/hwmon0/temp1_input", b"hot\n", top=self.root)
        self.put(".local/state/kizz-backup/last.json", b"[]")
        for answer in ("", "nonsense", "[]", "{}", "null", '{"data": []}', '{"data": [[]]}', '{"deployments": {}}', '{"deployments": [1]}', "[1]", "[{}]"):
            with self.subTest(answer=answer):
                self.k.run = lambda cmd, timeout=20: (0, answer)
                bad = [c for c in self.k.health()["checks"] if c["status"] != "unknown" and not (c["id"] == "services" and answer in ("[]", "{}"))]
                self.assertEqual(bad, [])

    def test_space(self):
        for free, status in ((60, "ok"), (9, "notice"), (2, "problem")):
            self.k.drive_space = lambda: (free * 10 ** 9, 119 * 10 ** 9)
            self.assertEqual(self.k.check_space()[0], status)

    def test_drive(self):
        ata, nvme = "org.freedesktop.UDisks2.Drive.Ata", "org.freedesktop.UDisks2.NVMe.Controller"
        fine = {"SmartUpdated": 5, "SmartFailing": False, "SmartNumBadSectors": 0, "SmartNumAttributesFailing": 0}
        self.assertEqual(self.drive(ata, fine)[0], "ok")
        self.assertEqual(self.drive(ata, {**fine, "SmartNumBadSectors": -1, "SmartNumAttributesFailing": -1})[0], "ok")
        self.assertEqual(self.drive(ata, {**fine, "SmartFailing": True})[0], "problem")
        self.assertEqual(self.drive(ata, {**fine, "SmartNumBadSectors": 8})[0], "notice")
        self.assertEqual(self.drive(ata, {**fine, "SmartUpdated": 0})[0], "unknown")
        self.assertEqual(self.drive("other", {})[0], "unknown")
        self.assertEqual(self.drive(ata, fine, ConnectionBus="usb")[0], "unknown")
        self.assertEqual(self.drive(nvme, {"SmartUpdated": 5, "SmartCriticalWarning": []})[0], "ok")
        self.assertEqual(self.drive(nvme, {"SmartUpdated": 5, "SmartCriticalWarning": ["temperature"]})[0], "notice")
        self.assertEqual(self.drive(nvme, {"SmartUpdated": 5, "SmartCriticalWarning": ["spare"]})[0], "problem")

    def test_battery(self):
        def battery(**files):
            for name, value in files.items():
                self.put(f"power/BAT0/{name}", f"{value}\n".encode(), top=self.root)
            return self.k.check_battery()
        (self.root / "power").mkdir()
        self.assertEqual(self.k.check_battery(), ("ok", "This computer has no battery."))
        self.put("power/mouse/type", b"Battery\n", top=self.root); self.put("power/mouse/scope", b"Device\n", top=self.root)
        self.assertEqual(battery(type="Battery", charge_full=0, charge_full_design=4000)[0], "unknown")
        self.assertEqual(battery(charge_full=3000), ("ok", "The battery holds 75% of what it did when new."))
        self.assertEqual(battery(charge_full=1200)[0], "notice")

    def show(self, **values):
        base = dict(LoadState="loaded", ActiveState="inactive", Result="success", ExecMainExitTimestamp="@1766500000")
        self.answers["systemctl show"] = 0, "".join(f"{k}={v}\n" for k, v in {**base, **values}.items())
        return self.k.check_updates()

    def test_updates(self):
        self.assertIn("worked", self.show()[1])
        self.assertEqual(self.show(Result="exit-code")[0], "notice")
        self.assertEqual(self.show(LoadState="not-found")[0], "unknown")
        self.assertIn("No update check yet", self.show(ExecMainExitTimestamp="")[1])
        self.put("waiting", b"a game is open.\n", top=self.root)
        self.assertEqual(self.show()[0], "ok")
        self.assertIn("waits: a game is open. It tries", self.show()[1])
        self.put("paused", b"", top=self.root)
        self.assertIn("paused", self.show()[1])

    def versions(self, *found):
        self.answers["rpm-ostree status"] = 0, json.dumps({"deployments": list(found)})
        return self.k.check_version(), self.k.check_restart()

    def test_versions(self):
        old, new = dict(version="0.4.20261201.9"), dict(version="0.4.20261223.10")
        here = lambda d: {**d, "booted": True}
        v, r = self.versions(here(new), old)
        self.assertEqual((v[0], r[1]), ("ok", "No restart is waiting."))
        v, r = self.versions({**new, "staged": True}, here(old))
        self.assertEqual(v[0], "ok"); self.assertIn("ready", r[1])
        v, _ = self.versions(new, here(old))
        self.assertEqual(v[0], "notice"); self.assertIn("Restart to use it", v[1])
        v, _ = self.versions(here(old), new)
        self.assertEqual(v[0], "notice"); self.assertIn("Check now", v[1])
        v, _ = self.versions(old, here(new))  # going back is planned, but not yet done
        self.assertEqual(v[0], "ok")
        self.assertEqual(self.versions(here({"timestamp": 5}), {"timestamp": 9})[0][0], "notice")
        self.assertEqual(self.versions(here({}), {})[0][0], "unknown")
        self.assertEqual(self.versions(old)[0][0], "unknown")
        self.put("paused", b"", top=self.root)  # on purpose, so updates say it and this doesn't
        self.assertEqual(self.versions(here(old), new)[0][0], "ok")

    def test_went_back_after_failed_starts(self):
        at = int(time.mktime((2026, 12, 22, 12, 0, 0, 0, 0, -1)))
        good = json.dumps(dict(broken="a" * 64, back_to="b" * 64, time=at)).encode()
        self.put("paused", b"", top=self.root)
        broken = [b"", b"nonsense", b"[]", b"5", b"null", b"\xff\xfe\x00", b"{}", b'{"time": "x"}', b'{"time": true}', b'{"time": -5}',
                  b'{"time": 1e999}', b'{"time": 99999999999999999999999}', b"[" * 5000, b'{"time": 5, "x": "' + b"y" * 9000]
        for data in [good, *broken]:
            with self.subTest(data=data[:30]):
                self.put("went-back", data, top=self.root)
                h = self.k.health()
                lines = [c for c in h["checks"] if c["status"] in ("notice", "problem") and c["id"] in ("version", "updates", "restart")]
                self.assertEqual([(c["id"], c["action"]) for c in lines], [("version", "resume")])
                start = "The last update didn't start, so kizzOS went back on 22 Dec." if data is good else "The last update didn't start, so kizzOS went back. "
                self.assertTrue(lines[0]["text"].startswith(start), lines[0]["text"])
        os.unlink(self.root / "went-back")
        self.assertFalse([c for c in self.k.health()["checks"] if c["action"]])

    def test_went_back_is_a_folder_or_a_link(self):
        self.put("secret/x", b'{"time": 1766400000}', top=self.root)
        self.link(self.root / "secret", self.root / "went-back")
        self.assertEqual(self.k.went_back(), "")
        self.k.WENT_BACK = str(self.root / "secret")
        self.assertEqual(self.k.went_back(), "")

    @unittest.skipIf(WINDOWS, "links to files and pipes need Linux")
    def test_went_back_link_to_a_file_or_pipe(self):
        self.link(self.put("note", b'{"time": 1766400000}', top=self.root), self.root / "went-back")
        self.assertEqual(self.k.went_back(), "")
        os.unlink(self.root / "went-back")
        os.mkfifo(self.root / "went-back")
        self.assertEqual(self.k.went_back(), "")

    def test_services(self):
        self.answers["systemctl"] = 0, "[]"
        self.assertEqual(self.k.check_services()[0], "ok")
        self.answers = {"systemctl --system": (0, json.dumps([{"unit": "x.service", "description": "Bad\nthing"}])),
                        "systemctl --user": (0, json.dumps([{"unit": "app-org.kde.kate@1.service", "description": "Kate"}]))}
        self.assertEqual(self.k.check_services(), ("notice", "A background service stopped working. Restart the computer.", "x.service: Bad thing"))

    def failed(self, *system, user=()):
        units = lambda names: json.dumps([{"unit": n + ".service", "description": f"The {n} daemon"} for n in names])
        self.answers.update({"systemctl --system": (0, units(system)), "systemctl --user": (0, units(user))})
        return self.k.check_services()

    def test_services_in_plain_words(self):
        status, text, detail = self.failed("bluetooth")
        self.assertEqual((status, text), ("notice", "Bluetooth stopped working, so headphones, mice and controllers may not connect. Restart the computer."))
        self.assertEqual(detail, "bluetooth.service: The bluetooth daemon")
        self.assertEqual(self.failed("cups")[1], "Printing stopped working. Restart the computer.")
        self.assertEqual(self.failed("cups", "bluetooth", "odd")[1], "Printing, Bluetooth and another background service stopped working. Restart the computer.")
        self.assertEqual(self.failed("odd", "strange")[1], "2 background services stopped working. Restart the computer.")
        self.assertEqual(self.failed("cups", "bluetooth", "chronyd", "udisks2", "odd")[1],
                         "Printing, Bluetooth, setting the clock and 2 other background services stopped working. Restart the computer.")
        # Three services, one thing
        self.assertEqual(self.failed(user=("pipewire", "wireplumber", "pipewire-pulse"))[1], "Sound stopped working. Restart the computer.")
        self.assertEqual(self.failed(user=("dbus-:1.3-org.kde.KSplash@1",))[1], "The loading screen stopped working. Restart the computer.")

    def test_services_nobody_notices(self):
        status, text, detail = self.failed("mcelog", user=("grub-boot-success",))
        self.assertEqual((status, text), ("ok", "All background services that matter work."))
        self.assertIn("grub-boot-success.service", detail)
        self.assertEqual(self.failed("mcelog", "cups")[1], "Printing stopped working. Restart the computer.")
        self.assertEqual(self.failed("kizzos-update")[1], "All background services work.")  # the updates check says it

    def test_every_service_text_fits_the_sentence(self):
        for name, (thing, so) in self.k.SERVICES.items():
            self.assertFalse(name.endswith(".service") or thing.endswith(".") or so.endswith(".") or so.startswith("so "), name)
            self.assertEqual(self.k.service(name + ".service"), name)

    def log(self, *failures, boots=("old", "older", "new", "now"), since="new", checksum="c1"):
        """failures: (boot, unit) or (boot, unit, a process id other than 1)"""
        self.put("last-update", json.dumps(dict(version="c1", boot=since)).encode(), top=self.root)
        self.answers["rpm-ostree status"] = 0, json.dumps({"deployments": [{"checksum": checksum, "booted": True}]})
        self.answers["journalctl --list-boots"] = 0, json.dumps([{"index": i - len(boots) + 1, "boot_id": b} for i, b in enumerate(boots)])
        self.answers["journalctl -q"] = 0, "".join(json.dumps({"_BOOT_ID": f[0], "_PID": str(f[2]) if len(f) > 2 else "1",
                                                              "USER_UNIT" if len(f) > 2 else "UNIT": f[1] + ".service"}) + "\n" for f in failures)

    NEW, OLD = "This is new since the last update.", "This also happened before the last update"

    def says(self, *system, user=()):
        text = self.failed(*system, user=user)[1]
        return "new" if self.NEW in text else "old" if self.OLD in text else "nothing"

    def test_the_update_is_only_blamed_for_new_failures(self):
        self.log(("now", "cups")); self.assertEqual(self.says("cups"), "new")
        self.log(("new", "cups"), ("now", "cups")); self.assertEqual(self.says("cups"), "new")
        self.log(("older", "cups"), ("now", "cups")); self.assertEqual(self.says("cups"), "old")
        self.log(("older", "bluetooth"), ("now", "cups")); self.assertEqual(self.says("cups"), "new")
        # Another program's word doesn't count for a system service
        self.log(("older", "cups", 77), ("now", "cups")); self.assertEqual(self.says("cups"), "new")
        # The numbers in these names change with every start
        self.log(("old", "dbus-:1.3-org.kde.KSplash@1", 900), ("now", "dbus-:1.2-org.kde.KSplash@0", 950))
        self.assertEqual(self.says(user=("dbus-:1.2-org.kde.KSplash@0",)), "old")
        # One is new, one isn't: no claim about both
        self.log(("old", "cups"), ("now", "cups"), ("now", "bluetooth")); self.assertEqual(self.says("cups", "bluetooth"), "nothing")

    def test_no_claim_about_the_update_without_proof(self):
        now = ("now", "cups")
        self.assertEqual(self.says("cups"), "nothing")  # no note
        self.log(now, since="gone"); self.assertEqual(self.says("cups"), "nothing")
        self.log(now, boots=("new", "now")); self.assertEqual(self.says("cups"), "nothing")  # the log starts with the update
        self.log(now, checksum="other"); self.assertEqual(self.says("cups"), "nothing")  # went back since
        self.log(); self.assertEqual(self.says("cups"), "nothing")  # not allowed to see the system's log
        self.k.MOST_FAILURES = 1
        self.log(now); self.assertEqual(self.says("cups"), "nothing")  # cut off
        self.k.MOST_FAILURES = 5000
        for command in ("journalctl --list-boots", "journalctl -q", "rpm-ostree status"):
            for answer in ((1, ""), (-1, ""), (0, "nonsense"), (0, "[5]"), (0, "5")):
                self.log(now); self.answers[command] = answer
                self.assertEqual(self.says("cups"), "nothing", (command, answer))
        for data in (b"", b"nonsense", b"[]", b"5", b"null", b"{}", b'{"version": null, "boot": 5}', b"[" * 5000):
            self.log(now); self.put("last-update", data, top=self.root)
            self.assertEqual(self.says("cups"), "nothing", data[:30])

    def test_memory(self):
        def memory(some, full, left):
            self.put("pressure", f"some avg10=0.00 avg60=0.00 avg300={some} total=1\nfull avg10=0.00 avg60=0.00 avg300={full} total=1\n".encode(), top=self.root)
            self.put("meminfo", f"MemTotal:        8000000 kB\nMemFree: 5 kB\nMemAvailable:    {left} kB\n".encode(), top=self.root)
            return self.k.check_memory()[0]
        self.assertEqual([memory("0.10", "0.00", 4000000), memory("12.5", "2.00", 4000000), memory("0.00", "0.00", 200000), memory("40.0", "15.0", 1)],
                         ["ok", "notice", "notice", "problem"])

    def test_backup_never_nags(self):
        line = lambda: next((c["status"], c["text"]) for c in self.k.health()["checks"] if c["id"] == "backup")
        self.assertEqual(line(), ("ok", "No backup yet."))
        at = int(time.mktime((2026, 12, 12, 14, 5, 0, 0, 0, -1)))
        self.k.now = lambda: at + 9 * DAY
        note = {"time": at, "drive": "KIZZ USB", "files": 3, "not_copied": 0}
        self.put(".local/state/kizz-backup/last.json", json.dumps(note).encode())
        self.assertEqual(line(), ("ok", "Last backup: 12 Dec, on 'KIZZ USB'."))
        self.k.now = lambda: at + 400 * DAY  # old, but still no warning
        self.assertEqual(line(), ("ok", "Last backup: 12 Dec 2026, on 'KIZZ USB'."))
        for broken in (b"", b"{", b"[]", b"{}", b'{"time": "x", "drive": "a"}', b'{"time": 5, "drive": null}', b'{"time": -1, "drive": "a"}'):
            self.put(".local/state/kizz-backup/last.json", broken)
            self.assertEqual(line(), ("unknown", "Couldn't check the last backup."), broken)

    def test_heat(self):
        self.put("hwmon/hwmon3/name", b"coretemp\n", top=self.root)
        self.put("hwmon/hwmon3/temp1_crit", b"100000\n", top=self.root)
        self.put("hwmon/hwmon4/name", b"acpitz\n", top=self.root); self.put("hwmon/hwmon4/temp1_input", b"999\n", top=self.root)
        for heat, status in ((61000, "ok"), (97000, "notice")):
            self.put("hwmon/hwmon3/temp1_input", f"{heat}\n".encode(), top=self.root)
            self.assertEqual(self.k.check_heat()[0], status)


class Output(Base):
    def call(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.k.main(list(args))
        return code, out.getvalue()

    def test_json_and_text(self):
        self.put(".cache/thumbnails/x/a.png")
        code, out = self.call("storage", "--json")
        s = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual([i["id"] for i in s["items"]], list(self.k.ITEMS))
        self.assertIsNone(s["history"])
        self.assertIn("Picture previews", self.call("storage")[1])
        self.assertEqual(len(json.loads(self.call("health", "--json")[1])["checks"]), 10)
        self.assertIn("Free space", self.call("health")[1])
        code, out = self.call("clean", "thumbnails", "--json", "--measured-at", str(s["measuredAt"]))
        self.assertEqual((code, json.loads(out)["text"]), (0, "Deleted less than 1 MB."))
        self.assertEqual(self.call("clean", "runtimes")[0], 1)

    def test_history_size(self):
        good = {"available": True, "versions": 3, "used_bytes": 5000}
        for known, wanted in ((good, 5000), ({**good, "used_bytes": None}, None), ({**good, "used_bytes": 0}, None), ({**good, "versions": 0}, None),
                              ({**good, "available": False}, None), ({**good, "used_bytes": "5"}, None), ([], None), ({}, None)):
            (self.root / "history.json").write_text(json.dumps(known), encoding="utf-8")
            self.assertEqual(self.k.history_space(), wanted, known)
        (self.root / "history.json").write_text("{broken", encoding="utf-8")
        self.assertIsNone(self.k.history_space())

    def test_not_as_admin(self):
        p = self.put(".cache/thumbnails/x/a.png")
        self.k.me = lambda: 0
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.k.main(["clean", "thumbnails"]), 2)
        self.assertTrue(p.exists())

    def test_texts_are_plain(self):
        text = pathlib.Path(SCRIPT).read_bytes()
        self.assertFalse(text.startswith(b"\xef\xbb\xbf") or b"\r" in text or "\u2014".encode() in text)


if __name__ == "__main__":
    unittest.main()
