#!/usr/bin/env bash
set -ouex pipefail

# Our files
cp -rvf /ctx/system_files/. /
chmod 0755 /usr/libexec/kizzos-first-boot /usr/libexec/kizzos-look /usr/libexec/kizzos-shortcuts /usr/bin/kizz-bios /usr/bin/kizz-studio /usr/bin/kizz-style /usr/libexec/kizzos-keep-looks /usr/libexec/kizzos-update-when /usr/libexec/kizzos-startcheck /usr/libexec/kizzos-bootmenu /usr/libexec/kizzos-startscreen-end /usr/libexec/kizzos-steam-hud

# Approved basics: photo viewer, video player, camera, snipping, account setup on first start
dnf5 install -y gwenview haruna kamoso spectacle plasma-setup librsvg2-tools

# The bootloader updater, in the version that plain Fedora has. With the base image's older one, its service failed after
# switching from Fedora. The newer one also writes its list of updates in a new form, so the list is made again
dnf5 upgrade -y bootupd
if [[ $(rpm -q --qf '%{VERSION}' bootupd) == 0.3.* ]]; then # some download servers are a few days behind, so ask Fedora's own
  dnf5 upgrade -y --refresh --setopt=updates.metalink= \
    --setopt='updates.baseurl=https://dl.fedoraproject.org/pub/fedora/linux/updates/$releasever/Everything/$basearch/' bootupd
fi
bootupctl backend generate-update-metadata
grep -q '"evr"' /usr/lib/bootupd/updates/EFI.json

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

# Text files open in Notepad (KWrite). KDE would take the Code Editor (Kate), and other kinds of text follow plain text, so
# the kinds for programmers are named here. What someone picks under "Open with" is in their own folder and wins
notepad=org.kde.kwrite.desktop; code=org.kde.kate.desktop
test -f "/usr/share/applications/$notepad"; test -f "/usr/share/applications/$code"
echo "text/plain=$notepad;$code" >> /etc/xdg/mimeapps.list
for kind in text/x-csrc text/x-chdr text/x-c++src text/x-c++hdr text/x-csharp text/x-java text/x-kotlin text/x-go text/rust \
            text/x-swift text/x-python text/x-python3 text/x-lua text/x-r text/x-pascal text/x-asm text/x-makefile text/x-cmake \
            text/x-meson text/x-dockerfile text/x-patch text/x-qml text/css text/x-scss text/javascript text/jsx \
            application/typescript application/json application/yaml application/toml application/xml application/sql \
            application/x-perl application/x-php application/x-ruby application/x-powershell application/x-bat \
            text/x-shellscript application/x-shellscript application/javascript application/x-yaml; do # the last three: older names
  echo "$kind=$code;$notepad" >> /etc/xdg/mimeapps.list
done

# Proton VPN from Proton's own signed source. Installed, but off until the user turns it on
P=protonvpn-stable-release-1.0.5-1.noarch.rpm
curl -fsSL "https://repo.protonvpn.com/fedora-45-stable/protonvpn-stable-release/$P" -o "/tmp/$P"
echo "208c0d6ebb8d17d1d9ab4d16a9b9246ff59977bf742978d56f5e65b074bf6c05  /tmp/$P" | sha256sum -c
dnf5 install -y "/tmp/$P"
grep -q '^gpgcheck *= *1' /etc/yum.repos.d/protonvpn-stable.repo
# Its installer wants to start a service, which can't work during a build. SYSTEMD_OFFLINE skips that.
# Without the optional packages it is 300 MB smaller. Split tunneling needs those, so its service is off
SYSTEMD_OFFLINE=1 dnf5 install -y --setopt=install_weak_deps=False proton-vpn-gnome-desktop
systemctl disable me.proton.vpn.split_tunneling.service
sed -i 's/^enabled *= *1/enabled=0/' /etc/yum.repos.d/protonvpn-stable.repo

# Virus scanner engine. Only the list updater runs, once a day; nothing stays in memory
dnf5 install -y clamav clamav-freshclam swayidle kdialog
chmod 0755 /usr/bin/kizz-scan /usr/bin/kizz-care /usr/bin/kizz-backup /usr/bin/kizz-history /usr/libexec/kizz-history-helper
systemctl --global enable kizz-scan-idle.service kizz-guard.service
systemctl disable clamav-freshclam.service
systemctl enable clamav-freshclam-once.timer
if rpm -q clamd; then echo "clamd must not be installed"; exit 1; fi

# Kizz Audio talks to the sound system through these
dnf5 install -y pipewire-utils wireplumber

# FPS overlay for games, only loaded by games that ask for it
dnf5 install -y mangohud

