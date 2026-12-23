#!/usr/bin/env python3
"""Tests for File History with a pretend btrfs and pretend snapshots. Needs nothing but Python 3.12.

On Linux the reading tests use real folders and the real Tree class, elsewhere a copy of its rules in memory.
"""
import contextlib, errno, importlib.machinery, importlib.util, io, json, os, pathlib, shutil, stat, sys, tempfile, time
import types, unittest
from unittest import mock

BASE = pathlib.Path(__file__).resolve().parents[2] / "system_files/usr"
LINUX = sys.platform == "linux"
T0 = 1_790_000_000  # a normal day in 2026


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


sys.dont_write_bytecode = True
h = load("helper", BASE / "libexec/kizz-history-helper")
c = load("client", BASE / "bin/kizz-history")


class Pretend:
    """Stands in for the btrfs command. Snapshots are plain copies, their being a subvolume is only noted down."""

    def __init__(self, root):
        self.home, self.store = str(root / "home"), str(root / "home/.kizz-history")
        self.subvolumes, self.readonly, self.calls, self.fail = set(), set(), [], {}
        self.each = 0  # space one snapshot holds
        self.other = 0  # space used by the user's own files
        self.size = 119 * h.GB

    def __call__(self, *args, timeout=0):
        self.calls.append(args)
        what = args[1] if args[0] == "subvolume" else args[0]
        if what in self.fail:
            raise self.fail[what]
        if what == "snapshot":
            assert args[2] == "-r" and args[3] == self.home, args
            target = args[4]
            assert os.path.dirname(target) == self.store and not os.path.exists(target), target
            shutil.copytree(self.home, target, symlinks=True, ignore=shutil.ignore_patterns(".kizz-history"))
            self.add(target)
        elif what == "property":
            assert args[1:3] == ("get", "-ts") and args[4] == "ro"
            return b"ro=true\n" if args[3] in self.readonly else b"ro=false\n"
        elif what == "delete":
            assert len(args) == 4 and args[2] == "--commit-after"
            path = args[3]
            assert os.path.dirname(path) == self.store, f"tried to delete {path}"
            assert path in self.subvolumes and path in self.readonly, f"tried to delete {path}"
            shutil.rmtree(path)
            self.subvolumes.discard(path)
        elif what == "show":
            return b"\tGeneration: \t\t99\n\tGen at creation: \t7\n"
        else:
            assert what == "sync", args
        return b""

    def add(self, path, readonly=True):
        os.makedirs(path, exist_ok=True)
        self.subvolumes.add(path)
        if readonly:
            self.readonly.add(path)

    def disk(self):
        return self.size - self.other - self.each * len(self.subvolumes), self.size

    def deleted(self):
        return [os.path.basename(a[3]) for a in self.calls if a[1] == "delete"]


class Machine(unittest.TestCase):
    """A pretend computer."""

    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="kizz-history-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.home = self.root / "home"
        (self.home / "ann").mkdir(parents=True)
        (self.home / "ann/letter.txt").write_text("one")
        for d in ("run", "power", "proc", "state"):
            (self.root / d).mkdir()
        (self.root / "run/1000").mkdir()
        self.fs = Pretend(self.root)
        real = os.lstat

        def lstat(path, **kw):
            st = real(path, **kw)
            path = os.fspath(path)
            top = path == self.fs.home or path in self.fs.subvolumes
            return types.SimpleNamespace(st_mode=st.st_mode, st_ino=256 if top else 9999, st_mtime=st.st_mtime,
                                         st_dev=hash(path) if path in self.fs.subvolumes else 1, st_uid=0)
        fake_os = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os)})
        fake_os.lstat = lstat
        patches = dict(HOME=self.fs.home, STORE=self.fs.store, STATE=str(self.root / "state"),
                       LOCK=str(self.root / "lock"), RUNTIME=str(self.root / "run"), POWER=str(self.root / "power"),
                       PROC=str(self.root / "proc"), btrfs=self.fs, disk=self.fs.disk, os=fake_os,
                       file_system=lambda path: "btrfs", pieces=lambda path, since: iter(()),
                       only_root=lambda st: stat.S_ISDIR(st.st_mode))
        for name, value in patches.items():
            p = mock.patch.object(h, name, value)
            p.start()
            self.addCleanup(p.stop)
        out = contextlib.redirect_stdout(io.StringIO())
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)
        err = contextlib.redirect_stderr(io.StringIO())
        err.__enter__()
        self.addCleanup(err.__exit__, None, None, None)

    def names(self):
        return [s[2] for s in h.snapshots()]

    def status(self):
        return json.loads((self.root / "state/status.json").read_text())

    def power(self, name, **values):
        (self.root / "power" / name).mkdir()
        for key, value in values.items():
            (self.root / "power" / name / key).write_text(f"{value}\n")

    def game(self):
        (self.root / "proc/77").mkdir()
        (self.root / "proc/77/cmdline").write_bytes(b"/home/ann/.steam/SteamApps/common/Fun/fun\0")


