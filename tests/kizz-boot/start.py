#!/usr/bin/env python3
"""Watches a test machine from power button to off: a picture whenever the screen changed, at most two a second.

start.py SOCKET OUT NAME PID     NAME is normal, broken, encrypted, signin, menu, repeat (eight starts, for what goes wrong only sometimes), f8 or esc (that key, tapped after a good start)
"""
import hashlib, os, pathlib, re, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from screen import Screen  # noqa: E402

sock, out, name, pid = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
log = out / f"{name}-serial.log"
begin, last, starts = time.monotonic(), None, dict(encrypted=1, signin=1, menu=3, repeat=8).get(name, 2)
s = Screen(sock, out, name)


def serial():
    return log.read_text(errors="replace") if log.exists() else ""


def alive():
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def look(label=""):
    """Keeps the picture only if it isn't the same as the one before"""
    global last
    path = out / f"{name}-{time.monotonic() - begin:05.1f}{label}.png"
    s.cmd("screendump", filename=str(path), format="png")
    now = hashlib.sha256(path.read_bytes()).hexdigest()
    if now == last and not label:
        path.unlink()
    last = now


def watch(seconds, until=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        look()
        time.sleep(3 if name == "repeat" else 0.5)


try:
    if name == "encrypted":
        watch(30)
        look("-asks")
        s.keys("esc"); time.sleep(2); look("-escape")
        s.keys("esc"); time.sleep(2); look("-escape-again")
        s.write("wrong"); time.sleep(1); look("-typed-wrong"); s.keys("ret"); watch(25); look("-after-wrong")
        s.write("kizzdrive"); time.sleep(1); look("-typed"); s.keys("ret")
    if name == "signin":
        watch(80)  # the test computer can take almost a minute to get there
        s.mouse(0.4, 0.4); time.sleep(0.3); s.mouse(0.5, 0.45); time.sleep(2)
        s.write("kizz"); look("-typed"); s.keys("ret")
    if name in ("f8", "esc"):
        watch(300, lambda: "start: done 1" in serial())
        end = time.monotonic() + 45  # from switching off until long after the menu would have been gone
        while time.monotonic() < end:
            s.keys(name); look(); time.sleep(0.3)
        time.sleep(15); look("-menu")
        still = last; time.sleep(5); look("-menu-later")
        print("The picture after the taps:", "stays" if last == still else "changes")
        s.keys("ret")
    for number in range(1, starts + 1):
        watch(240, lambda: f"start: done {number}" in serial() or not alive())
        look(f"-end-of-start-{number}")
    watch(90, lambda: not alive())
except (OSError, ValueError, RuntimeError) as gone:  # the machine is off
    print("The connection ended:", type(gone).__name__)

for _ in range(20):
    if not alive():
        break
    time.sleep(1)
text = serial()
print(*re.findall(r"start: [^\r\n]*", text), sep="\n")
wrong = [f"start {n} didn't finish" for n in range(1, starts + 1) if f"start: done {n}" not in text]
if text.count("desktop: yes") != starts:
    wrong.append("the desktop didn't come every time")
if "start: FAIL" in text:
    wrong.append("see FAIL above")
if alive():
    wrong.append("it didn't shut down")
sys.exit("; ".join(wrong) if wrong else 0)
