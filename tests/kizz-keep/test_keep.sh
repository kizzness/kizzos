#!/usr/bin/env bash
# Runs kizzos-keep-looks on pretend folders
set -u
here=$(cd "$(dirname "$0")" && pwd)
root="$here/../system_files"; [ -d "$root" ] || root="$here/../../system_files"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export KIZZ_FROM="$tmp/share" KIZZ_TO="$tmp/kept"
bad=0
put() { mkdir -p "$(dirname "$tmp/$1")"; echo "$2" > "$tmp/$1"; }
go() { bash "$root/usr/libexec/kizzos-keep-looks"; }
check() { if [ "$2" = "$3" ]; then echo "ok: $1"; else echo "FAILED: $1: got '$2'"; bad=1; fi; }
kept() { (cd "$KIZZ_TO" && find . -type f | sort | paste -sd' '); }

put share/aurorae/themes/KizzAqua/decoration.svg 1
put share/aurorae/themes/Other/decoration.svg 1
put share/color-schemes/KizzAqua.colors 1
put share/icons/KizzAqua/a.svg 1
put share/plasma/plasmoids/org.kizzos.taskbarpop/metadata.json 1
put share/plasma/look-and-feel/org.kde.breeze.desktop/metadata.json 1
all="./aurorae/themes/KizzAqua/decoration.svg ./color-schemes/KizzAqua.colors ./icons/KizzAqua/a.svg ./plasma/plasmoids/org.kizzos.taskbarpop/metadata.json"
go; check "works" "$?" 0
check "all of ours and nothing else" "$(kept)" "$all"
touch -d 2001-01-01 "$KIZZ_TO/color-schemes/KizzAqua.colors"; go
check "nothing is copied again" "$(date -r "$KIZZ_TO/color-schemes/KizzAqua.colors" +%Y)" 2001
put share/aurorae/themes/KizzAqua/decoration.svg 2
put kept/aurorae/themes/KizzAqua/old.svg 1
put kept/aurorae/themes/.kizz-part/half.svg 1
put kept/aurorae/themes/Mine/decoration.svg mine
go
check "a new version replaces the old copy completely" "$(cat "$KIZZ_TO/aurorae/themes/KizzAqua/"*)" 2
check "other files stay" "$(cat "$KIZZ_TO/aurorae/themes/Mine/decoration.svg")" mine
check "nothing half done is left" "$(find "$KIZZ_TO" -name .kizz-part)" ""

# The first setup screen's rule, with pretend accounts
rule=$(sed -n "s/^ExecCondition=.* -c '\(.*\)'$/\1/p" "$root/usr/lib/systemd/system/plasma-setup.service.d/kizzos-existing-user.conf")
setup() { getent() { printf 'root:x:0:0::/:\nnobody:x:65534:65534::/:\nplasma-setup:x:958:958::/:\n%s' "$people"; }; if eval "$rule"; then echo shown; else echo skipped; fi; }
people=""; check "no account yet: the setup screen comes" "$(setup)" shown
people=$'kizz:x:1000:1000::/home/kizz:/bin/bash\n'; check "already an account: it is skipped" "$(setup)" skipped
exit $bad
