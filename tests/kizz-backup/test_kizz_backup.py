#!/usr/bin/env python3
"""Tests for kizz-backup with pretend drives. They cut backups off at every single step and look if anything is lost."""
import contextlib, errno, hashlib, importlib.machinery, importlib.util, io, json, os, pathlib, re, stat, sys, tempfile, time, types, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = os.environ.get("KIZZ_BACKUP_SCRIPT") or str(HERE.parents[1] / "system_files/usr/bin/kizz-backup")
WINDOWS = os.name == "nt"
DAY = 86400
sys.dont_write_bytecode = True


def load():
    loader = importlib.machinery.SourceFileLoader("kizz_backup", SCRIPT)
    k = importlib.util.module_from_spec(importlib.util.spec_from_loader("kizz_backup", loader))
    loader.exec_module(k)
    return k


class Cut(BaseException):
    """The power is gone. Not an Exception, so nothing can catch it by mistake."""


class PretendOs:
    """The real os module, but every change can be counted, and fail at a chosen moment."""

    def __init__(self):
        self.steps, self.stop_at, self.what, self.room, self.fat, self.dead = 0, None, Cut, None, False, False

    def __getattr__(self, name):
        return getattr(os, name)

    def step(self, *paths):
        if self.dead:
            raise Cut
        self.steps += 1
        if self.steps == self.stop_at:
            self.dead = self.what is Cut
            raise self.what() if self.what is Cut else self.what
        for p in paths if self.fat else ():
            for name in pathlib.PurePath(os.path.splitdrive(str(p))[1]).parts[1:]:
                if re.search(r'[<>:"\\|?*\x00-\x1f]|[. ]$', name):
                    raise OSError(errno.EINVAL, "bad name", p)

    def open(self, path, flags, *more, **kw):
        if flags & (os.O_WRONLY | os.O_RDWR):
            self.step(path)
        return os.open(path, flags, *more, **kw)

    def fdopen(self, handle, mode="r", *more):
        f = os.fdopen(handle, mode, *more)
        return Writer(self, f) if "w" in mode else f

    def one(name):
        def call(self, *paths, **kw):
            self.step(*paths)
            return getattr(os, name)(*paths, **kw)
        return call

    mkdir, unlink, rmdir = one("mkdir"), one("unlink"), one("rmdir")
    rename, replace, fsync = one("rename"), one("replace"), one("fsync")


class Writer:
    def __init__(self, pretend, f):
        self.pretend, self.f = pretend, f

    def __getattr__(self, name):
        return getattr(self.f, name)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.f.close()

    def write(self, data):
        if self.pretend.room is not None:
            self.pretend.room -= len(data)
            if self.pretend.room < 0:
                raise OSError(errno.ENOSPC, "full")
        return self.f.write(data)


class PretendHome:
    """A home folder in memory, so it can hold names, links and sizes that Windows can't."""
    top = "/home/kim"

    def __init__(self, files=(), links=()):
        self.files, self.links, self.clock, self.inode, self.locked, self.on_read, self.on_other, self.special = {}, dict(links), 10 ** 18, 0, set(), {}, set(), set()
        for path, data in dict(files).items():
            self.put(path, data)

    def put(self, path, data, size=None, mode=0o644):
        self.clock += 10 ** 9
        self.inode += 1
        self.files[path] = types.SimpleNamespace(data=data, size=len(data) if size is None else size, at=self.clock, changed=self.clock, ino=self.inode, mode=mode)

    def folders(self):
        return {"/".join(p.split("/")[:i]) for p in [*self.files, *self.links] for i in range(1, p.count("/") + 1)} | {""}

    def names(self, parts):
        here = "/".join(parts)
        if here in self.locked:
            raise PermissionError(errno.EACCES, "no")
        start = here + "/" if here else ""
        return list(dict.fromkeys(p[len(start):].split("/")[0] for p in [*self.files, *self.links] if p.startswith(start)))

    def st(self, f):
        return types.SimpleNamespace(st_mode=stat.S_IFREG | f.mode, st_size=f.size, st_mtime_ns=f.at, st_ctime_ns=f.changed, st_ino=f.ino, st_dev=1)

    def look(self, parts):
        path = "/".join(parts)
        if path in self.links:
            return "link", None
        if path in self.special:
            return "other", None
        if path in self.files:
            return "file", self.st(self.files[path])
        if path in self.folders():
            return "folder", types.SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_mtime_ns=5, st_dev=2 if path in self.on_other else 1)
        raise FileNotFoundError(errno.ENOENT, "gone", path)

    def link(self, parts):
        return self.links["/".join(parts)]

    def open(self, parts):
        path = "/".join(parts)
        if path in self.locked:
            raise PermissionError(errno.EACCES, "no")
        if path not in self.files:
            raise FileNotFoundError(errno.ENOENT, "gone", path)
        f = io.BytesIO(self.files[path].data)
        f.path = path
        if path in self.on_read:
            self.on_read[path]()
        return f

    def stat(self, f):
        return self.st(self.files[f.path])

    def contents(self):
        return {p: f.data for p, f in self.files.items()}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name).resolve()
        self.k = load()
        self.os = self.k.os = PretendOs()
        if os.name != "nt":  # there it renames through libc, and that has to count as a change too
            real_move, pretend = self.k.move, self.os

            def move(old, new):
                pretend.step(old, new)
                real_move(old, new)
            self.k.move = move
        self.k.SPARE = 1000
        self.k.home_folder = lambda: str(self.root / "home/kim")
        self.k.me = lambda: 1000
        self.k.computer_id = lambda: "a1b2c3d4"
        (self.root / "home/kim").mkdir(parents=True)
        self.clock = time.mktime((2026, 12, 1, 12, 0, 0, 0, 0, -1))
        for name in ("move", "flush"):  # on Linux these don't go through os
            real = getattr(self.k, name)
            setattr(self.k, name, lambda *a, real=real: (self.os.step(*a), real(*a))[1])
        self.drive = self.new_drive("usb")

    def new_drive(self, name, fs="exfat"):
        (self.root / name).mkdir()
        d = self.k.Drive(str(self.root / name), "KIZZ USB", fs, 10 ** 10).hold()
        d.free = lambda: 10 ** 10
        d.cluster = lambda: 1
        return d

    def backup(self, home, drive=None):
        self.clock += DAY
        with mock.patch.object(self.k.time, "time", lambda: self.clock):
            job = self.k.Backup(drive or self.drive, home)
            plan = job.prepare()
            return job.run(plan)

    def store(self, drive=None):
        return self.k.own_store(drive or self.drive)

    def saved(self, number, drive=None):
        """What a version holds, found and compared like a restore does."""
        store, out = self.store(drive), {}
        store.ready_to_read()
        data = store.load(number)
        self.assertIsNotNone(data)
        for path, e in data["files"].items():
            for copy in store.copies(number, e, path):
                content = pathlib.Path(copy).read_bytes()
                if hashlib.sha256(content).hexdigest() == e["h"]:
                    out[path] = content
                    break
            else:
                self.fail(f"version {number} lost {path}")
        return out

    def on_drive(self, folder):
        top = pathlib.Path(self.store().top) / folder
        return {p.relative_to(top).as_posix(): p.read_bytes() for p in top.rglob("*") if p.is_file()} if top.exists() else {}


