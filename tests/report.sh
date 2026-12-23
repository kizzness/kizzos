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
echo "memory per program, shared parts split (MB):"
for p in /proc/[0-9]*; do
  kb=$(awk '/^Pss:/{print $2}' "$p/smaps_rollup" 2>/dev/null) && [ -n "$kb" ] && echo "$kb $(cat "$p/comm" 2>/dev/null)"
done | awk '{k=$1; $1=""; s[$0]+=k; n[$0]++; t+=k} END {for (c in s) printf "%.0f%s x%d\n", s[c]/1024, c, n[c]; printf "%.0f all programs together\n", t/1024}' | sort -rn | head -50
grep -E '^(Shmem|Slab|SUnreclaim|KernelStack|PageTables|Percpu):' /proc/meminfo
echo "swap:"; swapon --show --noheadings
echo "running services:"; systemctl list-units --type=service --state=running --no-legend --plain | awk '{print $1}' | tr '\n' ' '; echo
echo "should be off:"; ps -eo comm | grep -E 'plasma-keyboard|xwaylandvideob|DiscoverNotifie|kdeconnectd|vmware-user'
pgrep -a 'gnome-keyring|proton'
echo "guard:"; runuser -u tester -- env XDG_RUNTIME_DIR="/run/user/$(id -u tester)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u tester)/bus" kizz-guard status | head -15
echo "shortcuts:"; grep -E '^(Overview|Walk Through Windows|Kizz [A-Za-z ]+)=' /home/tester/.config/kglobalshortcutsrc
echo "problems:"
journalctl -b --no-pager -o cat _UID="$(id -u tester)" | grep -iE 'qml|wallpaper|kizz|error|cannot|failed' | tail -40
bash /usr/libexec/kizz-test-power new 2>&1
for unit in ModemManager gssproxy systemd-homed; do
  if systemctl is-active --quiet "$unit.service"; then echo "services: FAIL $unit is running"; else echo "services: $unit is off"; fi
done
# drive.py plugs in a serial USB device at the very end
systemd-run --quiet --no-block bash -c 'for _ in $(seq 2400); do sleep 1; systemctl is-active --quiet ModemManager.service && { echo "modem: started" > /dev/ttyS0; exit; }; done'
# drive.py opens a text file in Files
systemd-run --quiet --no-block bash -c 'for _ in $(seq 2400); do sleep 1; for app in kate kwrite; do pgrep -u tester -x $app > /dev/null && { echo "text file: opened in $app" > /dev/ttyS0; exit; }; done; done'
echo "File History:"
cat /run/kizz-test-history.log 2>/dev/null
timeout 300 python3 /usr/libexec/kizz-test-history check 2>&1 || echo "history: FAIL the test was cut off"
systemctl start --no-block kizz-test-buttons.service # waits for the buttons drive.py presses later
echo "KIZZ-REPORT-END"
