#!/usr/bin/env bash
# Checks when the daily update waits, with pretend programs. Needs no admin rights
set -euo pipefail
tool=$(cd "$(dirname "$0")/../.." && pwd)/system_files/usr/libexec/kizzos-update-when
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/proc/12" "$tmp/proc/13"
printf '#!/usr/bin/env bash\nexit $(cat "%s/offline")\n' "$tmp" > "$tmp/bin/nm-online"
printf '#!/usr/bin/env bash\ncat "%s/metered"\n' "$tmp" > "$tmp/bin/busctl"
printf '#!/usr/bin/env bash\necho "$*" >> "%s/log"\n' "$tmp" > "$tmp/bin/systemctl"
chmod +x "$tmp/bin/"*
printf '/usr/bin/plasmashell\0' > "$tmp/proc/12/cmdline"
reset() { echo 0 > "$tmp/offline"; echo "u 4" > "$tmp/metered"; printf 'x\0y\0' > "$tmp/proc/13/cmdline"; rm -f "$tmp/log" "$tmp/paused"; }
# wanted exit code, "starts" or "waits" or "nothing", words in the note
is() {
  code=0; PATH="$tmp/bin:$PATH" KIZZ_NOTE="$tmp/note" KIZZ_PROC="$tmp/proc" KIZZ_PAUSED="$tmp/paused" bash "$tool" > /dev/null || code=$?
  [ "$code" = "$1" ] || { echo "$4: ended with $code"; exit 1; }
  if [ "$2" = starts ]; then [ "$(cat "$tmp/log")" = "start kizzos-update.service" ]; else [ ! -e "$tmp/log" ]; fi || { echo "$4: wrong start"; exit 1; }
  if [ "$2" = waits ]; then grep -q "$3" "$tmp/note"; else [ ! -e "$tmp/note" ]; fi || { echo "$4: wrong note"; exit 1; }
}
reset; is 0 starts "" "a normal day"
reset; echo 1 > "$tmp/offline"; is 75 waits internet offline
reset; is 0 starts "" "online again, and the old note goes"
reset; echo "u 1" > "$tmp/metered"; is 75 waits hotspot metered
reset; echo "u 3" > "$tmp/metered"; is 75 waits hotspot "probably metered"
reset; echo "u 2" > "$tmp/metered"; is 0 starts "" "not metered"
reset; : > "$tmp/metered"; is 0 starts "" "no answer"
reset; printf '/home/k/.local/share/Steam/steamapps/common/Game/game.exe\0-x\0' > "$tmp/proc/13/cmdline"; is 75 waits "game" "a Steam game"
reset; printf 'bwrap\0org.vinegarhq.Sober\0' > "$tmp/proc/13/cmdline"; is 75 waits "game" Roblox
reset; printf 'C:\\RobloxStudioBeta.exe\0' > "$tmp/proc/13/cmdline"; is 0 starts "" "Roblox Studio"
reset; echo 1 > "$tmp/offline"; touch "$tmp/paused"; is 0 nothing "" paused
echo "update-when: all checks passed"
