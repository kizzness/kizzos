#!/usr/bin/env bash
# Starts an image made with Containerfile.start and takes a picture whenever the screen changes. Usage: start.sh IMAGE normal|broken|encrypted|signin
set -euo pipefail
image=$1; name=$2
here=$(dirname "$0"); out="$PWD/shots"; mkdir -p "$out"
. tests/machine.sh
# What a computer that came from Fedora has. The last one only matters here: with a serial console Plymouth would show text
args=(--karg rhgb --karg quiet --karg plymouth.ignore-serial-consoles)

encrypted_disk() {
  local loop drive boot
  truncate -s 24G "$name.raw"; loop=$(losetup -P --show -f "$name.raw")
  sgdisk -n1:0:+1M -t1:ef02 -n2:0:+512M -t2:ef00 -n3:0:+1G -t3:8300 -n4:0:0 -t4:8309 "$loop"; partprobe "$loop"; udevadm settle
  mkfs.vfat -F32 "${loop}p2"; mkfs.ext4 -q "${loop}p3"
  printf kizzdrive | cryptsetup luksFormat -q --key-file - "${loop}p4"
  printf kizzdrive | cryptsetup open --key-file - "${loop}p4" kizztest
  mkfs.btrfs -q /dev/mapper/kizztest
  mkdir -p target; mount /dev/mapper/kizztest target
  mkdir target/boot; mount "${loop}p3" target/boot; mkdir target/boot/efi; mount "${loop}p2" target/boot/efi
  drive=$(blkid -s UUID -o value "${loop}p4"); boot=$(blkid -s UUID -o value "${loop}p3")
  podman run --rm --privileged --pid=host --security-opt label=disable \
    -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v "$PWD/target:/target:rslave" "$image" \
    bootc install to-filesystem --generic-image \
    --root-mount-spec "UUID=$(blkid -s UUID -o value /dev/mapper/kizztest)" --boot-mount-spec "UUID=$boot" \
    --karg "rd.luks.uuid=luks-$drive" --karg console=tty0 --karg console=ttyS0 --karg kizz.once "${args[@]}" /target
  sync; umount -R target; cryptsetup close kizztest; losetup -d "$loop"
}

[ "$name" != signin ] || args+=(--karg kizz.once)
if [ "$name" = encrypted ]; then encrypted_disk; else make_disk "$image" "$name" 24G "${args[@]}"; fi
start_machine "$name" "$out"
python3 "$here/start.py" "$PWD/$name.sock" "$out" "$name" "$(cat "$name.pid")" || result=$?
stop_machine "$name" 2>/dev/null || true
chmod -R a+rX "$out"
exit "${result:-0}"
