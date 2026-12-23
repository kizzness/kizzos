#!/usr/bin/env bash
# Runs kizzos-steam-hud with a pretend flatpak. With "real" it asks Flathub if the add-on for today's Steam exists
set -euo pipefail
script=${KIZZ_STEAM_HUD:-$(dirname "$0")/../../system_files/usr/libexec/kizzos-steam-hud}
hud=org.freedesktop.Platform.VulkanLayer.MangoHud

if [ "${1:-}" = real ]; then
  flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
  version=$(flatpak remote-info --system --show-metadata flathub com.valvesoftware.Steam | sed -n 's|^runtime=org\.freedesktop\.Platform/[^/]*/\([0-9][0-9.]*\)$|\1|p' | head -1)
  echo "Steam's runtime: ${version:?not found}"
  flatpak remote-info --system "flathub" "$hud//$version" >/dev/null
  echo "ok   the add-on for it is on Flathub"
  exit
fi

t=$(mktemp -d); trap 'rm -r "$t"' EXIT
mkdir "$t/bin" "$t/apps"; touch "$t/calls"
cat > "$t/bin/flatpak" <<'FAKE'
#!/usr/bin/env bash
what=$1; name=${*: -1}; name=${name//\/\//_}
case $what in
  info) [ -e "$FAKE/apps/$name" ] || { echo "not installed" >&2; exit 1; }; cat "$FAKE/apps/$name" ;;
  install) echo "$*" >> "$FAKE/calls"; [ ! -e "$FAKE/offline" ] || exit 1; touch "$FAKE/apps/$name" ;;
  *) echo "unexpected: $*" >> "$FAKE/calls"; exit 9 ;;
esac
FAKE
printf '#!/usr/bin/env bash\ncat "%s/metered"\n' "$t" > "$t/bin/busctl"; echo "u 4" > "$t/metered"
chmod +x "$t/bin/"*
export FAKE=$t PATH="$t/bin:$PATH"
steam() { printf '[Application]\nname=com.valvesoftware.Steam\nruntime=org.freedesktop.Platform/x86_64/%s\nsdk=org.freedesktop.Sdk/x86_64/1.0\n' "$1" > "$t/apps/com.valvesoftware.Steam"; }
# check WHAT EXPECTED-EXIT-CODE EXPECTED-NUMBER-OF-INSTALLS
check() {
  local code=0 calls; bash "$script" >/dev/null 2>&1 || code=$?
  calls=$(cat "$t/calls" 2>/dev/null | wc -l)
  if [ "$code" = "$2" ] && [ "$((calls))" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: exit $code, $calls installs"; exit 1; fi
}
check "no Steam: nothing happens" 0 0
steam 26.08; touch "$t/offline"
check "no internet: fails, so systemd tries again" 1 1
rm "$t/offline"; echo "u 3" > "$t/metered"
check "a phone hotspot: waits" 75 1
: > "$t/metered"
check "Steam: the add-on is installed" 0 2
grep -qx "install --system --noninteractive flathub $hud//26.08" "$t/calls"; echo "ok   in Steam's version"
check "already there: nothing happens" 0 2
steam 27.08
check "Steam moved on: the new version is added" 0 3
tail -1 "$t/calls" | grep -q "//27.08$"; echo "ok   the right one"
steam '../../evil'
check "a strange version is left alone" 0 3

# The starter apps on the first start use the same question
first=$(dirname "$script")/kizzos-first-boot
if [ ! -e /var/lib/kizzos/apps-version ]; then
  echo "u 1" > "$t/metered"; : > "$t/calls"
  code=0; bash "$first" > /dev/null 2>&1 || code=$?
  [ "$code" = 75 ] && [ ! -s "$t/calls" ] || { echo "FAIL first start on a hotspot: exit $code"; exit 1; }
  echo "ok   the first start waits on a hotspot too"
fi
echo "All tests passed"