HOME = {"Documents/letter.odt": b"one", "Documents/old.txt": b"old", "Pictures/cat.jpg": b"cat" * 1000, "x": b"was a file",
        "deep/a/b/c.txt": b"c", ".config/app/settings.ini": b"s=1", "empty": b""}


def changed(home):
    """Everything that can happen between two backups."""
    home.put("Documents/letter.odt", b"two!")
    del home.files["Documents/old.txt"], home.files["x"], home.files["deep/a/b/c.txt"]
    home.put("x/now a folder", b"n")
    home.put("deep/a", b"now a file")
    home.put("Documents/new.txt", b"new")
    home.files["Pictures/cat.jpg"].at += 5  # only touched


class Backups(Base):
    def test_first_and_second(self):
        home = PretendHome(HOME, {"Documents/link": "/etc/passwd"})
        first = self.backup(home)
        self.assertEqual(self.on_drive("Latest"), HOME)
        self.assertEqual(first["links"], {"Documents/link": "/etc/passwd"})
        self.assertEqual(first["not_copied"], [])
        changed(home)
        with mock.patch.object(self.k.Backup, "copy_in", autospec=True, side_effect=self.k.Backup.copy_in) as copied:
            self.backup(home)
        self.assertNotIn("Pictures/cat.jpg", [c.args[1] for c in copied.call_args_list])  # same content, so not written again
        self.assertEqual(self.on_drive("Latest"), home.contents())
        self.assertEqual(self.saved(1), HOME)
        self.assertEqual(self.saved(2), home.contents())
        old = self.on_drive("Older")
        self.assertEqual({p.split("/", 1)[1] for p in old}, {"Documents/letter.odt", "Documents/old.txt", "x", "deep/a/b/c.txt"})
        self.assertFalse([p for p in os.listdir(self.store().top) if p.startswith(("New", "partial"))])
        self.assertIn("normal files", self.on_drive("")["READ ME.txt"].decode())

    def test_nothing_new_and_back_again(self):
        home = PretendHome(HOME)
        self.backup(home)
        self.backup(home)
        self.assertEqual(self.on_drive("Older"), {})
        home.put("empty", b"full")
        self.backup(home)
        home.put("empty", b"")
        self.backup(home)
        self.assertEqual([self.saved(n)["empty"] for n in (1, 2, 3, 4)], [b"", b"", b"full", b""])

    def test_same_size_and_date_but_other_content(self):
        home = PretendHome({"a": b"1111"})
        self.backup(home)
        at = home.files["a"].at
        home.put("a", b"2222")
        home.files["a"].at = at  # some programs put the old date back
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(2)), ({"a": b"1111"}, {"a": b"2222"}))

    def test_copy_on_the_drive_was_changed_or_deleted_by_hand(self):
        home = PretendHome(HOME)
        self.backup(home)
        latest = pathlib.Path(self.store().latest)
        (latest / "empty").unlink()
        (latest / "Documents/letter.odt").write_bytes(b"scribble")
        (latest / "Documents/mine.txt").write_bytes(b"put here by hand")
        self.backup(home)
        self.assertEqual(self.saved(2), HOME)
        self.assertIn(b"put here by hand", self.on_drive("Older").values())
        self.assertIn(b"scribble", self.on_drive("Older").values())

    def test_unreadable_things_keep_their_last_copy(self):
        home = PretendHome({**HOME, "shut/in/a.txt": b"a"}, {"shut/link": "x"})
        self.backup(home)
        home.locked = {"shut/in", "Documents/letter.odt"}
        home.files["Documents/letter.odt"].at += 1
        second = self.backup(home)
        self.assertEqual({p for p, _ in second["not_copied"]}, {"shut/in/", "Documents/letter.odt"})
        self.assertEqual(self.saved(2), self.saved(1))
        home.locked = {"shut"}
        third = self.backup(home)
        self.assertEqual(self.saved(3)["shut/in/a.txt"], b"a")
        self.assertEqual(third["links"], {"shut/link": "x"})

    def test_changing_file_is_tried_twice_then_listed(self):
        home = PretendHome({"log": b"x", "calm": b"y"})
        reads = []

        def write_more():
            reads.append(1)
            home.files["log"].at += 1
        home.on_read["log"] = write_more
        # The stand-in changes before the first look at it, so make the change show up afterwards
        real, looks = home.stat, []

        def later(f):
            looks.append(1)
            if f.path == "log":
                home.files["log"].at += 1
            return real(f)
        home.stat = later
        data = self.backup(home)
        self.assertEqual(len(reads), 2)
        self.assertEqual(data["not_copied"], [("log", "it changed while it was being copied")])
        self.assertEqual(self.saved(1), {"calm": b"y"})

    def test_changed_once_is_copied(self):
        home = PretendHome({"a": b"before"})
        real, calls = home.stat, []

        def once(f):
            calls.append(1)
            if len(calls) == 2:
                home.put("a", b"after it")
            return real(f)
        home.stat = once
        self.assertEqual(self.backup(home)["not_copied"], [])
        self.assertEqual(self.saved(1), {"a": b"after it"})

    def test_deleted_while_running(self):
        home = PretendHome({"a": b"1", "b": b"2"})
        job = self.k.Backup(self.drive, home)
        plan = job.prepare()
        del home.files["b"]
        self.assertEqual(job.run(plan)["not_copied"], [])
        self.assertEqual(self.saved(1), {"a": b"1"})

    def test_what_is_left_out(self):
        steam = ".var/app/com.valvesoftware.Steam/.local/share/Steam/"
        yes = ["Documents/.cache/x", ".config/kwinrc", ".ssh/id", "Projects/game/Cache/a", ".local/share/Steam/userdata/1/save", "Desktop/a",
               steam + "steamapps/compatdata/5/pfx/drive_c/users/me/save", ".var/app/org.app/config/a", ".local/share/fonts/a.ttf", "Steam/a"]
        no = [".cache/x", ".local/share/Trash/files/a", ".local/share/flatpak/a", ".var/app/org.app/cache/a", steam + "steamapps/common/Game/big",
              ".local/share/Steam/ubuntu12_32/x", steam + "steamapps/compatdata/5/pfx/drive_c/windows/x", ".config/BraveSoftware/B/Default/Cache/f",
              ".config/BraveSoftware/B/SingletonLock", "Games/steamapps/common/G/a", ".kizz-restore-abc", ".snapshots/1/a", ".local/state/kizz-backup/last.json"]
        home = PretendHome({p: b"1" for p in yes + no})
        home.put("socket", b"")
        home.special = {"socket"}
        self.assertEqual(set(self.backup(home)["files"]), set(yes))

    def test_link_and_other_drive_are_not_followed(self):
        home = PretendHome({"a": b"1", "stick/secret": b"2"}, {"out": "/", "Documents": "/mnt/data"})
        home.on_other = {"stick"}
        data = self.backup(home)
        self.assertEqual(set(data["files"]), {"a"})
        self.assertEqual(data["links"], {"out": "/", "Documents": "/mnt/data"})
        self.assertEqual([p for p, _ in data["not_copied"]], ["stick"])

    def test_real_home_with_a_real_link(self):
        top, outside = self.root / "home/kim", self.root / "outside"
        outside.mkdir()
        (outside / "secret").write_bytes(b"secret")
        (top / "Documents").mkdir()
        (top / "Documents/a.txt").write_bytes(b"a")
        if WINDOWS:
            import _winapi
            _winapi.CreateJunction(str(outside), str(top / "way out"))
        else:
            os.symlink(outside, top / "way out")
        data = self.backup(None)
        self.assertEqual(list(data["files"]), ["Documents/a.txt"])
        self.assertIn("outside", data["links"]["way out"])
        self.assertNotIn(b"secret", self.on_drive("").values())


