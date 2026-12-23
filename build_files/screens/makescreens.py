#!/usr/bin/env python3
"""Runs while the image is built: our own lock screen and sign-in screen, on top of KDE's.

makescreens.py lock|signin [ROOT]

KDE's own files keep doing everything that has to do with passwords. Only the files that decide how the clock,
the card and the buttons look are ours, in qml/. If a part stops with an error, that screen stays KDE's.

lock     KDE's lock screen files take ours from the folder "kizz" next to them. If they can't be loaded, the lock program
         itself shows its built-in emergency screen
signin   the sign-in program looks in our folder first. kizzos-signin watches it and starts KDE's own if ours fails
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
QML = HERE / "qml"
LOCK = "usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen"
IMPORT = "import org.kde.breeze.components\n"
UNIT = "usr/lib/systemd/user/plasma-login.service"
# The KDE version these files were written for. With another one they have to be compared with KDE's again
PLASMA = "6.8."


class Stop(Exception):
    """This part can't be done. Nothing was changed."""


def version(root, package):
    out = subprocess.run(["rpm", "--root", str(root.resolve()), "-q", "--qf", "%{VERSION}", package], capture_output=True, text=True)
    if out.returncode or not out.stdout.startswith(PLASMA):
        raise Stop(f"{package} is {out.stdout.strip() or 'missing'}, and our screen was made for {PLASMA}x")


def install(data, target, mode=0o644):
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(".kizz-" + target.name)
    try:
        part.write_bytes(data)
        os.chmod(part, mode)
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)


def our_files():
    names = re.findall(r"^\w+ 1\.0 (\w+\.qml)$", (HERE / "qmldir").read_text(encoding="utf-8"), re.M)
    if sorted(names) != sorted(p.name for p in QML.glob("*.qml")):
        raise Stop("qmldir and the folder qml don't list the same files")
    return {name: (QML / name).read_bytes() for name in names}


def lock(root):
    version(root, "plasma-desktop")
    folder, files = root / LOCK, our_files()
    changed = {}
    for path in sorted(folder.glob("*.qml")):
        text = path.read_text(encoding="utf-8")
        if "org.kde.breeze.components" in text:
            if text.count("org.kde.breeze.components") != 1 or IMPORT not in text:
                raise Stop(f"{path.name} uses KDE's parts in another way now")
            changed[path] = text.replace(IMPORT, 'import "kizz"\n')
    if sorted(p.name for p in changed) != ["LockScreenUi.qml", "MainBlock.qml", "NoPasswordUnlock.qml"]:
        raise Stop(f"other files than expected use KDE's parts: {[p.name for p in changed]}")
    if (folder / "kizz").exists():
        raise Stop("the folder kizz is already there")
    try:
        for name, data in files.items():
            install(data, folder / "kizz" / name)
    except OSError:
        shutil.rmtree(folder / "kizz", ignore_errors=True)
        raise
    for path, text in changed.items():
        install(text.encode(), path)
    return f"{len(files)} files of ours, {len(changed)} of KDE's use them"


def signin(root):
    version(root, "plasma-login-manager")
    unit = root / UNIT
    text = unit.read_text(encoding="utf-8") if unit.is_file() else ""
    if re.findall(r"^ExecStart=(.*)$", text, re.M) != ["/usr/libexec/plasma-login-greeter"]:
        raise Stop("the sign-in screen is started in another way now")
    if not os.access(root / "usr/libexec/plasma-login-greeter", os.X_OK):
        raise Stop("the sign-in program isn't there")
    module = root / "usr/share/kizzos/signin/org/kde/breeze/components"
    for name, data in our_files().items():
        install(data, module / name)
    install((HERE / "qmldir").read_bytes(), module / "qmldir")
    install((HERE / "kizzos-signin").read_bytes(), root / "usr/libexec/kizzos-signin", 0o755)
    # Last, because this switches it on
    install(b"[Service]\nExecStart=\nExecStart=/usr/libexec/kizzos-signin\n", root / (UNIT + ".d/50-kizzos.conf"))
    return "ours, with KDE's behind it"


PARTS = dict(lock=lock, signin=signin)


def main(argv):
    if not 1 <= len(argv) <= 2 or argv[0] not in PARTS:
        sys.exit(__doc__)
    try:
        print(f"{argv[0]}: {PARTS[argv[0]](pathlib.Path(argv[1] if len(argv) > 1 else '/'))}")
    except (Stop, OSError, ValueError) as problem:
        print(f"{argv[0]}: not done, KDE's own stays. {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
