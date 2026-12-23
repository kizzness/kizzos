#!/usr/bin/env bash
# Runs inside the finished image: are all parts there, and do Plasma's real tools switch the settings?
# There is no desktop here, so only plasmashell's side (busctl) is a stand-in.
#   podman run --rm -v "$PWD/tests/kizz-styles:/t:ro,z" IMAGE bash /t/check_image.sh
set -euo pipefail
S=/usr/share
fail() { echo "FAILED: $*"; exit 1; }

rpm -q aurorae kwin plasma-workspace
test -f /usr/lib64/qt6/plugins/org.kde.kdecoration3/org.kde.kwin.aurorae.v2.so || fail "the window frame plugin is missing"
command -v kizz-style plasma-apply-lookandfeel plasma-apply-colorscheme plasma-apply-desktoptheme plasma-apply-cursortheme kwriteconfig6 kreadconfig6 busctl
test -x /usr/libexec/plasma-changeicons || fail "plasma-changeicons is missing"
for look in bare current gummy glass aqua goo desktop; do
  test -s "$S/plasma/look-and-feel/org.kizzos.$look/contents/previews/preview.png" || fail "no preview for $look"
done
for name in Bare Current Gummy Glass Aqua Goo; do test -s "$S/wallpapers/Kizz$name/contents/images/1920x1080.png" || fail "no picture for $name"; done
for name in current gummy glass aqua goo fish bubble; do test -s "$S/plasma/wallpapers/org.kizzos.scene/contents/images/$name.png" || fail "$name.png"; done
for name in Gummy Glass Aqua Goo; do test -f "$S/icons/Kizz$name/apps/scalable/kizz-start.svg" || fail "no icons for $name"; done
theme=$(sed -n '/^\[plasmarc\]\[Theme\]/,/^\[/s/^name=//p' $S/plasma/look-and-feel/org.kizzos.desktop/contents/defaults)
test -d "$S/plasma/desktoptheme/$theme" || fail "Your mix names the Plasma theme $theme, which isn't in the image. Merge kizz-taskbar first"
grep -q '^theme=__aurorae__svg__KizzMix$' $S/plasma/look-and-feel/org.kizzos.desktop/contents/defaults || fail "the round buttons got lost in a merge"

# From here on with Plasma's real tools and an empty user folder
HOME=$(mktemp -d); export HOME
export XDG_RUNTIME_DIR=$HOME/run QT_QPA_PLATFORM=offscreen
mkdir -m 700 "$XDG_RUNTIME_DIR"; mkdir -p "$HOME/bin" "$HOME/.config/kdedefaults"
export XDG_CONFIG_DIRS="$HOME/.config/kdedefaults:/etc/xdg" PATH="$HOME/bin:$PATH"
cat > "$HOME/bin/busctl" <<'STUB'
#!/usr/bin/env python3
import json, os, pathlib, sys
note = pathlib.Path(os.environ["HOME"], "desk.json")
desk = json.loads(note.read_text()) if note.exists() else dict(id="1", plugin="org.kizzos.flow", scene="", image="", animate="true")
if "evaluateScript" in sys.argv:
    script, text = sys.argv[-1], "ok"
    if "var jobs = " in script:
        job = json.loads(script.split("var jobs = ", 1)[1].split(", all = desktops();", 1)[0]).get("1")
        if job:
            desk.update(plugin=job["plugin"], scene=job["scene"], animate=str(job["animate"]).lower())
            note.write_text(json.dumps(desk))
    else:
        text = json.dumps([desk])
    print(json.dumps(dict(type="s", data=[text])))
STUB
chmod +x "$HOME/bin/busctl"
printf '[Containments][2]\nmine=yes\n' > "$HOME/.config/plasma-org.kde.plasma.desktop-appletsrc"
cat > "$HOME/run.sh" <<'RUN'
set -euo pipefail
read_key() { kreadconfig6 --file "$1" --group "$2" --key "$3"; }
want() { got=$(read_key "$1" "$2" "$3"); [ "$got" = "$4" ] || { echo "FAILED: $1 $2 $3 is '$got', not '$4'"; exit 1; }; }
plasma-apply-lookandfeel -a org.kizzos.desktop
kwriteconfig6 --file kcminputrc --group Mouse --key cursorTheme Adwaita
for look in bare:Bare current:Current gummy:Gummy glass:Glass aqua:Aqua goo:Goo; do
  id=${look%%:*} name=${look##*:}
  kizz-style set "$id"
  want kdeglobals General ColorScheme "Kizz$name"
  want plasmarc Theme name "kizz-$id"
  want kcminputrc Mouse cursorTheme Adwaita
done
want kwinrc org.kde.kdecoration2 theme __aurorae__svg__KizzGoo
kizz-style effects light
want kwinrc org.kde.kdecoration2 theme __aurorae__svg__KizzGooLight
want kwinrc Plugins blurEnabled false
want kdeglobals KDE AnimationDurationFactor 0
kizz-style effects full
want kwinrc Plugins blurEnabled true
want kdeglobals KDE AnimationDurationFactor 0.5
kizz-style undo
want kdeglobals General ColorScheme KizzAqua
kizz-style set mix
want kwinrc org.kde.kdecoration2 theme __aurorae__svg__KizzMix
want kwinrc Plugins blurEnabled false
# Someone who used kizzOS before it had round buttons
kwriteconfig6 --file "$HOME/.config/kdedefaults/kwinrc" --group org.kde.kdecoration2 --key library org.kde.breeze
kwriteconfig6 --file "$HOME/.config/kdedefaults/kwinrc" --group org.kde.kdecoration2 --key theme Breeze
kizz-style refresh
want kwinrc org.kde.kdecoration2 theme __aurorae__svg__KizzMix
kizz-style list --json | python3 -m json.tool >/dev/null
grep -q mine=yes "$HOME/.config/plasma-org.kde.plasma.desktop-appletsrc"
RUN
dbus-run-session -- bash "$HOME/run.sh"
echo "All looks switch with the real tools"
