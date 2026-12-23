#!/usr/bin/env python3
"""Runs as root in a test machine: switches the screen reader on, opens each of our apps and the Start menu, and looks for buttons
and fields without a name, because the reader could only say "button" there. Also prints what the reader said. Prints "reader: ..." lines"""
import pathlib, re, subprocess, sys, time

APPS = {"Control Center": ["kizz-control"], "Task Manager": ["kizz-taskmanager"], "Sound": ["kizz-audio"], "Game Mode": ["kizz-gamemode"],
        "Virus scan": ["kizz-scan", "window"], "Deleted files": ["kizz-history", "deleted", "/home/tester/Documents"], "Backup": ["kizz-backup"]}
SPOKEN = pathlib.Path("/home/tester/orca.txt")
bad = 0


def say(good, text):
    global bad
    bad += not good
    print(f"reader: {'ok  ' if good else 'FAIL'} {text}", flush=True)


def look(pids):
    """Inside the user's session: prints one line for each thing to use in the programs with these numbers"""
    import pyatspi
    uses = {getattr(pyatspi, "ROLE_" + r) for r in ("PUSH_BUTTON", "TOGGLE_BUTTON", "CHECK_BOX", "RADIO_BUTTON", "COMBO_BOX", "SLIDER", "ENTRY",
                                                     "PASSWORD_TEXT", "SPIN_BUTTON", "LIST_ITEM", "MENU_ITEM", "PAGE_TAB", "LINK") if hasattr(pyatspi, "ROLE_" + r)}
    left = 4000

    def walk(thing, where):
        nonlocal left
        left -= 1
        if thing is None or left < 0:
            return
        try:
            states, role, name = thing.getState(), thing.getRole(), (thing.name or "").strip()
            if role in uses and states.contains(pyatspi.STATE_SHOWING):
                print(f"{'NAMED' if name or (thing.description or '').strip() else 'NAMELESS'}\t{thing.getRoleName()}\t{name}\t{where}")
            below = f"{where} > {name or thing.getRoleName()}"[-160:]
            for i in range(min(thing.childCount, 300)):
                walk(thing.getChildAtIndex(i), below)
        except Exception as e: # it may go away while we look
            print(f"GONE\t{type(e).__name__}\t\t{where}")

    for app in pyatspi.Registry.getDesktop(0):
        try:
            if app and app.get_process_id() in pids:
                walk(app, "")
        except Exception as e:
            print(f"GONE\t{type(e).__name__}\t\t")


def main():
    import runpy
    as_user = runpy.run_path("/usr/libexec/kizz-test-slow")["as_user"]
    env = subprocess.run(as_user("systemctl", "--user", "show-environment"), capture_output=True, text=True).stdout
    env = [l for l in env.splitlines() if l.startswith(("WAYLAND_DISPLAY=", "DISPLAY=", "XAUTHORITY=", "XDG_SESSION_TYPE=", "XDG_CURRENT_DESKTOP=", "KDE_"))]

    def user(*args, wait=60):
        return subprocess.run([*as_user(*env), *args], capture_output=True, text=True, timeout=wait)

    def start(name, *args):
        user("systemd-run", "--user", "--quiet", "--collect", f"--unit=kizz-reader-{name}", *(f"--setenv={e}" for e in env), *args)

    def number(name):
        out = user("systemctl", "--user", "show", f"kizz-reader-{name}", "-pControlGroup", "--value").stdout.strip()
        try:
            return pathlib.Path(f"/sys/fs/cgroup{out}/cgroup.procs").read_text().split() if out else []
        except OSError:
            return []

    def check(name, pids):
        found = [l.split("\t") for l in user("python3", __file__, "look", *pids, wait=120).stdout.splitlines()]
        nameless = [f for f in found if f[0] == "NAMELESS"]
        named = [f for f in found if f[0] == "NAMED"]
        say(named and not nameless, f"{name}: {len(named)} things to use have a name, {len(nameless)} don't")
        for f in nameless[:12]:
            print(f"reader:      no name: {f[1]} in {f[3]}", flush=True)
        print("reader:      names: " + ", ".join(dict.fromkeys(f[2] for f in named))[:500], flush=True)

    spoken = 0

    def heard():
        nonlocal spoken
        text = SPOKEN.read_text(errors="replace") if SPOKEN.exists() else ""
        new, spoken = text[spoken:], len(text)
        return list(dict.fromkeys(re.findall(r"SPEECH OUTPUT: '([^'\n]+)", new)))

    for what in ("IsEnabled", "ScreenReaderEnabled"):
        user("busctl", "--user", "set-property", "org.a11y.Bus", "/org/a11y/bus", "org.a11y.Status", what, "b", "true")
    start("orca", "orca", "--replace", f"--debug-file={SPOKEN}")
    time.sleep(20)
    say(user("systemctl", "--user", "is-active", "kizz-reader-orca").stdout.strip() == "active", "the screen reader runs")
    voices = user("spd-say", "-O")
    say("espeak-ng" in voices.stdout, f"it has a voice: {voices.stdout.split()}")
    heard()

    everything = []
    for name, command in APPS.items():
        unit = name.lower().replace(" ", "-")
        start(unit, *command)
        time.sleep(15)
        pids = number(unit)
        if pids:
            check(name, pids)
        else:
            say(False, f"{name} didn't stay open")
        everything += (said := heard())
        print(f"reader:      it said: {said[:15]}", flush=True)
        user("systemctl", "--user", "stop", f"kizz-reader-{unit}")
        time.sleep(3)

    user("busctl", "--user", "call", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell", "activateLauncherMenu")
    time.sleep(8)
    check("The desktop with Start open", subprocess.run(["pgrep", "-u", "tester", "-x", "plasmashell"], capture_output=True, text=True).stdout.split())
    everything += (said := heard())
    print(f"reader:      it said: {said[:15]}", flush=True)
    say(everything, "it said something")
    user("systemctl", "--user", "stop", "kizz-reader-orca")
    print("reader: FAIL, see above" if bad else "reader: done", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["look"]:
        look({int(p) for p in sys.argv[2:]})
    else:
        main()
        sys.exit(bool(bad))
