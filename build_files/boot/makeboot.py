#!/usr/bin/env python3
"""Runs while the image is built: our own screens from power button to desktop. Each part stands alone.

makeboot.py PART [ROOT]

names     About page and the logo files that still show Fedora's logo
lock      lock screen wallpaper
login     login screen wallpaper
splash    the screen between login and desktop, for all looks
startup   the startup screen

A part prepares and checks everything first and only then puts it in place. If it stops with an error, the system keeps
what Fedora or KDE ship for it. The logo is the Start button's, the name comes from os-release: change them there.
"""
import math
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import initrd  # noqa: E402

# look: (its Start button's icon theme, its color scheme, does it glow)
LOOKS = {
    "desktop": ("Kizz", "KizzMix", True),
    "bare": ("Kizz", "KizzBare", False),
    "current": ("Kizz", "KizzCurrent", True),
    "gummy": ("KizzGummy", "KizzGummy", True),
    "glass": ("KizzGlass", "KizzGlass", True),
    "aqua": ("KizzAqua", "KizzAqua", True),
    "goo": ("KizzGoo", "KizzGoo", True),
}
SIZE = 512     # the whole drawing with its glow, in pixels of the startup screen
DISC = 132     # the logo's disc in it
RING = 94      # radius of the ring
FIELD = 104    # height of the password box with the lines above and below it
FRAMES = 60    # for one round. Plymouth takes 2 seconds for them, at 30 pictures a second
WALL = "wallpapers/KizzFlow/contents/images"


class Stop(Exception):
    """This part can't be done. Nothing was changed."""


# Drawing

def draw(svg, out, w, h):
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", str(out)], input=svg.encode(), check=True)
    if png_size(out) != (w, h):
        raise Stop(f"{out.name} didn't come out as a picture of {w} x {h}")


def png_size(path):
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n" or len(head) < 24:
        raise Stop(f"{path} isn't a PNG picture")
    return struct.unpack(">II", head[16:24])


def logo(share, theme):
    """The Start button's own drawing."""
    path = share / f"icons/{theme}/apps/scalable/kizz-start.svg"
    if not path.is_file():
        raise Stop(f"{path} isn't there. Run this after the icons are made")
    svg = path.read_text(encoding="utf-8")
    if 'viewBox="0 0 64 64"' not in svg:
        raise Stop("The Start button isn't 64 x 64 any more, so its place in the drawing has to be adapted")
    return re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", svg, flags=re.S)


def accent(share, scheme):
    """The color of selected things in this look."""
    path = share / f"color-schemes/{scheme}.colors"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    found = re.search(r"^\[Colors:Selection\]\n(?:(?!\[).*\n)*?BackgroundNormal=(\d+),(\d+),(\d+)$", text, re.M)
    if not found:
        raise Stop(f"{scheme} has no color for selected things")
    return tuple(int(x) for x in found.groups())


def mix(a, b, part):
    return tuple(round(x + (y - x) * part) for x, y in zip(a, b))


def hexa(c):
    return "%02x%02x%02x" % c


def backdrop(color):
    """Nearly black, with a hint of the look's color."""
    return hexa(mix((12, 11, 13), color, .05))


def picture(inner, defs="", w=SIZE, h=SIZE):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}">'
            f"<defs>{defs}</defs>{inner}</svg>")


def word(root):
    """The system's name as in the logo: the capitals at its end are bold."""
    found = re.search(r'^NAME="?(\w+?)([A-Z]*)"?$', (root / "usr/lib/os-release").read_text(encoding="utf-8"), re.M)
    if not found:
        raise Stop("the system has no name of its own yet. Run this after the name step")
    return found.groups()


