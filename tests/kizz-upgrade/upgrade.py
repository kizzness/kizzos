#!/usr/bin/env python3
"""Drives the update test. upgrade.sh starts the machine and calls this. See README.md"""
import argparse, json, pathlib, re, shlex, socket, subprocess, sys, time

import compare
from compare import FAILED, NOT_CHECKED

HERE = pathlib.Path(__file__).resolve().parent
USER = "tester"
MINUTE = 60
PLASMA = "qdbus-qt6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "
WALLPAPER = f"/home/{USER}/Pictures/my-wallpaper.png"
NOTE = f"/home/{USER}/Documents/my-note.txt"
COLOURS = "BreezeDark"
EDITOR = "org.kde.kate.desktop"  # since 0.6 text files open in KWrite, unless someone picked another app
WIDGET = "org.kde.plasma.trash"
NEW_PINS = ["applications:org.kde.konsole.desktop", "applications:org.kde.gwenview.desktop"]
# Name in KWin -> (label, new key as Qt's number, the key for people)
SHORTCUTS = {
    "Window Maximize": ("Maximize Window", 0x14000000 + ord("M"), "Win+Ctrl+M"),
    # kizzOS sets this one itself, so its own shortcut update has to leave the user's choice alone
    "Overview": ("Toggle Overview", 0x14000000 + ord("O"), "Win+Ctrl+O"),
}
# The numbers Qt uses for the keys in versions.json
KEYS = {"Meta+Tab": 0x11000001, "Meta+W": 0x10000000 + ord("W"), "Alt+Tab": 0x09000001}
STAGES = [
    "1. The released version starts and has its look",
    "2. A user's own settings are made and stay after logging out",
    "3. The update is downloaded the way the laptop does it",
    "4. After the restart: new version, own settings kept",
    "5. Logging in again changes nothing",
    "6. Going back to the released version",
    "7. Forward again, then back while using another look",
    "8. A version that keeps failing makes room for the one before",
]
FEDORA_STAGES = [
    "1. Plain Fedora starts and its user signs in",
    "2. The switch to kizzOS, with the command for the laptop",
    "3. After the restart: kizzOS is set up without typing anything",
    "4. Logging in again changes nothing",
    "5. Going back to plain Fedora",
    "6. Forward to kizzOS again",
]


class Stop(Exception):
    """The test can't go on. The message says why, in plain words"""


class Machine:
    """The virtual machine: its screen, a line to its helper service, and the registry it updates from"""

    def __init__(self, folder, name, out, offer, minutes):
        sys.path.insert(0, str(HERE.parent))
        from screen import Screen
        self.screen = Screen(f"{folder}/{name}.sock", out, name)
        self.line = socket.socket(socket.AF_UNIX)
        self.line.connect(f"{folder}/{name}.helper")
        self.waiting, self.number, self.offer_command = b"", 0, offer
        self.now, self.sleep = time.monotonic, time.sleep
        self.deadline = self.now() + minutes * MINUTE

    def run(self, command, user=None, limit=60):
        """Returns (exit code, output, errors). The exit code is None when the machine didn't answer"""
        self.number += 1
        ask = {"id": self.number, "run": command, "user": user, "limit": limit}
        end = time.monotonic() + limit + 15
        try:
            self.line.settimeout(15)
            self.line.sendall(json.dumps(ask).encode() + b"\n")
            while time.monotonic() < end:
                while b"\n" in self.waiting:
                    reply, self.waiting = self.waiting.split(b"\n", 1)
                    try:
                        said = json.loads(reply)
                    except ValueError:
                        continue
                    if said.get("id") == self.number:
                        return said["code"], said["out"], said["err"]
                self.line.settimeout(max(0.1, end - time.monotonic()))
                new = self.line.recv(65536)
                if not new:
                    raise Stop("The virtual machine itself stopped")
                self.waiting += new
        except TimeoutError:
            pass
        return None, "", "the machine didn't answer"

    def shot(self, label):
        self.screen.mouse(0.5, 0.5); time.sleep(1)
        self.screen.edge(0.5); time.sleep(3)  # brings the hidden taskbar up
        self.screen.shot(label)
        self.screen.mouse(0.5, 0.5)

    def nudge(self):
        """Keeps the screen from locking during a long wait"""
        self.screen.mouse(0.5, 0.45); self.screen.mouse(0.5, 0.5)

    def offer(self):
        """Puts the new version behind the tag that the machine follows"""
        subprocess.run(self.offer_command, shell=True, check=True, timeout=10 * MINUTE)


def wait(m, what, look, limit, every=5):
    """Asks again until look() gives something. Stops the test with a clear message when it takes too long"""
    end = m.now() + limit
    while True:
        found = look()
        if found:
            return found
        if m.now() >= m.deadline:
            raise Stop(f"{what}: the time for the whole test ran out while waiting for this")
        if m.now() >= end:
            raise Stop(f"{what}: this didn't happen within {limit // MINUTE} minutes")
        m.sleep(every)
        m.nudge()


