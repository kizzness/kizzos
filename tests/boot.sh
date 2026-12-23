#!/usr/bin/env bash
# Installs an image on a virtual disk, starts it, takes screenshots. Usage: boot.sh IMAGE NAME [desktop]
set -euo pipefail
image=$1; name=$2; mode=${3:-setup}
out="$PWD/shots"; disk="$PWD/$name.raw"; mkdir -p "$out"
truncate -s 24G "$disk"
podman run --rm --privileged --pid=host --security-opt label=disable \
  -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v "$PWD:/work" "$image" \
  bootc install to-disk --via-loopback --generic-image --filesystem btrfs --wipe \
  --karg console=tty0 --karg console=ttyS0 "/work/$name.raw"

cp /usr/share/OVMF/OVMF_VARS_4M.fd "$name-vars.fd"
qemu-system-x86_64 -enable-kvm -cpu host -smp 2 -m 4096 -machine q35 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive if=pflash,format=raw,file="$name-vars.fd" \
  -drive file="$disk",format=raw,if=virtio,cache=unsafe \
  -device virtio-vga,xres=1366,yres=768 -device qemu-xhci -device usb-tablet -device usb-kbd \
  -nic user,model=virtio-net-pci -display none -serial "file:$out/$name-serial.log" \
  -qmp "unix:$PWD/$name.sock,server=on,wait=off" -daemonize -pidfile "$name.pid"

python3 tests/drive.py "$PWD/$name.sock" "$out" "$name" "$mode" || result=$?
kill "$(cat "$name.pid")" || true
rm -f "$disk"
chmod -R a+rX "$out" # made by root, read by the upload step
exit "${result:-0}"