def still(art, color, glow=True, name=("", "")):
    """Everything that doesn't move: the glow, the logo, the ring's track and the name."""
    c, shine = SIZE / 2, hexa(mix(color, (255, 255, 255), .12))
    stops = "".join(f'<stop offset="{k / 10:g}" stop-color="#{shine}" stop-opacity="{.42 * (1 - k / 10) ** 2:.3f}"/>' for k in range(11))
    defs = (f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{c:g}" cy="{c:g}" r="{c:g}">{stops}</radialGradient>'
            '<radialGradient id="shine"><stop offset="0" stop-color="#fff" stop-opacity=".42"/>'
            '<stop offset=".5" stop-color="#fff" stop-opacity=".14"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>')
    scale = DISC / 59  # the disc is 59 of the icon's 64 wide
    out = f'<circle cx="{c:g}" cy="{c:g}" r="{c:g}" fill="url(#glow)"/>' if glow else ""
    out += f'<circle cx="{c:g}" cy="{c:g}" r="{RING}" fill="none" stroke="#fff" stroke-opacity=".09" stroke-width="3"/>'
    out += f'<g transform="translate({c - 32 * scale:g} {c - 32 * scale:g}) scale({scale:g})">{art}</g>'
    if glow:  # satin, like the rest: a soft shine near the top, without an edge
        out += f'<ellipse cx="{c:g}" cy="{c - DISC * .3:g}" rx="{DISC * .36:g}" ry="{DISC * .19:g}" fill="url(#shine)"/>'
    if any(name):
        out += (f'<text x="{c:g}" y="{c + RING + 78:g}" text-anchor="middle" font-family="Noto Sans" font-size="38" font-weight="300" '
                f'letter-spacing="1" fill="#fff">{name[0]}<tspan font-weight="700">{name[1]}</tspan></text>')
    return out, defs


def ring(color, turn=0, box=SIZE):
    """A light with a long tail. Many see-through arcs with the same end, each a bit longer than the one before."""
    c, tone, parts = box / 2, hexa(mix(color, (255, 255, 255), .72)), 72
    end = (c, c - RING)
    out = []
    for k in range(1, parts + 1):
        angle = math.radians(-275 * k / parts)
        x, y = c + RING * math.sin(angle), c - RING * math.cos(angle)
        out.append(f'<path d="M{x:.2f} {y:.2f}A{RING} {RING} 0 {int(angle < -math.pi)} 1 {end[0]:g} {end[1]:g}" stroke-opacity=".045"/>')
    return (f'<g transform="rotate({turn:g} {c:g} {c:g})" fill="none" stroke="#{tone}" stroke-width="3.4" stroke-linecap="round">'
            + "".join(out) + "</g>")


def field():
    """Where a password for an encrypted drive is typed. Plymouth can't write these lines itself: it only shows the question
    of the system, and says nothing after a wrong password. The box stays in the middle, that's where the dots go"""
    c = FIELD / 2
    line = '<text x="150" y="{}" text-anchor="middle" font-family="Noto Sans" font-size="{}" fill="#fff" {}>{}</text>'
    return picture(line.format(c - 31, 17, 'font-weight="700"', "Drive password")
                   + f'<rect x="1" y="{c - 19:g}" width="298" height="38" rx="19" fill="#211a1d" stroke="#fff" stroke-opacity=".28" stroke-width="1.5"/>'
                   + line.format(c + 38, 12.5, 'fill-opacity=".8"', "Box went empty? Wrong password, try again."), w=300, h=FIELD)


PADLOCK = picture('<g fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
                  '<rect x="8" y="17" width="18" height="14" rx="3.5"/><path d="M12 17v-4a5 5 0 0 1 10 0v4"/></g>', w=40, h=40)
DOT = picture('<circle cx="5" cy="5" r="4" fill="#fff"/>', w=10, h=10)


# Putting things in place