def must(m, what, command, user=None, limit=60):
    code, out, err = m.run(command, user, limit)
    if code != 0:
        raise Stop(f"{what}: this didn't work ({(err or out).strip()[-500:] or f'exit code {code}'})")
    return out.strip()


def as_json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


# ---- starting, logging in and out

def boot_id(m):
    code, out, _ = m.run("cat /proc/sys/kernel/random/boot_id", limit=5)
    return out.strip() if code == 0 else None


def wait_started(m, before=None, limit=15 * MINUTE):
    def look():
        now = boot_id(m)
        return now if now != before else None
    return wait(m, "The machine starts and its test helper answers", look, limit)


def shell(m):
    """Process number of the user's desktop, or an empty text"""
    return m.run(f"pgrep -o -x -u {USER} plasmashell")[1].strip()


def wait_desktop(m, limit=8 * MINUTE):
    """Ready means: running for over a minute, answering, and the look scripts finished for four looks in a row"""
    seen = {"pid": "", "quiet": 0}

    def look():
        pid = shell(m)
        busy = m.run(f"pgrep -u {USER} -f '/usr/libexec/kizzos-look|kizz-style refresh'")[0] != 1
        age = m.run(f"ps -o etimes= -p {pid}")[1].strip() if pid else ""
        settled = pid and pid == seen["pid"] and not busy and age.isdigit() and int(age) > MINUTE
        seen["quiet"] = seen["quiet"] + 1 if settled else 0
        seen["pid"] = pid
        return seen["quiet"] >= 4 and m.run(PLASMA + "'print(1)'", USER)[1].strip() == "1"
    wait(m, "The desktop starts and its look is finished", look, limit)


def log_out(m):
    old = shell(m)
    if not old:
        raise Stop("Logging out: no desktop was running")
    m.run("qdbus-qt6 org.kde.Shutdown /Shutdown org.kde.Shutdown.logout", USER)
    wait(m, "The desktop closes when logging out", lambda: shell(m) != old, 3 * MINUTE)


def log_in_again(m):
    log_out(m)
    m.sleep(10)
    if not shell(m):  # the login screen logs the test user in only once each time it starts
        must(m, "Restarting the login screen", "systemctl restart display-manager.service", limit=2 * MINUTE)
    wait_desktop(m)


def title_bar(m):
    """Height of a real window's title bar in pixels. KWin draws none when the window frame isn't installed"""
    script = f"/home/{USER}/.cache/kizz-title-bar.js"
    text = (HERE / "titlebar.js").read_text(encoding="utf-8")
    mark = f"kizz-test-{m.number}"
    kwin = "qdbus-qt6 org.kde.KWin /Scripting org.kde.kwin.Scripting."
    must(m, "Opening a window", f"mkdir -p ~/.cache && printf %s {shlex.quote(text)} > {script} && "
                                f"systemd-run --user --collect --unit={mark} konsole", USER)
    m.sleep(15)
    must(m, "Asking about the title bar", f"{kwin}loadScript {script} {mark} && {kwin}start", USER)
    m.sleep(3)
    said = m.run("journalctl -b --no-pager -o cat --since=-30s | grep -o 'kizz-title-bar [0-9-]*' | tail -1")[1].split()
    m.run(f"{kwin}unloadScript {mark}; systemctl --user stop {mark}", USER)
    return int(said[1]) if len(said) == 2 and said[1].lstrip("-").isdigit() else None


def usable(m, report, when):
    """No missing title bars, and no error box in place of a part the version doesn't have"""
    height = title_bar(m)
    report.check(f"Windows have title bars {when}", "couldn't be read" if height is None else "" if height > 10 else f"it is {height} px tall")
    code, said, _ = m.run(f"journalctl -b --no-pager -o cat _UID=$(id -u {USER}) | grep -i 'error when loading applet\\|loading the wallpaper' | sort -u")
    report.check(f"No broken parts on the desktop {when}", "the log couldn't be read" if code is None else said.strip()[:500])


# KDE keeps app names in a cache that Start and search read. In there a text is its length and then UTF-16, big end first
APP_NAMES = """import glob, os, struct, sys
for path in glob.glob(os.path.expanduser("~/.cache/ksycoca6_*")):
    data = open(path, "rb").read()
    text = lambda t: struct.pack(">I", 2 * len(t)) + t.encode("utf-16-be")
    print("names", *(int(text(t) in data) for t in sys.argv[1:]))
"""


def app_names(m, report, v):
    """Does Start know the names of this version? After an update KDE could go on using its old list"""
    old, new = v["app_names"]["always"], v["app_names"]["new"]
    code, said, err = m.run(f"python3 -c {shlex.quote(APP_NAMES)} {shlex.quote(old)} {shlex.quote(new)}", USER)
    lists = [line.split()[1:] for line in said.splitlines() if line.startswith("names ")] if code == 0 else []
    if not lists or any(found[0] != "1" for found in lists):  # a name that never changed has to be there, or we read it wrongly
        report.check("Start shows the new app names", f"KDE's list couldn't be read {err.strip()[-300:]}".strip())
    else:
        report.check("Start shows the new app names", "" if all(found[1] == "1" for found in lists) else f"{new} isn't in KDE's list")


