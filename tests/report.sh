#!/usr/bin/env bash
# Runs inside the test machine and prints what the screenshots can't show.
for _ in $(seq 60); do pgrep -u tester plasmashell >/dev/null && break; sleep 2; done
sleep 45
echo "KIZZ-REPORT-START"
pgrep -u tester plasmashell >/dev/null && echo "desktop: running" || echo "desktop: NOT running"
echo "look: $(cat /home/tester/.config/kizzos-look-version 2>/dev/null || echo none)"
free -m | awk '/^Mem/{print "memory used MB: "$3" of "$2}'
echo "boot: $(systemd-analyze time 2>/dev/null | head -1)"
echo "failed services:"; systemctl --failed --no-legend --plain
echo "login manager: $(systemctl show -p Id --value display-manager.service)"
echo "biggest processes:"; ps -eo rss,comm --sort=-rss | head -25
echo "should be off:"; ps -eo comm | grep -E 'plasma-keyboard|xwaylandvideob|DiscoverNotifie|kdeconnectd|vmware-user'
pgrep -a 'gnome-keyring|proton'
echo "guard:"; runuser -u tester -- env XDG_RUNTIME_DIR="/run/user/$(id -u tester)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u tester)/bus" kizz-guard status | head -15
echo "shortcuts:"; grep -E '^(Overview|Walk Through Windows|Kizz [A-Za-z ]+)=' /home/tester/.config/kglobalshortcutsrc
echo "problems:"
journalctl -b --no-pager -o cat _UID="$(id -u tester)" | grep -iE 'qml|wallpaper|kizz|error|cannot|failed' | tail -40
echo "KIZZ-REPORT-END"