class Interrupted(Base):
    def test_cut_off_at_every_step(self):
        """First, second and thinning backup, each cut off at every change it makes. No finished version may ever lose a file."""
        self.k.KEEP_NEWEST, self.k.KEEP_DAYS = 1, 1.5
        cuts, n, done = 0, 0, False
        while not done:
            n += 1
            drive = self.new_drive(f"cut{n}")
            home = PretendHome(HOME)
            states, tries = {}, [lambda h: None, changed, lambda h: h.put("empty", b"filled")]
            self.os.steps, self.os.stop_at, self.os.dead = 0, n, False
            done = True
            for number, change in enumerate(tries, 1):
                change(home)
                states[number] = home.contents()
                try:
                    self.backup(home, drive)
                except Cut:
                    cuts, done = cuts + 1, False
                    self.os.stop_at, self.os.dead = None, False
                    if self.k.real_folder(self.store(drive).lists):
                        for v in self.store(drive).versions():
                            self.assertEqual(self.saved(v, drive), states[v], f"cut {n}")
                    # Another change before the next try, so that leftovers don't fit any more
                    if n % 2:
                        home.put("Documents/letter.odt", b"other")
                        home.files.pop("Documents/new.txt", None)
                    self.backup(home, drive)
                    versions = list(self.store(drive).versions())
                    states[versions[-1]] = home.contents()
                    for v in versions:
                        self.assertEqual(self.saved(v, drive), states[v], f"cut {n}, version {v}")
                    top = pathlib.Path(self.store(drive).top)
                    self.assertFalse([p for p in os.listdir(top) if p.startswith("New")], f"cut {n}")
                    latest = {p.relative_to(top / "Latest").as_posix() for p in (top / "Latest").rglob("*") if p.is_file()}
                    self.assertEqual(latest, set(home.files), f"cut {n}")
                    self.assertFalse(list((top / "Lists").glob("*.removing")))
                    break
        self.assertGreater(cuts, 100)

    def test_carries_on(self):
        home = PretendHome({f"f{i}": bytes([i]) * 100 for i in range(20)})
        self.os.stop_at = 60
        with self.assertRaises(Cut):
            self.backup(home)
        self.os.stop_at, self.os.dead = None, False
        there = [p for p in os.listdir(self.store().top) if p.startswith("New")]
        self.assertEqual(there, ["New 0001"])
        half = len(self.on_drive("New 0001"))
        self.assertGreater(half, 3)
        self.assertEqual(self.store().versions(), {})
        job = self.k.Backup(self.drive, home)
        self.assertEqual(job.prepare().need, (20 - half) * 100 + 1000)
        self.os.steps = 0
        self.backup(home)
        self.assertEqual(self.saved(1), home.contents())

    def test_damaged_leftover_is_not_used(self):
        home = PretendHome({"a": b"right", "b": b"2"})
        new = pathlib.Path(self.store().top) / "New 0001"
        self.store().create()
        new.mkdir()
        (new / "a").write_bytes(b"wrong")
        (new / "stale").write_bytes(b"1")
        self.backup(home)
        self.assertEqual(self.on_drive("Latest"), home.contents())

    def test_full(self):
        home = PretendHome(HOME)
        self.backup(home)
        changed(home)
        home.put("movie", b"m" * 5000)
        self.os.room = 3000
        with self.assertRaisesRegex(self.k.Trouble, "drive is full.*still fine"):
            with self.k.plain_errors(self.drive):
                self.backup(home)
        self.assertEqual(self.saved(1), HOME)
        self.os.room = None
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(2)), (HOME, home.contents()))

    def test_does_not_fit(self):
        self.drive.free = lambda: 1500
        with self.assertRaisesRegex(self.k.Trouble, "only has 1.5 KB free"):
            self.backup(PretendHome(HOME))
        self.assertEqual(os.listdir(self.drive.path), [])

    def test_pulled_out(self):
        for step in (3, 9, 20, 30):
            self.tearDown(); self.setUp()  # the steps left depend on how far the one before came
            home = PretendHome(HOME)
            self.backup(home)
            changed(home)
            self.os.steps, self.os.stop_at, self.os.what = 0, step, OSError(errno.EIO, "gone")
            real = self.os.step
            with self.assertRaisesRegex(self.k.Trouble, "taken out"), mock.patch.object(self.k.Drive, "alive", lambda d: self.os.steps < step):
                with self.k.plain_errors(self.drive):
                    self.backup(home)
            self.assertGreaterEqual(self.os.steps, step)
            self.os.stop_at = None
            self.assertEqual(self.saved(1), HOME)

    def test_unfinished_folder_that_does_not_open(self):
        """Seen on NTFS after the drive was pulled out"""
        home = PretendHome(HOME)
        self.backup(home)
        changed(home)
        new = self.store().new_folder(2)
        os.mkdir(new)
        pathlib.Path(new, "half").write_bytes(b"h")
        for where in (new, os.path.join(new, "half")):
            def look(path, *a, **kw):
                if str(path) == where:
                    raise OSError(errno.EINVAL, "Invalid argument")
                return os.lstat(path, *a, **kw)

            def names(path):
                if str(path) == os.path.dirname(where) == new:
                    raise OSError(errno.EINVAL, "Invalid argument")
                return os.scandir(path)
            self.os.lstat, self.os.scandir = look, names
            self.assertEqual(self.store().next_number(), 3)
        self.backup(home)
        del self.os.lstat, self.os.scandir
        self.assertEqual((self.saved(1), self.saved(3)), (HOME, home.contents()))
        self.assertEqual(sorted(self.store().versions()), [1, 3])
        home.put("later", b"l")
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(4)), (HOME, home.contents()))

    def test_folder_left_behind_by_a_pulled_drive_is_not_written_to(self):
        home = PretendHome(HOME)
        job = self.k.Backup(self.drive, home)
        plan = job.prepare()
        self.drive.device = -5  # the same path now belongs to another drive
        with self.assertRaisesRegex(self.k.Trouble, "taken out"), self.k.plain_errors(self.drive):
            job.run(plan)
        self.assertEqual(self.on_drive("New 0001"), {})

    def test_drive_that_forgets(self):
        """Fake sticks take everything and give back something else."""
        real = self.k.hash_file
        self.k.hash_file = lambda path, *a, **kw: "0" * 64 if path.endswith("partial.tmp") and os.path.getsize(path) == 3000 else real(path, *a, **kw)
        with self.assertRaisesRegex(self.k.Trouble, "something else"):
            self.backup(PretendHome(HOME))
        self.assertEqual(self.store().versions(), {})

    def test_stopped(self):
        job = self.k.Backup(self.drive, PretendHome(HOME))
        plan = job.prepare()
        job.bar = mock.Mock(side_effect=self.k.Stopped)
        with self.assertRaisesRegex(self.k.Trouble, "Stopped. The next backup"), self.k.plain_errors(self.drive):
            job.run(plan)

    def test_damaged_newest_list(self):
        home = PretendHome({"a": b"1111", "b": b"2"})
        self.backup(home)
        first = home.contents()
        before = home.files["a"]
        home.put("a", b"9999")
        self.backup(home)
        lists = pathlib.Path(self.store().lists)
        newest = sorted(lists.iterdir())[-1]
        newest.write_bytes(newest.read_bytes()[:40])
        self.assertIsNone(self.store().load(2))
        home.files["a"] = before  # looks just like in the last readable list, but the drive has 9999
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(3)), (first, first))
        self.assertIn(b"9999", self.on_drive("Older").values())

    def test_damaged_newest_list_in_the_middle(self):
        home = PretendHome(HOME)
        self.backup(home)
        changed(home)
        with mock.patch.object(self.k.Store, "settle", side_effect=[None, Cut]):
            with self.assertRaises(Cut):
                self.backup(home)
        sorted(pathlib.Path(self.store().lists).iterdir())[-1].write_bytes(b"")
        self.assertEqual(self.saved(1), HOME)
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(3)), (HOME, home.contents()))