class Making(Machine):
    def test_first_one_and_then_every_hour(self):
        for minute in range(0, 180, 5):
            h.tick(T0 + minute * 60)
        self.assertEqual(len(self.names()), 3)
        self.assertTrue(self.names()[0].startswith("00000001-"))
        self.assertEqual(self.status()["versions"], 3)
        self.assertEqual(self.status()["newest"], T0 + 120 * 60)
        self.assertTrue(self.status()["on"])

    def test_home_is_not_a_subvolume(self):
        with mock.patch.object(h, "file_system", lambda path: "ext2/ext3"):
            self.assertEqual(h.main(["tick"]), 0)
        self.assertEqual(self.fs.calls, [])
        self.assertFalse(os.path.exists(self.fs.store))
        self.assertIs(self.status()["available"], False)
        self.assertIn("can't work on this computer", self.status()["message"])

    def test_nobody_signed_in(self):
        (self.root / "run/1000").rmdir()
        (self.root / "run/42").mkdir()  # the login screen itself
        h.tick(T0)
        self.assertEqual(self.names(), [])

    def test_battery(self):
        self.power("mouse", type="Battery", scope="Device", capacity=3)
        self.assertFalse(h.battery_low())
        self.power("BAT0", type="Battery", capacity=12)
        self.assertTrue(h.battery_low())
        h.tick(T0)
        self.assertEqual(self.names(), [])
        self.power("AC", type="Mains", online=1)
        h.tick(T0)
        self.assertEqual(len(self.names()), 1)

    def test_game_waits_but_not_for_ever(self):
        h.tick(T0)
        self.game()
        h.tick(T0 + 5 * 3600)
        self.assertEqual(len(self.names()), 1)
        self.assertIn("A game is open", self.status()["message"])
        h.tick(T0 + 25 * 3600)
        self.assertEqual(len(self.names()), 2)

    def test_off_keeps_what_there_is(self):
        h.tick(T0)
        h.switch(False)
        h.tick(T0 + 9999)
        self.assertEqual(len(self.names()), 1)
        self.assertFalse(self.status()["on"])
        h.switch(True)
        h.tick(T0 + 9999)
        self.assertEqual(len(self.names()), 2)

    def test_interrupted_while_making(self):
        h.tick(T0)
        self.fs.fail["snapshot"] = h.Trouble("The drive refused: it was switched off")
        with mock.patch.object(h.time, "time", lambda: T0 + 4000):
            self.assertEqual(h.main(["tick"]), 3)
        self.assertEqual(len(self.names()), 1)
        self.assertIn("couldn't be kept", self.status()["message"])
        self.fs.fail.clear()
        h.tick(T0 + 4300)
        self.assertEqual(len(self.names()), 2)

    def test_clock_jumps(self):
        for hour in range(5):
            h.tick(T0 + hour * 3600)
        h.tick(T0 + 50 * 365 * 86400)   # far ahead
        self.assertEqual(len(self.names()), 6)
        h.tick(T0 + 6 * 3600)           # and back again
        self.assertEqual(len(self.names()), 7)
        h.tick(T0 + 6 * 3600 + 300)     # the one just made is the newest, although its date is older
        self.assertEqual(len(self.names()), 7)

    def test_months_without_the_laptop(self):
        for hour in range(3):
            h.tick(T0 + hour * 3600)
        h.tick(T0 + 200 * 86400)
        self.assertEqual(len(self.names()), 4)


class Keeping(Machine):
    def test_a_long_time(self):
        snaps, now = [], T0
        for hour in range(24 * 60):  # two months without a break
            now += 3600
            snaps.append((hour, now, f"n{hour}"))
            keep = h.keepers(snaps)
            snaps = [s for s in snaps if s[2] in keep]
        ages = [(now - at) / 3600 for _, at, _ in snaps]
        self.assertLessEqual(len(snaps), 24 + 8 + 5)
        self.assertEqual(sum(a < 24 for a in ages), 24)
        self.assertGreaterEqual(sum(24 <= a < 7 * 24 for a in ages), 5)
        self.assertGreater(max(ages), 21 * 24)

    def test_thinning_removes_only_extra_ones(self):
        for hour in range(40):
            h.tick(T0 + hour * 3600)
        self.assertLess(len(self.names()), 30)
        self.assertGreaterEqual(len(self.names()), 24)


class Strangers(Machine):
    """What isn't ours has to survive everything."""

    def test_foreign_things_survive(self):
        h.tick(T0)
        store = pathlib.Path(self.fs.store)
        self.fs.add(str(store / "my-own-snapshot"))                       # another name
        self.fs.add(str(store / "00000002-20260101T000000Z.bak"))
        self.fs.add(str(store / "00000003-20260101T000000Z"), readonly=False)  # not read-only
        (store / "00000004-20260101T000000Z").mkdir()                     # not a subvolume
        (store / "00000005-20260101T000000Z").write_text("a file")
        self.fs.add(str(self.home / "00000006-20260101T000000Z"))         # another place
        self.fs.other = 118 * h.GB
        h.tick(T0 + 60)
        self.assertEqual(self.fs.deleted(), ["00000001-" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(T0))])
        self.assertEqual(len(os.listdir(store)), 5)
        self.assertTrue((self.home / "00000006-20260101T000000Z").exists())
        self.assertTrue((self.home / "ann/letter.txt").exists())

    def test_names_that_point_elsewhere(self):
        h.tick(T0)
        for name in ("..", ".", "", "../ann", "00000001-20260101T000000Z/../../ann", "/", "00000001-20260101T000000Z\n"):
            with self.assertRaises(h.Trouble):
                h.remove(name)
        self.assertEqual(self.fs.deleted(), [])

    def test_store_made_by_somebody_else(self):
        os.mkdir(self.fs.store)
        with mock.patch.object(h, "only_root", lambda st: False):
            self.assertEqual(h.main(["tick"]), 3)
            self.assertEqual(h.main(["clear"]), 3)
        self.assertEqual(self.fs.calls, [])
        self.assertIn("nothing in it is touched", self.status()["message"])

    def test_store_rule(self):
        def st(mode, uid):
            return types.SimpleNamespace(st_mode=mode, st_uid=uid)
        real = load("helper2", BASE / "libexec/kizz-history-helper").only_root
        self.assertTrue(real(st(stat.S_IFDIR | 0o700, 0)))
        self.assertFalse(real(st(stat.S_IFDIR | 0o755, 0)))
        self.assertFalse(real(st(stat.S_IFDIR | 0o700, 1000)))
        self.assertFalse(real(st(stat.S_IFLNK | 0o700, 0)))


