#!/usr/bin/env python3
"""Splits flow.svg into still, background, wave and bubble layers for the moving wallpaper."""
import pathlib, re, subprocess, sys

src = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
out = pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
defs = re.search(r"<defs>.*?</defs>", src, re.S).group(0)
back = re.search(r'<rect width="1600".*?/>', src).group(0)
paths = re.search(r'<g fill="none">\s*(.*?)\s*</g>\s*<use', src, re.S).group(1).split("\n")
assert len(paths) == 4, len(paths)


def render(name, box, w, h, inner):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{box}">{defs}{inner}</svg>'
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", str(out / name)], input=svg.encode(), check=True)


# Qt keeps every picture twice, in its own memory and for the graphics card, so what nobody sees costs double.
# The background is one soft gradient and looks the same drawn small. The waves are cut to the part that isn't empty:
# WAVES is where that starts and how high it is, of 900. main.qml has the same numbers, see tests/kizz-flow
WAVES = {"wave1.png": (155, 685), "wave2.png": (355, 345)}
render("back.png", "0 0 1600 900", 480, 270, back)
for i, (name, (top, high)) in enumerate(WAVES.items()):
    render(name, f"0 {top} 1600 {high}", 1920, high * 6 // 5, f'<g fill="none">{paths[2 * i]}{paths[2 * i + 1]}</g>')
render("bubble.png", "-52 -52 104 104", 208, 208, '<use xlink:href="#bub" href="#bub"/>')
print("wallpaper layers:", sorted(p.name for p in out.iterdir()))
