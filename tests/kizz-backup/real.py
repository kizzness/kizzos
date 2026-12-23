#!/usr/bin/env python3
"""Backups on drives with the formats real USB sticks have. Linux and root only, on a test machine: it makes its own drives
out of files and never looks at others. For each format:
  1. back up, change things, back up again, get both versions back
  2. kill the program in the middle, many times, then finish
  3. pull the drive out in the middle (from one moment to the next it only gives errors), check it, plug it in, finish
  real.py [FORMAT...]"""
import contextlib, hashlib, importlib.machinery, importlib.util, os, pathlib, random, shutil, signal, stat, subprocess, sys, tempfile, time

sys.dont_write_bytecode = True
PROGRAM = pathlib.Path(__file__).resolve().parents[2] / "system_files/usr/bin/kizz-backup"
FORMATS = {
    "ext4": (["mkfs.ext4", "-q", "-F"], ["e2fsck", "-fy"], "ext4"), "btrfs": (["mkfs.btrfs", "-q", "-f"], None, "btrfs"),
    "exfat": (["mkfs.exfat"], ["fsck.exfat", "-y"], "exfat"), "vfat": (["mkfs.vfat", "-F", "32"], ["fsck.vfat", "-a"], "vfat"),
    "ntfs": (["mkfs.ntfs", "-Q", "-F"], ["ntfsfix", "-d"], "ntfs3")}
ODD = ["plain.txt", "Case.txt", "case.txt", "what: is? this*.txt", "end.", "aux.txt", "100%25.txt", "ünïcödé 日本.txt", "x" * 250, ".hidden/set tings.conf"]


def program(home):
    os.environ["HOME"] = str(home)
    loader = importlib.machinery.SourceFileLoader("kizz_backup_real", str(PROGRAM))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    module.user_name = lambda: "tester"  # the folders at home have other names here
    return module


def run(*cmd, ok=(0,), **more):
    done = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **more)
    if done.returncode not in ok:
        raise SystemExit(f"{' '.join(map(str, cmd))}: {done.returncode}\n{done.stdout}{done.stderr}")
    return done.stdout.strip()


class Stick:
    """A file as a drive, behind a switch that can make it fail"""

    def __init__(self, box, kind):
        self.kind, self.name = kind, f"kizz-test-{kind}"
        make, self.check, self.fs = FORMATS[kind]
        self.file, self.place = box / f"{kind}.img", box / f"media-{kind}"
        with open(self.file, "wb") as f:
            f.truncate(400 << 20)
        self.loop = run("losetup", "--find", "--show", self.file)
        self.size = run("blockdev", "--getsz", self.loop)
        run("dmsetup", "create", self.name, "--table", f"0 {self.size} linear {self.loop} 0")
        run(*make, f"/dev/mapper/{self.name}")
        self.place.mkdir()

    def plug(self):
        run("mount", "-t", self.fs, f"/dev/mapper/{self.name}", self.place)

    def pull(self):
        run("dmsetup", "suspend", "--noflush", "--nolockfs", self.name)
        run("dmsetup", "load", self.name, "--table", f"0 {self.size} error")
        run("dmsetup", "resume", self.name)

    def unplug(self):
        run("umount", "-l", self.place)

    def again(self):
        """After pulling: the same drive in the same socket, looked over the way a computer does it"""
        self.unplug()
        time.sleep(1)
        for _ in range(20):  # the old mount lets go a little later
            if run("dmsetup", "info", "-c", "--noheadings", "-o", "open", self.name) == "0":
                break
            time.sleep(0.5)
        run("dmsetup", "suspend", "--noflush", self.name)
        run("dmsetup", "load", self.name, "--table", f"0 {self.size} linear {self.loop} 0")
        run("dmsetup", "resume", self.name)
        # A stick that is plugged in again is a new drive to Linux. This one isn't, so its old errors have to be asked for first
        handle = os.open(f"/dev/mapper/{self.name}", os.O_RDWR)
        with contextlib.suppress(OSError):
            os.fsync(handle)
        os.close(handle)
        run("blockdev", "--flushbufs", f"/dev/mapper/{self.name}")
        if self.check:
            run(*self.check, f"/dev/mapper/{self.name}", ok=(0, 1))
        self.plug()

    def gone(self):
        for cmd in (["umount", "-l", self.place], ["dmsetup", "remove", "--retry", self.name], ["losetup", "-d", self.loop]):
            subprocess.run([str(c) for c in cmd], capture_output=True)


