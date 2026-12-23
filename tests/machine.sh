# Virtual machine functions for the tests. Source this file from a folder with enough free space.

# What a computer that came from Fedora has, so the startup screen shows. With a serial console Plymouth would show text without the last one
splash=(--karg rhgb --karg quiet --karg plymouth.ignore-serial-consoles)

# make_disk IMAGE NAME SIZE [more options for "bootc install to-disk"]
make_disk() {
  local image=$1 name=$2 size=$3; shift 3
  truncate -s "$size" "$PWD/$name.raw"
  podman run --rm --privileged --pid=host --security-opt label=disable \
    -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v "$PWD:/work" "$image" \
    bootc install to-disk --via-loopback --generic-image --filesystem btrfs --wipe \
    --karg console=tty0 --karg console=ttyS0 "${splash[@]}" "$@" "/work/$name.raw"
}

# start_machine NAME OUT [more QEMU options]. DRIVE_SPEED: at most this many bytes a second, else as fast as the server's memory
start_machine() {
  local name=$1 out=$2; shift 2
  cp /usr/share/OVMF/OVMF_VARS_4M.fd "$name-vars.fd"
  qemu-system-x86_64 -enable-kvm -cpu host -smp 2 -m 4096 -machine q35 \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
    -drive if=pflash,format=raw,file="$name-vars.fd" \
    -drive "file=$PWD/$name.raw,format=raw,if=virtio,cache=unsafe${DRIVE_SPEED:+,throttling.bps-total=$DRIVE_SPEED}" \
    -device virtio-vga,xres=1366,yres=768 -device qemu-xhci -device usb-tablet -device usb-kbd \
    -nic user,id=net0,model=virtio-net-pci -display none -serial "file:$out/$name-serial.log" \
    -qmp "unix:$PWD/$name.sock,server=on,wait=off" -daemonize -pidfile "$name.pid" "$@"
}

# stop_machine NAME: also removes its disk
stop_machine() {
  if [ -f "$1.pid" ]; then kill "$(cat "$1.pid")" || true; fi
  rm -f "$PWD/$1.raw" "$1.pid"
}
