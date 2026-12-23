#!/usr/bin/env python3
"""Tests the Kizz Scan window in a running test machine. Only for the throwaway user of tests/Containerfile.boot!

  desktop.py window   as the user: puts test files in Downloads and opens the window with a one-line threat list
  desktop.py watch    as root: waits until drive.py pressed the buttons, and checks what they did

The threat is a harmless made-up text, the same as in test_kizz_scan.py. One line per check, "scan: ok" or "scan: FAIL",
and "scan: NAME done" for drive.py.
"""
import json, os, pathlib, stat, sys, time

MARK = b"KIZZ-HARMLESS-TEST-THREAT"
HOME = pathlib.Path("/var/home/tester")
DOWNLOADS, ASIDE = HOME / "Downloads", HOME / ".local/share/kizz-scan/aside"
LISTS = "/usr/share/kizz-test-scan"
FIRST, SECOND, FINE = "a delete <b>me<b>.bin", "b put me back.bin", "c fine.txt"  # in the order of the list


def check(what, good, more=""):
    print(f"scan: {'ok  ' if good else 'FAIL'} {what}" + (f": {more}" if more and not good else ""), flush=True)


def aside():
    """name -> folder, only for files that are completely there"""
    found = {}
    for info in ASIDE.glob("*/info.json"):
        try:
            if (info.parent / "file").is_file():
                found[os.path.basename(json.loads(info.read_text())["path"])] = info.parent
        except (OSError, ValueError):
            pass
    return found


def window():
    here = pathlib.Path.home() / "Downloads"
    here.mkdir(exist_ok=True)
    for name, data in ((FIRST, MARK + b"1"), (SECOND, MARK + b"2"), (FINE, b"fine")):
        (here / name).write_bytes(data)
    (here / SECOND).chmod(0o640)
    os.environ["KIZZ_SCAN_DB"] = LISTS
    os.execv("/usr/bin/kizz-scan", ["kizz-scan", "window"])


def watch(patience=40 * 60, pause=time.sleep):
    def found():
        check("both bad downloads are set aside", not (DOWNLOADS / FIRST).exists() and not (DOWNLOADS / SECOND).exists())
        check("the fine file stays", (DOWNLOADS / FINE).read_bytes() == b"fine")

    def deleted():
        check("Delete: only that one is gone", set(aside()) == {SECOND} and not (DOWNLOADS / FIRST).exists(), sorted(aside()))
        check("Delete: nothing of it is left", len(list(ASIDE.iterdir())) == 1)

    def restored():
        back = DOWNLOADS / SECOND
        check("Put back: the same file with the same rights", back.read_bytes() == MARK + b"2" and stat.S_IMODE(back.stat().st_mode) == 0o640)
        check("Put back: nothing is set aside any more", not list(ASIDE.iterdir()))

    steps = [("found", lambda: set(aside()) == {FIRST, SECOND}, found),
             ("delete", lambda: FIRST not in aside(), deleted),
             ("restore", lambda: (DOWNLOADS / SECOND).exists(), restored)]
    end = time.monotonic() + patience
    for name, happened, look in steps:
        while not happened():
            if time.monotonic() > end:
                return check(f"{name} happened", False)
            pause(1)
        pause(2)
        try:
            look()
        except Exception as e:
            check(f"{name} could be checked", False, f"{type(e).__name__}: {e}")
        print(f"scan: {name} done", flush=True)


if __name__ == "__main__":
    {"window": window, "watch": watch}[sys.argv[1]]()
