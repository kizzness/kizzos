#!/usr/bin/env bash
# Makes the installer: Fedora's small network installer, told to install kizzOS. Runs in a fedora:45 container with the repo at /w
set -euo pipefail
dnf5 install -y -q lorax xorriso cpio gzip gnupg2 librsvg2-tools google-noto-sans-vf-fonts
work=/w/installer-work; mkdir -p "$work"; cd "$work"
# Only what Fedora signed. Fedora's key comes from Fedora's own package, which dnf checked
rpm -q fedora-gpg-keys || dnf5 install -y -q fedora-gpg-keys
key=$(rpm -ql fedora-gpg-keys | grep -E '/RPM-GPG-KEY-fedora-45(-primary|-x86_64)?$' | while read -r f; do if [ -s "$f" ]; then echo "$f"; fi; done | head -1 || true)
[ -n "$key" ] || { echo "Fedora 45's key wasn't found. The package has:"; rpm -ql fedora-gpg-keys | grep 45; exit 1; }
echo "Key: $key"
gpg --batch --quiet --no-default-keyring --keyring "$work/fedora.gpg" --import "$key"
from=https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Everything/x86_64/iso/
list=$(curl -fsSL --retry 3 "$from")
iso=$(grep -o 'Fedora-Everything-netinst-x86_64-[0-9.-]*\.iso' <<< "$list" | sort -Vu | tail -1 || true)
sums=$(grep -o 'Fedora-Everything-[0-9A-Za-z._-]*CHECKSUM' <<< "$list" | sort -Vu | tail -1 || true)
[ -n "$iso" ] && [ -n "$sums" ] || { echo "Fedora's installer wasn't found at $from"; exit 1; }
curl -fsSL --retry 3 -o sums "$from$sums"; curl -fsSL --retry 3 -o "$iso" "$from$iso"
gpgv --keyring "$work/fedora.gpg" --output signed-sums sums
grep -F "($iso)" signed-sums | sha256sum -c -

cp -r /w/installer/root root; bash /w/installer/look.sh "$work/root"
# The installer thinks every system like ours needs 500 MB. The same file from the release Fedora made the installer with, with our size
(mkdir core; cd core; dnf5 download -q --repo=fedora anaconda-core; rpm2cpio anaconda-core-*.x86_64.rpm | cpio -idm --quiet
 file=$(find . -path '*/source/rpm_ostree/rpm_ostree.py'); [ "$(grep -c 'Size("500 MB")' "$file")" = 1 ] || { echo "The needed space isn't where it was"; exit 1; }
 sed -i 's/Size("500 MB")/Size("25 GB")/' "$file"; mkdir -p "$work/root/$(dirname "$file")"; cp "$file" "$work/root/$file"; rpm -qp anaconda-core-*.rpm)
# What Fedora's own look is made of, for comparison
(mkdir logos; cd logos; dnf5 download -q fedora-logos; rpm2cpio fedora-logos*.rpm | cpio -idm --quiet; find . -path '*anaconda*'; find . -name '*.css' -exec cat {} +) || true
(cd root && find . | cpio -o -H newc -R 0:0 --quiet | gzip -9n) > updates.img
mkksiso -V KIZZOS -u updates.img -c "inst.profile=kizzos" -R "Install Fedora 45" "Install kizzOS" -R "install Fedora 45" "install kizzOS" "$iso" /w/kizzos-installer.iso
ls -l /w/kizzos-installer.iso
# No answers on it, so it can't start by itself
xorriso -indev /w/kizzos-installer.iso -find / -name '*.ks' 2>/dev/null | grep . && { echo "There is a kickstart file on it"; exit 1; }
xorriso -osirrox on -indev /w/kizzos-installer.iso -extract /boot/grub2/grub.cfg grub.cfg 2>/dev/null
grep -E 'menuentry|linux' grub.cfg
if grep -q 'inst\.ks' grub.cfg; then echo "The startup menu names a kickstart file"; exit 1; fi
grep -q 'inst\.profile=kizzos' grub.cfg
if grep -q 'nstall Fedora' grub.cfg; then echo "The startup menu still says Fedora"; exit 1; fi
rm -rf "$work"