def power(m, report, state, when, want="new"):
    """The power modes answer and can be switched. 'any' is for the old version, which can have another service for them"""
    code, said, err = m.run(f"set -- {want}\n" + (HERE.parent / "power.sh").read_text(encoding="utf-8"), limit=3 * MINUTE)
    fine = code == 0 and "power: ok" in said
    problem = "" if fine else "; ".join(re.findall("power: FAIL (.*)", said)) or (err or said).strip()[-300:] or f"exit code {code}"
    if want == "any leave":
        state["power"] = re.findall("power: ok, now (.*)", said)
    if not want.startswith("any") or fine:
        report.check(f"Power modes {when}", problem)
    elif state["power"] and want == "any":  # they worked here before the update
        report.check(f"Power modes {when}", problem)
    else:
        report.add(NOT_CHECKED, f"Power modes {when}", f"they didn't work in the old version before the update either: {problem}")
    report.note(f"Power modes {when}", said.strip() or "no answer")
    return re.findall("power: mode at the start: (.*)", said)


def power_after_update(m, report, state, when):
    now, before = power(m, report, state, when), state["power"]
    if before and now and before != now:
        report.note("The chosen power mode", f"was {before[0]} and is {now[0]} after the update. It has to be chosen again once")


def restart(m):
    before = boot_id(m)
    if not before:
        raise Stop("Restarting: the machine didn't answer")
    if shell(m):
        log_out(m)
    must(m, "Asking for a restart", "systemd-run --on-active=2 --timer-property=AccuracySec=100ms systemctl reboot")
    wait_started(m, before)


# ---- reading settings

def system(m):
    """What is running and what is waiting. Missing parts are None"""
    status = as_json(m.run("bootc status --json", limit=2 * MINUTE)[1])
    found = {"name": m.run(". /usr/lib/os-release && echo \"$PRETTY_NAME\"")[1].strip() or None}
    for part in ("booted", "staged", "rollback"):
        try:
            image = status["status"][part]["image"]
            found[part], found[f"{part}_from"] = image["imageDigest"], image["image"]["image"]
        except (KeyError, TypeError):
            found[part] = found[f"{part}_from"] = None
    return found


def shortcut(m, name, label=None):
    said = as_json(m.run("busctl --user --json=short call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel shortcutKeys as 4 "
                         f"kwin {shlex.quote(name)} KWin {shlex.quote(label or SHORTCUTS[name][0])}", USER)[1])
    try:
        return sorted(key for sequences in said["data"] for (keys,) in sequences for key in keys if key)
    except (KeyError, TypeError, ValueError):
        return None


def failed_services(m):
    found = []
    for command, user in (("systemctl --failed", None), ("systemctl --user --failed", USER)):
        code, out, _ = m.run(command + " --no-legend --plain", user)
        if code != 0:
            return None
        found += [line.split()[0] for line in out.splitlines() if line.strip()]
    return found


def device(m, folder):
    code, out, _ = m.run(f"findmnt -nvo SOURCE {folder} | tail -n 1")
    return out.strip() if code == 0 else ""


def services(m, report, failed, before, allowed=()):
    """Checks for failed services and puts the end of each one's log in the result file"""
    accepted, logs = {}, {}
    for name in failed or []:
        quoted = shlex.quote(name)
        for scope, user in (("", None), ("--user ", USER)):  # it's one of the system's or one of the user's
            if m.run(f"systemctl {scope}is-failed --quiet {quoted}", user)[0] == 0:
                show = m.run(f"systemctl {scope}show {quoted} -p Result -p ExecMainStatus", user)[1].strip()
                log = m.run(f"journalctl {scope}-b -u {quoted} -o cat --no-pager", user)[1].strip()
                logs[name] = "\n".join([show] + log.splitlines()[-20:]).strip()
                boot, root = device(m, "/boot"), device(m, "/sysroot")
                reason = compare.vm_reason(name, log, boot, root)
                if not reason:
                    whose = f"_UID=$(id -u {USER})" if user else ""
                    part = compare.own_part(name, m.run(f"journalctl -b -o cat --no-pager {whose}")[1])
                    reason = compare.vm_reason(name, part, boot, root)
                    if reason:
                        logs[name] += "\nFrom the log of everything, between its start and its failure:\n" + "\n".join(part.splitlines()[-20:])
                if reason and name not in allowed:
                    accepted[name] = reason
                break
    compare.services(report, failed, before, allowed, accepted)
    for name in failed or []:
        report.note(f"Why {name} failed", logs.get(name) or "its log couldn't be read")


