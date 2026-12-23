#!/usr/bin/env python3
"""Pictures of a test machine whenever its screen changed. watch.py SOCKET OUT NAME PID SECONDS [words in the serial log that end it]"""
import hashlib, os, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from screen import Screen  # noqa: E402

sock, out, name, pid, seconds = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
words, log = sys.argv[6] if len(sys.argv) > 6 else None, out / f"{name}-serial.log"
screen, begin, last, found = Screen(sock, out, name), time.monotonic(), None, False


def alive():
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


while time.monotonic() - begin < seconds and alive() and not found:
    found = bool(words) and log.exists() and words in log.read_text(errors="replace")
    path = out / f"{name}-{time.monotonic() - begin:06.0f}.png"
    try:
        screen.cmd("screendump", filename=str(path), format="png")
        now = hashlib.sha256(path.read_bytes()).hexdigest()
    except (OSError, ValueError, RuntimeError):
        break  # it switched off
    if now == last:
        path.unlink()
    last = now
    time.sleep(10)
print(f"{name}: watched for {time.monotonic() - begin:.0f} s, {'still on' if alive() else 'off'}")
sys.exit(0 if found or not words else f"{name}: '{words}' never came")
