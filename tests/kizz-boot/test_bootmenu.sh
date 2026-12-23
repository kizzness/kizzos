#!/usr/bin/env bash
# kizzos-bootmenu with a pretend /boot. No GRUB needed. If grub-script-check is there, it reads the result too
set -euo pipefail
cd "$(dirname "$0")/../.."
box=$(mktemp -d); trap 'rm -rf "$box"' EXIT
g=$box/grub2; mkdir "$g"; n=0
go() { KIZZ_BOOT=$box KIZZ_FS=${1:-ext4} bash system_files/usr/libexec/kizzos-bootmenu write; }
ok() { n=$((n + 1)); echo "ok $n $*"; }
fail() { echo "FAILED: $*"; exit 1; }

go > /dev/null; [ ! -e "$g/custom.cfg" ] || fail "wrote without a GRUB"; ok "no GRUB: nothing written"
echo 'source $prefix/custom.cfg' > "$g/grub.cfg"; echo > "$g/grubenv"
go btrfs > /dev/null; [ ! -e "$g/custom.cfg" ] || fail "wrote although GRUB can't write there"; ok "btrfs: nothing written"
go > /dev/null; grep -q timeout_style=hidden "$g/custom.cfg" || fail "nothing written"; ok "ext4: written"
grep -q '"${kizz_good}"' "$g/custom.cfg" || fail "GRUB's variables are gone"; ok "GRUB's variables are still in it"
[ -z "$(go)" ] || fail "written again"; ok "a second time: nothing to do"
if command -v grub-script-check > /dev/null; then grub-script-check "$g/custom.cfg"; ok "GRUB can read it"; fi
echo "set timeout=9" > "$g/custom.cfg"; go > /dev/null; grep -qx "set timeout=9" "$g/custom.cfg" || fail "someone's own file is gone"; ok "someone's own file stays"
rm "$g/custom.cfg"; echo nothing > "$g/grub.cfg"; go > /dev/null; [ ! -e "$g/custom.cfg" ] || fail "written for a GRUB that doesn't read it"; ok "another GRUB: nothing written"
ls -A "$g" | grep -q kizz- && fail "a leftover file"; ok "no leftovers"