# Power modes. Fedora's tuned uses about 50 MB for them, and this service does it with less. Both answer to the same name,
# so KDE and Game Mode don't notice. Nothing else may disappear with tuned
names() { rpm -qa --qf '%{NAME}\n' | LC_ALL=C sort -u; }
before=$(names)
dnf5 swap -y --setopt=clean_requirements_on_remove=False tuned-ppd power-profiles-daemon
dnf5 remove -y --setopt=clean_requirements_on_remove=False tuned
gone=$(LC_ALL=C comm -23 <(echo "$before") <(names))
if [ "$gone" != $'tuned\ntuned-ppd' ]; then echo "Only tuned and tuned-ppd should be gone, but it was: $gone"; exit 1; fi
systemctl enable power-profiles-daemon.service
systemctl is-enabled power-profiles-daemon.service

# Things nobody asked for: Fedora's welcome tour and remote desktop sharing
for pkg in plasma-welcome krfb krdp; do
  if rpm -q "$pkg"; then dnf5 remove -y --setopt=clean_requirements_on_remove=False "$pkg"; fi
done
rpm -q konsole plasma-desktop plasma-workspace kwin plasma-login-manager plasma-setup dolphin

# Wallpaper: drawn as SVG, shipped as PNG so the desktop never has to redraw it
W=/usr/share/wallpapers/KizzFlow/contents/images
mkdir -p "$W"
rsvg-convert -w 1920 -h 1080 /ctx/flow.svg -o "$W/1920x1080.png"
rsvg-convert -w 2560 -h 1440 /ctx/flow.svg -o "$W/2560x1440.png"
python3 /ctx/makewallpaper.py /ctx/flow.svg /usr/share/plasma/wallpapers/org.kizzos.flow/contents/images

# Icons: ours are drawn, other apps keep their own logo on the same disc
BRAVE_ICON=$(sed -n 's/^Icon=//p' "$DESK" | head -1)
BRAVE_PNG=$(rpm -ql brave-origin | grep 'product_logo_128.*\.png$' | head -1)
python3 /ctx/makeicons.py /usr/share/icons/Kizz "$BRAVE_ICON=$BRAVE_PNG"

# The other looks: pictures, previews and icon colors
python3 /ctx/makestyles.py
# Logos of all other apps go on the same disc. The tool for drawing them stays, for apps installed later
chmod 0755 /usr/libexec/kizzos-app-icons
/usr/libexec/kizzos-app-icons --build

# Fewer programs starting with the desktop. All of them can be turned back on
python3 /ctx/trim.py

# Plain names, and an explanation when someone opens a Windows program. After the last app and the browser's defaults
python3 /ctx/names.py
bash /ctx/windows.sh

# Name. ID and ID_LIKE stay as they are ("fedora-remix", like "fedora") so apps and drivers still recognise the system
sed -i \
  -e 's|^NAME=.*|NAME="kizzOS"|' \
  -e 's|^PRETTY_NAME=.*|PRETTY_NAME="kizzOS 0.95"|' \
  -e 's|^DEFAULT_HOSTNAME=.*|DEFAULT_HOSTNAME="kizzos"|' \
  /usr/lib/os-release
grep -q '^PRETTY_NAME="kizzOS' /usr/lib/os-release

# Our own name, lock screen, login, loading and startup screen, the safest first. Without one of them, Fedora's or KDE's own is shown
for part in names lock login splash startup; do
  python3 /ctx/boot/makeboot.py "$part" || echo "::warning::This image keeps the stock version of: $part"
done

# Our own card, clock and buttons on the lock and sign-in screens. KDE's stay if something doesn't fit
for part in lock signin; do
  python3 /ctx/screens/makescreens.py "$part" || echo "::warning::This image keeps KDE's layout for: $part"
done

# Updates: download quietly, apply at the next restart, never restart alone
for unit in bootc-fetch-apply-updates.timer rpm-ostreed-automatic.timer; do
  if systemctl cat "$unit" >/dev/null 2>&1; then systemctl disable "$unit"; systemctl mask "$unit"; fi
done
# Fedora's installer lists the system part in fstab, and this can't change it on a system like ours, so it fails at every start. Nothing is lost
systemctl mask systemd-remount-fs.service
systemctl enable kizz-history.timer kizzos-update.timer kizzos-first-boot.service kizzos-keep-looks.service kizzos-start-count.service kizzos-start-watch.service kizzos-app-icons.service kizzos-app-icons.path kizzos-steam-hud.service kizzos-steam-hud.path kizzos-bootmenu.service

# A converted laptop starts with no account, so the setup screen has to be there
systemctl cat plasma-setup.service >/dev/null
systemctl enable plasma-setup.service

# Our name on the first setup screen. One line of text must never hold back a system update
bash /ctx/welcome/install.sh || echo "::warning::This image keeps Fedora's welcome screen"
