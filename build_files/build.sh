#!/usr/bin/env bash
set -ouex pipefail

# Our files
cp -rvf /ctx/system_files/. /
chmod 0755 /usr/libexec/kizzos-first-boot /usr/libexec/kizzos-look

# Approved basics: photo viewer, video player, camera, snipping, account setup on first start
dnf5 install -y gwenview haruna kamoso spectacle plasma-setup librsvg2-tools

# Browser: Brave Origin from Brave's own signed source. /opt has to be a real folder
# in the image, otherwise the browser's files are lost when it is installed
if [ -L /opt ]; then rm /opt; mkdir /opt; fi
curl -fsSL https://brave-browser-rpm-release.s3.brave.com/brave-browser.repo -o /etc/yum.repos.d/brave-browser.repo
grep -q '^gpgcheck=1' /etc/yum.repos.d/brave-browser.repo
dnf5 install -y brave-origin
sed -i 's/^enabled=1/enabled=0/' /etc/yum.repos.d/brave-browser.repo
DESK=$(rpm -ql brave-origin | grep -m1 '^/usr/share/applications/.*\.desktop$')
printf '[Default Applications]\n' > /etc/xdg/mimeapps.list
for kind in text/html x-scheme-handler/http x-scheme-handler/https; do
  echo "$kind=$(basename "$DESK")" >> /etc/xdg/mimeapps.list
done

# Wallpaper: drawn as SVG, shipped as PNG so the desktop never has to redraw it
W=/usr/share/wallpapers/KizzFlow/contents/images
mkdir -p "$W"
rsvg-convert -w 1920 -h 1080 /ctx/flow.svg -o "$W/1920x1080.png"
rsvg-convert -w 2560 -h 1440 /ctx/flow.svg -o "$W/2560x1440.png"
python3 /ctx/makewallpaper.py /ctx/flow.svg /usr/share/plasma/wallpapers/org.kizzos.flow/contents/images
dnf5 remove -y librsvg2-tools

# Icons: ours are drawn, other apps keep their own logo on the same disc
BRAVE_ICON=$(sed -n 's/^Icon=//p' "$DESK" | head -1)
BRAVE_PNG=$(rpm -ql brave-origin | grep 'product_logo_128.*\.png$' | head -1)
python3 /ctx/makeicons.py /usr/share/icons/Kizz "$BRAVE_ICON=$BRAVE_PNG"

# Name. ID stays "fedora" so apps and drivers still recognise the system
sed -i \
  -e 's|^NAME=.*|NAME="kizzOS"|' \
  -e 's|^PRETTY_NAME=.*|PRETTY_NAME="kizzOS 0.2"|' \
  -e 's|^DEFAULT_HOSTNAME=.*|DEFAULT_HOSTNAME="kizzos"|' \
  /usr/lib/os-release
grep -q '^PRETTY_NAME="kizzOS' /usr/lib/os-release

# Updates: download quietly, apply at the next restart, never restart alone
for unit in bootc-fetch-apply-updates.timer rpm-ostreed-automatic.timer; do
  if systemctl cat "$unit" >/dev/null 2>&1; then systemctl disable "$unit"; systemctl mask "$unit"; fi
done
systemctl enable kizzos-update.timer kizzos-first-boot.service

# A converted laptop starts with no account, so the setup screen has to be there
systemctl cat plasma-setup.service >/dev/null
systemctl enable plasma-setup.service
