#!/usr/bin/env python3
"""Checks that a built plasma-setup has our line and still looks for the picture names our tmpfiles.d file provides.
Qt keeps the texts of compiled QML as UTF-16. Usage: check.py PROGRAM"""
import pathlib, sys

WANTED = {
    "Welcome to<br/><b>Plasma Desktop</b>": "the sentence the translations are found by",
    "<b>.*<": "our change to the welcome line",
    "wallpapers/Default/contents/images/": "the wallpaper folder",
    "wallpapers/Default/contents/images_dark/": "the dark wallpaper folder",
    "5120x2880.jxl": "the wide picture's name",
    "1440x2960.jxl": "the tall picture's name",
}


def missing(data):
    return [f"{why} ({text})" for text, why in WANTED.items() if text.encode("utf-16-le") not in data]


if __name__ == "__main__":
    found = missing(pathlib.Path(sys.argv[1]).read_bytes())
    for item in found:
        print(f"kizz-welcome: not in the built setup program: {item}", file=sys.stderr)
    sys.exit(1 if found else 0)
