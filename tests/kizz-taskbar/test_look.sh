#!/usr/bin/env bash
# Runs kizzos-look with pretend KDE commands that only note what they were asked to do
set -u
here=$(cd "$(dirname "$0")" && pwd)
root="$here/../system_files"; [ -d "$root" ] || root="$here/../../system_files"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/bin"
export PATH="$tmp/bin:$PATH" XDG_CONFIG_HOME="$tmp/config" KIZZ_SCRIPTS="$root/usr/share/kizzos" LOG="$tmp/log"
bad=0

fake() { printf '#!/usr/bin/env bash\n%s\n' "$2" > "$tmp/bin/$1"; chmod +x "$tmp/bin/$1"; }
fake sleep ':'
fake qdbus-qt6 '[ $# -gt 1 ] || exit 0
grep -q "notes the" <<< "$4" && echo keep-pins >> "$LOG"
grep -q "up to date" <<< "$4" && echo update >> "$LOG"
exit "${PLASMA_FAILS:-0}"'
fake plasma-apply-lookandfeel 'echo "look $*" >> "$LOG"'
fake plasma-apply-desktoptheme 'echo "theme $*" >> "$LOG"'
fake kreadconfig6 'echo "${THEME_NOW:-}"'

# try NAME VERSION-BEFORE WANTED-LOG WANTED-VERSION [arguments]
try() {
  rm -rf "$XDG_CONFIG_HOME"; mkdir "$XDG_CONFIG_HOME"; : > "$LOG"
  [ -n "$2" ] && echo "$2" > "$XDG_CONFIG_HOME/kizzos-look-version"
  bash "$root/usr/libexec/kizzos-look" "${@:5}" > /dev/null
  got=$(paste -sd, "$LOG"); now=$(cat "$XDG_CONFIG_HOME/kizzos-look-version" 2>/dev/null)
  if [ "$got" = "$3" ] && [ "$now" = "$4" ]; then echo "ok: $1"
  else echo "FAILED: $1: got '$got' and version '$now'"; bad=1; fi
}

try "first login keeps pins, then sets the look" "" "keep-pins,look -a org.kizzos.desktop --resetLayout" 3
try "version 2 is updated without a new layout" 2 "theme kizz-mix,update" 3
THEME_NOW=oxygen try "a theme the user chose stays" 2 "update" 3
try "nothing to do the next time" 3 "" 3
PLASMA_FAILS=1 try "no reset when the pins can't be read, tried again next time" "" "keep-pins" ""
PLASMA_FAILS=1 try "a failed update is tried again" 2 "theme kizz-mix,update" 2
try "switching to another look" 3 "keep-pins,look -a org.kizzos.bare --resetLayout" 3 org.kizzos.bare
exit $bad