def snapshot(m, version, apps=True):
    def one(command, user=USER):
        code, out, _ = m.run(command, user)
        return out.strip() if code == 0 and out.strip() else None

    keys = {name: shortcut(m, name) for name in SHORTCUTS}
    installed = one("flatpak list --system --app --columns=application", None) if apps else None
    script = (HERE / "settings.js").read_text(encoding="utf-8")
    return {
        "system": system(m),
        "desktop": as_json(m.run(PLASMA + shlex.quote(script), USER)[1]),
        "look": one(f"cat /home/{USER}/{version['look_file']}", None),
        "theme": one("kreadconfig6 --file plasmarc --group Theme --key name"),
        "frame": one("kreadconfig6 --file kwinrc --group org.kde.kdecoration2 --key theme"),
        "colours": one("kreadconfig6 --file kdeglobals --group General --key ColorScheme"),
        "shortcuts": None if None in keys.values() else keys,
        "note": one(f"cat {NOTE}", None),
        "editor": one("xdg-mime query default text/plain"),
        "apps": sorted(installed.splitlines()) if installed else None,
        "failed": failed_services(m),
    }


def evidence(m, out, label, settings=None):
    """Screenshot, settings as text, and the errors in the journal"""
    if settings:
        (out / f"upgrade-{label}-settings.txt").write_text(compare.readable(settings), encoding="utf-8", newline="\n")
        (out / f"upgrade-{label}-settings.json").write_text(json.dumps(settings, indent=1), encoding="utf-8", newline="\n")
    log = ""
    for title, command in (
        ("Errors", "journalctl -b --no-pager -p err | tail -200"),
        ("Update service", "journalctl -b --no-pager -u kizzos-update.service | tail -80"),
        ("Desktop", f"journalctl -b --no-pager -o cat _UID=$(id -u {USER}) | grep -iE 'qml|kizz|error|cannot|failed' | tail -100"),
        ("Versions", "bootc status"),
    ):
        code, said, err = m.run(command, limit=2 * MINUTE)
        log += f"=== {title}\n{said or err or 'nothing'}\n"
    (out / f"upgrade-{label}-journal.txt").write_text(log, encoding="utf-8", newline="\n")
    m.shot(label)


# ---- the stages

def released(m, report, args, v, state):
    wait_started(m)
    now = system(m)
    report.check("It is the released version", compare.value_problem(v["from"]["name"], now["name"]))
    report.check("It is exactly the released image", compare.value_problem(args.old, now["booted"]))
    if (now["name"], now["booted"]) != (v["from"]["name"], args.old):
        raise Stop("The machine isn't running the released version, so there is nothing to update from")
    report.check("It follows the same tag as the laptop", compare.value_problem(v["tag"], now["booted_from"]))
    must(m, "Making the test user", (HERE.parent / "test-user.sh").read_text(encoding="utf-8"))
    use_test_registry(m, args, v)
    restart(m)
    wait_desktop(m)
    look = m.run(f"cat /home/{USER}/{v['from']['look_file']}")[1].strip()
    report.check("Its look is set up", compare.value_problem(v["from"]["look"], look or None))
    if look != v["from"]["look"]:
        raise Stop("The released version's look was never set up, so an update of it can't be tested")
    m.shot("1-released")
    state["apps"] = starter_apps(m, report)


def use_test_registry(m, args, v):
    registry = f'[[registry]]\nprefix = "{v["tag"].rpartition(":")[0]}"\nlocation = "{args.registry}"\ninsecure = true\n'
    folder = "/etc/containers/registries.conf.d"
    must(m, "Pointing the machine at the test registry",
         f"mkdir -p {folder} && printf %s {shlex.quote(registry)} > {folder}/zz-kizz-test.conf")


def starter_apps(m, report):
    try:
        wait(m, "The starter apps are installed", lambda: m.run("test -s /var/lib/kizzos/apps-version")[0] == 0, 15 * MINUTE, 15)
        return True
    except Stop as e:
        report.add(NOT_CHECKED, "Starter apps", str(e))
        return False


