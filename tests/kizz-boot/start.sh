#!/usr/bin/env bash
# Starts an image made with Containerfile.start and takes a picture whenever the screen changes. Usage: start.sh IMAGE normal|broken|encrypted|signin|menu|repeat
set -euo pipefail
image=$1; name=$2
here=$(dirname "$0"); out="$PWD/shots"; mkdir -p "$out"
. tests/machine.sh
# What a computer that came from Fedora has. The last one only matters here: with a serial console Plymouth would show text
args=(--karg rhgb --karg quiet --karg plymouth.ignore-serial-consoles)

# With a /boot of its own, like Fedora's installer makes it. Only there GRUB can write its notes
own_disk() {
  local loop boot top more=()
  truncate -s 24G "$name.raw"; loop=$(losetup -P --show -f "$name.raw")
  sgdisk -n1:0:+1M -t1:ef02 -n2:0:+512M -t2:ef00 -n3:0:+1G -t3:8300 -n4:0:0 -t4:8309 "$loop"; partprobe "$loop"; udevadm settle
  mkfs.vfat -F32 "${loop}p2"; mkfs.ext4 -q "${loop}p3"
  top=${loop}p4
  if [ "$name" = encrypted ]; then
    printf kizzdrive | cryptsetup luksFormat -q --key-file - "$top"
    printf kizzdrive | cryptsetup open --key-file - "$top" kizztest
    more=(--karg "rd.luks.uuid=luks-$(blkid -s UUID -o value "$top")"); top=/dev/mapper/kizztest
  fi
  mkfs.btrfs -q "$top"
  mkdir -p target; mount "$top" target
  mkdir target/boot; mount "${loop}p3" target/boot; mkdir target/boot/efi; mount "${loop}p2" target/boot/efi
  boot=$(blkid -s UUID -o value "${loop}p3")
  podman run --rm --privileged --pid=host --security-opt label=disable \
    -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v "$PWD/target:/target:rslave" "$image" \
    bootc install to-filesystem --generic-image \
    --root-mount-spec "UUID=$(blkid -s UUID -o value "$top")" --boot-mount-spec "UUID=$boot" \
    --karg console=tty0 --karg console=ttyS0 "${more[@]}" "${args[@]}" /target
  if [ "$name" = menu ]; then # /boot in fstab, as Fedora's installer does it. bootc's own way is what the encrypted one tests
    mount -o remount,rw target; mount -o remount,rw target/boot
    fstab=$(echo target/ostree/deploy/*/deploy/*.0/etc)/fstab
    echo "UUID=$boot /boot ext4 defaults 1 2" >> "$fstab"; chmod 0644 "$fstab"
    setfattr -n security.selinux -v system_u:object_r:etc_t:s0 "$fstab"
    sed -i 's| boot=UUID=[^ ]*||' target/boot/loader*/entries/*.conf
    cat "$fstab"; grep -h ^options target/boot/loader*/entries/*.conf
  fi
  sync; umount -R target; [ "$name" != encrypted ] || cryptsetup close kizztest; losetup -d "$loop"
}

case $name in encrypted | signin) args+=(--karg kizz.once) ;; menu) args+=(--karg kizz.menu) ;; repeat) args+=(--karg kizz.repeat) ;; esac
if [ "$name" = encrypted ] || [ "$name" = menu ]; then own_disk; else make_disk "$image" "$name" 24G "${args[@]}"; fi
start_machine "$name" "$out"
python3 "$here/start.py" "$PWD/$name.sock" "$out" "$name" "$(cat "$name.pid")" || result=$?
stop_machine "$name" 2>/dev/null || true
chmod -R a+rX "$out"
exit "${result:-0}"
