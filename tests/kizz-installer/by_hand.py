#!/usr/bin/env python3
"""Uses the installer the way a person does. by_hand.py SOCKET OUT: up to the page with everything on it, and waits there.
by_hand.py SOCKET OUT used: chooses a drive that is full, and stops at the question about it.
by_hand.py SOCKET OUT install: chooses the drive, installs and restarts"""
import pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from screen import Screen  # noqa: E402

used, install = sys.argv[3:] == ["used"], sys.argv[3:] == ["install"]
s = Screen(sys.argv[1], sys.argv[2], "clicks" if install else "used" if used else "asks")


def click(x, y):
    s.mouse(x / 1366, y / 768); time.sleep(1); s.click()


s.shot("hand-1-language")
click(1311, 739)  # Continue
if not install and not used:
    for i in range(2, 6):
        time.sleep(45); s.shot(f"hand-{i}-summary")
    sys.exit()

time.sleep(60); s.shot("hand-2-summary")
click(930, 311); time.sleep(20); s.shot("hand-3-drive")  # Installation Destination
s.keys("f12"); time.sleep(30); s.shot("hand-4-drive-chosen")  # Done
if used:
    time.sleep(30); s.shot("hand-5-question")
    click(905, 507); time.sleep(20); s.shot("hand-6-reclaim"); sys.exit()  # Reclaim space. Nothing is erased before Begin Installation
click(1285, 714); time.sleep(20); s.shot("hand-5-begin")  # Begin Installation. It moves down when the yellow bar goes
for i in range(1, 16):
    time.sleep(60); s.shot(f"hand-6-installing-{i:02}")
click(1292, 739)  # Reboot System
time.sleep(5)
try:
    s.shot("hand-7-restart"); time.sleep(40)
except (OSError, ValueError):
    print("it restarted")