def own_changes(m, report, args, v, state):
    start = compare.pins(snapshot(m, v["from"], False))
    if not start or len(start) < 3:
        raise Stop(f"The released version's pinned apps couldn't be used for the test: {start}")
    added = next((p for p in NEW_PINS if p not in start), None)
    if not added:
        raise Stop("There is no app left to pin")
    chosen = [start[-1], added] + start[:-2]  # last one first, one added, one removed
    script = (HERE / "change.js").read_text(encoding="utf-8")
    script = script.replace("PINS", json.dumps(chosen)).replace("WIDGET", json.dumps(WIDGET))
    must(m, "Changing the taskbar", PLASMA + shlex.quote(script), USER)
    source = "/usr/share/wallpapers/KizzFlow/contents/images/1920x1080.png"
    must(m, "Making files", f"mkdir -p ~/Pictures ~/Documents && cp {source} {WALLPAPER} && "
                            f"echo \"my own note, $(date +%s)\" > {NOTE}", USER)
    must(m, "Choosing a wallpaper", f"plasma-apply-wallpaperimage {WALLPAPER}", USER)
    must(m, "Choosing colours", f"plasma-apply-colorscheme {COLOURS}", USER)
    must(m, "Choosing an app for text files", f"xdg-mime default {EDITOR} text/plain", USER)
    for name, (label, key, _) in SHORTCUTS.items():
        must(m, f"Setting the shortcut {name}",
             "busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel setForeignShortcutKeys 'asa(ai)' 4 "
             f"kwin {shlex.quote(name)} KWin {shlex.quote(label)} 1 4 {key} 0 0 0", USER)
    m.sleep(20)  # settings are written a little later
    log_in_again(m)

    before = state["before"] = snapshot(m, v["from"], state["apps"])
    evidence(m, args.out, "2-before", before)
    problems = report.count(FAILED)
    report.check("Pinned apps as chosen", compare.pins_problem(chosen, compare.pins(before)))
    types = [w["type"] for p in compare.panels(before) or [] for w in p["widgets"]]
    report.check("Own widget on the taskbar", "" if types.count(WIDGET) == 1 else f"found {types.count(WIDGET)} times")
    wallpapers = compare.wallpaper(before)
    fine = wallpapers and all(p == "org.kde.image" and str(i).endswith(WALLPAPER) for p, i in wallpapers)
    report.check("Wallpaper as chosen", "" if fine else f"is {wallpapers}")
    report.check("Colours as chosen", compare.value_problem(COLOURS, before["colours"]))
    report.check("Shortcuts as chosen", compare.value_problem({n: [s[1]] for n, s in SHORTCUTS.items()}, before["shortcuts"]))
    report.check("App for text files as chosen", compare.value_problem(EDITOR, before["editor"]))
    report.check("Own file is there", "" if before["note"] else "it couldn't be read")
    if report.count(FAILED) > problems:
        raise Stop("The user's own settings didn't stay on the released version, so the update can't be judged")


def start_update(m):
    """Starts the quiet update like the timer does. Returns a function that gives its result, or None while it runs"""
    def service():
        shown = m.run("systemctl show kizzos-update.service -p ConditionTimestampMonotonic -p ConditionResult -p ActiveState -p Result")[1]
        return dict(line.split("=", 1) for line in shown.splitlines() if "=" in line)
    # 0.9 forgets an update as soon as it is done, because nothing there names it any more. This name lasts until the restart
    must(m, "Keeping the result of the update", "printf '[Unit]\\nAfter=kizzos-update.service\\n' > /run/systemd/system/kizz-test-keep.target && systemctl daemon-reload && systemctl start kizz-test-keep.target")
    before = service().get("ConditionTimestampMonotonic")
    must(m, "Starting kizzos-update.service", "systemctl start --no-block kizzos-update.service")

    def finished():
        now = service()
        if now.get("ConditionTimestampMonotonic") in (None, before):
            return None  # not started yet
        if now.get("ConditionResult") == "no":
            raise Stop("kizzos-update.service refused to run: one of its conditions isn't met")
        return now.get("Result") if now.get("ActiveState") in ("inactive", "failed") else None
    return finished


def update(m, report, args, v, state):
    power(m, report, state, "in the released version", "any leave")
    m.offer()
    repo_tag = "docker://" + v["tag"]
    seen = must(m, "Asking the registry what is new", f"skopeo inspect --no-tags --format '{{{{.Digest}}}}' {repo_tag}", limit=2 * MINUTE)
    report.check("The tag now gives the new image", compare.value_problem(args.new, seen))
    if seen != args.new:
        raise Stop("The machine would get a different image than the one to test")

    result = wait(m, "kizzos-update.service finishes", start_update(m), 25 * MINUTE, 10)
    report.check("kizzos-update.service", "" if result == "success" else f"ended with {result}")
    staged = system(m)["staged"]
    report.check("The new version waits for the restart", compare.value_problem(args.new, staged))
    evidence(m, args.out, "3-downloaded")
    if result != "success" or staged != args.new:
        raise Stop("The update wasn't prepared, so there is nothing to restart into")


def noted_version(m, report, when):
    """The start check finds the running version without bootc. A wrong answer could replace a good version"""
    try:
        real = as_json(m.run("bootc status --json", limit=2 * MINUTE)[1])["status"]["booted"]["ostree"]["checksum"]
    except (KeyError, TypeError):
        real = None
    noted = m.run("cat /run/kizzos-version")[1].strip() or None
    report.check(f"The start check knows the running version {when}", compare.value_problem(real, noted))


def after_update(m, report, args, v, state):
    restart(m)
    now = system(m)
    report.check("It runs exactly the new image", compare.value_problem(args.new, now["booted"]))
    report.check("Its name", compare.value_problem(v["to"]["name"], now["name"]))
    if now["booted"] != args.new:
        raise Stop("The machine didn't start the new version")
    wait_desktop(m)
    noted_version(m, report, "after the update")
    want = v["to"]["look"]
    try:
        wait(m, "The look update", lambda: m.run(f"cat /home/{USER}/{v['to']['look_file']}")[1].strip() == want, 5 * MINUTE)
        report.check("The look update finished", "")
    except Stop as e:
        report.check("The look update finished", str(e))
    after = state["after"] = snapshot(m, v["to"], state["apps"])
    evidence(m, args.out, "4-after", after)
    compare.own_settings(report, state["before"], after, v["to"]["new_widgets"])
    compare.new_parts(report, after, v["to"])
    app_names(m, report, v["to"])
    services(m, report, after["failed"], state["before"]["failed"], args.allow_failed)
    power_after_update(m, report, state, "after the update")


