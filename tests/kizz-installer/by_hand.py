#!/usr/bin/env python3
"""Uses the installer the way a person does, up to the page with everything on it. by_hand.py SOCKET OUT"""
import pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from screen import Screen  # noqa: E402

s = Screen(sys.argv[1], sys.argv[2], "asks")
s.shot("hand-1-language")
s.mouse(1311 / 1366, 739 / 768); time.sleep(1); s.click()  # Continue
for i in range(2, 6):
    time.sleep(45); s.shot(f"hand-{i}-summary")
