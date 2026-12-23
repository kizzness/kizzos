#!/usr/bin/env python3
"""Moves the mouse, presses keys and takes screenshots of a test machine through QEMU's QMP socket."""
import pathlib, re, sys, time

from screen import Screen

sock, out, name, mode = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4]
s = Screen(sock, out, name)
shot, mouse, click, keys, drag, start = s.shot, s.mouse, s.click, s.keys, s.drag, s.start


def corner(look):
    """Maximizes a window and clicks the very corner of the screen. It has to close, like in Windows"""
    keys("meta_l", "e"); time.sleep(6)
    keys("meta_l", "up"); time.sleep(3)
    shot(f"17-{look}-maximized")
    mouse(1, 0); time.sleep(1)
    click(); time.sleep(2)
    mouse(0.5, 0.5); time.sleep(1)
    shot(f"17-{look}-closed")


def pressed(name, window="buttons"):
    """Waits until the test machine saw what a button did. "buttons" is the File History window, "scan" is Kizz Scan"""
    for _ in range(60):
        if f"{window}: {name} done" in log.read_text(errors="replace"):
            return
        time.sleep(1)
    print(f"No answer about the button: {window} {name}", flush=True)


if mode == "setup":
    # Fresh machine: the account setup screen has to appear
    for i in range(1, 6):
        time.sleep(30)
        shot(f"{i * 30}s")
    sys.exit(0)

log = out / f"{name}-serial.log"
if mode == "memory":
    # Another test image, see kizz-memory. It only needs pictures, and a moving mouse so the screen doesn't lock
    seen, text = set(), ""
    for i in range(360):
        time.sleep(5)
        text = log.read_text(errors="replace") if log.exists() else ""
        for version in re.findall(r"memory: picture (\S+)", text):
            if version not in seen:
                seen.add(version)
                shot(f"memory-{version}")
        if i % 12 == 0:
            mouse(0.5, 0.45); mouse(0.5, 0.5)
        if "memory: done" in text or "memory: FAIL" in text:
            break
    print(*re.findall(r"memory: [^\r\n]*", text), sep="\n")
    sys.exit(0 if "memory: done" in text else "The measurement didn't finish")

if mode == "day":
    # Another test image, see kizz-day. Nobody touches it; the mouse only keeps the screen from locking, except at the end of each hour
    begun, text = time.time(), ""
    while time.time() - begun < 5 * 3600 + 600:
        time.sleep(60)
        minute = int(time.time() - begun) // 60
        text = log.read_text(errors="replace") if log.exists() else ""
        if minute % 60 < 40 or minute % 60 >= 55:
            mouse(0.5, 0.4 + minute % 2 * 0.1)
        if minute % 60 == 30:
            shot(f"day-{minute}-minutes")
        if "day: done" in text:
            break
    print(*re.findall(r"day: [^\r\n]*", text), sep="\n")
    sys.exit(0 if "day: done" in text else "The day didn't end")

if mode == "slow":
    # Another test image, see kizz-slow. It answers in the log; the moving mouse keeps the screen from locking
    for i in range(480):
        time.sleep(5)
        text = log.read_text(errors="replace") if log.exists() else ""
        mouse(0.5, 0.4 + i % 4 * 0.02)
        if i == 60:
            shot("slow-5-minutes")
        if "all: finished" in text:
            break
    shot("slow-end")
    print(*re.findall(r"(?:slow|guard|reader): [^\r\n]*", text), sep="\n")
    if "slow: done" not in text:
        sys.exit("Task Manager didn't explain enough slowdowns, see the lines with WRONG above")
    if "guard: done" not in text or "guard: FAIL" in text:
        sys.exit("Background Guard didn't pass, see the lines with guard: above")
    sys.exit(0 if "reader: done" in text and "reader: FAIL" not in text else "The screen reader can't read everything, see the lines with reader: above")

text = ""
for i in range(1, 15):  # what someone sees while the computer starts
    time.sleep(3)
    shot(f"0-start-{i * 3:02}s")
for _ in range(150):
    time.sleep(5)
    text = log.read_text(errors="replace") if log.exists() else ""
    if "KIZZ-REPORT-END" in text:
        break