class FullDrive(Machine):
    def fill(self, count=10):
        for hour in range(count):
            h.tick(T0 + hour * 3600)
        self.fs.calls.clear()
        return T0 + count * 3600

    def test_removes_oldest_until_there_is_room(self):
        now = self.fill()
        before = self.names()
        self.fs.each, self.fs.other = 2 * h.GB, 91 * h.GB  # 8 free, 11.9 needed
        h.tick(now - 3000)
        self.assertEqual(self.names(), before[2:])
        self.assertEqual(self.status()["space"], "ok")

    def test_little_space_keeps_the_newest_two(self):
        now = self.fill()
        before = self.names()
        self.fs.other = 110 * h.GB  # 9 free, whatever is removed
        h.tick(now - 3000)
        self.assertEqual(self.names(), before[-2:])
        h.tick(now)  # and still makes new ones, so the last hour is covered
        self.assertEqual(len(self.names()), 2)
        self.assertNotEqual(self.names(), before[-2:])
        self.assertIn("little free space", self.status()["message"])

    def test_almost_full_removes_all_and_makes_none(self):
        now = self.fill()
        self.fs.other = 115 * h.GB
        h.tick(now)
        self.assertEqual(self.names(), [])
        self.assertNotIn("snapshot", [a[1] for a in self.fs.calls])
        self.assertIn("almost full", self.status()["message"])

    def test_slow_cleanup_does_not_remove_too_much(self):
        now = self.fill()
        self.fs.other = 115 * h.GB
        self.fs.fail["sync"] = h.Trouble("The drive took too long to answer.")
        h.tick(now)
        self.assertEqual(len(self.fs.deleted()), 1)

    def test_also_while_off_and_on_low_battery(self):
        now = self.fill()
        self.power("BAT0", type="Battery", capacity=5)
        h.switch(False)
        self.fs.other = 115 * h.GB
        h.tick(now)
        self.assertEqual(self.names(), [])

    def test_refused_deletion_ends(self):
        now = self.fill(3)
        self.fs.other = 115 * h.GB
        self.fs.fail["delete"] = h.Trouble("The drive refused")
        h.tick(now)
        self.assertEqual(len(self.names()), 3)


class Space(Machine):
    def test_only_counts_what_nothing_else_uses(self):
        h.tick(T0)
        h.tick(T0 + 3600)
        first, second = [os.path.join(self.fs.store, n) for n in self.names()]
        data = {(self.fs.home, 0): [(10, 0, 100), (20, 0, 100)],
                (first, 0): [(10, 0, 100), (30, 0, 1000)],
                (second, 7): [(20, 0, 100), (40, 0, 5), (40, 5, 5), (30, 0, 1000)]}
        with mock.patch.object(h, "pieces", lambda path, since: iter(data[path, since])):
            self.assertEqual(h.measure(), 1010)

    def test_reads_btrfs_words(self):
        line = (b"inode 257 file offset 0 len 4096 disk start 13631488 offset 0 gen 9 flags NONE ann/x\n"
                b"inode 258 file offset 0 len 12 disk start 0 offset 0 gen 9 flags INLINE ann/y\n"
                b"transid marker was 10\n")
        real = load("helper3", BASE / "libexec/kizz-history-helper")
        run = mock.MagicMock(stdout=io.BytesIO(line), returncode=0)
        with mock.patch.object(real.subprocess, "Popen", return_value=run):
            self.assertEqual(list(real.pieces("/x", 0)), [(13631488, 0, 4096)])

    def test_clear(self):
        h.tick(T0)
        h.clear()
        self.assertEqual(self.names(), [])
        self.assertEqual((self.status()["versions"], self.status()["used_bytes"]), (0, 0))

    def test_clear_waits_for_the_space(self):
        h.tick(T0)
        for slow in (None, h.Trouble("The drive took too long to answer.")):
            self.fs.fail = {"sync": slow} if slow else {}
            self.fs.calls.clear()
            self.assertEqual(h.main(["clear"]), 0)
            self.assertEqual(self.fs.calls[-1][:2], ("subvolume", "sync"))

    def test_clear_goes_on_past_a_stranger(self):
        stranger = os.path.join(self.fs.store, "00000000-20200101T000000Z")
        h.tick(T0)
        self.fs.add(stranger, readonly=False)
        self.assertEqual(h.main(["clear"]), 3)
        self.assertEqual(self.names(), [os.path.basename(stranger)])


# ---------- reading and restoring ----------

class Link(str):
    pass


class Pipe:
    pass


