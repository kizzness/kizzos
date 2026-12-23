#!/usr/bin/env bash
# Puts our build of the setup screen in place of Fedora's. Runs while the image is built, after the name is set.
# Usage: install.sh [folder to treat as /]
set -euo pipefail
root=${1:-}
new="$root/usr/libexec/kizz-welcome"
old="$root/usr/libexec/plasma-setup"
stop() { echo "kizz-welcome: $*" >&2; exit 1; }

[ -s "$new/plasma-setup" ] && [ -s "$new/version" ] || stop "our build of the setup screen is missing"
[ -f "$old" ] || stop "Fedora's setup screen isn't at $old any more"
built=$(cat "$new/version")
have=$(rpm -q --qf '%{VERSION}' plasma-setup)
[ "$built" = "$have" ] || stop "we built plasma-setup $built, but this image has $have. Run the build again once the base image has caught up"
[ -s "$root/usr/share/wallpapers/KizzFlow/contents/images/2560x1440.png" ] || stop "the wallpaper isn't there. Run this after the wallpaper step"
grep -q '^NAME="kizzOS"' "$root/usr/lib/os-release" || stop "the system isn't named kizzOS yet. Run this after the name step"

# --help loads every library the program needs, then quits without starting setup
chmod 0755 "$new/plasma-setup"
help=$(HOME=/tmp QT_QPA_PLATFORM=offscreen timeout 60 "$new/plasma-setup" --help) ||
  stop "our build of the setup screen doesn't start in this image"
[[ $help == *--remove-autologin* ]] || stop "our build of the setup screen started, but isn't the program we expect"
cp "$new/plasma-setup" "$old"
rm -r "$new"
echo "setup screen: plasma-setup $built with the kizzOS name"
