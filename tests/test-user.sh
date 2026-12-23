#!/usr/bin/env bash
# Test machines only: a throwaway user without a password that logs in by itself, and no first setup screen
set -euo pipefail
useradd -m -G wheel tester
mkdir -p /etc/sddm.conf.d /etc/plasmalogin.conf.d /var/lib/plasma-setup
printf '[Autologin]\nUser=tester\nSession=plasma\nRelogin=false\n' |
  tee /etc/sddm.conf.d/zz-test.conf /etc/plasmalogin.conf.d/zz-test.conf >> /etc/plasmalogin.conf
systemctl disable plasma-setup.service
systemctl mask plasma-setup.service