class Memory:
    """The rules of helper.Tree, without Linux: a link on the way is never followed."""

    def __init__(self, name, at, spec):
        self.name, self.at, self.spec = name, at, spec

    def at_(self, parts):
        here = self.spec
        for i, part in enumerate(parts):
            if not isinstance(here, dict):
                raise NotADirectoryError(errno.ENOTDIR, "x")
            if part not in here:
                raise FileNotFoundError(errno.ENOENT, "x")
            here = here[part]
        return here

    def look(self, parts):
        try:
            it = self.at_(parts)
        except (FileNotFoundError, NotADirectoryError):
            return None
        data, mtime, mode = it if isinstance(it, tuple) else (it, 1, 0o644)
        form = (stat.S_IFDIR if isinstance(data, dict) else stat.S_IFLNK if isinstance(data, Link)
                else stat.S_IFIFO if isinstance(data, Pipe) else stat.S_IFREG)
        size = len(data) if isinstance(data, bytes) else 0
        return types.SimpleNamespace(st_mode=form | mode, st_ino=id(data), st_size=size,
                                     st_mtime_ns=mtime * 10 ** 9, st_ctime_ns=mtime)

    def names(self, parts):
        it = self.at_(parts)
        if not isinstance(it, dict):
            raise NotADirectoryError(errno.ENOTDIR, "x")
        return list(it)

    def link(self, parts):
        return str(self.at_(parts))

    def open(self, parts):
        it = self.at_(parts)
        data = it[0] if isinstance(it, tuple) else it
        if not isinstance(data, bytes):
            raise OSError(errno.ELOOP, "x")
        return io.BytesIO(data)


def write(folder, spec):
    folder.mkdir(exist_ok=True)
    for name, it in spec.items():
        path = folder / name
        data, mtime, mode = it if isinstance(it, tuple) else (it, 1, 0o644)
        if isinstance(data, dict):
            write(path, data)
        elif isinstance(data, Link):
            os.symlink(str(data), path)
        elif isinstance(data, Pipe):
            os.mkfifo(path)
        else:
            path.write_bytes(data)
            os.utime(path, (mtime, mtime))
            os.chmod(path, mode)