class Names(Base):
    BAD = ['a: b?.txt', 'a*b', 'back\\slash', '"q"', "dot.", "space ", "CON", "con.txt", "nul", "LPT1.log", "tab\there", "50%3A off", "100%", "caf\u00e9",
           "\udcff\udc80 old", "%~12345678", "COMPUTER", "aux"]

    def test_there_and_back(self):
        for name in self.BAD + ["normal.txt", "CONcert", "😀.png", ".hidden", "a%zz"]:
            there = self.k.encode(name)
            self.assertNotRegex(there, r'[<>:"/\\|?*\x00-\x1f\ud800-\udfff]|[. ]$')
            self.assertNotRegex(there, r"(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)")
            self.assertEqual(self.k.decode(there), name)
        for name in ("normal.txt", "100%", "a%zz", "caf\u00e9", ".hidden"):
            self.assertEqual(self.k.encode(name), name)
        long = self.k.encode("ä?" * 85 + ".txt")
        self.assertTrue(len(long.encode()) <= 240 and long.endswith(".txt"))
        self.assertNotEqual(long, self.k.encode("ä?" * 85 + "!.txt"))

    def test_bad_names_on_a_pretend_fat(self):
        files = {f"Documents/{n}": n.encode("utf-8", "surrogateescape") for n in self.BAD}
        files["what: ever/in?side/CON"] = b"deep"
        home = PretendHome(files)
        self.os.fat, self.drive.fs = True, "vfat"
        self.assertEqual(self.backup(home)["not_copied"], [])
        self.assertEqual(self.saved(1), files)
        home.put("Documents/a: b?.txt", b"changed")
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(2)), (files, home.contents()))

    def test_big_and_small_letters(self):
        home = PretendHome({"d/A.txt": b"1", "d/a.txt": b"2", "D/a.txt": b"3", "caf\u00e9": b"4", "cafe\u0301": b"5"})
        self.backup(home)
        self.assertEqual(self.saved(1), home.contents())
        places = [p.casefold() for p in self.on_drive("Latest")]
        self.assertEqual(len(places), 5)
        self.assertEqual(len(set(places)), 5)
        # Places stay, so nothing is copied again
        self.assertEqual(self.k.Backup(self.drive, home).prepare().need, 0)
        first = home.contents()
        del home.files["d/A.txt"]
        home.put("d/a.txt", b"22")
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(2)), (first, home.contents()))

    def test_renamed_to_other_letters(self):
        home = PretendHome({"Trip/photo.jpg": b"1"})
        self.backup(home)
        home.files = {}
        home.put("trip/photo.JPG", b"1")
        self.backup(home)
        self.assertEqual((self.saved(1), self.saved(2)), ({"Trip/photo.jpg": b"1"}, {"trip/photo.JPG": b"1"}))

    def test_refused_name_is_listed(self):
        home = PretendHome({"ok": b"1", "odd name": b"2"})
        real = self.os.step

        def step(*paths):
            if any("odd name" in str(p) for p in paths):
                raise OSError(errno.EINVAL, "no")
            real(*paths)
        self.os.step = step
        self.assertEqual(self.backup(home)["not_copied"], [("odd name", "the drive can't take its name")])
        self.assertEqual(self.saved(1), {"ok": b"1"})

    def test_four_gigabytes(self):
        home = PretendHome({"small": b"1", "film.mkv": b"tiny"})
        self.drive.fs = "vfat"
        self.backup(home)
        home.put("film.mkv", b"", size=2 ** 32)
        data = self.backup(home)
        self.assertRegex(data["not_copied"][0][1], "up to 4 GB. The copy from an earlier backup was kept")
        self.assertEqual(self.saved(2), {"small": b"1", "film.mkv": b"tiny"})
        home.files["film.mkv"].size = 2 ** 32 - 1
        self.assertEqual(len(self.k.Backup(self.drive, home).prepare().copy), 1)
        self.drive.fs = "exfat"
        home.files["film.mkv"].size = 2 ** 33
        self.assertEqual(len(self.k.Backup(self.drive, home).prepare().copy), 1)


