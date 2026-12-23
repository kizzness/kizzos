#!/usr/bin/env bash
# Tests File History on a real btrfs drive in a file. For a Linux build machine, as root. Needs btrfs-progs and Python 3.12.
# Everything happens in one new temporary folder. No account is made and nothing else on the machine is changed.
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Run this as root"; exit 2; }
for tool in btrfs mkfs.btrfs losetup python3 setpriv; do command -v "$tool" >/dev/null || { echo "$tool is missing"; exit 2; }; done

work=$(mktemp -d /tmp/kizz-history-real.XXXXXXXX)
work=$(realpath "$work")
[[ "$work" =~ /kizz-history-real\.[A-Za-z0-9]{8}$ ]] || { echo "Odd temporary folder"; exit 2; }
loop=
cleanup() {
  # Only takes the drive away and deletes its files by name. Never a recursive delete
  cd /
  for m in home all; do if mountpoint -q "${work:?}/$m"; then umount "${work:?}/$m" || true; fi; done
  if [ -n "$loop" ]; then losetup -d "$loop" || true; fi
  for f in drive.img lock state/status.json state/status.new state/off; do rm -f -- "${work:?}/$f"; done
  for d in run/1000 run state home all; do rmdir -- "${work:?}/$d" 2>/dev/null || true; done
  rmdir -- "${work:?}" || echo "Something is left in $work"
}
trap cleanup EXIT

passed=0
ok() { passed=$((passed + 1)); echo "ok   $1"; }
bad() { echo "FAIL $1"; exit 1; }
check() { local what=$1; shift; if "$@"; then ok "$what"; else bad "$what"; fi; }
fails() { ! "$@" >/dev/null 2>&1; }
helper() { python3 real.py "$work" "$@"; }
ask() { helper browse "$1" "$2" || true; }                      # ask PERSON QUESTION
value() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(eval(sys.argv[1], {"d": d, "len": len}))' "$1"; }
status() { value "$1" < "$work/state/status.json"; }
as() { local who=$1; shift; setpriv --reuid="$who" --regid="$who" --clear-groups "$@"; }
free_mb() { df --output=avail -BM "$work/home" | tail -1 | tr -dc 0-9; }
# Number 0 is used below for things that only look like ours
ours() { find "$S" -mindepth 1 -maxdepth 1 -name '0*Z' ! -name '00000000-*' | wc -l; }

chmod 0711 "$work"
mkdir -p "$work/home" "$work/all" "$work/run/1000"
truncate -s 3G "$work/drive.img"
mkfs.btrfs -q "$work/drive.img"
loop=$(losetup -f --show "$work/drive.img")
mount "$loop" "$work/all"
btrfs -q subvolume create "$work/all/home"
btrfs -q subvolume create "$work/all/system"
mount -o subvol=home "$loop" "$work/home"

A=$work/home/ann B=$work/home/bob S=$work/home/.kizz-history
install -d -m 0700 -o 40001 -g 40001 "$A"
install -d -m 0755 -o 40002 -g 40002 "$B"        # careless on purpose
as 40001 mkdir "$A/docs"
as 40001 sh -c 'echo one > "$1/docs/letter.txt"; echo gone > "$1/docs/gone.txt"; printf x > "$1/docs/$(printf "new\nline")"' _ "$A"
as 40002 sh -c 'echo secret > "$1/plans.txt"' _ "$B" # everybody may read it
ln -s ../bob "$A/tobob"; ln -s ../bob/plans.txt "$A/toplans"
install -m 4755 /usr/bin/id "$A/rootid"             # runs as admin
as 40001 dd if=/dev/zero of="$A/big" bs=1M count=600 status=none

echo "== keeping"
helper tick+0
check "one snapshot" [ "$(ours)" = 1 ]
first=$(basename "$(find "$S" -mindepth 1 -maxdepth 1)")
check "it can't be changed" fails touch "$S/$first/ann/x"
check "nobody else can look inside" fails as 40001 ls "$S"
helper tick+300
check "not again after 5 minutes" [ "$(ours)" = 1 ]

echo "== restoring"
as 40001 sh -c 'echo two > "$1/docs/letter.txt"; rm "$1/docs/gone.txt"' _ "$A"
check "one earlier version" [ "$(ask 40001 '{"do":"versions","path":"docs/letter.txt"}' | value 'len(d["versions"])')" = 1 ]
check "none for a file that's the same" [ "$(ask 40001 '{"do":"versions","path":"rootid"}' | value 'len(d["versions"])')" = 0 ]
check "the folder is different too" [ "$(ask 40001 '{"do":"versions","path":"docs"}' | value 'len(d["versions"])')" = 1 ]
check "finds the deleted one" [ "$(ask 40001 '{"do":"deleted","path":"docs"}' | value 'd["deleted"][0]["name"]')" = gone.txt ]
kept=$(ask 40001 "{\"do\":\"restore\",\"path\":\"docs/letter.txt\",\"id\":\"$first\"}" | value 'd["kept"]')
check "the old text is back" [ "$(cat "$A/docs/letter.txt")" = one ]
check "the new text is kept" [ "$(cat "$kept")" = two ]
check "it belongs to the person" [ "$(stat -c %u "$A/docs/letter.txt")" = 40001 ]
ask 40001 "{\"do\":\"restore\",\"path\":\"docs/gone.txt\",\"id\":\"$first\"}" >/dev/null
check "the deleted one is back" [ "$(cat "$A/docs/gone.txt")" = gone ]
ask 40001 "{\"do\":\"restore\",\"path\":\"docs\",\"id\":\"$first\"}" >/dev/null
check "a whole folder is back, with the odd name" [ "$(find "$A/docs" -type f -printf x)" = xxx ]
sync -f "$work/home"; before=$(free_mb)
rm "$A/big"
ask 40001 "{\"do\":\"restore\",\"path\":\"big\",\"id\":\"$first\"}" >/dev/null
sync -f "$work/home"
check "a big file comes back" [ "$(stat -c %s "$A/big")" = 629145600 ]
check "and shares its data instead of using space twice" [ $((before - $(free_mb))) -lt 100 ]