def install(source, target):
    """Whole or not at all, and never through a link: Fedora's logo files share their content with each other."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(".kizz-" + target.name)
    try:
        if isinstance(source, bytes):
            part.write_bytes(source)
        else:
            shutil.copyfile(source, part)
        os.chmod(part, 0o644)
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)


def install_tree(source, target):
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        install(path, target / path.relative_to(source))


def wallpaper(root):
    folder = root / "usr/share" / WALL
    for name in ("1920x1080.png", "2560x1440.png"):
        if not (folder / name).is_file() or min(png_size(folder / name)) < 1000:
            raise Stop(f"the wallpaper {name} isn't there. Run this after the wallpapers are made")
    return "file:///usr/share/wallpapers/KizzFlow/"


def new_config(path, text):
    if path.exists() and path.read_text(encoding="utf-8") != text:
        raise Stop(f"{path} already has other settings in it")
    install(text.encode(), path)


# The parts

def names(root, work):
    share = root / "usr/share"
    release = dict(re.findall(r'^(\w+)="?(.*?)"?$', (root / "usr/lib/os-release").read_text(encoding="utf-8"), re.M))
    name, full = release.get("NAME", ""), release.get("PRETTY_NAME", "")
    version = full[len(name):].strip()
    if not name or "Fedora" in full or not full.startswith(name) or not version:
        raise Stop("the system has no name and version of its own yet. Run this after the name step")
    art = picture(logo(share, "Kizz"), w=64, h=64)
    (work / "logo.svg").write_text(art, encoding="utf-8", newline="\n")
    jobs = [(work / "logo.svg", share / "icons/hicolor/scalable/apps/kizzos-logo.svg")]
    # Fedora's own pictures get our drawing in exactly the size they had. What isn't there isn't made
    old = [p for p in (share / "pixmaps").glob("*") if re.fullmatch(r"(fedora-logo(-small|-sprite)?|fedora_whitelogo|fedora-gdm-logo|system-logo-white)\.(png|svg)", p.name)]
    for folder in ("apps", "places"):
        old += [p for p in (share / "icons/hicolor").glob(f"*/{folder}/*") if re.fullmatch(r"(fedora-logo-icon|start-here)\.(png|svg)", p.name)]
    for number, path in enumerate(sorted(old)):
        if path.is_symlink() or not path.is_file():
            continue
        if path.suffix == ".svg":
            jobs.append((work / "logo.svg", path))
        else:
            draw(art, work / f"{number}.png", *png_size(path))
            jobs.append((work / f"{number}.png", path))
    about = ("[General]\nLogoPath=/usr/share/icons/hicolor/scalable/apps/kizzos-logo.svg\n"
             f"Name={name}\nVersion={version}\nVariant=KDE Plasma\nWebsite=https://github.com/kizzness/kizzos\n")
    for source, target in jobs:
        install(source, target)
    install(about.encode(), root / "etc/xdg/kcm-about-distrorc")
    return f"{name} {version}, {len(jobs) - 1} of Fedora's logo files replaced"


def lock(root, work):
    url = wallpaper(root)
    new_config(root / "etc/xdg/kscreenlockerrc",
               f"[Greeter]\nWallpaperPlugin=org.kde.image\n\n[Greeter][Wallpaper][org.kde.image][General]\nImage={url}\nPreviewImage={url}\n")
    return "our wallpaper"


def login(root, work):
    url = wallpaper(root)
    folder = root / "usr/lib/plasmalogin"
    if not folder.is_dir():
        raise Stop("plasma-login-manager keeps its settings somewhere else now")
    # Read after Fedora's defaults.conf and before /etc/plasmalogin.conf, where Settings saves the user's own choice
    new_config(folder / "plasmalogin.conf.d/50-kizzos.conf",
               f"[Greeter]\nWallpaperPluginId=org.kde.image\n\n[Greeter][Wallpaper][org.kde.image][General]\nImage={url}\nPreviewImage={url}\n")
    return "our wallpaper"


def splash(root, work):
    share, jobs = root / "usr/share", []
    source = (HERE / "Splash.qml").read_text(encoding="utf-8")
    for look, (icons, scheme, glow) in LOOKS.items():
        package = share / f"plasma/look-and-feel/org.kizzos.{look}"
        defaults = package / "contents/defaults"
        if not defaults.is_file():
            raise Stop(f"the look {look} isn't there")
        color = accent(share, scheme)
        back = backdrop(color)
        here = work / look
        qml, changed = re.subn(r'color: "#[0-9a-f]{6}" // this look\'s', f'color: "#{back}"', source)
        if changed != 1:
            raise Stop("Splash.qml has lost the place for the background color")
        (here / "splash").mkdir(parents=True)
        (here / "splash/Splash.qml").write_text(qml, encoding="utf-8", newline="\n")
        inner, defs = still(logo(share, icons), color, glow, word(root))
        # Twice the size, for sharp screens. Smaller ones scale it down
        draw(picture(inner, defs), here / "splash/images/logo.png", 2 * SIZE, 2 * SIZE)
        draw(picture(ring(color)), here / "splash/images/ring.png", 2 * SIZE, 2 * SIZE)
        whole = (f'<rect width="1600" height="900" fill="#{back}"/><g transform="translate(544 194)">{inner}{ring(color, 40)}</g>')
        draw(picture(whole, defs, 1600, 900), here / "previews/splash.png", 600, 338)

        text = defaults.read_text(encoding="utf-8")
        ident = f"org.kizzos.{look}"
        if "[ksplashrc][KSplash]" in text:
            text, changed = re.subn(r"(\[ksplashrc\]\[KSplash\]\nTheme=).*", rf"\g<1>{ident}", text)
            if changed != 1:
                raise Stop(f"the look {look} sets its loading screen in a new way")
        else:
            text = text.rstrip("\n") + f"\n\n[ksplashrc][KSplash]\nTheme={ident}\n"
        jobs.append((here, package / "contents", text, defaults))
    for here, contents, text, defaults in jobs:
        install_tree(here, contents)
        install(text.encode(), defaults)
    return f"{len(jobs)} looks"


def startup(root, work):
    share = root / "usr/share"
    theme, spinner = work / "theme", share / "plymouth/themes/spinner"
    images = list(root.glob("usr/lib/modules/*/initramfs.img"))
    if len(images) != 1:
        raise Stop(f"there are {len(images)} startup images instead of 1")
    color = accent(share, "KizzMix")
    text = (HERE / "kizz.plymouth").read_text(encoding="utf-8").replace("0xBACK", "0x" + backdrop(color))
    theme.mkdir()
    (theme / "kizz.plymouth").write_text(text, encoding="utf-8", newline="\n")
    inner, defs = still(logo(share, "Kizz"), color, name=word(root))
    draw(picture(inner, defs), theme / "watermark.png", SIZE, SIZE)
    small = 2 * RING + 12
    for i in range(FRAMES):
        draw(picture(ring(color, 360 * i / FRAMES, small), w=small, h=small), theme / f"throbber-{i + 1:04}.png", small, small)
    draw(field(), theme / "entry.png", 300, FIELD)
    draw(PADLOCK, theme / "lock.png", 40, 40)
    draw(DOT, theme / "bullet.png", 10, 10)
    # Small signs next to the password field: Caps Lock, and which keyboard layout is used
    for name in ("capslock.png", "keyboard.png", "keymap-render.png"):
        if (spinner / name).is_file():
            shutil.copyfile(spinner / name, theme / name)

    conf = root / "etc/plymouth/plymouthd.conf"
    lines = conf.read_text(encoding="utf-8").splitlines() if conf.is_file() else []
    lines = [x for x in lines if not re.match(r"\s*Theme(Dir)?\s*=", x)]
    if "[Daemon]" not in lines:
        lines.append("[Daemon]")
    lines.insert(lines.index("[Daemon]") + 1, "Theme=kizz")
    setting = ("\n".join(lines) + "\n").encode()

    files = {initrd.THEME + p.name: p.read_bytes() for p in theme.iterdir()}
    files[initrd.CONF] = setting
    old, ours = initrd.add(images[0], files)
    # The same theme for shutting down, which doesn't use the startup image
    install_tree(theme, share / "plymouth/themes/kizz")
    install(setting, conf)
    return f"added {ours / 1024:.0f} KB behind the {old / 1048576:.0f} MB startup image"


PARTS = dict(names=names, lock=lock, login=login, splash=splash, startup=startup)


def main(argv):
    if not 1 <= len(argv) <= 2 or argv[0] not in PARTS:
        sys.exit(__doc__)
    root = pathlib.Path(argv[1] if len(argv) > 1 else "/")
    try:
        with tempfile.TemporaryDirectory() as work:
            print(f"{argv[0]}: {PARTS[argv[0]](root, pathlib.Path(work))}")
    except (Stop, initrd.Refused, OSError, ValueError, subprocess.SubprocessError) as problem:
        print(f"{argv[0]}: not done, the system keeps the stock one. {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
