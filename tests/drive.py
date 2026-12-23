#!/usr/bin/env python3
"""Moves the mouse, presses keys and takes screenshots of a test machine through QEMU's QMP socket."""
import json, pathlib, socket, sys, time

sock, out, name, mode = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4]
s = socket.socket(socket.AF_UNIX)
s.connect(sock)
f = s.makefile("rw")
f.readline()


def cmd(what, **args):
    f.write(json.dumps({"execute": what, "arguments": args}) + "\n")
    f.flush()
    while True:
        r = json.loads(f.readline())
        if "return" in r:
            return r["return"]
        if "error" in r:
            raise RuntimeError(r["error"])


def shot(label):
    cmd("screendump", filename=str(out / f"{name}-{label}.png"), format="png")
    print("screenshot", label, flush=True)


def mouse(x, y):
    """x and y go from 0 to 1"""
    cmd("input-send-event", events=[{"type": "abs", "data": {"axis": a, "value": int(v * 32767)}} for a, v in (("x", x), ("y", y))])


def click():
    for down in (True, False):
        cmd("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": "left"}}])
        time.sleep(0.1)


def keys(*names):
    cmd("send-key", keys=[{"type": "qcode", "data": k} for k in names])


def drag(x1, y1, x2, y2):
    """In pixels of the 1366x768 test screen"""
    button = lambda down: cmd("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": "left"}}])
    mouse(x1 / 1366, y1 / 768); time.sleep(0.5)
    button(True); time.sleep(0.3)
    for i in range(1, 21):
        mouse((x1 + (x2 - x1) * i / 20) / 1366, (y1 + (y2 - y1) * i / 20) / 768); time.sleep(0.05)
    button(False); time.sleep(1)


def start(app):
    """Opens an app by typing its name, like a person would"""
    keys("meta_l", "r"); time.sleep(3)
    for letter in app:
        keys({" ": "spc", "-": "minus"}.get(letter, letter)); time.sleep(0.15)
    time.sleep(4)
    keys("ret"); time.sleep(12)


def corner(look):
    """Maximizes a window and clicks the very corner of the screen. It has to close, like in Windows"""
    keys("meta_l", "e"); time.sleep(6)
    keys("meta_l", "up"); time.sleep(3)
    shot(f"17-{look}-maximized")
    mouse(1, 0); time.sleep(1)
    click(); time.sleep(2)
    mouse(0.5, 0.5); time.sleep(1)
    shot(f"17-{look}-closed")


cmd("qmp_capabilities")
if mode == "setup":
    # Fresh machine: the account setup screen has to appear
    for i in range(1, 6):
        time.sleep(30)
        shot(f"{i * 30}s")
    sys.exit(0)

log = out / f"{name}-serial.log"
text = ""
for _ in range(80):
    time.sleep(5)
    text = log.read_text(errors="replace") if log.exists() else ""
    if "KIZZ-REPORT-END" in text:
        break
shot("1-desktop")
mouse(0.5, 0.5); time.sleep(1)
mouse(0.5, 0.999); time.sleep(3)
shot("2-taskbar")
mouse(0.0725, 0.95); time.sleep(2)
shot("2b-icon-pops")
mouse(0.5, 0.999); time.sleep(1)
keys("meta_l"); time.sleep(4)
shot("3-start")
keys("esc"); time.sleep(1)
keys("meta_l", "e"); time.sleep(12)
shot("4-files")
mouse(0.5, 0.999); time.sleep(3)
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
start("kizz-style set aqua"); time.sleep(8); mouse(0.5, 0.999); time.sleep(3); shot("15-aqua")
keys("meta_l", "e"); time.sleep(6); shot("15b-aqua-files"); keys("alt", "f4"); time.sleep(2)
corner("aqua")
start("kizz-style set bare"); time.sleep(8); corner("bare")
start("kizz-style set mix"); time.sleep(8); mouse(0.5, 0.999); time.sleep(3); shot("16-mix-again"); corner("mix")

report = text.partition("KIZZ-REPORT-START")[2].partition("KIZZ-REPORT-END")[0]
print(report)
if "desktop: running" not in report:
    sys.exit("The desktop did not start")
