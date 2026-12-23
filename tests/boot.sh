#!/usr/bin/env bash
# Installs an image on a virtual disk, starts it, takes screenshots. Usage: boot.sh IMAGE NAME [desktop]
set -euo pipefail
image=$1; name=$2; mode=${3:-setup}
out="$PWD/shots"; mkdir -p "$out"
. "$(dirname "$0")/machine.sh"
make_disk "$image" "$name" 24G
stick=()
if [ "$mode" = slow ]; then
  stick=(-m 6144) # room for an app that has almost half of it
  DRIVE_SPEED=100000000 # like a laptop's hard drive, or it can't be kept busy
fi
if [ "$mode" = desktop ]; then # a pretend USB stick for the Backup test, in the format most sticks have
  truncate -s 1G "$PWD/$name-stick.raw"
  mkfs.vfat -F 32 -n KIZZ "$PWD/$name-stick.raw"
  stick=(-drive "if=none,id=stick,format=raw,file=$PWD/$name-stick.raw" -device usb-storage,drive=stick,removable=on)
fi
# Records the start of every packet, to see who kizzOS talks to by itself. The recording stays here, only the list of names is printed
start_machine "$name" "$out" "${stick[@]}" -object "filter-dump,id=record,netdev=net0,maxlen=600,file=$PWD/$name.pcap"

python3 tests/drive.py "$PWD/$name.sock" "$out" "$name" "$mode" || result=$?
stop_machine "$name"
echo "Contacts of this machine, with the seconds since its first one:"
python3 tests/kizz-net/contacts.py "$PWD/$name.pcap" | tee "$out/$name-contacts.txt" || true
rm -f "$PWD/$name-stick.raw" "$PWD/$name.pcap"
chmod -R a+rX "$out" # made by root, read by the upload step
exit "${result:-0}"