def second_login(m, report, args, v, state):
    log_in_again(m)
    second = snapshot(m, v["to"], state["apps"])
    evidence(m, args.out, "5-second-login", second)
    compare.unchanged(report, state["after"], second)
    services(m, report, second["failed"], state["before"]["failed"], args.allow_failed)
    usable(m, report, "in the new version")
    code, out, _ = m.run("systemctl start kizzos-update.service && sleep 5 && systemctl show kizzos-update.service -p ExecMainExitTimestampMonotonic --value", limit=5 * MINUTE)
    report.check("It remembers its last update check", "" if code == 0 and out.strip() not in ("", "0") else f"the health check can't show it ({out.strip() or code})")


def go_back(m, report, args, v, state):
    # What the button in Control Center runs: pauses updates, then "bootc rollback"
    must(m, "Going back a version", "/usr/libexec/kizz-control-helper undo", limit=5 * MINUTE)
    restart(m)
    now = system(m)
    report.check("It runs exactly the released image again", compare.value_problem(args.old, now["booted"]))
    if now["booted"] != args.old:
        raise Stop("The machine didn't go back to the released version")
    wait_desktop(m)
    m.sleep(MINUTE)
    report.check("The desktop still starts", "" if shell(m) else "it isn't running any more")
    back = snapshot(m, v["from"], state["apps"])
    evidence(m, args.out, "6-back", back)
    # The new taskbar part may stay behind: the old version leaves it out
    compare.own_settings(report, state["before"], back, v["to"]["new_widgets"])
    services(m, report, back["failed"], state["before"]["failed"], args.allow_failed)
    usable(m, report, "after going back")
    power(m, report, state, "after going back", "any")


def other_version(m, report, what, digest):
    """Both versions are on the disk by now, so this only swaps them"""
    must(m, what, "bootc rollback", limit=5 * MINUTE)
    restart(m)
    now = system(m)["booted"]
    report.check(what, compare.value_problem(digest, now))
    if now != digest:
        raise Stop("The machine didn't start the other version")
    wait_desktop(m)
    m.sleep(MINUTE)


def other_look(m, report, args, v, state):
    other_version(m, report, "The new version starts again", args.new)
    after = snapshot(m, v["to"], state["apps"])
    compare.own_settings(report, state["before"], after, v["to"]["new_widgets"])
    compare.new_parts(report, after, v["to"])
    look = v["to"]["other_look"]
    must(m, "Switching the look", f"kizz-style set {look}", USER, 3 * MINUTE)
    m.sleep(20)
    log_in_again(m)
    chosen = snapshot(m, v["to"], state["apps"])
    evidence(m, args.out, "7-other-look", chosen)
    services(m, report, chosen["failed"], state["before"]["failed"], args.allow_failed)

    def same(now, when):
        report.check(f"Pinned apps {when}", compare.pins_problem(compare.pins(chosen), compare.pins(now)))
        report.check(f"Widgets {when}", compare.widgets_problem(chosen, now))
        for key in ("theme", "frame", "colours", "shortcuts", "note"):
            report.check(f"Same {key} {when}", compare.value_problem(chosen.get(key), now.get(key)))
        usable(m, report, when)
    other_version(m, report, "Going back while using another look", args.old)
    back = snapshot(m, v["from"], state["apps"])
    evidence(m, args.out, "7-other-look-back", back)
    same(back, f"with {look} in the old version")
    services(m, report, back["failed"], state["before"]["failed"], args.allow_failed)
    other_version(m, report, "Returning to the new version", args.new)
    again = snapshot(m, v["to"], state["apps"])
    evidence(m, args.out, "7-other-look-again", again)
    same(again, f"with {look} after returning")
    services(m, report, again["failed"], state["before"]["failed"], args.allow_failed)
    power(m, report, state, "after returning")


def keeps_failing(m, report, args, v, state):
    """The new version's desktop is really broken here, like by a bad update, and nothing is known about the version before"""
    notes = "/var/lib/kizzos/starts.json"
    status = as_json(m.run("bootc status --json", limit=2 * MINUTE)[1]) or {}
    try:
        new, old = (status["status"][part]["ostree"]["checksum"] for part in ("booted", "rollback"))
    except (KeyError, TypeError):
        raise Stop("The versions on the disk couldn't be read")

    def kept():
        return as_json(m.run(f"cat {notes}")[1]) or {}
    report.check("It remembered that the new version works here", "" if new in kept().get("good", []) else f"it has {kept()}")
    noted_version(m, report, "after going back and forth")
    # /etc belongs to this version, so the one before keeps its desktop
    must(m, "Breaking the desktop", f"rm -f {notes} /var/lib/kizzos/updates-paused && systemctl --global mask plasma-plasmashell.service")
    for i in (1, 2, 3):
        restart(m)
        m.sleep(80)  # longer than a working desktop needs to count as one
        now, notes_now = system(m)["booted"], kept()
        fine = now == args.new and (notes_now.get("good"), notes_now.get("tries"), notes_now.get("back", {})) == ([old], {new: i}, {}) and not shell(m)
        report.check(f"Failed start {i} is counted, and nothing else happens", "" if fine else f"it runs {now} and has {notes_now}")
        if not fine:
            return
    restart(m)
    try:
        wait(m, "The version before comes back", lambda: system(m)["booted"] == args.old, 10 * MINUTE)
        report.check("The version before comes back by itself", "")
    except Stop as e:
        report.check("The version before comes back by itself", str(e))
        return
    wait_desktop(m)
    report.check("The broken version isn't downloaded again", "" if m.run("test -e /var/lib/kizzos/updates-paused")[0] == 0 else "updates aren't paused")
    evidence(m, args.out, "8-failed-starts")

