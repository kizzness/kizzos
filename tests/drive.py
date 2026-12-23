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
keys("meta_l", "e"); time.sleep(6)
keys("meta_l", "a"); time.sleep(4)
shot("10b-control-center-again")
keys("alt", "f4"); time.sleep(2)
keys("meta_l", "g"); time.sleep(10)
shot("11-game-mode")
keys("alt", "f4"); time.sleep(2)

report = text.partition("KIZZ-REPORT-START")[2].partition("KIZZ-REPORT-END")[0]
print(report)
if "desktop: running" not in report:
    sys.exit("The desktop did not start")
