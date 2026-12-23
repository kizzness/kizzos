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
start_script() { # what taskbar-start.js would print
  case "$1" in
    *"var step = "?bring?,*) echo bring >> "$LOG"; echo "${START_ASKED:-asked}" ;;
    *"var step = "?ask?,*) echo ask >> "$LOG"; echo "${START_ASKED:-asked}" ;;
    *"var step = "?look?,*) [ -n "${START_BROKEN:-}" ] && echo waiting || echo ready ;;
    *"var step = "?settle?,*) [ -n "${START_BROKEN:-}" ] && r=back || r=kept; echo "$r" >> "$LOG"; echo "$r" ;;
  esac
}
start_script "$4"
grep -q "notes the" <<< "$4" && echo keep-pins >> "$LOG"
grep -q "up to date" <<< "$4" && echo update >> "$LOG"
exit "${PLASMA_FAILS:-0}"'
fake plasma-apply-lookandfeel 'echo "look $*" >> "$LOG"'
fake plasma-apply-desktoptheme 'echo "theme $*" >> "$LOG"'
fake kreadconfig6 'echo "${THEME_NOW:-}"'

# Written by the last run when the Start menu failed: how often. "" when it works
failures() { local n=""; read -r _ n 2>/dev/null < "$XDG_CONFIG_HOME/kizzos-start-failed"; echo "$n"; }

# try NAME VERSIONS-BEFORE WANTED-LOG WANTED-VERSIONS [arguments]. Versions are "look" or "look/taskbar"
try() {
  [ -n "${KEEP:-}" ] || rm -rf "$XDG_CONFIG_HOME"; mkdir -p "$XDG_CONFIG_HOME"; : > "$LOG"
  [ -n "$2" ] && echo "${2%/*}" > "$XDG_CONFIG_HOME/kizzos-look-version"
  [[ $2 == */* ]] && echo "${2#*/}" > "$XDG_CONFIG_HOME/kizzos-taskbar-version"
  bash "$root/usr/libexec/kizzos-look" "${@:5}" > /dev/null 2>&1
  got=$(paste -sd, "$LOG"); now=$(cd "$XDG_CONFIG_HOME" && cat kizzos-look-version kizzos-taskbar-version 2>/dev/null | paste -sd/)
  if [ "$got" = "$3" ] && [ "$now" = "$4" ]; then echo "ok: $1"
  else echo "FAILED: $1: got '$got' and version '$now'"; bad=1; fi
}

try "first login keeps pins, then sets the look" "" "keep-pins,look -a org.kizzos.desktop --resetLayout,ask,kept" 2/4
try "version 2 is updated without a new layout" 2 "theme kizz-mix,update,bring,kept" 2/4
try "0.3 gets the new Start menu" 2/3 "theme kizz-mix,update,bring,kept" 2/4
THEME_NOW=oxygen try "a theme the user chose stays" 2 "update,bring,kept" 2/4
try "the next time only asks whether the Start menu works" 2/4 "ask,kept" 2/4
START_ASKED=none try "someone without our Start menu is left alone" 2/4 "ask" 2/4
PLASMA_FAILS=1 try "no reset when the pins can't be read, tried again next time" "" "keep-pins" ""
PLASMA_FAILS=1 try "a failed update is tried again" 2 "theme kizz-mix,update" 2
try "switching to another look" 2/4 "keep-pins,look -a org.kizzos.bare --resetLayout" 2/4 org.kizzos.bare
PLASMA_FAILS=1 try "a desktop that doesn't answer is not taken for a broken Start menu" 2/4 "ask" 2/4
[ -z "$(failures)" ] || { echo "FAILED: counted as a failure"; bad=1; }

# A Start menu that never loads: tried again at three logins, then left alone until the system changes
export START_BROKEN=1
try "a broken Start menu, first login" 2/3 "theme kizz-mix,update,bring,back" 2/4
export KEEP=1
try "second login" 2/4 "bring,back" 2/4
try "third login" 2/4 "bring,back" 2/4
[ "$(failures)" = 3 ] || { echo "FAILED: counted $(failures) failures instead of 3"; bad=1; }
START_ASKED=none try "fourth login leaves KDE's Start menu alone" 2/4 "ask" 2/4
sed -i 's/^[^ ]*/another-system/' "$XDG_CONFIG_HOME/kizzos-start-failed"
unset START_BROKEN
try "after a system update it is tried again and works" 2/4 "bring,kept" 2/4
[ -z "$(failures)" ] || { echo "FAILED: the old failures weren't forgotten"; bad=1; }
unset KEEP
# 0.2's own check, which can't be changed any more. Any other number makes it reset the desktop
grep -q '^look=2$' "$root/usr/libexec/kizzos-look" || { echo "FAILED: 0.2 would reset the desktop after going back"; bad=1; }
exit $bad
