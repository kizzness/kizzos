#!/usr/bin/env python3
"""Tests the Kizz Scan window in a running test machine. Only for the throwaway user of tests/Containerfile.boot!

  desktop.py window   as the user: puts test files in Downloads and opens the window with a one-line threat list
  desktop.py long     as the user: "Scan this" on a folder that takes minutes, so drive.py can press Stop
  desktop.py watch    as root: waits until drive.py pressed the buttons, and checks what they did

The threat is a harmless made-up text, the same as in test_kizz_scan.py. One line per check, "scan: ok" or "scan: FAIL",
and "scan: NAME done" for drive.py.
"""
import json, os, pathlib, shutil, sqlite3, stat, subprocess, sys, time

MARK = b"KIZZ-HARMLESS-TEST-THREAT"
HOME = pathlib.Path("/var/home/tester")
DOWNLOADS, ASIDE = HOME / "Downloads", HOME / ".local/share/kizz-scan/aside"
LISTS = "/usr/share/kizz-test-scan"
FIRST, SECOND, FINE = "a delete <b>me<b>.bin", "b put me back.bin", "c fine.txt"  # in the order of the list

LONG, MANY = "long scan", 400  # big files full of nothing. They take no room on the drive, but the scanner reads all of it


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
    scanner()


def long():
    folder = pathlib.Path.home() / LONG
    folder.mkdir(exist_ok=True)
    for i in range(MANY):
        with open(folder / f"{i:03}.bin", "wb") as f:
            f.truncate(100 * 2 ** 20)
    scanner(str(folder))


def scanner(*paths):
    os.environ["KIZZ_SCAN_DB"] = LISTS
    os.execv("/usr/bin/kizz-scan", ["kizz-scan", "window", *paths])


def scanning():
    return subprocess.run(["pgrep", "-u", "tester", "-x", "clamscan"], stdout=subprocess.DEVNULL).returncode == 0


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

    def stopped():
        db = sqlite3.connect(f"file:{ASIDE.parent / 'state.sqlite'}?mode=ro", uri=True, timeout=20)
        last = json.loads(db.execute("SELECT value FROM notes WHERE key = 'last'").fetchone()[0])
        db.close()
        check("Stop: the scan is remembered as not finished", last["done"] is False and 0 < last["files"] < MANY, (last["done"], last["files"]))
        # The same question the window asks. What it makes of the answer is on picture 17v
        page = subprocess.run(["runuser", "-u", "tester", "--", "env", "HOME=/home/tester", "kizz-scan", "for-window", "page"],
                              capture_output=True, text=True, timeout=60).stdout
        text = json.loads(page)["text"]
        check("Stop: the page says so", "stopped before it finished" in text and "Looks clean" not in text, text)
        check("Stop: no scanner is left", not scanning())
        shutil.rmtree(HOME / LONG)

    steps = [("found", lambda: set(aside()) == {FIRST, SECOND}, found),
             ("delete", lambda: FIRST not in aside(), deleted),
             ("restore", lambda: (DOWNLOADS / SECOND).exists(), restored),
             ("running", scanning, lambda: check("a long scan is running", scanning())),
             ("stop", lambda: not scanning(), stopped)]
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
    {"window": window, "long": long, "watch": watch}[sys.argv[1]]()
