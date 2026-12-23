#!/usr/bin/python3
"""A pretend app for the Background Guard test: shows a window, closes it after a while and keeps running.
window.py NAME WHAT   WHAT: plain, sound, download, unsaved, awake or stubborn"""
import math, pathlib, signal, struct, subprocess, sys, wave

from PyQt6.QtCore import QTimer
from PyQt6.QtDBus import QDBusConnection, QDBusInterface
from PyQt6.QtWidgets import QApplication, QLabel

name, what = sys.argv[1:3]
app = QApplication([name.lower()])
app.setDesktopFileName(name.lower())
app.setQuitOnLastWindowClosed(False)
signal.signal(signal.SIGTERM, signal.SIG_IGN if what == "stubborn" else signal.SIG_DFL)
window = QLabel(f"{name}: {what}")
window.setWindowTitle("*notes.txt - " + name if what == "unsaved" else name)
window.resize(300, 120)
window.show()

if what == "download":
    held = open(pathlib.Path.home() / "Downloads/film.mp4.part", "wb")
if what == "awake":
    saver = QDBusInterface("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", QDBusConnection.sessionBus())
    print("awake:", saver.call("Inhibit", name, "busy").arguments(), flush=True)
if what == "sound":  # for 150 seconds: as long as it plays it has to stay, and afterwards it may go
    tone = pathlib.Path.home() / "tone.wav"
    with wave.open(str(tone), "wb") as f:
        f.setparams((1, 2, 8000, 0, "NONE", ""))
        f.writeframes(b"".join(struct.pack("<h", int(300 * math.sin(i / 5))) for i in range(8000 * 150)))
    player = subprocess.Popen(["pw-play", str(tone)])

QTimer.singleShot(75_000, window.close)  # less than a minute counts as a splash screen
app.exec()
