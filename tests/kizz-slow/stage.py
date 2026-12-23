#!/usr/bin/env python3
"""Runs as root in a test machine: makes it slow in different ways and asks Task Manager why. Prints "slow: ..." lines.
Passes if at least 9 of 10 answers are right, and if everything is fine again after each one"""
import json, mmap, os, pathlib, pwd, random, shutil, subprocess, sys, time

USER = "tester"
WORK = "/usr/libexec/kizz-test-work"
HOME = pathlib.Path("/home") / USER
GAME = HOME / "steamapps/common/Space Game/space"
FILL, FILE = HOME / "fill", HOME / "big-file"
NAMES = ("Encoder", "Editor", "Chat", "Player", "Notes", "Painter")


def as_user(*args):
    run = f"/run/user/{pwd.getpwnam(USER).pw_uid}"
    return ["runuser", "-u", USER, "--", "env", f"HOME={HOME}", f"XDG_RUNTIME_DIR={run}", f"DBUS_SESSION_BUS_ADDRESS=unix:path={run}/bus", *args]


def memory():
    """(total, free) in MB"""
    lines = dict(l.split(":") for l in open("/proc/meminfo"))
    return [int(lines[k].split()[0]) // 1024 for k in ("MemTotal", "MemAvailable")]


def pressure():
    """How much of the last 10 seconds something waited for the drive, in percent"""
    return pathlib.Path("/proc/pressure/io").read_text().split("avg10=")[1].split()[0]


def filled():
    """Waits until the pretend apps have all the memory they want"""
    end, last = time.time() + 120, memory()[1]
    while time.time() < end:
        time.sleep(3)
        now = memory()[1]
        if now > last - 40:
            return
        last = now


def drive_feels():
    """What someone notices: how long a small read takes, like the many that opening an app needs. Also how busy the drive is"""
    def ticks():
        return max(int(l.split()[12]) for l in open("/proc/diskstats") if l.split()[2].startswith("vd"))
    files = [p for p in pathlib.Path("/usr/lib64").glob("*.so*") if p.is_file() and p.stat().st_size > 1 << 18]
    block, took = mmap.mmap(-1, 1 << 14), []
    before, begun = ticks(), time.time()
    for _ in range(60):
        file = random.choice(files)
        handle = os.open(file, os.O_RDONLY)
        os.posix_fadvise(handle, 0, 0, os.POSIX_FADV_DONTNEED) # from the drive, not from the copy in memory
        os.posix_fadvise(handle, 0, 0, os.POSIX_FADV_RANDOM)
        at = random.randrange(file.stat().st_size >> 14) << 14
        start = time.time()
        os.preadv(handle, [block], at)
        took.append((time.time() - start) * 1000)
        os.close(handle)
        time.sleep(0.05)
    took.sort()
    busy = (ticks() - before) / 10 / (time.time() - begun)
    return f"a small read takes {took[30]:.1f} ms, a slow one {took[56]:.1f} ms, the drive is busy {busy:.0f}% of the time, programs wait {pressure()}%"


count = 0


def app(name, *work, program=(WORK,)):
    """Starts a pretend app the way Plasma starts apps: in a unit of its own"""
    global count
    count += 1
    subprocess.run(as_user("systemd-run", "--user", "--quiet", "--collect", "--slice=app.slice", f"--unit=app-{name.lower()}-{count}.scope",
                           "--scope", "sh", "-c", 'setsid "$@" >/dev/null 2>&1 </dev/null &', "sh", *program, *map(str, work)), check=True, timeout=30)


def stop():
    subprocess.run(["pkill", "-9", "-f", WORK]) # one of them runs as root
    subprocess.run(["pkill", "-9", "-u", USER, "-f", str(GAME)])
    for file in (FILL, FILE):
        file.unlink(missing_ok=True)


def ask(seconds=18):
    out = subprocess.run(as_user("kizz-taskmanager", "--say", str(seconds)), capture_output=True, text=True, timeout=seconds + 60)
    try:
        return json.loads(out.stdout)
    except ValueError:
        return {"rule": "no answer", "headline": out.stderr[-300:], "reason": "", "fix": ""}


def much_memory_one():
    app("Editor", "memory", memory()[1] - memory()[0] * 6 // 100)
    filled()


def much_memory_many():
    each = (memory()[1] - memory()[0] * 6 // 100) // len(NAMES)
    for name in NAMES:
        app(name, "memory", each)
    filled()


def game():
    GAME.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(WORK, GAME)
    subprocess.run(["chown", "-R", USER, str(HOME / "steamapps")], check=True)
    app("steam", "cpu", os.cpu_count(), "SteamLaunch", "AppId=5", program=(str(GAME),))


def big_file():
    """Real content: an empty file never reaches the drive"""
    with open(FILE, "wb") as f:
        for _ in range(512):
            f.write(os.urandom(1 << 20))
        os.fsync(f.fileno())
    os.chmod(FILE, 0o644)


def busy_drive(readers=4):
    big_file()
    for _ in range(readers):
        app("Player", "drive", FILE)


def busy_drive_system():
    big_file()
    for _ in range(4):
        subprocess.Popen([WORK, "drive", str(FILE)])


def full_drive():
    # What was deleted before gives its space back a while later, so more than once
    for i in range(12):
        os.sync()
        more = shutil.disk_usage(HOME).free - (700 << 20)
        if more > 20 << 20:
            had = FILL.stat().st_size if FILL.exists() else 0
            subprocess.run(["fallocate", "-o", str(had), "-l", str(more), str(FILL)], check=True)
        time.sleep(5)


# (what, how, the rule that has to speak, words in the headline, words in the button)
STAGES = [
    ("one app uses the whole processor", lambda: app("Encoder", "cpu", os.cpu_count()), "cpu-app", "Encoder", "Let other apps"),
    ("many apps use it together", lambda: [app(n, "cpu", 1) for n in NAMES], "cpu-many", "", ""),
    ("a game uses the processor", game, "cpu-game", "Space Game", ""),
    ("one app fills the memory", much_memory_one, "memory-low", "Editor", "Close Editor"),
    ("many apps fill the memory", much_memory_many, "memory-low", "Memory is", ""),
    ("one app has a lot of memory, but there is room", lambda: app("Painter", "memory", memory()[0] * 45 // 100), "memory-hog", "Painter", ""),
    ("an app left parts behind", lambda: [app("Chat", "memory", 80, "--type=renderer") for _ in range(2)], "leftovers", "Chat", "Close 2"),
    ("one app keeps the drive busy", busy_drive, "drive-busy", "Player", ""),
    ("the system keeps the drive busy", busy_drive_system, "drive-busy", "The drive is very busy", ""),
    ("the drive is full", full_drive, "drive-full", "almost full", ""),
]


def main():
    right, noisy = 0, 0
    for _ in range(12): # what starts with the desktop has to finish first
        calm = ask(10)
        if calm["rule"] == "fine":
            break
    print(f"slow: before: {calm}", flush=True)
    for what, start, rule, headline, fix in STAGES:
        stop()
        for _ in range(4): # averages over 10 seconds have to go down again
            before = ask(8)
            if before["rule"] == "fine":
                break
        else:
            noisy += 1
            print(f"slow: NOT CALM before '{what}': {before}", flush=True)
        try:
            start()
            time.sleep(4)
            got = ask()
        except (subprocess.SubprocessError, OSError) as e:
            got = {"rule": "test failed", "headline": str(e), "reason": "", "fix": ""}
        good = got["rule"] == rule and headline in got["headline"] and (fix in got["fix"] if fix else not got["fix"])
        right += good
        if rule == "drive-busy":
            print(f"slow:      {drive_feels()}", flush=True)
        print(f"slow: {'ok  ' if good else 'WRONG'} {what}: \"{got['headline']}\" {got['reason']} [{got['rule']}] [{got['fix']}] free: {memory()[1]} MB, on the drive {shutil.disk_usage(HOME).free >> 20} MB, waiting for the drive: {pressure()}%", flush=True)
    stop()
    for readers in (0, 1, 2, 8): # not judged: to see when a busy drive is really felt
        if readers:
            busy_drive(readers)
        time.sleep(20)
        print(f"slow: with {readers} programs reading: {drive_feels()}. Task Manager: {ask(8)['headline']}", flush=True)
        stop()
    passed = right >= 9 and not noisy
    print(f"slow: {right} of {len(STAGES)} right" + (f", {noisy} times not calm" if noisy else ""))
    print("slow: done" if passed else "slow: FAIL", flush=True)
    return not passed


if __name__ == "__main__":
    sys.exit(main())
