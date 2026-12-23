#!/usr/bin/env bash
# Runs inside the finished image: is each part really there, and can the real tools read it?
#   podman run --rm -v "$PWD/tests/kizz-boot:/t:ro,z" IMAGE bash /t/check_image.sh [PART...]
# Without a part, all five. A part that fell back to the stock one counts as an error here, so it gets noticed
set -euo pipefail
S=/usr/share
fail() { echo "FAILED: $*"; exit 1; }
[ $# -gt 0 ] || set -- names lock login splash startup

names() {
  grep -q '^LogoPath=/usr/share/icons/hicolor/scalable/apps/kizzos-logo.svg$' /etc/xdg/kcm-about-distrorc || fail "the About page"
  test -s $S/icons/hicolor/scalable/apps/kizzos-logo.svg || fail "the logo"
  # The base calls itself fedora-remix. Apps and drivers know from ID_LIKE that it works like Fedora
  case " $(. /usr/lib/os-release; echo "$ID ${ID_LIKE:-}") " in *" fedora "*) ;; *) fail "nothing says any more that this is like Fedora: $(grep ^ID /usr/lib/os-release)" ;; esac
}
lock() {
  test "$(XDG_CONFIG_DIRS=/etc/xdg kreadconfig6 --file kscreenlockerrc --group Greeter --group Wallpaper --group org.kde.image --group General --key Image)" \
    = file:///usr/share/wallpapers/KizzFlow/ || fail "the lock screen's picture"
}
login() {
  rpm -q plasma-login-manager
  test -d /usr/lib/plasmalogin || fail "the login screen's folder has moved"
  grep -q '^Image=file:///usr/share/wallpapers/KizzFlow/$' /usr/lib/plasmalogin/plasmalogin.conf.d/50-kizzos.conf || fail "the login screen's picture"
  if [ -e /etc/plasmalogin.conf ]; then echo "note: /etc/plasmalogin.conf exists and wins over ours"; fi
}
splash() {
  for look in desktop bare current gummy glass aqua goo; do
    c=$S/plasma/look-and-feel/org.kizzos.$look/contents
    for f in splash/Splash.qml splash/images/logo.png splash/images/ring.png previews/splash.png; do test -s "$c/$f" || fail "$look has no $f"; done
    grep -A1 '^\[ksplashrc\]\[KSplash\]$' "$c/defaults" | grep -qx "Theme=org.kizzos.$look" || fail "$look doesn't use its loading screen"
  done
}
startup() {
  image=$(ls /usr/lib/modules/*/initramfs.img)
  test "$(stat -c '%a %u:%g' "$image")" = "600 0:0" || fail "the startup image's owner or permissions"
  # dracut's own reader still has to find everything Fedora's screen needs. It stops before our part. Written to a file, so grep can't cut lsinitrd short
  list=$(mktemp)
  lsinitrd "$image" > "$list" 2>&1 || echo "note: lsinitrd ended with an error, looking at what it listed"
  grep -q 'themes/bgrt/bgrt.plymouth' "$list" || fail "Fedora's startup screen is gone, so there is nothing to fall back to"
  grep -q '^Theme=kizz$' /etc/plymouth/plymouthd.conf || fail "the setting"
  grep -q '^Theme=bgrt$' $S/plymouth/plymouthd.defaults || fail "Plymouth's fallback isn't bgrt any more"
  for f in kizz.plymouth watermark.png entry.png bullet.png lock.png throbber-0001.png throbber-0060.png; do test -s "$S/plymouth/themes/kizz/$f" || fail "$f"; done
  ls -l "$image"; du -sh $S/plymouth/themes/kizz
}
# Several parts: look at all of them, so one run shows everything that is wrong
if [ $# -gt 1 ]; then
  bad=0
  for part; do bash "$0" "$part" || bad=1; done
  exit $bad
fi
"$1"; echo "$1: ours"
