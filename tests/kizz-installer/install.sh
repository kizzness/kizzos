#!/usr/bin/env bash
# Starts the finished installer. install.sh asks: as it is, it has to wait and leave the drive alone.
# install.sh used: a drive that is full of Windows. It has to ask, and leave it alone until then
# install.sh clicks: a whole install with the mouse, as a person does it.
# install.sh erase: the same, after agreeing to erase a drive full of Windows
# install.sh installs: with answers from a second drive, then the installed kizzOS has to start
set -euo pipefail
what=$1; iso=$PWD/kizzos-installer.iso; out=$PWD/shots; here=$(dirname "$0"); mkdir -p "$out"
. tests/machine.sh
trap 'stop_machine "$what" 2>/dev/null || true; chmod -R a+rX "$out"' EXIT
cd=(-drive "file=$iso,media=cdrom,readonly=on" -m 6144)
watch() { python3 "$here/watch.py" "$PWD/$what.sock" "$out" "$1" "$(cat "$what.pid")" "${@:2}"; }

# windows DRIVE: fills it the way a PC with Windows has it
windows() {
  local loop
  sgdisk -n1:0:+100M -t1:ef00 -n2:0:+16M -t2:0c01 -n3:0:0 -t3:0700 "$1"
  loop=$(losetup -Pf --show "$1"); mkdir -p look
  mkfs.vfat -F32 "${loop}p1"; mount "${loop}p1" look; mkdir -p look/EFI/Microsoft/Boot; echo test > look/EFI/Microsoft/Boot/bootmgfw.efi; umount look
  mkfs.ntfs -Q -L Windows "${loop}p3"; mount -t ntfs-3g "${loop}p3" look; mkdir -p look/Windows look/Users/me; echo "my photos" > look/Users/me/photos.txt; umount look
  losetup -d "$loop"
}

truncate -s 40G "$what.raw"
if [ "$what" = asks ]; then
  printf 'do not touch' | dd of=asks.raw conv=notrunc status=none; before=$(sha256sum < asks.raw)
  start_machine asks "$out" "${cd[@]}"; watch asks 240
  python3 "$here/by_hand.py" "$PWD/asks.sock" "$out"
  pid=$(cat asks.pid); kill "$pid"; while kill -0 "$pid" 2>/dev/null; do sleep 1; done; rm -f asks.pid
  [ "$before" = "$(sha256sum < asks.raw)" ] || { echo "FAILED: the installer wrote to the drive without being asked"; exit 1; }
  echo "The drive is untouched. Look at the pictures: the installer has to be waiting for a choice"
elif [ "$what" = used ]; then
  windows used.raw; before=$(sha256sum < used.raw)
  start_machine used "$out" "${cd[@]}"; watch used 240
  python3 "$here/by_hand.py" "$PWD/used.sock" "$out" used
  pid=$(cat used.pid); kill "$pid"; while kill -0 "$pid" 2>/dev/null; do sleep 1; done; rm -f used.pid
  [ "$before" = "$(sha256sum < used.raw)" ] || { echo "FAILED: the installer changed a drive with Windows on it before anyone agreed"; exit 1; }
  echo "Windows is untouched. Look at the pictures: it has to say that the drive is full and ask"
elif [ "$what" = clicks ] || [ "$what" = erase ]; then
  if [ "$what" = erase ]; then windows erase.raw; how=erase; else how=install; fi
  start_machine "$what" "$out" "${cd[@]}" -no-reboot; pid=$(cat "$what.pid")
  watch "$what" 240; python3 "$here/by_hand.py" "$PWD/$what.sock" "$out" "$how"
  if kill -0 "$pid" 2>/dev/null; then echo "FAILED: the restart button at the end didn't work, look at the pictures"; exit 1; fi
  start_machine "$what" "$out"; python3 "$here/watch.py" "$PWD/$what.sock" "$out" "$what-installed" "$(cat "$what.pid")" 150
  echo "It started from the drive. Look at the pictures: the first setup has to be there"
else
  truncate -s 64M answers.raw; mkfs.vfat -n OEMDRV answers.raw; mcopy -i answers.raw "$here/ks.cfg" ::ks.cfg
  start_machine installs "$out" "${cd[@]}" -no-reboot -drive "file=$PWD/answers.raw,format=raw,if=virtio"
  pid=$(cat installs.pid); watch installs 3600; if kill -0 "$pid" 2>/dev/null; then echo "FAILED: it wasn't finished after an hour"; exit 1; fi
  mv "$out/installs-serial.log" "$out/installs-first-serial.log"; mkdir "$out/installing"; mv "$out"/installs-0*.png "$out/installing/"
  start_machine installs "$out"; watch installs 600 "installer: done" || true
  sleep 60; python3 "$here/watch.py" "$PWD/installs.sock" "$out" installs-end "$(cat installs.pid)" 15 || true
  grep -a 'installer: ' "$out/installs-serial.log" || true
  if ! grep -aq 'installer: done' "$out/installs-serial.log"; then
    echo "The check said nothing. What the installed system wrote down:"
    pid=$(cat installs.pid); kill "$pid"; while kill -0 "$pid" 2>/dev/null; do sleep 1; done
    loop=$(losetup -Pf --show installs.raw); mkdir -p look; mount -o ro,subvolid=5 "${loop}p3" look; ls look
    journalctl --no-pager -q -D "$(find look -type d -path '*log/journal' | head -1)" > "$out/installs-journal.txt" || true
    grep -iE 'kizz-check|avc.*denied|preset|Failed' "$out/installs-journal.txt" | head -60 || true
    umount look; losetup -d "$loop"
  fi
  grep -aq 'installer: done' "$out/installs-serial.log" && ! grep -aq 'installer: FAIL' "$out/installs-serial.log"
fi