echo "== other people's files"
for path in ../bob/plans.txt /etc/shadow tobob/../../bob/plans.txt; do
  check "refuses $path" [ "$(ask 40001 "{\"do\":\"versions\",\"path\":\"$path\"}" | value '"error" in d')" = True ]
done
rm "$A/tobob"; as 40001 mkdir "$A/tobob"
check "doesn't follow an old link" [ "$(ask 40001 '{"do":"deleted","path":"tobob"}' | value 'len(d["deleted"])')" = 0 ]
ask 40001 "{\"do\":\"restore\",\"path\":\"tobob/plans.txt\",\"id\":\"$first\"}" >/dev/null
check "and restores nothing through it" fails test -e "$A/tobob/plans.txt"
rm "$A/toplans"
ask 40001 "{\"do\":\"restore\",\"path\":\"toplans\",\"id\":\"$first\"}" >/dev/null
check "a link comes back as a link" [ "$(readlink "$A/toplans")" = ../bob/plans.txt ]
check "bob doesn't see ann's" [ "$(ask 40002 '{"do":"versions","path":"docs/letter.txt"}' | value 'len(d["versions"])')" = 0 ]
rm "$A/rootid"
ask 40001 "{\"do\":\"restore\",\"path\":\"rootid\",\"id\":\"$first\"}" >/dev/null
check "admin programs come back without their rights" [ "$(stat -c '%a %u' "$A/rootid")" = "755 40001" ]
rights=$(helper rights 40001)
check "read-only, no programs, no devices" [ "$(value 'd["flags"]' <<<"$rights")" = True ]
check "admin rights are gone" [ "$(value 'd["admin"]' <<<"$rights")" = False ]
check "no leftovers" [ -z "$(find "$A" -name '.kizz-restore-*')" ]
check "no mount stays behind" [ "$(grep -cF "$work" /proc/self/mountinfo)" = 2 ]

echo "== space"
rm "$A/big"
helper space >/dev/null
used=$(status 'd["used_bytes"]')
echo "measured: $used bytes, 600 MB file"
check "not too little" [ "$used" -gt 550000000 ]
check "not too much" [ "$used" -lt 750000000 ]

echo "== cut off in the middle"
for delay in 0.05 0.1 0.2 0.4; do
  python3 real.py "$work" "tick+7200" & pid=$!
  sleep "$delay"; kill -9 "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true
done
helper tick+14400
check "works again afterwards" [ "$(status 'd["versions"]')" = "$(ours)" ]

echo "== a full drive, and things that aren't ours"
W=$S/00000000-20200101T000000Z  # can be written to, so it isn't ours. Also the oldest, so the first one looked at
btrfs -q subvolume create "$W"
echo mine > "$W/file"
mkdir "$S/00000000-20200102T000000Z"
btrfs -q subvolume snapshot -r "$work/all/system" "$S/somebody-elses"
btrfs -q subvolume snapshot -r "$work/home" "$work/all/home-by-hand"
n=0
while [ "$(free_mb)" -gt 120 ] && [ "$n" -lt 200 ]; do
  n=$((n + 1)); dd if=/dev/zero of="$A/fill$n" bs=1M count=20 status=none || break; sync -f "$work/home"
done
echo "free before: $(free_mb) MB"
helper tick+18000 || true
echo "free after: $(free_mb) MB"
check "the one that held the space is gone" fails test -e "$S/$first"
check "there is room again" [ "$(free_mb)" -gt 300 ]
strangers() {
  check "one that can be changed survives" [ "$(cat "$W/file")" = mine ]
  check "one with another name survives" test -d "$S/somebody-elses"
  check "a normal folder survives" test -d "$S/00000000-20200102T000000Z"
  check "one in another place survives" test -d "$work/all/home-by-hand/ann"
  check "current files survive" [ "$(cat "$A/docs/letter.txt")" = one ]
}
strangers

echo "== clear, and a home that isn't a subvolume"
helper clear >/dev/null || true
check "nothing of ours is left" [ "$(ours)" = 0 ]
strangers
mkdir "$work/all/plain"
KIZZ_TEST_HOME=$work/all/plain helper tick+0
check "does nothing there" [ -z "$(ls -A "$work/all/plain")" ]
check "and says so" [ "$(status 'd["available"]')" = False ]

echo "$passed checks passed"
