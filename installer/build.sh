#!/usr/bin/env bash
# Makes the installer: Fedora's small network installer, told to install kizzOS. Runs in a fedora:45 container with the repo at /w
set -euo pipefail
dnf5 install -y -q lorax xorriso cpio gzip gnupg2
work=/w/installer-work; mkdir -p "$work"; cd "$work"
from=https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Everything/x86_64/iso/
list=$(curl -fsSL --retry 3 "$from")
iso=$(grep -o 'Fedora-Everything-netinst-x86_64-[0-9.-]*\.iso' <<< "$list" | sort -Vu | tail -1)
sums=$(grep -o 'Fedora-Everything-[0-9A-Za-z._-]*CHECKSUM' <<< "$list" | sort -Vu | tail -1)
[ -n "$iso" ] && [ -n "$sums" ] || { echo "Fedora's installer wasn't found at $from"; exit 1; }
curl -fsSL --retry 3 -o sums "$from$sums"; curl -fsSL --retry 3 -o "$iso" "$from$iso"
# Only what Fedora signed. Fedora's key comes with the container
gpg --batch --quiet --no-default-keyring --keyring "$work/fedora.gpg" --import /etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-45-primary
gpgv --keyring "$work/fedora.gpg" --output signed-sums sums
grep -F "($iso)" signed-sums | sha256sum -c -

(cd /w/installer/root && find . | cpio -o -H newc -R 0:0 --quiet | gzip -9n) > updates.img
mkksiso -V KIZZOS -u updates.img -c "inst.profile=kizzos" -R "Install Fedora 45" "Install kizzOS" "$iso" /w/kizzos-installer.iso
ls -l /w/kizzos-installer.iso
# No answers on it, so it can't start by itself
xorriso -indev /w/kizzos-installer.iso -find / -name '*.ks' 2>/dev/null | grep . && { echo "There is a kickstart file on it"; exit 1; }
xorriso -osirrox on -indev /w/kizzos-installer.iso -extract /boot/grub2/grub.cfg grub.cfg 2>/dev/null
grep -E 'menuentry|linux' grub.cfg
if grep -q 'inst\.ks' grub.cfg; then echo "The startup menu names a kickstart file"; exit 1; fi
grep -q 'inst\.profile=kizzos' grub.cfg
rm -rf "$work"
