#!/usr/bin/env python3
"""Draws the startup and loading screens with a browser, to look at them on a PC without the build tools.

preview.py REPOSITORY OUT.png [BROWSER]      REPOSITORY is the kizzos folder with the icons and colors
"""
import pathlib
import re
import subprocess
import sys
import tempfile

BOOT = next(p / "build_files/boot" for p in pathlib.Path(__file__).resolve().parents if (p / "build_files/boot").is_dir())
sys.path.insert(0, str(BOOT))
sys.dont_write_bytecode = True
import makeboot as mb  # noqa: E402

repo, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).resolve()
browser = sys.argv[3] if len(sys.argv) > 3 else r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
share = repo / "system_files/usr/share"
sys.path.insert(0, str(repo / "build_files"))
import makestyles  # noqa: E402

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    tmp = pathlib.Path(tmp)
    subprocess.run([sys.executable, "-B", str(repo / "build_files/makeicons.py"), str(tmp / "icons/Kizz")], check=True)
    makestyles.icons.__globals__["print"] = lambda *a: None
    (tmp / "icons/Kizz/index.theme").exists() or (tmp / "icons/Kizz/index.theme").write_bytes((share / "icons/Kizz/index.theme").read_bytes())
    makestyles.icons(tmp)

    def screen(look, w, h, scale=1.0, turn=40, extra=""):
        icons, scheme, glow = mb.LOOKS[look]
        color = mb.accent(share, scheme)
        inner, defs = mb.still(mb.logo(tmp, icons), color, glow)
        # Several drawings on one page: their gradients must not get each other's names
        art = re.sub(r'(id="|url\(#)', rf"\g<1>{look}{w}", inner + mb.ring(color, turn))
        defs = re.sub(r'id="', f'id="{look}{w}', defs)
        s, x = 512 * scale, (w - 512 * scale) / 2
        return (f'<svg width="{w}" height="{h}" style="background:#{mb.backdrop(color)}"><defs>{defs}</defs>'
                f'<g transform="translate({x} {(h - s) / 2}) scale({scale})">{art}</g>{extra}</svg>')

    ask = "".join(f'<g transform="translate({x} {y})">{re.sub("^<svg[^>]*>|</svg>$", "", art)}</g>'
                  for x, y, art in ((513, 582, mb.PADLOCK), (553, 582, mb.field()), *((565 + i * 14, 597, mb.DOT) for i in range(6))))
    body = screen("desktop", 1366, 768) + screen("current", 1366, 768, turn=200, extra=ask)
    body += "".join(screen(k, 680, 383, .62, 40 + 30 * i) for i, k in enumerate(mb.LOOKS))
    page = tmp / "page.html"
    page.write_text(f'<body style="margin:0;background:#777;width:2740px;font-size:0">{body}', encoding="utf-8")
    subprocess.run([browser, "--headless", "--disable-gpu", f"--user-data-dir={tmp / 'profile'}", "--window-size=2740,1540",
                    f"--screenshot={out}", page.as_uri()], check=True, stderr=subprocess.DEVNULL, timeout=90)
print(out)
