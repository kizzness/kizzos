#!/usr/bin/env python3
"""Makes small lock screens for tst_fallback.qml around the real Loader from makescreens.py."""
import pathlib
import shutil
import sys

sys.dont_write_bytecode = True
here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "build_files/screens"))
import makescreens as ms  # noqa: E402

out = here / "fallback"
shutil.rmtree(out, ignore_errors=True)
for name in ("fine", "broken", "missing"):
    (out / name / "kizz").mkdir(parents=True)
    (out / name / "LockScreen.qml").write_text("import QtQuick\nItem {\n" + ms.LOADER + "}\n", encoding="utf-8")
    (out / name / "LockScreenUi.qml").write_text('import QtQuick\nItem { property string which: "KDE\'s" }\n', encoding="utf-8")
    if name != "missing":
        (out / name / "kizz/LockScreenUi.qml").write_text('import QtQuick\nItem { property string which: "ours"; Part {} }\n', encoding="utf-8")
        mistake = "this is a mistake {\n" if name == "broken" else ""
        (out / name / "kizz/Part.qml").write_text("import QtQuick\nItem {}\n" + mistake, encoding="utf-8")
