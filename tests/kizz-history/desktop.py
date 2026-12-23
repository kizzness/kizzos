#!/usr/bin/env python3
"""Tests File History inside a running test machine. Only for the throwaway user of tests/Containerfile.boot!

  desktop.py before    as root, early in the start: what happens when the home folders have no part of the drive of their own.
                       Then gives them one, like Fedora's installer does on a real computer
  desktop.py check     as root, with the user's desktop running: keeping, finding, restoring, labels
  desktop.py open      as the user: shows the test folder in Files, for a picture of the right-click menu
  desktop.py window    as the user: the window with the earlier versions
  desktop.py missing   as the user: the window with the deleted files
  desktop.py buttons   as root, after "check": waits until drive.py pressed the buttons of the window, and checks what they did

One line per check, and at the end "history: N passed, N failed".
"""
import configparser, importlib.machinery, importlib.util, json, os, pathlib, re, stat, subprocess, sys, time, urllib.parse

USER = "tester"
HOME, STORE = "/var/home", "/var/home/.kizz-history"
HELPER, TOOL = "/usr/libexec/kizz-history-helper", "/usr/bin/kizz-history"
STATUS, NOTES = pathlib.Path("/var/lib/kizz-history/status.json"), pathlib.Path("/run/kizz-test-history")
MENUS = pathlib.Path("/usr/share/kio/servicemenus")
FOLDER = "history test"  # with a space on purpose
LETTER, GONE = "letter ü.txt", "gone.txt"
DAY = 86400
passed = failed = 0
topic = "history"  # what every line starts with


def check(what, good, more=""):
    global passed, failed
    passed, failed = passed + bool(good), failed + (not good)
    print(f"{topic}: {'ok  ' if good else 'FAIL'} {what}" + (f": {str(more).strip()[:400]}" if more and not good else ""), flush=True)
    return bool(good)