shot("1-desktop")
mouse(0.5, 0.5); time.sleep(1)
s.edge(0.5); time.sleep(3)
shot("2-taskbar")
mouse(0.0725, 0.95); time.sleep(2)
shot("2b-icon-pops")
s.edge(0.5); time.sleep(1)
keys("meta_l"); time.sleep(4)
shot("3-start")
# Search by the old name, open the first result, the list of all apps, the right-click menu, and Win closes it again
s.write("dolphin"); time.sleep(3); shot("3b-start-search")
keys("ret"); time.sleep(8); shot("3c-start-opened"); keys("alt", "f4"); time.sleep(2)
# Down goes to the first pinned app, and Up from there to the button "All apps"
keys("meta_l"); time.sleep(3); keys("down"); time.sleep(0.5); keys("up"); time.sleep(0.5); keys("ret"); time.sleep(3); shot("3d-start-all-apps")
keys("meta_l"); time.sleep(2); keys("meta_l"); time.sleep(3)
keys("down"); time.sleep(0.5); keys("compose"); time.sleep(2); shot("3e-start-right-click")
keys("esc"); time.sleep(1); keys("esc"); time.sleep(2)
keys("meta_l"); time.sleep(3); keys("meta_l"); time.sleep(2); shot("3f-start-closed")
# Enter before the results are in has to open Files too. After that, right-click on it in the recent apps
keys("meta_l"); time.sleep(3); s.write("dolphin"); keys("ret"); time.sleep(8); shot("3g-start-quick-enter"); keys("alt", "f4"); time.sleep(2)
keys("meta_l"); time.sleep(3); keys("up"); time.sleep(0.5); keys("compose"); time.sleep(2); shot("3h-recent-right-click")
keys("esc"); time.sleep(1); keys("esc"); time.sleep(2)
keys("meta_l", "e"); time.sleep(12)
shot("4-files")
s.edge(0.5); time.sleep(3)
shot("5-files-taskbar")

keys("meta_l", "up"); time.sleep(3)
shot("6-win-up")
keys("meta_l", "ctrl", "t"); time.sleep(3)
shot("6b-pinned")
keys("meta_l", "ctrl", "t"); time.sleep(1)
keys("meta_l", "down"); time.sleep(2)
# A pinned window that is moved: the red line has to follow, and go away again
keys("meta_l", "ctrl", "t"); time.sleep(2)
drag(500, 128, 400, 90)
shot("6c-pinned-moved")
keys("meta_l", "ctrl", "t"); time.sleep(1)
keys("meta_l", "tab"); time.sleep(4)
shot("7-win-tab")
keys("esc"); time.sleep(2)
keys("meta_l", "r"); time.sleep(3)
shot("8-win-r")
keys("esc"); time.sleep(1)
keys("ctrl", "shift", "esc"); time.sleep(12)
shot("9-task-manager")
keys("alt", "f4"); time.sleep(2)
keys("meta_l", "a"); time.sleep(10)
shot("10-control-center")
mouse(0.92, 0.6); time.sleep(0.5); s.wheel(30); time.sleep(2); shot("10c-control-center-bottom")
drag(1050, 38, 500, 60)  # it has to stay here when it's called again
keys("meta_l", "e"); time.sleep(6)
keys("meta_l", "a"); time.sleep(4)
shot("10b-control-center-again")
keys("alt", "f4"); time.sleep(2)
keys("meta_l", "g"); time.sleep(10)
shot("11-game-mode")
keys("alt", "f4"); time.sleep(2)

start("kizz audio"); shot("12-audio"); keys("alt", "f4"); time.sleep(2)
start("kizz scan"); shot("13-scan"); keys("esc"); time.sleep(2)
start("set up roblox"); shot("14-studio-setup"); keys("ret"); time.sleep(2)
# Another look and back. The taskbar has to keep its apps
start("kizz-style set aqua"); time.sleep(8); s.edge(0.5); time.sleep(3); shot("15-aqua")
keys("meta_l"); time.sleep(3); shot("15e-aqua-start"); keys("esc"); time.sleep(1)
keys("meta_l", "e"); time.sleep(6); shot("15b-aqua-files"); keys("alt", "f4"); time.sleep(2)
keys("ctrl", "shift", "esc"); time.sleep(10); shot("15d-aqua-task-manager"); keys("alt", "f4"); time.sleep(2)
start("kizz-control --looks"); shot("15c-looks"); keys("alt", "f4"); time.sleep(2)
corner("aqua")
start("kizz-style set bare"); time.sleep(8); corner("bare")
start("kizz-style set mix"); time.sleep(8); s.edge(0.5); time.sleep(3); shot("16-mix-again"); corner("mix")