def fill(home, seed, many=250):
    pick = random.Random(seed)
    for name in ODD:
        file = home / "Documents" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(pick.randbytes(pick.randrange(1, 9000)))
    for i in range(many):
        file = home / f"Projects/{i % 9}/part {i}.dat"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(pick.randbytes(pick.choice((0, 100, 5000, 200_000))))
    link = home / "Documents/link"
    if not link.is_symlink():
        link.symlink_to(home / "Projects")


def change(home, seed):
    pick = random.Random(seed)
    files = sorted((home / "Projects").rglob("*.dat"))
    for file in pick.sample(files, 30):
        file.write_bytes(pick.randbytes(3000))
    for file in pick.sample(files, 15):
        file.unlink(missing_ok=True)
    (home / f"new {seed}.txt").write_text(str(seed))


def picture(home):
    out = {}
    for path in sorted(home.rglob("*")):
        name = path.relative_to(home).as_posix()
        if name.startswith((".local", ".cache")):
            continue
        out[name] = os.readlink(path).replace(str(home), "~") if path.is_symlink() else "folder" if path.is_dir() \
            else (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns, stat.S_IMODE(path.stat().st_mode))
    return out


def drive(k, stick):
    return k.Drive(str(stick.place), "TEST", stick.kind).hold()


def back_up(k, stick):
    job = k.Backup(drive(k, stick))
    with k.plain_errors(job.drive):
        data = job.run(job.prepare())
    if data["not_copied"]:
        raise SystemExit(f"{stick.kind}: not copied: {data['not_copied']}")
    return data["number"]


def compare(k, stick, box, wanted):
    """Every version comes back exactly, on a fresh home with another name"""
    store = k.own_store(drive(k, stick))
    numbers = sorted(store.versions())
    for number, want in wanted.items():
        if number not in numbers:
            raise SystemExit(f"{stick.kind}: version {number} is gone, there are {numbers}")
        fresh = pathlib.Path(tempfile.mkdtemp(prefix="fresh-", dir=box))
        done = k.Restore(store, number, home=str(fresh)).run("")
        got = picture(fresh)
        if done.failed or got != want:
            wrong = [n for n in {*got, *want} if got.get(n) != want.get(n)]
            raise SystemExit(f"{stick.kind}: version {number} came back wrong: {done.failed[:5]} {[(n, want.get(n), got.get(n)) for n in wrong[:5]]}")
        shutil.rmtree(fresh)


class Counting:
    """The os module, but it stops before a chosen change and waits"""

    def __init__(self, stop):
        self.left, self.reached = stop, None

    def __getattr__(self, name):
        return getattr(os, name)

    def step(self):
        self.left -= 1
        if self.left == 0:
            self.reached()

    def counted(name):
        def call(self, *args, **more):
            self.step()
            return getattr(os, name)(*args, **more)
        return call

    mkdir, unlink, rmdir, rename, replace, fsync = map(counted, ("mkdir", "unlink", "rmdir", "rename", "replace", "fsync"))


def stopped_at(k, stick, step, what):
    """Starts a backup, does what() to it right before its change number `step`. True if it came that far and didn't finish"""
    sys.stdout.flush()
    (hear, tell), (wait, go) = os.pipe(), os.pipe()
    pid = os.fork()
    if not pid:
        code = 1
        with contextlib.suppress(BaseException):
            count, real_move = Counting(step), k.move
            count.reached = lambda: (os.write(tell, b"x"), os.read(wait, 1))

            def move(old, new):
                count.step()
                real_move(old, new)
            k.os, k.move = count, move
            os.close(hear)
            back_up(k, stick)
            code = 0
        os._exit(code)
    os.close(tell)
    reached = os.read(hear, 1) == b"x"
    if reached:
        what(pid)
        os.write(go, b"x")
    failed = os.waitpid(pid, 0)[1] != 0
    for handle in (hear, wait, go):
        os.close(handle)
    return reached and failed