def run(*cmd, timeout=90, text=None):
    """(exit code, output, errors)"""
    try:
        done = subprocess.run(cmd, input=text, stdin=subprocess.DEVNULL if text is None else None, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
        return done.returncode, done.stdout, done.stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"no answer after {timeout} seconds"
    except OSError as e:
        return -1, "", str(e)


def user(*cmd, timeout=90):
    """As a program that the desktop started. Started any other way it wouldn't belong to somebody who sits at the
    computer, and would be asked for a password"""
    number = run("id", "-u", USER)[1].strip()
    return run("runuser", "-u", USER, "--", "env", f"XDG_RUNTIME_DIR=/run/user/{number}",
               f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{number}/bus",
               "systemd-run", "--user", "--pipe", "--wait", "--collect", "--quiet", "--", *cmd, timeout=timeout)


def history(*args):
    """The answer of kizz-history as the user, or {} with the reason printed"""
    code, out, err = user(TOOL, *args)
    try:
        return json.loads(out)
    except ValueError:
        print(f"history: kizz-history {args[0]} said {code}: {(out + err).strip()[:300]}", flush=True)
        return {}


def write(path, text):
    code, _, err = user("/usr/bin/python3", "-c", "import pathlib, sys; p = pathlib.Path(sys.argv[1]); "
                        "p.parent.mkdir(parents=True, exist_ok=True); p.write_text(sys.argv[2], encoding='utf-8')", str(path), text)
    if code:
        raise RuntimeError(f"{path} couldn't be written: {err}")


def read(path):
    try:
        return pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as e:
        return f"({e.strerror})"


def status():
    try:
        return json.loads(STATUS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def kept():
    """Names of the snapshots, oldest first"""
    return sorted(p.name for p in pathlib.Path(STORE).glob("[0-9]*Z")) if os.path.isdir(STORE) else []


def is_top(path):
    st = os.lstat(path)
    return stat.S_ISDIR(st.st_mode) and st.st_ino == 256


def label(path):
    """The type in the SELinux label"""
    try:
        return os.getxattr(path, "security.selinux", follow_symlinks=False).decode().rstrip("\0").split(":")[2]
    except (OSError, IndexError):
        return "none"


def load_helper():
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("helper", HELPER)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("helper", loader))
    loader.exec_module(module)
    return module


# ---------- early in the start ----------

def before():
    if is_top(HOME):
        print("history: NOT TRIED: home folders without their own part of the drive, because here they have one")
    else:
        code, _, err = run(HELPER, "tick")
        s = status()
        check("no own part: nothing breaks", code == 0, err)
        check("no own part: it says that it can't work here", s.get("available") is False and "can't work on this computer" in s.get("message", ""), s)
        check("no own part: it leaves no folder behind", not os.path.lexists(STORE))
        code, out, _ = run("env", f"PKEXEC_UID={run('id', '-u', USER)[1].strip()}", HELPER, "browse", text='{"do": "deleted", "path": ""}')
        check("no own part: a question gets the same answer", "can't work on this computer" in out, out)
        give_home_its_own_part()
    # No versions until the test has made its files
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    (STATUS.parent / "off").touch()


def give_home_its_own_part():
    """A subvolume called "home" at the top of the drive, mounted on /var/home. That is what Fedora's installer makes"""
    drive, top = run("findmnt", "-nvo", "SOURCE", "--target", HOME)[1].strip(), "/run/kizz-test-top"
    os.makedirs(top, exist_ok=True)
    for cmd in (("mount", "-t", "btrfs", "-o", "subvolid=5", drive, top), ("btrfs", "subvolume", "create", f"{top}/home"),
                ("cp", "-a", "--reflink=auto", f"{HOME}/.", f"{top}/home/"), ("umount", top),
                ("mount", "-t", "btrfs", "-o", "subvol=home,compress=zstd:1", drive, HOME), ("restorecon", "-R", HOME)):
        code, out, err = run(*cmd)
        if not check(f"own part for the home folders: {cmd[0]}", code == 0, out + err):
            return


# ---------- with the desktop running ----------

def main_check():
    began = int(time.time())
    if not check("the home folders are a part of the drive of their own", is_top(HOME) and os.path.ismount(HOME)):
        return
    check("SELinux is on", run("getenforce")[1].strip() == "Enforcing", run("getenforce")[1])
    home = pathlib.Path(HOME, USER)
    folder, letter, gone, secret = home / FOLDER, home / FOLDER / LETTER, home / FOLDER / GONE, home / ".ssh/authorized_keys"
    number = home.stat().st_uid
    check("switched off, it kept nothing", kept() == [], kept())

    write(letter, "one"); write(gone, "gone"); write(secret, "key"); write(folder / "same.txt", "same")
    big = home / "big file.bin"
    user("/usr/bin/dd", "if=/dev/urandom", f"of={big}", "bs=1M", "count=30", "conv=fsync")
    user("/usr/bin/chmod", "640", str(letter)); user("/usr/bin/chmod", "700", str(secret.parent)); user("/usr/bin/chmod", "600", str(secret))
    run("restorecon", "-R", str(folder), str(secret.parent))
    labels = {p: label(p) for p in (folder, letter, gone, secret.parent, secret)}

    # Keeping
    code, out, err = user(TOOL, "on")
    check("the user can switch it on without a password", code == 0, out + err)
    code, _, err = run("systemctl", "start", "kizz-history.service")
    log = run("journalctl", "-b", "-u", "kizz-history.service", "--no-pager", "-o", "cat", "-n", "5")[1]
    check("its service runs", code == 0, err + log)
    first = kept()
    check("a version is kept", len(first) == 1, first or log)
    if not first:
        return
    check("it says that it's on", status().get("available") is True and status().get("message") == "File History is on.", status())
    run("systemctl", "start", "kizz-history.service")
    check("not another one right away", kept() == first, kept())
    check("the timer runs", run("systemctl", "is-active", "kizz-history.timer")[1].strip() == "active")
    check("the user can't open the kept versions directly", user("/usr/bin/ls", STORE)[0] != 0)
    check("nor change them", run("touch", f"{STORE}/{first[0]}/x")[0] != 0)

    # A second version, as if a day had passed. The timer must not come in between
    run("systemctl", "stop", "kizz-history.timer")
    write(letter, "two, longer")
    load_helper().tick(int(time.time()) + DAY + 3600)
    second = kept()
    check("a day later there is a second one", len(second) == 2, second)
    write(letter, "three")
    user("/usr/bin/rm", "--", str(gone), str(big)); user("/usr/bin/rm", "-r", "--", str(secret.parent))
    check("the test files are gone", not gone.exists() and not secret.parent.exists())

    # Finding
    found = history("list", str(letter)).get("versions", [])
    check("a changed file has two earlier versions, the newest first", [v["id"] for v in found] == second[::-1], found)
    check("a file that didn't change has none", history("list", str(folder / "same.txt")).get("versions") == [])
    missing = history("list-deleted", str(folder)).get("deleted", [])
    check("the deleted file is found", [d["name"] for d in missing] == [GONE], missing)
    texts = []
    for version in second:
        path = history("copy", str(letter), version).get("copy")
        texts.append(read(path) if path else "")
        if path:
            check("a copy to look at can't be changed", stat.S_IMODE(os.stat(path).st_mode) == 0o400)
    check("copies hold the old texts", texts == ["one", "two, longer"], texts)
    check("looking changed nothing", read(letter) == "three", read(letter))

    # Restoring
    done = history("restore", str(letter), first[0])
    check("the older version is back", read(letter) == "one", read(letter))
    check("what was there is kept next to it", done.get("kept") and read(done["kept"]) == "three", done)
    st = letter.stat()
    check("it belongs to the user, with the same rights", (st.st_uid, stat.S_IMODE(st.st_mode)) == (number, 0o640), oct(st.st_mode))
    history("restore", str(gone), second[-1])
    check("the deleted file is back", read(gone) == "gone", read(gone))
    history("restore", str(secret.parent), second[-1])
    check("a deleted folder is back with its files", read(secret) == "key", read(secret))
    check("and is as private as before", secret.exists() and [stat.S_IMODE(p.stat().st_mode) for p in (secret.parent, secret)] == [0o700, 0o600])
    left = [str(p) for p in (home, folder) for p in p.glob(".kizz-restore-*")]
    check("no temporary folders are left", not left, left)

    # Labels
    for path, old in labels.items():
        check(f"SELinux label of {path.name}: {old}", label(path) == old and old != "none", f"now {label(path)}")
    if done.get("kept"):
        check("SELinux label of the kept file", label(done["kept"]) == labels[letter], label(done["kept"]))
    code, wrong, err = run("restorecon", "-n", "-v", "-R", str(folder), str(secret.parent))
    check("SELinux has nothing to correct", code == 0 and not wrong.strip(), wrong + err)
    log = run("journalctl", "-b", f"--since=@{began}", "--no-pager", "-o", "cat")[1].splitlines()
    try:  # with auditd running, some only end up here
        with open("/var/log/audit/audit.log", encoding="utf-8", errors="replace") as f:
            log += [line for line in f if (m := re.search(r"audit\((\d+)", line)) and int(m[1]) >= began]
    except OSError:
        pass
    denied = [line for line in log if "avc:" in line and "denied" in line and any(w in line for w in ("kizz", "btrfs", "restorecon", "pkexec", 'comm="python3"'))]
    check("SELinux stopped nothing of it", not denied, " | ".join(denied[:3]))

    # The entries in Files. If they really show up is on the picture
    for name, action, text in (("kizz-history", "earlier", "Earlier versions"), ("kizz-history-deleted", "deleted", "Find deleted files here")):
        menu = configparser.RawConfigParser(strict=False)
        menu.optionxform = str
        menu.read(MENUS / f"{name}.desktop", encoding="utf-8")
        there = menu.has_section(f"Desktop Action {action}") and menu.get(f"Desktop Action {action}", "Name", fallback="") == text
        program = menu.get(f"Desktop Action {action}", "Exec", fallback="").split(" ")[0] if there else ""
        check(f"right-click entry “{text}” is installed and its program too", there and os.access(program, os.X_OK), program)
        # KDE splits this one at commas. With "file;" the entry never shows up
        places = menu.get("Desktop Entry", "X-KDE-Protocols", fallback="file").split(",")
        check(f"right-click entry “{text}” is meant for normal files", "file" in places, places)
        shown = user("/usr/bin/kreadconfig6", "--file", "kservicemenurc", "--group", "Show", "--key", action, "--default", "true")
        check(f"right-click entry “{text}” isn't switched off", shown[0] == 0 and shown[1].strip() == "true", shown)

    code, out, err = user(TOOL, "space")
    check("the user can measure its space", code == 0, out + err)
    os.sync()
    code, out, err = user("/usr/bin/kizz-care", "storage", "--json", timeout=200)
    try:
        offer = next(i for i in json.loads(out)["items"] if i["id"] == "history")
    except (ValueError, KeyError, StopIteration):
        offer = {}
    check("the cleanup list offers the space of a big deleted file", offer.get("ready") is True and offer["bytes"] >= 30 * 2 ** 20, offer or out + err)
    # The timer stays off: for the real clock the second version is from tomorrow, so it would tidy up between the pictures
    # For the pictures: something to find in both windows
    write(letter, "four")
    user("/usr/bin/rm", "--", str(gone))
    # The window itself. How it looks is on the pictures
    page = history("for-window", "earlier", urllib.parse.quote(str(letter)))
    check("the window gets its list", page.get("heading") == LETTER and len(page.get("items", [])) == 2, page)
    code, out, err = user("/usr/bin/env", "QT_QPA_PLATFORM=offscreen", "/usr/bin/kizz-history-window", "--demo", "--screenshot",
                          f"/run/user/{number}/kizz-window.png", "earlier")
    check("the window opens without a warning", code == 0, out + err)


# ---------- the buttons of the window ----------

def buttons(patience=40 * 60, pause=time.sleep):
    """drive.py presses the real buttons and waits for "buttons: NAME done". Nothing here can press them itself"""
    folder = pathlib.Path(HOME, USER, FOLDER)
    letter, gone, shelf = folder / LETTER, folder / GONE, pathlib.Path(HOME, USER, ".cache/kizz-history")
    before, copies = set(folder.iterdir()), set(shelf.glob("copy-*/*"))
    owner = folder.stat().st_uid

    def tidy(path):
        code, wrong, err = run("restorecon", "-n", "-v", str(path))
        check(f"{path.name} belongs to the user and has the right label", path.stat().st_uid == owner and code == 0 and not wrong.strip(), wrong + err)

    def after_restore():
        others = [p for p in folder.iterdir() if p not in before and p != gone]
        check("Restore: what was there is kept under one other name", [read(p) for p in others] == ["four"], [p.name for p in others])
        check("Restore: that name says why", all("(before restore" in p.name for p in others), [p.name for p in others])
        tidy(letter)

    def after_copy():
        new = [p for p in shelf.glob("copy-*/*") if p not in copies]
        check("Open a copy: one copy with the old text", [read(p) for p in new] == ["two, longer"], [p.name for p in new])
        check("Open a copy: it can't be changed", all(stat.S_IMODE(p.stat().st_mode) == 0o400 for p in new))
        check("Open a copy: the file itself stays", read(letter) == "one", read(letter))

    waiting = {"restore": (lambda: read(letter) == "one", after_restore),
               "copy": (lambda: any(read(p) for p in shelf.glob("copy-*/*") if p not in copies), after_copy),
               "deleted": (lambda: read(gone) == "gone", lambda: tidy(gone))}
    if not check("nothing is pressed yet", read(letter) == "four" and not gone.exists(), read(letter)):
        return
    end = time.monotonic() + patience
    while waiting and time.monotonic() < end:
        for name, (happened, look) in list(waiting.items()):
            if happened():
                del waiting[name]
                pause(4)  # the label comes right after the file
                try:
                    look()
                except Exception as e:
                    check(f"{name} could be checked", False, f"{type(e).__name__}: {e}")
                print(f"buttons: {name} done", flush=True)
        pause(1)


def main(what):
    here = pathlib.Path.home() / FOLDER
    if what == "open":
        os.execvp("dolphin", ["dolphin", "--new-window", "--select", str(here / LETTER)])
    if what == "window":
        os.execv(TOOL, [TOOL, "earlier", str(here / LETTER)])
    if what == "missing":
        os.execv(TOOL, [TOOL, "deleted", str(here)])
    if what == "buttons":
        global topic
        topic = "buttons"
        return buttons()
    if what == "before":
        try:
            before()
        except Exception as e:
            check("the first part of the test ran to its end", False, f"{type(e).__name__}: {e}")
        NOTES.write_text(json.dumps([passed, failed]))
        return
    global_count = json.loads(NOTES.read_text()) if NOTES.exists() else None
    check("the first part of the test ran", global_count is not None)
    try:
        main_check()
    except Exception as e:  # a broken answer must not look like a pass
        check("the test ran to its end", False, f"{type(e).__name__}: {e}")
    one, two = global_count or (0, 0)
    print(f"history: {passed + one} passed, {failed + two} failed", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("before", "check", "open", "window", "missing", "buttons"):
        sys.exit(__doc__)
    main(sys.argv[1])