# ---- the laptop's own route: plain Fedora with an account, switched to kizzOS

def account(m):
    """The account's lines, with its groups and password entry, and its files' owner and content"""
    code, said, _ = m.run(f"getent passwd {USER} && getent shadow {USER} && id -Gn {USER} | tr ' ' '\\n' | sort && "
                          f"stat -c '%U %a' {NOTE} && cat {NOTE}")
    return said.strip() if code == 0 else None


def plain_fedora(m, report, args, v, state):
    wait_started(m)
    now = system(m)
    report.check("It is plain Fedora", "" if (now["name"] or "").startswith("Fedora") else f"it is {now['name']}")
    report.check("It is exactly the downloaded image", compare.value_problem(args.old, now["booted"]))
    if now["booted"] != args.old:
        raise Stop("The machine isn't running plain Fedora, so there is nothing to switch from")
    # Like an account made on the first start: Fedora's setup is done, and nothing of kizzOS is switched off
    must(m, "Making the user", f"useradd -m -G wheel {USER} && touch /etc/plasma-setup-done && mkdir -p /etc/sddm.conf.d /etc/plasmalogin.conf.d && "
         f"printf '[Autologin]\\nUser={USER}\\nSession=plasma\\nRelogin=false\\n' | "
         "tee /etc/sddm.conf.d/zz-test.conf /etc/plasmalogin.conf.d/zz-test.conf >> /etc/plasmalogin.conf")
    use_test_registry(m, args, v)
    restart(m)
    wait_desktop(m)
    must(m, "Making a file", f"mkdir -p ~/Documents && echo \"my own note, $(date +%s)\" > {NOTE}", USER)
    state["account"] = account(m)
    state["failed"] = failed_services(m)
    report.check("The user is signed in and has a file", "" if state["account"] else "that couldn't be read")
    if not state["account"]:
        raise Stop("There is no user to keep")
    m.shot("1-fedora")
    power(m, report, state, "in plain Fedora", "any leave")


def switch_over(m, report, args, v, state):
    m.offer()
    must(m, "bootc switch", f"bootc switch {v['tag']}", limit=30 * MINUTE)
    staged = system(m)["staged"]
    report.check("kizzOS waits for the restart", compare.value_problem(args.new, staged))
    if staged != args.new:
        raise Stop("The switch wasn't prepared, so there is nothing to restart into")


def without_typing(m, report, args, v, state):
    restart(m)
    now = system(m)
    report.check("It runs exactly the new image", compare.value_problem(args.new, now["booted"]))
    report.check("Its name", compare.value_problem(v["to"]["name"], now["name"]))
    if now["booted"] != args.new:
        raise Stop("The machine didn't start kizzOS")
    report.check("It will get its updates from the right place", compare.value_problem(v["tag"], now["booted_from"]))
    wait_desktop(m, 12 * MINUTE)
    noted_version(m, report, "after the switch")
    look = f"cat /home/{USER}/{v['to']['look_file']}"
    try:
        wait(m, "The kizzOS look", lambda: m.run(look)[1].strip() == v["to"]["look"], 5 * MINUTE)
        report.check("The look was set up", "")
    except Stop as e:
        report.check("The look was set up", str(e))
    report.check("The account and its file", compare.value_problem(state["account"], account(m)))
    # An account from Fedora's installer leaves no note that the first setup is done
    must(m, "Asking for the setup screen", "rm /etc/plasma-setup-done && systemctl start --no-block plasma-setup.service && sleep 5")
    said = m.run("systemctl show plasma-setup.service -p Result --value")[1].strip()
    must(m, "Putting the note back", "touch /etc/plasma-setup-done")
    report.check("No first setup screen for someone with an account", compare.value_problem("exec-condition", said))
    state["apps"] = starter_apps(m, report)
    after = state["after"] = snapshot(m, v["to"], state["apps"])
    evidence(m, args.out, "3-kizzos", after)
    compare.new_parts(report, after, v["to"])
    report.check("Colours", compare.value_problem(v["to"]["colours"], after["colours"]))
    pins = compare.pins(after)
    app_names(m, report, v["to"])
    report.check("Apps are pinned", "" if pins else "there are none, or they couldn't be read")
    labels = {"Overview": "Toggle Overview", "Walk Through Windows": "Walk Through Windows"}
    for name, keys in v["to"]["keys"].items():
        report.check(f"Shortcut {' and '.join(keys)}", compare.value_problem(sorted(KEYS[k] for k in keys), shortcut(m, name, labels[name])))
    services(m, report, after["failed"], state["failed"], args.allow_failed)
    usable(m, report, "in kizzOS")
    power_after_update(m, report, state, "in kizzOS")


