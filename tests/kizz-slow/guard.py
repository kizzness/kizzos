#!/usr/bin/env python3
"""Runs as root in a test machine: real windows that close while their app keeps running, with the rule "close" in Background
Guard. Only the app that does nothing may go. Prints "guard: ..." lines"""
import json, pathlib, runpy, subprocess, sys, time

as_user = runpy.run_path("/usr/libexec/kizz-test-slow")["as_user"]
HOME = pathlib.Path("/home/tester")
WINDOW = "/usr/libexec/kizz-test-window"
# name: (what it does, may it be closed while it does that)
APPS = {"Chat": ("plain", True), "Player": ("sound", False), "Encoder": ("download", False), "Editor": ("unsaved", False),
        "Notes": ("awake", False), "Painter": ("plain", False), "Stubborn": ("stubborn", False)}
bad = 0


def say(good, text):
    global bad
    bad += not good
    print(f"guard: {'ok  ' if good else 'FAIL'} {text}", flush=True)


def guard(*args):
    return subprocess.run(as_user("kizz-guard", *args), capture_output=True, text=True, timeout=30)


def alive(name):
    return subprocess.run(["pgrep", "-u", "tester", "-f", f"{WINDOW} {name} "], capture_output=True).returncode == 0


def states():
    try:
        return {a["name"]: f"{a['state']}/{a['code']}" for a in json.loads(guard("status", "--json").stdout)["apps"]}
    except (ValueError, KeyError):
        return {}


for name in APPS:
    if name != "Painter":  # nobody made a rule for this one
        done = guard("set", name.lower(), "close")
        if done.returncode:
            say(False, f"the rule for {name} wasn't taken: {done.stderr.strip()}")
for name in ("org.vinegarhq.Sober", "com.valvesoftware.Steam", "org.kde.kwrite", "md.obsidian.Obsidian"):
    say(guard("set", name, "close").returncode == 3, f"a rule to close {name} is refused")
rules = HOME / ".config/kizz-guard/rules.json"
text = json.loads(rules.read_text())
text["graceSeconds"] = 15
rules.write_text(json.dumps(text))  # keeps its owner

(HOME / "Downloads").mkdir(exist_ok=True)
subprocess.run(["chown", "tester:", str(HOME / "Downloads")])
env = subprocess.run(as_user("systemctl", "--user", "show-environment"), capture_output=True, text=True).stdout
display = [f"--setenv={line}" for line in env.splitlines() if line.startswith(("WAYLAND_DISPLAY=", "DISPLAY=", "XDG_SESSION_TYPE=", "XDG_CURRENT_DESKTOP="))]
for name, (what, _) in APPS.items():
    subprocess.run(as_user("systemd-run", "--user", "--quiet", "--collect", "--slice=app.slice", f"--unit=app-{name.lower()}-1.scope", "--scope",
                           "env", *(d.removeprefix("--setenv=") for d in display), "QT_QPA_PLATFORM=wayland", "sh", "-c",
                           f'setsid {WINDOW} {name} {what} >"$HOME/{name}.log" 2>&1 </dev/null &'), check=True, timeout=30)
time.sleep(30)
print("guard: with windows:", states(), flush=True)
for name in APPS:
    if not alive(name):
        log = HOME / f"{name}.log"
        say(False, f"{name} didn't start: {log.read_text()[-300:] if log.exists() else ''}")
time.sleep(45 + 15 + 25)  # the windows close, the wait is over, and some time to quit
print("guard: windows closed:", states(), flush=True)
for name, (what, goes) in APPS.items():
    here = alive(name)
    say(here != goes, f"{name} ({what}) " + ("is still running" if here else "was closed"))
# The sound ends. Guard looks again after one minute, then after two more
end = time.time() + 360
while alive("Player") and time.time() < end:
    time.sleep(5)
say(not alive("Player"), "Player (sound) goes once its sound has ended")
print("guard: at the end:", states(), flush=True)
for name in ("Encoder", "Editor", "Notes", "Painter", "Stubborn"):
    say(alive(name), f"{name} is still running at the end")
subprocess.run(["pkill", "-9", "-f", WINDOW])
print("guard: FAIL, see above" if bad else "guard: done", flush=True)
sys.exit(bool(bad))
