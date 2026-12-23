#!/usr/bin/env bash
# Builds Fedora's own plasma-setup package with one changed line. Runs in a throwaway Fedora stage.
# Usage: build.sh OUTPUT_FOLDER
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=$1
work=$(mktemp -d)
top="$work/rpm"
stop() { echo "kizz-welcome: $*" >&2; exit 1; }

dnf5 install -y rpm-build dnf5-plugins cpio python3
dnf5 download --srpm --destdir "$work" plasma-setup
srpm=$(ls "$work"/plasma-setup-*.src.rpm)
dnf5 builddep -y "$srpm"
rpm -i --define "_topdir $top" "$srpm"

# Our patch goes after Fedora's own ones
spec="$top/SPECS/plasma-setup.spec"
grep -q '^%autosetup.* -p1' "$spec" || stop "Fedora's spec file no longer applies patches with %autosetup -p1. Read it and update build.sh"
last=$(grep -nE '^(Source|Patch)[0-9]*:' "$spec" | tail -1 | cut -d: -f1) ||
  stop "Fedora's spec file has no Source or Patch lines. Read it and update build.sh"
sed -i "${last}a Patch9001: kizz-welcome.patch" "$spec"
cp "$here/welcome.patch" "$top/SOURCES/kizz-welcome.patch"

rpmbuild -bp --define "_topdir $top" "$spec" ||
  stop "a patch no longer fits plasma-setup. If the log names kizz-welcome.patch, KDE changed the welcome line in src/qml/LandingComponent.qml: update welcome.patch"
rpmbuild -bb --define "_topdir $top" --define "debug_package %{nil}" "$spec" || stop "plasma-setup didn't compile, see the log above"

cd "$work"
rpm2cpio "$top"/RPMS/*/plasma-setup-[0-9]*.rpm | cpio -idm ./usr/libexec/plasma-setup
python3 "$here/check.py" "$work/usr/libexec/plasma-setup"

mkdir -p "$out/usr/libexec/kizz-welcome"
cp usr/libexec/plasma-setup "$out/usr/libexec/kizz-welcome/plasma-setup"
rpm -qp --qf '%{VERSION}\n' "$top"/RPMS/*/plasma-setup-[0-9]*.rpm > "$out/usr/libexec/kizz-welcome/version"