# File History: the right-click menu of a file and of a folder, and both windows
start("kizz-test-open"); shot("17b-history-files"); keys("compose"); time.sleep(2); shot("17c-history-file-menu"); keys("esc"); time.sleep(1)
keys("esc"); time.sleep(1); keys("alt", "up"); time.sleep(3); keys("compose"); time.sleep(2); shot("17d-history-folder-menu"); keys("esc"); time.sleep(1)
keys("alt", "f4"); time.sleep(2)
# Enter on a text file: Notepad, not the Code Editor
start("kizz-test-open"); keys("ret"); time.sleep(10); shot("17d2-text-file-opened")
text_file = re.findall(r"text file: opened in (\w+)", log.read_text(errors="replace"))
keys("alt", "f4"); time.sleep(2); keys("alt", "f4"); time.sleep(2)
start("kizz-test-window"); shot("17e-history-versions"); keys("down"); time.sleep(2); shot("17f-history-older"); keys("esc"); time.sleep(2)
start("kizz-test-missing"); shot("17g-history-deleted"); keys("esc"); time.sleep(2)
# Its real buttons. From the list, Tab goes to "Open a copy" and then to "Restore". First the older version comes back
start("kizz-test-window"); keys("down"); time.sleep(1); keys("tab"); time.sleep(0.5); keys("tab"); time.sleep(1); shot("17h-history-restore-chosen")
keys("spc"); pressed("restore"); time.sleep(2); shot("17i-history-restored"); keys("esc"); time.sleep(2)
start("kizz-test-missing"); keys("tab"); time.sleep(0.5); keys("tab"); time.sleep(1); keys("spc"); pressed("deleted"); time.sleep(2); shot("17j-history-deleted-back"); keys("esc"); time.sleep(2)
start("kizz-test-window"); keys("tab"); time.sleep(1); keys("spc"); pressed("copy"); time.sleep(10); shot("17k-history-copy-open")
keys("alt", "f4"); time.sleep(2); keys("alt", "f4"); time.sleep(2); shot("17l-history-closed")

# The Kizz Scan window with two harmless made-up threats. It opens on "Scan my downloads", and after the scan on the list
start("kizz-test-viruses"); shot("17m-scan-before"); keys("spc"); time.sleep(1); shot("17n-scan-running"); pressed("found", "scan"); time.sleep(4); shot("17o-scan-found")
# Tab goes to "Delete" and then to "Put it back". The second step starts on Cancel, one Tab before the real button
keys("tab"); time.sleep(0.5); keys("spc"); time.sleep(1); shot("17p-scan-delete-asks"); keys("tab"); time.sleep(0.5); keys("spc"); pressed("delete", "scan"); time.sleep(3); shot("17q-scan-deleted")
keys("tab"); time.sleep(0.5); keys("tab"); time.sleep(0.5); keys("spc"); time.sleep(1); shot("17r-scan-back-asks")
keys("tab"); time.sleep(0.5); keys("spc"); pressed("restore", "scan"); time.sleep(3); shot("17s-scan-back"); keys("esc"); time.sleep(3); shot("17t-scan-closed")
# "Scan this" on a folder that takes minutes. The scan starts by itself, and the only button there is Stop
start("kizz-test-long"); pressed("running", "scan"); time.sleep(5); shot("17u-scan-long"); keys("spc"); pressed("stop", "scan"); time.sleep(3); shot("17v-scan-stopped")
keys("esc"); time.sleep(3)

# Backup to a USB stick, then a file that was deleted comes back. Every window starts on the button or line that goes on
start("kizz-test-stick"); pressed("stick", "backup"); shot("17w-backup"); keys("home"); time.sleep(0.5); keys("ret"); time.sleep(12); shot("17w2-backup-plan")
keys("ret"); time.sleep(1.5); shot("17w3-backup-copying"); pressed("saved", "backup"); time.sleep(4); shot("17w4-backup-finished"); keys("ret"); time.sleep(4)
shot("17x-backup-again"); keys("home"); time.sleep(0.5); keys("down"); time.sleep(0.5); keys("ret"); time.sleep(4); shot("17x2-backup-which-day")
keys("home"); time.sleep(0.5); keys("ret"); time.sleep(4); shot("17x3-backup-what"); keys("home"); time.sleep(0.5); keys("ret"); time.sleep(4); shot("17x4-backup-asks")
keys("ret"); pressed("back", "backup"); time.sleep(4); shot("17x5-backup-back"); keys("ret"); time.sleep(3); shot("17x6-backup-end"); keys("esc"); time.sleep(2)

# Lock, unlock with the password, log out, log in again
keys("meta_l", "l"); time.sleep(5); shot("18-lock")
mouse(0.4, 0.4); time.sleep(0.3); mouse(0.5, 0.45); time.sleep(2); shot("18b-lock-password")
keys("caps_lock"); time.sleep(1); shot("18b2-lock-caps"); keys("caps_lock"); time.sleep(1)
s.write("wrong"); shot("18b3-lock-typed"); keys("ret")
for i in range(1, 5):  # the answer comes after about 2 seconds and stays for 3
    time.sleep(1); shot(f"18b4-lock-wrong-{i}")