class Foreign(Base):
    def test_other_things_on_the_drive_stay(self):
        usb = pathlib.Path(self.drive.path)
        others = {"photo.jpg": b"p", "kizzOS Backup/mine.txt": b"m", "kizzOS Backup/ffffffff-ann/kizz-backup.json": b"{}", "Latest/x": b"x"}
        for p, data in others.items():
            (usb / p).parent.mkdir(parents=True, exist_ok=True)
            (usb / p).write_bytes(data)
        home = PretendHome(HOME)
        for change in (lambda h: None, changed):
            change(home)
            self.backup(home)
        for p, data in others.items():
            self.assertEqual((usb / p).read_bytes(), data)

    def test_folder_that_is_not_ours(self):
        top = pathlib.Path(self.store().top)
        top.mkdir(parents=True)
        (top / "Latest").mkdir()
        (top / "Latest/thesis.odt").write_bytes(b"t")
        for marker in (None, b"", b"[]", b'{"kizz-backup": "x"}'):
            if marker is not None:
                (top / "kizz-backup.json").write_bytes(marker)
            with self.assertRaisesRegex(self.k.Trouble, "isn't a backup. It was left alone"):
                self.backup(PretendHome(HOME))
        self.assertEqual((top / "Latest/thesis.odt").read_bytes(), b"t")
        (top / "kizz-backup.json").write_bytes(b'{"kizz-backup": 2}')
        with self.assertRaisesRegex(self.k.Trouble, "newer kizzOS"):
            self.backup(PretendHome(HOME))

    def link_folder(self, to, at):
        if WINDOWS:
            import _winapi
            _winapi.CreateJunction(str(to), str(at))
        else:
            os.symlink(to, at)

    def test_link_on_the_drive_leads_nowhere(self):
        """A prepared drive must not get the backup to change files somewhere else."""
        victim = self.root / "victim"
        (victim / "Documents").mkdir(parents=True)
        (victim / "Documents/letter.odt").write_bytes(b"precious")
        home = PretendHome(HOME)
        self.backup(home)
        top = pathlib.Path(self.store().top)
        for name in ("Older", "Latest"):
            os.rename(top / name, top / f"{name}x")
            self.link_folder(victim, top / name)
            with self.assertRaises(self.k.Trouble):
                self.backup(home)
            self.assertFalse(self.store().readable())
            os.rmdir(top / name) if WINDOWS else os.unlink(top / name)
            os.rename(top / f"{name}x", top / name)
        os.rename(top / "Latest/Documents", top / "x")
        self.link_folder(victim / "Documents", top / "Latest/Documents")
        changed(home)
        self.backup(home)
        self.assertEqual({p.name: p.read_bytes() for p in (victim / "Documents").iterdir()}, {"letter.odt": b"precious"})
        self.assertEqual(self.saved(2), home.contents())

    def test_lists_that_climb_out(self):
        self.backup(PretendHome({"a": b"1"}))
        store = self.store()
        name = pathlib.Path(store.lists) / (store.versions()[1] + ".json.gz")
        good = store.load(1)
        entry = good["files"]["a"]
        for bad in ({"files": {"../a": entry}}, {"files": {"/a": entry}}, {"files": {"a": {**entry, "a": "../../x"}}}, {"links": {"a/../../b": "x"}},
                    {"folders": {"..": [1, 1]}}, {"after": "../x"}, {"finished": False}, {"files": {"a": {**entry, "h": "../"}}}, {"files": []}):
            name.write_bytes(self.k.gzip.compress(json.dumps({**good, **bad}).encode()))
            self.assertIsNone(store.load(1), bad)