def one(kind, box):
    began, stick = time.monotonic(), Stick(box, kind)
    home = box / f"home-{kind}"
    home.mkdir()
    k = program(home)
    try:
        stick.plug()
        fill(home, 1)
        wanted = {back_up(k, stick): picture(home)}
        took = time.monotonic() - began
        change(home, 2)
        wanted[back_up(k, stick)] = picture(home)
        compare(k, stick, box, wanted)
        print(f"{kind}: two versions came back exactly. The first backup took {took:.1f} s", flush=True)

        cut = 0
        for seed in range(3, 6):
            change(home, seed)
            fill(home / f"more {seed}", seed, 60)
            for step in (4, 40, 130, 60, 30):  # each one carries on where the one before stopped
                cut += stopped_at(k, stick, step, lambda pid: os.kill(pid, signal.SIGKILL))
                compare(k, stick, box, {max(wanted): wanted[max(wanted)]})
            k.own_store(drive(k, stick)).versions()
            wanted[back_up(k, stick)] = picture(home)
        compare(k, stick, box, wanted)
        if cut < 9:
            raise SystemExit(f"{kind}: only {cut} backups were really cut off, so this shows nothing")
        print(f"{kind}: cut off {cut} times, all {len(wanted)} versions came back exactly", flush=True)

        pulled = 0
        for seed, step in ((6, 10), (7, 100), (8, 200), (9, 260), (10, 300)):  # while copying, and while moving into place
            change(home, seed)
            fill(home / f"more {seed}", seed, 80)
            run("sync", "-f", stick.place)
            hit = stopped_at(k, stick, step, lambda pid: stick.pull())
            if not hit:
                print(f"{kind}: change {step} never came", flush=True)
            pulled += hit
            stick.again()
            compare(k, stick, box, {max(wanted): wanted[max(wanted)]})
            wanted[back_up(k, stick)] = picture(home)
        compare(k, stick, box, wanted)
        if pulled < 4:
            raise SystemExit(f"{kind}: the drive was only pulled out {pulled} times in the middle, so this shows too little")
        print(f"{kind}: pulled out {pulled} times in the middle, all {len(wanted)} versions came back exactly", flush=True)
        print(f"{kind}: OK after {time.monotonic() - began:.0f} s", flush=True)
    finally:
        stick.gone()


def offered(box):
    """What the real lsblk says. scsi_debug is a pretend removable drive in the kernel, and not every kernel has it"""
    if subprocess.run(["modprobe", "scsi_debug", "removable=1", "dev_size_mb=64"], capture_output=True).returncode:
        print("lsblk: this kernel has no pretend removable drive, so the list of drives was NOT tested")
        return
    place = pathlib.Path("/run/media/tester/STICK")
    try:
        subprocess.run(["udevadm", "settle"], timeout=30)
        disk = next("/dev/" + p.name for p in pathlib.Path("/sys/block").iterdir() if (p / "device/model").is_file()
                    and "scsi_debug" in (p / "device/model").read_text())
        run("mkfs.vfat", "-I", "-n", "STICK", disk)
        place.mkdir(parents=True)
        run("mount", disk, place)
        subprocess.run(["udevadm", "settle"], timeout=30)
        k = program(box)
        found = [(d.path, d.name, d.fs) for d in k.drives()]
        if found != [(str(place), "STICK", "vfat")]:
            raise SystemExit(f"Only the pretend stick should be offered, but it was {found}\n{run('lsblk', '-o', 'NAME,TRAN,RM,FSTYPE,LABEL,MOUNTPOINTS')}")
        print("lsblk: only the stick is offered, no drive of the system")
    finally:
        subprocess.run(["umount", "-l", place], capture_output=True)
        subprocess.run(["modprobe", "-r", "scsi_debug"], capture_output=True)


if __name__ == "__main__":
    if os.name != "posix" or os.geteuid():
        raise SystemExit("Only for a test machine, as root")
    kinds = sys.argv[1:] or [*FORMATS, "offered"]
    with tempfile.TemporaryDirectory(prefix="kizz-real-", ignore_cleanup_errors=True) as box:
        for kind in kinds:
            offered(pathlib.Path(box)) if kind == "offered" else one(kind, pathlib.Path(box))
    print("All backup tests with real formats passed")