time.sleep(4)
s.write("kizz"); keys("ret"); time.sleep(5); shot("18c-unlocked")
start("kizz-test-leave"); time.sleep(8); shot("19-login")
mouse(0.4, 0.4); time.sleep(0.3); mouse(0.5, 0.45); time.sleep(2); shot("19a-login-password")
s.write("wrong"); keys("ret")
for i in range(1, 5):
    time.sleep(1); shot(f"19a2-login-wrong-{i}")
time.sleep(4)
s.write("kizz"); keys("ret")
for i in range(1, 7):
    time.sleep(0.7); shot(f"19b-loading-{i}")
time.sleep(25); shot("19c-logged-in")
# After signing in with a password, the browser must not ask about a "wallet"
start("brave"); shot("19d-browser-after-login")
keys("ctrl", "shift", "esc"); time.sleep(12); shot("19e-task-manager-with-browser"); keys("alt", "f4"); time.sleep(2); keys("alt", "f4"); time.sleep(2)

start("kizz-test-fail"); time.sleep(3); keys("meta_l", "a"); time.sleep(15)
mouse(0.92, 0.6); time.sleep(0.5); s.wheel(30); time.sleep(2); shot("19f-failed-service"); keys("alt", "f4"); time.sleep(2)

# A mistake in our Start menu, like after a bad update. KDE's has to take its place within about a minute
start("kizz-test-break-start"); start("kizz-test-leave"); time.sleep(8)
s.write("kizz"); keys("ret"); time.sleep(120)
s.edge(0.5); time.sleep(3); shot("20-broken-start-taskbar")
keys("meta_l"); time.sleep(4); shot("20b-broken-start-menu"); keys("esc")

# A mistake in our lock and sign-in screens. The password still has to get someone in, both times
start("kizz-test-break-screens"); pressed("broken", "screens"); time.sleep(2)
keys("meta_l", "l"); time.sleep(6); mouse(0.4, 0.4); time.sleep(0.3); mouse(0.5, 0.45); time.sleep(2); shot("21-broken-lock")  # KDE's own lock screen
s.write("kizz"); keys("ret"); time.sleep(6); shot("21b-broken-lock-unlocked"); pressed("lock-fallback", "screens"); pressed("unlocked-again", "screens")
start("kizz-test-leave"); time.sleep(20); shot("21c-broken-login")
s.write("kizz"); keys("ret"); time.sleep(40); shot("21d-broken-login-signed-in"); pressed("signin-fallback", "screens"); pressed("back", "screens")

report = text.partition("KIZZ-REPORT-START")[2].partition("KIZZ-REPORT-END")[0]
print(report)
if "desktop: running" not in report:
    sys.exit("The desktop did not start")
print("text file: opened in", *text_file or ["nothing"])
if text_file != ["kwrite"]:
    sys.exit("A text file didn't open in Notepad (kwrite), see 17d2")
if "power: FAIL" in report or "power: ok" not in report:
    sys.exit("The power modes didn't pass, see the lines with power: above")
if "history: FAIL" in report or not re.search(r"^history: \d+ passed, 0 failed", report, re.M):
    sys.exit("File History didn't pass, see the lines with FAIL above")
whole = log.read_text(errors="replace")
print(*re.findall(r"buttons: [^\r\n]*", whole), sep="\n")
missing = [name for name in ("restore", "deleted", "copy") if f"buttons: {name} done" not in whole]
if missing or "buttons: FAIL" in whole:
    sys.exit(f"The buttons of the File History window didn't pass. No answer: {', '.join(missing) or 'none'}. See 17h to 17l")
print(*re.findall(r"scan: [^\r\n]*", whole), sep="\n")
missing = [name for name in ("found", "delete", "restore", "running", "stop") if f"scan: {name} done" not in whole]
if missing or "scan: FAIL" in whole:
    sys.exit(f"The Kizz Scan window didn't pass. No answer: {', '.join(missing) or 'none'}. See 17m to 17v")
print(*re.findall(r"backup: [^\r\n]*", whole), sep="\n")
missing = [name for name in ("stick", "saved", "back") if f"backup: {name} done" not in whole]
if missing or "backup: FAIL" in whole:
    sys.exit(f"The Backup windows didn't pass. No answer: {', '.join(missing) or 'none'}. See 17w to 17x6")
print(*re.findall(r"screens: [^\r\n]*", whole), sep="\n")
missing = [name for name in ("lock", "unlocked", "signin", "broken", "lock-fallback", "unlocked-again", "signin-fallback", "back") if f"screens: {name} done" not in whole]
if missing or "screens: FAIL" in whole:
    sys.exit(f"The lock and sign-in screens didn't pass. No answer: {', '.join(missing) or 'none'}. See 18 to 19c and 21")