class Thinning(Base):
    def test_rules(self):
        now = time.mktime((2026, 12, 20, 12, 0, 0, 0, 0, -1))
        ages = [0, 5, 29, 33, 40, 70, 200, 201, 400, 500, 800]
        times = {len(ages) - i: now - a * DAY for i, a in enumerate(ages)}
        keep = {ages[len(ages) - n] for n in self.k.keepers(times)}
        self.assertEqual(keep, {0, 5, 29, 33, 40, 70, 200, 400, 800} - ({40} if time.localtime(now - 33 * DAY)[1] == time.localtime(now - 40 * DAY)[1] else set())
                         | ({201} if time.localtime(now - 200 * DAY)[1] != time.localtime(now - 201 * DAY)[1] else set())
                         | {500} - ({500} if time.localtime(now - 400 * DAY)[0] == time.localtime(now - 500 * DAY)[0] else set()))
        old = {1: 0, 2: DAY * 100, 3: DAY * 101, 4: DAY * 102}
        self.assertLessEqual({2, 3, 4}, self.k.keepers(old))
        self.assertEqual(self.k.keepers({7: 5.0}), {7})
        times[99] = now + 50 * 365 * DAY  # a wrong clock must not make everything look old
        self.assertEqual(self.k.keepers(times), set(times))

    def test_only_unneeded_files_go(self):
        home = PretendHome({"daily": b"0", "rare": b"r0", "never": b"n"})
        states = {}
        for n in range(1, 9):
            home.put("daily", b"day %d" % n)
            if n in (3, 6):
                home.put("rare", b"rare %d" % n)
            if n == 5:
                del home.files["never"]
            self.backup(home)
            states[n] = home.contents()
        self.store().drop([2, 4, 5])
        self.assertEqual(list(self.store().versions()), [1, 3, 6, 7, 8])
        for n in (1, 3, 6, 7, 8):
            self.assertEqual(self.saved(n), states[n])
        self.assertNotIn(b"day 4", self.on_drive("Older").values())
        self.store().drop([1, 3])
        for n in (6, 7, 8):
            self.assertEqual(self.saved(n), states[n])
        self.assertNotIn(b"n", self.on_drive("Older").values())

    def test_nothing_goes_when_a_list_is_damaged(self):
        home = PretendHome({"a": b"1"})
        for n in range(4):
            home.put("a", b"%d" % n)
            self.backup(home)
        lists = sorted(pathlib.Path(self.store().lists).iterdir())
        lists[1].write_bytes(b"broken")
        before = self.on_drive("")
        self.store().drop([1])
        self.assertEqual(self.on_drive(""), before)

    def test_newest_never_goes(self):
        home = PretendHome({"a": b"1"})
        self.backup(home)
        self.store().drop([1])
        self.assertEqual(list(self.store().versions()), [1])
        self.assertIsNone(self.store().room(1))

    def test_make_room(self):
        home = PretendHome({"a": b"1" * 100, "b": b"b"})
        for n in range(4):
            home.put("a", b"%d" % n * 100)
            self.backup(home)
        self.assertEqual(self.store().room(150), [1, 2])
        self.assertEqual(self.store().room(300), [1, 2, 3])
        self.assertIsNone(self.store().room(301))
        self.store().drop([1, 2])
        self.assertEqual(sum(map(len, self.on_drive("Older").values())), 100)
        self.assertEqual(self.saved(3)["a"], b"2" * 100)