def fedora_second_login(m, report, args, v, state):
    log_in_again(m)
    second = snapshot(m, v["to"], state["apps"])
    evidence(m, args.out, "4-second-login", second)
    compare.unchanged(report, state["after"], second)
    services(m, report, second["failed"], state["failed"], args.allow_failed)


def back_to_fedora(m, report, args, v, state):
    must(m, "Going back a version", "/usr/libexec/kizz-control-helper undo", limit=5 * MINUTE)
    restart(m)
    now = system(m)
    report.check("It runs plain Fedora again", compare.value_problem(args.old, now["booted"]))
    if now["booted"] != args.old:
        raise Stop("The machine didn't go back to plain Fedora")
    wait_desktop(m)
    m.sleep(MINUTE)
    report.check("The desktop stays on", "" if shell(m) else "it isn't running any more")
    report.check("The account and its file", compare.value_problem(state["account"], account(m)))
    evidence(m, args.out, "5-fedora-again")
    services(m, report, failed_services(m), state["failed"], args.allow_failed)
    usable(m, report, "in plain Fedora")
    power(m, report, state, "in plain Fedora again", "any")


def forward_again(m, report, args, v, state):
    other_version(m, report, "kizzOS starts again", args.new)
    again = snapshot(m, v["to"], state["apps"])
    evidence(m, args.out, "6-kizzos-again", again)
    report.check("The account and its file", compare.value_problem(state["account"], account(m)))
    compare.unchanged(report, state["after"], again)
    services(m, report, again["failed"], state["failed"], args.allow_failed)
    usable(m, report, "in kizzOS again")
    power(m, report, state, "in kizzOS again")


def run(m, args, v, plan=None):
    """Runs all stages. Whatever wasn't reached is reported as not checked"""
    report, state = compare.Report(), {}
    v = {**v, "from": v["from"][args.route]}
    if plan:
        stages, steps = plan
    elif args.route == "fedora":
        stages, steps = FEDORA_STAGES, [plain_fedora, switch_over, without_typing, fedora_second_login, back_to_fedora, forward_again]
    else:
        stages, steps = STAGES, [released, own_changes, update, after_update, second_login, go_back, other_look, keeps_failing]
    stopped = False
    for title, step in zip(stages, steps):
        report.title(title)
        if stopped:
            report.add(NOT_CHECKED, "This whole part", "the test had to stop earlier")
            continue
        if step in (go_back, other_look, keeps_failing, back_to_fedora, forward_again) and not args.rollback:
            report.add(NOT_CHECKED, "This whole part", "it was switched off for this run")
            continue
        try:
            step(m, report, args, v, state)
        except Exception as e:
            stopped = True
            report.add(FAILED, "The test had to stop", str(e) if isinstance(e, Stop) else f"mistake in the test, {type(e).__name__}: {e}")
            try:
                evidence(m, args.out, f"{title[0]}-stopped")
            except Exception as e:
                report.add(NOT_CHECKED, "Evidence for this", f"it couldn't be saved: {e}")
    return report


def main(plan=None):
    p = argparse.ArgumentParser()
    p.add_argument("--folder", required=True)
    p.add_argument("--name", default="upgrade")
    p.add_argument("--route", required=True, choices=("released", "fedora"), help="what the machine runs before")
    p.add_argument("--out", required=True, type=pathlib.Path)
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--offer", required=True, help="command that moves the tag to the new image")
    p.add_argument("--registry", required=True, help="the test registry, seen from inside the machine")
    p.add_argument("--minutes", type=int, default=95, help="time limit for everything together")
    p.add_argument("--no-rollback", dest="rollback", action="store_false")
    p.add_argument("--allow-failed", nargs="*", default=[], help="services that may fail, by full name")
    p.add_argument("--damage", help="for breaking.py: command that damages the new image in the registry, and repairs it the next time")
    args = p.parse_args()
    versions = json.loads((HERE / "versions.json").read_text(encoding="utf-8"))
    heading = f"Released image: {args.old}\nNew image:      {args.new}\n"
    if args.old == args.new:
        sys.exit(heading + "FAILED: both images are the same, so this would test nothing")
    print(heading, flush=True)
    report = run(Machine(args.folder, args.name, args.out, args.offer, args.minutes), args, versions, plan)
    text = heading + "\n" + report.text()
    (args.out / "upgrade-result.txt").write_text(text, encoding="utf-8", newline="\n")
    print("\n" + text)
    sys.exit(1 if report.verdict().startswith("FAILED") else 0)


if __name__ == "__main__":
    main()
