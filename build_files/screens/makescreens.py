#!/usr/bin/env python3
"""Runs while the image is built: our own lock screen and sign-in screen, on top of KDE's.

makescreens.py lock|signin [ROOT]

KDE's own files keep doing everything that has to do with passwords. Only the files that decide how the clock,
the card and the buttons look are ours, in qml/. If a part stops with an error, that screen stays KDE's.

lock     LockScreen.qml loads our screen from the folder "kizz" next to it, and KDE's untouched one if ours can't be loaded.
         The lock program's built-in emergency screen is no help: in 6.8.4 it doesn't accept the password (see README.md)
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
# In KDE's LockScreen.qml, and what we put there. The names in it (root, wallpaper, authenticator) are found through the Loader too
FACE = """    LockScreenUi {
        anchors.fill: parent
    }
"""
LOADER = """    Loader {
        id: face
        anchors.fill: parent
        focus: true
        source: "kizz/LockScreenUi.qml"
        property bool rescued: false
        function rescue() {
            if (rescued || status === Loader.Ready)
                return;
            rescued = true;
            console.warn("kizzos-screens: our lock screen failed, KDE's takes over");
            source = Qt.resolvedUrl("LockScreenUi.qml");
        }
        // Don't look for "/kizz/" in source to see which one failed: Qt keeps it the way it's written above, without a folder in front
        Component.onCompleted: if (status === Loader.Error) rescue()
        // For everything else that leaves the screen without a password field
        Timer { interval: 5000; running: true; onTriggered: face.rescue() }
    }
"""
MEDIA = "    implicitHeight: Kirigami.Units.gridUnit * 3\n"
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
    folder = root / LOCK
    front = folder / "LockScreen.qml"
    text = front.read_text(encoding="utf-8")
    if text.count(FACE) != 1 or text.count("LockScreenUi") != 1:
        raise Stop("LockScreen.qml looks different now")
    if (folder / "kizz").exists():
        raise Stop("the folder kizz is already there")
    # A whole lock screen of its own: copies of KDE's files that use our parts. KDE's own ones stay as they are, next to it
    files, using = {}, []
    for path in sorted(folder.iterdir()):
        if path.name in ("LockScreen.qml", "config.qml") or not (path.suffix == ".qml" or path.name == "qmldir"):
            continue
        part = path.read_text(encoding="utf-8")
        if "org.kde.breeze.components" in part:
            if part.count("org.kde.breeze.components") != 1 or part.count(IMPORT) != 1:
                raise Stop(f"{path.name} uses KDE's parts in another way now")
            part = part.replace(IMPORT, "")
            using.append(path.name)
        if path.name == "MediaControls.qml":  # no empty space on the card while nothing plays
            part = part.replace(MEDIA, MEDIA.replace(": ", ": instantiator.count === 0 ? 0 : "))
        files[path.name] = part.encode()
    if using != ["LockScreenUi.qml", "MainBlock.qml", "NoPasswordUnlock.qml"]:
        raise Stop(f"other files than expected use KDE's parts: {using}")
    ours = our_files()
    if set(ours) & set(files):
        raise Stop(f"KDE has files with the same names now: {sorted(set(ours) & set(files))}")
    try:
        for name, data in {**files, **ours}.items():
            install(data, folder / "kizz" / name)
    except OSError:
        shutil.rmtree(folder / "kizz", ignore_errors=True)
        raise
    # Last, because this switches it on
    install(text.replace(FACE, LOADER).encode(), front)
    return f"ours, with KDE's behind it. {len(ours)} files of ours, {len(files)} of KDE's"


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