class Restoring(Base):
    def setUp(self):
        super().setUp()
        self.top = self.root / "home/kim"
        self.home = PretendHome({"Documents/letter.odt": b"one", "Documents/sub/a.txt": b"a", ".config/autostart/x.desktop": b"old", "top.txt": b"t"})
        self.backup(self.home)
        self.k.shutil = mock.Mock(disk_usage=lambda p: types.SimpleNamespace(free=10 ** 12))

    def restore(self, path, number=1, settings=True, home=None):
        return self.k.Restore(self.store(), number, home=home, now=self.clock).run(path, settings)

    def files(self, top=None):
        top = top or self.top
        return {p.relative_to(top).as_posix(): p.read_bytes() for p in top.rglob("*") if p.is_file()}

    def test_one_file(self):
        job = self.restore("Documents/letter.odt")
        self.assertEqual(self.files(), {"Documents/letter.odt": b"one"})
        self.assertEqual((job.back, job.text()), (1, "1 file put back."))
        self.assertEqual(int((self.top / "Documents/letter.odt").stat().st_mtime), self.home.files["Documents/letter.odt"].at // 10 ** 9)
        self.assertEqual(self.restore("Documents/letter.odt").text(), "Nothing to do. What you have now is the same as in the backup.")

    def test_existing_file_is_kept(self):
        (self.top / "Documents").mkdir()
        for text in (b"mine", b"mine again"):
            (self.top / "Documents/letter.odt").write_bytes(text)
            job = self.restore("Documents")
        kept = {k: v for k, v in self.files().items() if "before restore" in k}
        self.assertEqual(sorted(kept.values()), [b"mine", b"mine again"])
        self.assertTrue(all(re.fullmatch(r"Documents/letter \(before restore 2 Dec 12\.00\)( 2)?\.odt", p) for p in kept), kept)
        self.assertEqual(self.files()["Documents/letter.odt"], b"one")
        self.assertIn("still there", job.text())

    def test_kept_settings_do_not_run_twice(self):
        (self.top / ".config/autostart").mkdir(parents=True)
        (self.top / ".config/autostart/x.desktop").write_bytes(b"now")
        self.restore("")
        self.assertEqual([p for p in os.listdir(self.top / ".config/autostart") if p.endswith(".desktop")], ["x.desktop"])
        self.assertIn(b"now", self.files().values())

    def test_everything_for_another_user(self):
        other = self.root / "home/sam"
        other.mkdir()
        self.restore("", home=str(other))
        self.assertEqual(self.files(other), self.home.contents())
        third = self.root / "home/ann"
        third.mkdir()
        self.restore("", settings=False, home=str(third))
        self.assertEqual(set(self.files(third)), {p for p in self.home.files if not p.startswith(".")})

    def test_older_version(self):
        self.home.put("Documents/letter.odt", b"two")
        self.backup(self.home)
        self.restore("Documents/letter.odt", 1)
        self.assertEqual(self.files()["Documents/letter.odt"], b"one")
        self.restore("Documents/letter.odt", 2)
        self.assertEqual(sorted(self.files().values()), [b"one", b"two"])

    def test_link_or_file_where_a_folder_was(self):
        outside = self.root / "outside"
        outside.mkdir()
        Foreign.link_folder(self, outside, self.top / "Documents")
        self.restore("Documents")
        self.assertEqual(os.listdir(outside), [])
        self.assertEqual(self.files()["Documents (from backup)/letter.odt"], b"one")

    def test_damaged_copy_is_never_put_in_place(self):
        (pathlib.Path(self.store().latest) / "Documents/letter.odt").write_bytes(b"0ne")
        (pathlib.Path(self.store().latest) / "top.txt").unlink()
        (self.top / "Documents").mkdir()
        (self.top / "Documents/letter.odt").write_bytes(b"mine")
        job = self.restore("")
        self.assertEqual(self.files()["Documents/letter.odt"], b"mine")
        self.assertEqual(self.files()["Documents/letter (damaged copy).odt"], b"0ne")
        self.assertEqual({p for p, _ in job.failed}, {"Documents/letter.odt", "top.txt"})
        self.assertFalse([p for p in self.files() if ".kizz-restore" in p])

    def test_failed_swap_brings_the_old_one_back(self):
        (self.top / "top.txt").write_bytes(b"mine")
        real = self.k.move

        def move(old, new):
            if ".kizz-restore-" in old:
                raise OSError(errno.EIO, "no")
            real(old, new)
        self.k.move = move
        job = self.restore("top.txt")
        self.assertEqual((self.files(), len(job.failed)), ({"top.txt": b"mine"}, 1))

    def test_no_space(self):
        self.k.shutil.disk_usage = lambda p: types.SimpleNamespace(free=100)
        with self.assertRaisesRegex(self.k.Trouble, "Nothing was changed"):
            self.restore("")
        self.k.shutil.disk_usage = lambda p: types.SimpleNamespace(free=10 ** 12)
        self.os.room = 2
        with self.assertRaisesRegex(self.k.Trouble, "enough free space"):
            self.restore("Documents")
        self.assertEqual(self.files(), {})

    @unittest.skipIf(WINDOWS, "links need Linux")
    def test_links_modes_and_bad_names(self):
        home = PretendHome({"s.sh": b"#!", 'a: "b".txt': b"q"}, {"in": "/home/kim/Documents", "out": "/etc", "rel": "s.sh", "real": "/x"})
        home.files["s.sh"].mode = 0o755
        self.backup(home)
        (self.top / "real").mkdir()
        (self.top / "out").write_bytes(b"mine")
        job = self.restore("", 2)
        self.assertEqual(os.readlink(self.top / "in"), str(self.top / "Documents"))
        self.assertEqual(os.readlink(self.top / "rel"), "s.sh")
        self.assertEqual({p for p, _ in job.failed}, {"real", "out"})
        self.assertEqual((self.top / "out").read_bytes(), b"mine")
        self.assertEqual((self.top / "s.sh").stat().st_mode & 0o777, 0o755)
        self.assertEqual((self.top / 'a: "b".txt').read_bytes(), b"q")

    def test_what_can_be_asked_for(self):
        for path in ("../x", "/etc/passwd", "a/../../b"):
            with self.assertRaisesRegex(self.k.Trouble, "home folder"):
                self.k.inside(path)
        for path in (".", "", str(self.top), str(self.top) + "/"):
            self.assertEqual(self.k.inside(path), "")
        self.assertEqual(self.k.inside(f"{self.top}/Documents/"), "Documents")
        with self.assertRaisesRegex(self.k.Trouble, "isn't in this version"):
            self.restore("Doc")


def disk(name, mounts, tran="usb", rm=False, children=True, **more):
    parts = [{"name": f"{name}{i}", "type": "part", "tran": None, "rm": rm, "ro": False, "fstype": "exfat", "label": more.get("label", f"L{name}{i}"),
              "size": 10 ** 9, "mountpoints": [m]} for i, m in enumerate(mounts)]
    top = {"name": name, "type": more.get("type", "disk"), "tran": tran, "rm": rm, "ro": False, "size": 10 ** 9, "model": "Stick", "fstype": None,
           "label": None, "mountpoints": [None]}
    return {**top, "children": parts} if children else {**top, "mountpoints": mounts}


class Drives(Base):
    def offered(self, *disks):
        self.k.ask_lsblk, self.k.own_drive = lambda: list(disks), lambda p: True
        self.os.access = lambda p, how: True
        return [d.path for d in self.k.drives()]

    def test_system_drive_is_never_offered(self):
        for system in (["/"], ["/boot/efi", "/run/media/kim/x"], ["/sysroot", None], ["/var/home"], ["[SWAP]", "/run/media/kim/x"], ["/var"], ["/run/media/kim/x", "/home"]):
            for tran, rm in (("usb", True), ("nvme", False), ("usb", False), ("sata", True)):
                self.assertEqual(self.offered(disk("sda", system, tran, rm)), [], system)
        # The system inside an encrypted part of a USB drive
        d = disk("sdb", ["/run/media/kim/DATA", None])
        d["children"][1]["children"] = [{"name": "luks-1", "type": "crypt", "mountpoints": ["/var/home", "/"]}]
        self.assertEqual(self.offered(d), [])

    def test_only_usb_and_removable(self):
        self.assertEqual(self.offered(disk("sda", ["/run/media/kim/WINDOWS"], "sata"), disk("sdb", ["/run/media/kim/A", None]), disk("sdc", ["/run/media/kim/B"], None, True),
                                      disk("sr0", ["/run/media/kim/DVD"], "usb", True, False, type="rom"), disk("sdd", ["/run/media/kim/WHOLE"], children=False),
                                      disk("sde", [None])), ["/run/media/kim/A", "/run/media/kim/B", "/run/media/kim/WHOLE"])

    def test_folder_without_a_drive_is_not_offered(self):
        self.k.MEDIA = (str(self.root),)
        self.k.ask_lsblk = lambda: [disk("sdb", [self.drive.path])]
        self.assertEqual(self.k.drives(), [])  # the real own_drive: it's on the same drive as everything else here

    def test_finding_one(self):
        self.k.MEDIA = (str(self.root),)
        self.offered(disk("sdb", [self.drive.path], label="KIZZ USB"))
        for name in ("KIZZ USB", self.drive.path, self.drive.path + "/"):
            self.assertEqual(self.k.find_drive(name).path, self.drive.path)
        for name in ("/", "sda", ""):
            with self.assertRaisesRegex(self.k.Trouble, "isn't a USB drive"):
                self.k.find_drive(name)
        self.offered(disk("sdb", [self.drive.path], label="X"), disk("sdc", [self.drive.path + "2"], label="X"))
        with self.assertRaisesRegex(self.k.Trouble, "Two drives"):
            self.k.find_drive("X")

    def test_lsblk_missing(self):
        with mock.patch.object(self.k.subprocess, "run", side_effect=FileNotFoundError), self.assertRaisesRegex(self.k.Trouble, "look for drives"):
            self.k.drives()


class Whole(Base):
    """The commands and the windows from start to end, with a pretend drive."""

    def setUp(self):
        super().setUp()
        self.k.MEDIA, self.k.own_drive = (str(self.root),), lambda p: True
        self.k.ask_lsblk = lambda: [disk("sdb", [self.drive.path], label="KIZZ USB")]
        self.k.awake = contextlib.nullcontext
        self.top = self.root / "home/kim"
        (self.top / "Documents").mkdir()
        (self.top / "Documents/a.txt").write_bytes(b"first")

    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.k.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_commands(self):
        self.assertEqual(self.call("status"), (0, "No backup yet.\n"))
        self.assertIn("KIZZ USB: ", self.call("drives")[1])
        self.assertIn("no backup on this drive", self.call("list", "KIZZ USB")[1])
        code, out = self.call("run", "KIZZ USB")
        self.assertEqual(code, 0, out)
        self.assertIn("so it fits", out)
        self.assertIn("Anyone who gets the drive", out)
        self.assertRegex(self.call("status")[1], r"^Last backup: \d+ \w+, \d\d:\d\d, on 'KIZZ USB'\.")
        self.assertEqual(json.loads(self.call("status", "--json")[1])["last"]["files"], 1)
        (self.top / "Documents/a.txt").write_bytes(b"second!")
        self.assertRegex(self.call("list", "KIZZ USB")[1], r"^1  \d")
        code, out = self.call("restore", "KIZZ USB", "1", "Documents/a.txt")
        self.assertEqual((code, (self.top / "Documents/a.txt").read_bytes()), (0, b"first"), out)
        self.assertEqual(len(os.listdir(self.top / "Documents")), 2)
        self.assertEqual(self.call("restore", "KIZZ USB", "9", ".")[0], 3)
        self.assertEqual(self.call("run", "/")[0], 3)

    def test_fresh_computer(self):
        self.call("run", "KIZZ USB")
        new = self.root / "home/sam"
        new.mkdir()
        self.k.home_folder, self.k.computer_id = lambda: str(new), lambda: "ffff0000"
        self.assertIn("a1b2c3d4-kim/1  ", self.call("list", "KIZZ USB")[1])
        code, out = self.call("restore", "KIZZ USB", "a1b2c3d4-kim/1", ".")
        self.assertEqual((code, (new / "Documents/a.txt").read_bytes()), (0, b"first"), out)
        self.assertEqual(self.call("run", "KIZZ USB")[0], 0)  # its own folder, next to the old one
        self.assertEqual(sorted(os.listdir(pathlib.Path(self.drive.path) / "kizzOS Backup")), ["a1b2c3d4-kim", "ffff0000-sam"])

    def test_not_as_admin(self):
        self.k.me = lambda: 0
        self.assertEqual(self.call("run", "KIZZ USB"), (2, "Run this as yourself, not as admin.\n"))

    def windows(self, *answers):
        asked, left = [], list(answers)

        def dialog(*args):
            asked.append(args)
            want = left.pop(0)
            if isinstance(want, str) and args[0] == "--menu":
                names = list(args[2:])
                return 0, names[next(i for i in range(1, len(names), 2) if want in names[i]) - 1]
            return (0, "") if want else (1, "")
        self.k.dialog, self.k.Progress = dialog, lambda text: contextlib.nullcontext(None)
        self.assertEqual(self.k.main([]), 0)
        self.assertEqual(left, [])
        return asked

    def test_windows(self):
        asked = self.windows("Back up now", True, True, False)
        self.assertIn("No backup yet.", asked[0])
        self.assertIn("Anyone who gets the drive", asked[1][1])
        self.assertIn("The backup is finished. 1 file is safe", asked[2][1])
        asked = self.windows("Back up now", True, True, False)
        self.assertNotIn("Anyone who gets the drive", asked[1][1])  # only said once
        (self.top / "Documents/a.txt").unlink()
        asked = self.windows("Get files back", "(newest)", "Documents", "a.txt", True, True, False)
        self.assertEqual((self.top / "Documents/a.txt").read_bytes(), b"first")
        self.assertIn("Put back 'a.txt' from", asked[4][1])
        self.windows("Get files back", "(newest)", "Documents", "Back", "Documents", "whole folder", True, True, False)
        self.windows("Get files back", "(newest)", False, False)

    def test_windows_without_a_drive(self):
        self.k.ask_lsblk = lambda: []
        asked = self.windows("Back up now", True, False)
        self.assertEqual(asked[1], ("--sorry", self.k.PLUG_IN))

    def test_windows_ask_before_removing_versions(self):
        for text in (b"1" * 100, b"2" * 100, b"3" * 100):
            (self.top / "Documents/a.txt").write_bytes(text)
            self.call("run", "KIZZ USB")
        (self.top / "Documents/a.txt").write_bytes(b"4" * 150)
        with mock.patch.object(self.k.Drive, "cluster", lambda d: 1), \
                mock.patch.object(self.k.Drive, "free", lambda d: 1000 + 250 - sum(p.stat().st_size for p in (pathlib.Path(self.store().older)).rglob("*") if p.is_file())):
            asked = self.windows("Back up now", False, False)
            self.assertIn("Remove the oldest version", asked[1][1])
            self.assertEqual(len(self.store().versions()), 3)
            self.windows("Back up now", True, True, False)
        self.assertEqual(list(self.store().versions()), [2, 3, 4])

    def test_long_folders_have_pages(self):
        data = {"files": {f"f{i:04d}": {} for i in range(450)}, "links": {}, "folders": {}}
        picks = iter(["Show more (250", "Show more (50", "f0449"])
        self.k.menu = lambda text, items: next(iter([i for w in [next(picks)] for i, n in enumerate(items) if w in n]))
        self.assertEqual(self.k.browse(data, "1 Dec"), ("f0449", True))

    def test_names_cannot_mess_up_windows(self):
        self.assertEqual(self.k.shown("<b>x</b>\n\x1b\udcff"), "‹b›x‹/b›???")

    def test_files_are_clean(self):
        root = HERE.parents[1]
        for path in (SCRIPT, root / "system_files/usr/share/applications/org.kizzos.backup.desktop", HERE / "README.md", __file__):
            data = pathlib.Path(path).read_bytes()
            self.assertFalse(b"\r" in data or data.startswith(b"\xef\xbb\xbf") or "\u2014".encode() in data, path)


if __name__ == "__main__":
    unittest.main()
