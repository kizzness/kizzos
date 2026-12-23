#!/usr/bin/env python3
"""Puts our change into KDE's real lock screen files, then makes small stand-ins for the two screens it chooses from.
   lock_cases.py KDE'S-LOCKSCREEN-FOLDER OUT      afterwards tst_lock.qml loads each case"""
import pathlib
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "build_files/screens"))
import makescreens as ms  # noqa: E402

# "root" is an id in LockScreen.qml. Both screens have to reach it from inside of the Loader
SCREEN = """import QtQuick
Item {
    property string which: "%s"
    property bool reached: root.viewVisible === false
    property alias field: field
    TextInput { id: field; focus: true }
}
"""
OURS = SCREEN % "ours"
CASES = {
    "good": {"LockScreenUi.qml": OURS},
    "mistake": {"LockScreenUi.qml": OURS + "this is a mistake {\n"},
    "mistake-inside": {"LockScreenUi.qml": OURS.replace("TextInput {", "Part { }\n    TextInput {"), "Part.qml": "import QtQuick\nItem { this is a mistake {\n"},
    "wrong-property": {"LockScreenUi.qml": OURS.replace("TextInput {", "Item { nothingLikeThis: 1 }\n    TextInput {")},
    "missing": {},
}

source, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
ms.version = lambda root, package: None  # the job already took the version Fedora has
with tempfile.TemporaryDirectory() as box:
    folder = pathlib.Path(box) / ms.LOCK
    shutil.copytree(source, folder)
    print(ms.lock(pathlib.Path(box)))
    front = (folder / "LockScreen.qml").read_bytes()
for name, files in CASES.items():
    (out / name / "kizz").mkdir(parents=True)
    (out / name / "LockScreen.qml").write_bytes(front)
    (out / name / "LockScreenUi.qml").write_text(SCREEN % "kde", encoding="utf-8")
    for file, text in files.items():
        (out / name / "kizz" / file).write_text(text, encoding="utf-8")
