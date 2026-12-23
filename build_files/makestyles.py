#!/usr/bin/env python3
"""Runs while the image is built: turns the drawn scenes into pictures and gives the light looks their icons.

makestyles.py [SHARE_FOLDER]     needs rsvg-convert, and the Kizz icon theme already in place
"""
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
NAMES = dict(bare="KizzBare", current="KizzCurrent", gummy="KizzGummy", glass="KizzGlass", aqua="KizzAqua", goo="KizzGoo")
# Colors of the icon disc from top to bottom, then of the red Start disc
ICONS = {
    "Gummy": (("#8f6fd6", "#6a4bb5", "#4d3392"), ("#e8559f", "#c41f75", "#96145a")),
    "Glass": (("#7d5059", "#4a1f27", "#2e0d13"), ("#ee6b77", "#d02031", "#a81525")),
    "Aqua": (("#5cb6ea", "#0f74b8", "#08568c"), ("#4fd05c", "#1f8a2e", "#146320")),
    "Goo": (("#e872bb", "#b8308a", "#841c66"), ("#b98af5", "#7d3fd0", "#5a259f")),
}
DARK = (("#6d5a60", "#3a2d31", "#281e21"), ("#ee6b77", "#d02031", "#a81525"))


def groups(svg, name):
    """Top-level groups with this class. The scenes never put a group inside them."""
    return re.findall(rf'<g class="{name}[^"]*">.*?</g>\n?', svg, re.S)


def draw(svg, out, w, h):
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", str(out)], input=svg.encode(), check=True)
    if out.stat().st_size < 100:
        raise SystemExit(f"{out} is empty")


def part(svg, box, inner):
    defs = re.search(r"<defs>.*?</defs>", svg, re.S)[0]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{defs}{inner}</svg>'


def pictures(share):
    layers = share / "plasma/wallpapers/org.kizzos.scene/contents/images"
    for key, name in NAMES.items():
        svg = (HERE / f"scenes/{key}.svg").read_text(encoding="utf-8")
        draw(svg, share / f"wallpapers/{name}/contents/images/1920x1080.png", 1920, 1080)
        over = (HERE / f"previews/{key}.svg").read_text(encoding="utf-8")
        look = share / f"plasma/look-and-feel/org.kizzos.{key}/contents/previews"
        preview(svg, over, look)
        if key != "bare":
            still = svg
            for moving in groups(svg, "bob") + groups(svg, "swim"):
                still = still.replace(moving, "")
            draw(still, layers / f"{key}.png", 1920, 1080)
    aqua = (HERE / "scenes/aqua.svg").read_text(encoding="utf-8")
    goo = (HERE / "scenes/goo.svg").read_text(encoding="utf-8")
    draw(part(aqua, "469.7 289.7 180.6 180.6", groups(aqua, "bob")[0]), layers / "bubble.png", 256, 256)
    draw(part(goo, "500 320 340 170", groups(goo, "swim")[0]), layers / "fish.png", 440, 220)
    preview((HERE / "flow.svg").read_text(encoding="utf-8"), (HERE / "previews/mix.svg").read_text(encoding="utf-8"),
            share / "plasma/look-and-feel/org.kizzos.desktop/contents/previews")


def stack(back, front):
    """Two drawings on top of each other. Names are changed so they can't mix up each other's colors."""
    out = []
    for tag, svg in (("a", back), ("b", front)):
        svg = re.sub(r'\bid="([\w-]+)"', rf'id="{tag}\1"', svg)
        svg = re.sub(r"url\(#([\w-]+)\)", rf"url(#{tag}\1)", svg)
        svg = re.sub(r'href="#([\w-]+)"', rf'href="#{tag}\1"', svg)
        out.append(re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", svg, flags=re.S))
    return ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1600 900">'
            + "".join(out) + "</svg>")


def preview(back, front, folder):
    svg = stack(back, front)
    draw(svg, folder / "preview.png", 600, 338)
    draw(svg, folder / "fullscreenpreview.png", 1920, 1080)


def icons(share):
    source = share / "icons/Kizz"
    for name, colors in ICONS.items():
        target, changed = share / f"icons/Kizz{name}", 0
        for file in source.rglob("*.svg"):
            svg = file.read_text(encoding="utf-8")
            for old, new in zip(DARK, colors):
                for a, b in zip(old, new):
                    changed += svg.count(f'stop-color="{a}"')
                    svg = svg.replace(f'stop-color="{a}"', f'stop-color="{b}"')
            out = target / file.relative_to(source)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(svg, encoding="utf-8", newline="\n")
        if not changed:
            raise SystemExit("The Kizz icons changed, so makestyles.py can't recolor them any more")
        index = (source / "index.theme").read_text(encoding="utf-8")
        new = index.replace("Name=Kizz\n", f"Name=Kizz {name}\n").replace(
            "Inherits=breeze-dark,breeze,hicolor", "Inherits=breeze,hicolor").replace("FollowsColorScheme=false", "FollowsColorScheme=true")
        if new.count("Inherits=breeze,hicolor") != 1 or "FollowsColorScheme=true" not in new:
            raise SystemExit("The Kizz icon theme changed, so makestyles.py can't adapt it any more")
        (target / "index.theme").write_text(new, encoding="utf-8", newline="\n")
        print(f"Kizz{name}: {sum(1 for _ in target.rglob('*.svg'))} icons")


def main():
    share = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/share")
    if "--icons-only" not in sys.argv:
        pictures(share)
    icons(share)


if __name__ == "__main__":
    main()
