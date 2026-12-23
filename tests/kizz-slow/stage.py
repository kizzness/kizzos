#!/usr/bin/env python3
"""Runs as root in a test machine: makes it slow in different ways and asks Task Manager why. Prints "slow: ..." lines.
Passes if at least 9 of 10 answers are right, and if everything is fine again after each one"""
import json, os, pathlib, pwd, shutil, subprocess, sys, time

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


def busy_drive():
    big_file()
    app("Player", "drive", FILE)


def busy_drive_system():
    big_file()
    subprocess.Popen([WORK, "drive", str(FILE)])


def full_drive():
    free = shutil.disk_usage(HOME).free
    subprocess.run(["fallocate", "-l", str(free - (700 << 20)), str(FILL)], check=True)
    os.sync()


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
        print(f"slow: {'ok  ' if good else 'WRONG'} {what}: \"{got['headline']}\" {got['reason']} [{got['rule']}] [{got['fix']}] free: {memory()[1]} MB, waiting for the drive: {pressure()}%", flush=True)
    stop()
    passed = right >= 9 and not noisy
    print(f"slow: {right} of {len(STAGES)} right" + (f", {noisy} times not calm" if noisy else ""))
    print("slow: done" if passed else "slow: FAIL", flush=True)
    return not passed


if __name__ == "__main__":
    sys.exit(main())