class Files(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="kizz-history-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.count = 0

    def tree(self, name, spec, at=T0):
        if not LINUX:
            return Memory(name, at, spec)
        self.count += 1
        folder = self.root / f"tree{self.count}"
        write(folder, spec)
        handle = os.open(folder, os.O_RDONLY)
        self.addCleanup(os.close, handle)
        return h.Tree(name, at, handle)

    def real_home(self, **files):
        home = self.root / "ann"
        home.mkdir()
        for name, text in files.items():
            (home / name.replace("_", ".")).write_bytes(text)
        return home

    def ids(self, past, live, *parts, **kw):
        return [v["id"] for v in h.versions(past, live, list(parts), **kw)["versions"]]


class Versions(Files):
    def test_only_real_differences(self):
        past = [self.tree("5", {"a": (b"new", 50, 0o644)}), self.tree("4", {"a": (b"new", 40, 0o600)}),
                self.tree("3", {"a": (b"old", 30, 0o644)}), self.tree("2", {"a": (b"old", 29, 0o644)}),
                self.tree("1", {"a": b"first!"})]
        live = self.tree("now", {"a": (b"new", 60, 0o644)})
        self.assertEqual(self.ids(past, live, "a"), ["3", "1"])

    def test_same_as_now_is_left_out_later_too(self):
        past = [self.tree("3", {"a": b"B"}), self.tree("2", {"a": b"A"}), self.tree("1", {"a": b"C"})]
        self.assertEqual(self.ids(past, self.tree("now", {"a": b"A"}), "a"), ["3", "1"])

    def test_folders(self):
        past = [self.tree("3", {"d": {"x": b"1", "s": {"y": b"2"}}}), self.tree("2", {"d": {"x": b"1", "s": {"y": b"3"}}}),
                self.tree("1", {"d": {"x": b"1"}})]
        self.assertEqual(self.ids(past, self.tree("now", {"d": {"x": b"1", "s": {"y": b"2"}}}), "d"), ["2", "1"])

    def test_gone_file_and_changed_kind(self):
        past = [self.tree("2", {}), self.tree("1", {"a": b"x"})]
        self.assertEqual(self.ids(past, self.tree("now", {}), "a"), ["1"])
        self.assertEqual(self.ids(past, self.tree("now", {"a": {}}), "a"), ["1"])

    def test_out_of_time_says_so(self):
        past = [self.tree("1", {"d": {"x": b"1"}})]
        found = h.versions(past, self.tree("now", {"d": {"x": b"1"}}), ["d"], seconds=-1)
        self.assertFalse(found["compared"])
        self.assertFalse(found["versions"][0]["certain"])

    def test_damaged_current_file(self):
        live = self.tree("now", {"a": (b"bad", 9, 0o644)})
        past = [self.tree("1", {"a": (b"yes", 1, 0o644)})]
        real = live.open
        live.open = lambda parts: (_ for _ in ()).throw(OSError(errno.EIO, "x"))
        self.assertEqual(self.ids(past, live, "a"), ["1"])
        live.open = real


class Escapes(Files):
    def test_paths(self):
        for bad in ("..", "../bob/x", "a/../../bob", "/etc/shadow", "a//b", ".", "a/.", "a\0b", None, 5, ["a"], "a/"):
            with self.assertRaises(h.Trouble, msg=repr(bad)):
                h.split(bad)
        self.assertEqual(h.split(""), [])
        self.assertEqual(h.split("a/..b/c\nd"), ["a", "..b", "c\nd"])

    @unittest.skipIf(not LINUX, "real links")
    def test_links_in_real_folders(self):
        secret = self.root / "bob"
        secret.mkdir()
        (secret / "x").write_text("secret")
        self.check_links(str(secret))

    def test_links(self):
        self.check_links("/var/home/bob")

    def check_links(self, target):
        past = self.tree("1", {"way": Link(target), "x": Link(target + "/x"), "up": Link("..")})
        live = self.tree("now", {"way": {"x": b"mine"}, "x": b"mine"})
        self.assertEqual(self.ids([past], live, "way", "x"), [])
        self.assertEqual(self.ids([past], live, "up", "bob", "x"), [])
        self.assertEqual(h.deleted([past], live, ["way"])["deleted"], [])
        found = h.versions([past], live, ["x"])["versions"]
        self.assertEqual([v["kind"] for v in found], ["link"])
        with self.assertRaises(OSError):
            past.open(["x"])
        for do in (h.restore, h.copy_to_look):
            home = self.root / do.__name__
            (home / "way").mkdir(parents=True)
            with self.assertRaises(h.Trouble):
                do(past, ["way", "x"], str(home))
            self.assertEqual([p.name for p in (home / "way").iterdir()], [])

    @unittest.skipIf(not LINUX, "real links")
    def test_link_comes_back_as_a_link(self):
        home = self.real_home()
        h.restore(self.tree("1", {"d": {"l": Link("/etc/shadow")}}), ["d"], str(home))
        self.assertEqual(os.readlink(home / "d/l"), "/etc/shadow")

    @unittest.skipIf(not LINUX, "pipes")
    def test_pipe_does_not_hang(self):
        past = self.tree("1", {"p": Pipe(), "d": {"p": Pipe(), "f": b"x"}})
        self.assertEqual(self.ids([past], self.tree("now", {}), "p"), [])
        with self.assertRaises(OSError):
            past.open(["p"])
        done = h.restore(past, ["d"], str(self.real_home()))
        self.assertEqual(done["skipped"], 1)

    def test_odd_names(self):
        odd = ["new\nline", "-rf", "--help", "a b", "ü€", "<b>x", "back\\slash", "\x1b[31m"]
        if LINUX:
            odd.append(os.fsdecode(b"\xff\xfe"))
        found = h.deleted([self.tree("1", {n: b"x" for n in odd})], self.tree("now", {}), [])["deleted"]
        self.assertEqual(sorted(f["name"] for f in found), sorted(odd))
        self.assertEqual(json.loads(json.dumps(found)), found)

    def test_only_known_versions_and_questions(self):
        past, live = [self.tree("1", {"a": b"x"})], self.tree("now", {})
        for question in ({"do": "restore", "path": "a", "id": "../2"}, {"do": "restore", "path": "a"}, {"do": "x", "path": "a"},
                         {"do": "versions"}, [], "x", {"do": "restore", "path": "", "id": "1"}, {"do": "copy", "path": "", "id": "1"}):
            with self.assertRaises(h.Trouble, msg=repr(question)):
                h.answer(question, past, live, str(self.root))


@unittest.skipIf(not LINUX, "needs Linux")
class Caller(unittest.TestCase):
    """Whose files are opened."""

    def test_only_own_folder(self):
        root = pathlib.Path(tempfile.mkdtemp(prefix="kizz-history-test-"))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        for snap in "123":
            (root / snap).mkdir()
        (root / "1/ann").mkdir()
        (root / "2/bob").mkdir()
        os.symlink("../1/ann", root / "3/ann")
        me = types.SimpleNamespace(pw_uid=os.getuid())
        snaps = [(int(n), T0, n) for n in "123"]
        with mock.patch.object(h, "STORE", str(root)), mock.patch.object(h, "snapshots", lambda: snaps), \
                mock.patch.object(h, "private_view", lambda: None):
            self.assertEqual([t.name for t in h.open_past(me, "ann")], ["1"])
            self.assertEqual(h.open_past(types.SimpleNamespace(pw_uid=os.getuid() + 1), "ann"), [])

    def test_callers_that_are_refused(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("PKEXEC_UID", None)
            for uid in (None, "x", "0", "-1", "4294967295"):
                if uid is not None:
                    os.environ["PKEXEC_UID"] = uid
                with self.assertRaises((h.Trouble, OverflowError)):
                    h.browse()


class Deleted(Files):
    def test_newest_version_of_each(self):
        past = [self.tree("2", {"a": b"2", "keep": b"k", ".hidden": b"", "x~": b""}, 20), self.tree("1", {"a": b"1", "b": {}, "keep": b"k"}, 10)]
        found = h.deleted(past, self.tree("now", {"keep": b"other"}), [])["deleted"]
        self.assertEqual([(f["name"], f["id"], f["kind"]) for f in found], [("a", "2", "file"), ("b", "1", "folder")])

    def test_many(self):
        found = h.deleted([self.tree("1", {f"f{i}": b"" for i in range(h.MOST_FOUND + 3)})], self.tree("now", {}), [])
        self.assertEqual((len(found["deleted"]), found["more"]), (h.MOST_FOUND, 3))


class Restoring(Files):
    def left(self, home):
        return sorted(p.name for p in home.iterdir())

    def test_current_one_is_kept(self):
        home = self.real_home(a_txt=b"now")
        past = self.tree("1", {"a.txt": (b"old", 1_700_000_000, 0o644)})
        done = h.restore(past, ["a.txt"], str(home), T0)
        kept = os.path.basename(done["kept"])
        self.assertRegex(kept, r"^a \(before restore \d+ \w+ \d\d\.\d\d\)\.txt$")
        self.assertEqual((home / "a.txt").read_bytes(), b"old")
        self.assertEqual((home / kept).read_bytes(), b"now")
        self.assertEqual(int((home / "a.txt").stat().st_mtime), 1_700_000_000)
        # Again in the same minute: nothing is written over
        again = h.restore(past, ["a.txt"], str(home), T0)
        self.assertRegex(os.path.basename(again["kept"]), r"\) 2\.txt$|\) 2$|2\.txt$")
        self.assertEqual((home / kept).read_bytes(), b"now")
        self.assertEqual(len(self.left(home)), 3)

    def test_deleted_file_and_folder(self):
        home = self.real_home()
        past = self.tree("1", {"a": b"x", "d": {"e": {"f": b"y"}, "g": b"z"}})
        self.assertIsNone(h.restore(past, ["a"], str(home))["kept"])
        h.restore(past, ["d"], str(home))
        self.assertEqual((home / "d/e/f").read_bytes(), b"y")
        self.assertEqual(self.left(home), ["a", "d"])

    def test_folder_keeps_the_current_one(self):
        home = self.real_home()
        (home / "d.v1").mkdir()
        (home / "d.v1/new").write_text("n")
        done = h.restore(self.tree("1", {"d.v1": {"old": b"o"}}), ["d.v1"], str(home), T0)
        self.assertEqual(self.left(home / "d.v1"), ["old"])
        self.assertRegex(os.path.basename(done["kept"]), r"^d\.v1 \(before")
        self.assertTrue(os.path.exists(os.path.join(done["kept"], "new")))

    def test_full_drive_changes_nothing(self):
        home = self.real_home(a=b"now")
        past = self.tree("1", {"a": b"old", "d": {"a": b"old"}})
        with mock.patch.object(h, "copy_file", side_effect=OSError(errno.ENOSPC, "full")):
            for parts in (["a"], ["d"]):
                with self.assertRaisesRegex(h.Trouble, "free space.*Nothing was changed"):
                    h.restore(past, parts, str(home))
        self.assertEqual((home / "a").read_bytes(), b"now")
        self.assertEqual(self.left(home), ["a"])

    def test_last_step_fails(self):
        home, real = self.real_home(a=b"now"), h.move

        def move(old, new):
            if ".kizz-restore-" in old:
                raise OSError(errno.EIO, "x")
            real(old, new)
        with mock.patch.object(h, "move", move), self.assertRaisesRegex(h.Trouble, "Nothing was changed"):
            h.restore(self.tree("1", {"a": b"old"}), ["a"], str(home))
        self.assertEqual((home / "a").read_bytes(), b"now")
        self.assertEqual(self.left(home), ["a"])

    def test_cut_off_between_the_steps(self):
        """The power goes at the worst moment: the current file is there, under its other name."""
        home, real = self.real_home(a=b"now"), h.move

        def move(old, new):
            if ".kizz-restore-" in old:
                raise KeyboardInterrupt
            real(old, new)
        with mock.patch.object(h, "move", move), self.assertRaises(KeyboardInterrupt):
            h.restore(self.tree("1", {"a": b"old"}), ["a"], str(home))
        self.assertEqual([(home / n).read_bytes() for n in self.left(home)], [b"now"])

    def test_leftovers_of_a_cut_off_restore(self):
        home = self.real_home()
        for name, age in ((".kizz-restore-old", 90000), (".kizz-restore-fresh", 10)):
            (home / name / "item").mkdir(parents=True)
            os.utime(home / name, (time.time() - age,) * 2)
        h.restore(self.tree("1", {"a": b"x"}), ["a"], str(home))
        self.assertEqual(self.left(home), [".kizz-restore-fresh", "a"])

    def test_unreadable_parts_are_counted(self):
        home, real = self.real_home(), h.copy_file

        def copy_file(tree, parts, *rest):
            if parts[-1] == "locked":
                raise PermissionError(errno.EACCES, "x")
            real(tree, parts, *rest)
        with mock.patch.object(h, "copy_file", copy_file):
            done = h.restore(self.tree("1", {"d": {"locked": b"", "ok": b"1"}}), ["d"], str(home))
        self.assertEqual((done["skipped"], self.left(home / "d")), (1, ["ok"]))

    @unittest.skipIf(not LINUX, "file rights")
    def test_rights(self):
        home = self.real_home()
        past = self.tree("1", {"run": (b"#!", 1, 0o6755), "private": (b"s", 1, 0o600), "d": {"in": b"x"}})
        os.chmod(self.root / f"tree{self.count}/d", 0o555)
        self.addCleanup(os.chmod, self.root / f"tree{self.count}/d", 0o755)
        for name in ("run", "private", "d", "d"):
            h.restore(past, [name], str(home), T0)
        self.assertEqual([stat.S_IMODE((home / n).stat().st_mode) for n in ("run", "private", "d")], [0o755, 0o600, 0o555])
        self.assertFalse([n for n in self.left(home) if n.startswith(".kizz")])
        copy = h.copy_to_look(past, ["run"], str(home))["copy"]
        self.assertEqual(stat.S_IMODE(os.stat(copy).st_mode), 0o400)

    @unittest.skipIf(not LINUX, "real links")
    def test_leftover_with_a_link_to_a_real_folder(self):
        home = self.real_home()
        (home / "real").mkdir(mode=0o755)
        (home / ".kizz-restore-old/item").mkdir(parents=True)
        os.symlink(home / "real", home / ".kizz-restore-old/item/link")
        os.symlink(home / "real", home / ".kizz-restore-link")
        os.utime(home / ".kizz-restore-old", (1, 1))
        h.tidy(str(home), ".kizz-restore-", 100)
        self.assertEqual(self.left(home), [".kizz-restore-link", "real"])
        self.assertEqual(stat.S_IMODE((home / "real").stat().st_mode), 0o755)

    def test_copy_to_look_at(self):
        home = self.real_home(a_txt=b"now")
        done = h.copy_to_look(self.tree("1", {"a.txt": b"old"}), ["a.txt"], str(home))
        copy = pathlib.Path(done["copy"])
        self.assertEqual(copy.read_bytes(), b"old")
        self.assertRegex(copy.name, r"^a \(from .*\)\.txt$")
        self.assertFalse(os.access(copy, os.W_OK) and not LINUX)
        self.assertEqual((home / "a.txt").read_bytes(), b"now")
        os.chmod(copy, 0o600)

    def test_long_names(self):
        for name in ("a" * 251 + ".txt", "ü" * 127, "x." + "y" * 200, ".bashrc"):
            new = h.named(name, "before restore 23 Dec 14.00", False)
            self.assertLessEqual(len(os.fsencode(new)) + 3, 255)
            self.assertIn("before restore", new)

    def test_folder_it_was_in_is_gone(self):
        with self.assertRaisesRegex(h.Trouble, "folder it was in is gone"):
            h.restore(self.tree("1", {"d": {"a": b""}}), ["d", "a"], str(self.real_home()))


# ---------- the windows ----------

class Windows(unittest.TestCase):
    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp(prefix="kizz-history-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.asked, self.shown, self.answers, self.replies = [], [], [], {}
        for name, value in {"ask": self.ask, "dialog": self.dialog, "relabel": lambda path: None}.items():
            p = mock.patch.object(c, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(c, "WINDOW", str(self.home / "no-window"))  # so the plain ones are used
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(c.os.path, "expanduser", lambda _: str(self.home))
        p.start()
        self.addCleanup(p.stop)

    def ask(self, action, question=None, waiting=None):
        self.asked.append((action, question))
        reply = self.replies[question["do"] if question else action]
        if isinstance(reply, Exception):
            raise reply
        return reply

    def dialog(self, *args):
        self.shown.append(args)
        if args[0] in ("--msgbox", "--sorry", "--passivepopup"):
            return 0, ""
        return self.answers.pop(0)

    def test_restore(self):
        (self.home / "a.txt").write_text("x")
        now = time.time()
        self.replies = {"versions": {"versions": [{"id": "v2", "time": now, "size": 1500, "certain": True},
                                                  {"id": "v1", "time": now - 86400, "size": 3, "certain": True}],
                                     "compared": True, "unreadable": 0},
                        "restore": {"restored": "/x/a.txt", "kept": "/x/a (before restore).txt", "skipped": 0}}
        self.answers = [(0, "1"), (2, ""), (0, "1"), (1, "")]  # pick, back, pick, restore
        self.assertEqual(c.main(["earlier", str(self.home / "a.txt")]), 0)
        self.assertEqual(self.asked[-1], ("browse", {"path": "a.txt", "id": "v1", "do": "restore"}))
        items = self.shown[0][self.shown[0].index("--") + 1:]
        self.assertTrue(items[1].startswith("Today") and "1.5 KB" in items[1] and items[3].startswith("Yesterday"))
        self.assertIn("same drive", " ".join(self.shown[0]))
        self.assertEqual(self.shown[-1][0], "--passivepopup")

    def test_deleted_with_an_odd_name(self):
        name = "--<b>x\\n"
        self.replies = {"deleted": {"deleted": [{"name": name, "id": "v1", "time": 1, "kind": "file", "size": 1}], "more": 0}}
        self.answers = [(0, "0"), (2, ""), (1, "")]
        self.assertEqual(c.main(["deleted", str(self.home)]), 0)
        first = self.shown[0]
        self.assertTrue(all("<" not in a for a in first))
        self.assertGreater(first.index(next(a for a in first if a.startswith("--‹b"))), first.index("--"))

    def test_nothing_and_errors(self):
        self.replies = {"versions": {"versions": [], "compared": True, "unreadable": 0}}
        with mock.patch.object(c, "STATUS", str(self.home / "none")):
            self.assertEqual(c.main(["earlier", str(self.home / "a")]), 0)
        self.assertIn("no other version", self.shown[-1][1])
        self.replies = {"versions": c.Trouble("Busy.")}
        self.assertEqual(c.main(["earlier", str(self.home / "a")]), 3)
        self.assertEqual(self.shown[-1], ("--sorry", "Busy."))

    def for_window(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = c.main(["for-window", *args])
        return code, json.loads(out.getvalue())

    def test_page_of_our_window(self):
        path = self.home / "a b%.txt"
        path.write_text("x")
        now = time.time()
        self.replies = {"versions": {"versions": [{"id": "v2", "time": now, "kind": "file", "size": 1500, "certain": True}],
                                     "compared": False, "unreadable": 0},
                        "restore": {"restored": "/x", "kept": "/x/a b% (before restore).txt", "skipped": 0}}
        code, page = self.for_window("earlier", c.quoted(path))
        self.assertEqual((code, page["heading"], page["exists"], page["empty"], len(page["notes"])), (0, "a b%.txt", True, "", 2))
        self.assertEqual(self.asked[-1], ("browse", {"do": "versions", "path": "a b%.txt"}))
        entry = page["items"][0]
        self.assertTrue(entry["when"].startswith("Today") and entry["size"] == "1.5 KB")
        code, done = self.for_window("restore", entry["file"], entry["id"])
        self.assertEqual(self.asked[-1], ("browse", {"path": "a b%.txt", "id": "v2", "do": "restore"}))
        self.assertEqual((code, done["trouble"]), (0, False))
        self.assertIn("before restore", done["text"])
        self.replies["restore"]["skipped"] = 2
        self.assertTrue(self.for_window("restore", entry["file"], entry["id"])[1]["trouble"])
        self.assertEqual(self.shown, [])

    def test_deleted_page_of_our_window(self):
        name = os.fsdecode("ü<b>".encode()) if os.name == "nt" else os.fsdecode(b"\xff<b>")  # not valid text
        self.replies = {"deleted": {"deleted": [{"name": name, "id": "v1", "time": 1, "kind": "folder", "size": None}], "more": 3},
                        "restore": {"restored": "/x", "kept": None, "skipped": 0}}
        page = self.for_window("deleted", c.quoted(self.home))[1]
        entry = page["items"][0]
        self.assertEqual((entry["size"], page["byName"], page["exists"], len(page["notes"])), ("Folder", True, False, 2))
        self.assertNotIn("<", entry["name"])
        json.dumps(page, ensure_ascii=False).encode()
        self.for_window("restore", entry["file"], "v1")
        self.assertEqual(self.asked[-1][1]["path"], name)

    def test_page_with_nothing_or_trouble(self):
        self.replies = {"versions": {"versions": [], "compared": True, "unreadable": 0}}
        with mock.patch.object(c, "STATUS", str(self.home / "none")):
            page = self.for_window("earlier", c.quoted(self.home / "a"))[1]
        self.assertIn("no other version", page["empty"])
        self.replies = {"versions": c.Trouble("Busy.")}
        self.assertEqual(self.for_window("earlier", c.quoted(self.home / "a")), (3, {"error": "Busy."}))
        for args in (("earlier", c.quoted(self.home / "a"), "v1"), ("restore", c.quoted(self.home / "a")), ("clear", "/")):
            self.assertEqual(self.for_window(*args)[0], 3)

    @unittest.skipIf(os.name == "nt", "needs Linux")
    def test_plain_windows_only_if_ours_does_not_open(self):
        self.replies = {"versions": {"versions": [], "compared": True, "unreadable": 0}}
        ours = self.home / "ours"
        for script, plain in (("echo open; exit 1", False), ("exit 1", True), ("kill -SEGV $$", True), ("exit 0", True)):
            ours.write_text(f"#!/bin/sh\n{script}\n")
            ours.chmod(0o755)
            self.shown.clear()
            with mock.patch.object(c, "WINDOW", str(ours)), mock.patch.object(c, "STATUS", str(self.home / "none")):
                self.assertEqual(c.main(["earlier", str(self.home / "a")]), 0)
            self.assertEqual(bool(self.shown), plain, script)

    def test_only_inside_home(self):
        for path in (self.home, self.home.parent / "other", self.home / ".." / "x", str(self.home) + "-two/x"):
            with self.assertRaises(c.Trouble):
                c.within(path)
        self.assertEqual(c.within(self.home / "a/b"), "a/b")
        self.assertEqual(c.within(str(self.home / "a") + os.sep), "a")
        self.assertEqual(c.within(self.home, folder_itself=True), "")

    def test_times(self):
        now = time.mktime((2026, 12, 23, 15, 0, 0, 0, 0, -1))
        for at, text in (((2026, 12, 23, 14, 0), "Today 14:00"), ((2026, 12, 22, 23, 59), "Yesterday 23:59"),
                         ((2026, 12, 18, 9, 5), "Friday 09:05"), ((2026, 12, 2, 9, 5), "2 December 09:05"),
                         ((2025, 12, 23, 9, 5), "23 December 2025 09:05"), ((2026, 12, 24, 1, 0), "24 December 01:00")):
            self.assertEqual(c.when(time.mktime((*at, 0, 0, 0, -1)), now), text)

    def test_times_in_a_sentence(self):
        now = time.mktime((2026, 12, 23, 15, 0, 0, 0, 0, -1))
        for at, text in (((2026, 12, 23, 14, 0), "today at 14:00"), ((2026, 12, 22, 23, 59), "yesterday at 23:59"),
                         ((2026, 12, 18, 9, 5), "Friday at 09:05"), ((2025, 12, 23, 9, 5), "23 December 2025 at 09:05")):
            self.assertEqual(c.when_inside(time.mktime((*at, 0, 0, 0, -1)), now), text)

    def test_status_without_anything(self):
        with mock.patch.object(c, "STATUS", str(self.home / "none")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(c.main(["status", "--json"]), 0)
            self.assertIsNone(json.loads(out.getvalue())["available"])
            self.assertIn("hasn't started", c.status_text(c.status()))


class Shipped(unittest.TestCase):
    """The files themselves."""

    def test_bytes(self):
        for path in (*BASE.parent.rglob("*"), *pathlib.Path(__file__).parent.glob("*.*")):
            if path.is_file() and path.suffix != ".pyc":
                raw = path.read_bytes()
                self.assertNotIn(b"\r", raw, path)
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), path)
                raw.decode()

    def test_actions_match(self):
        import xml.etree.ElementTree as xml
        tree = xml.parse(BASE / "share/polkit-1/actions/org.kizzos.history.policy")
        rules = {}
        for action in tree.iter("action"):
            notes = {a.get("key").rsplit(".", 1)[1]: a.text for a in action.iter("annotate")}
            self.assertEqual(notes["path"], c.HELPER)
            rules[notes["argv1"]] = action.find("defaults/allow_active").text
        self.assertEqual(rules, {"browse": "yes", "space": "yes", "on": "yes", "off": "auth_admin", "clear": "auth_admin"})

    def test_no_promise_of_a_backup(self):
        text = (BASE / "bin/kizz-history").read_text(encoding="utf-8")
        self.assertIn("isn't a backup", text)
        self.assertNotIn("cloud", text.lower())


if __name__ == "__main__":
    unittest.main()
