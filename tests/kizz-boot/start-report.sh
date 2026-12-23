#!/usr/bin/env bash
# Runs in the test machine. The first start ends with a restart, the second one with shutting down.
# With kizz.once in the kernel's arguments there is only one start
count=/var/lib/kizz-test-starts
n=$(( $(cat $count 2>/dev/null || echo 0) + 1 )); echo $n > $count; sync
for _ in $(seq 120); do pgrep -u tester -x plasmashell > /dev/null && there=yes && break; sleep 1; done
sleep 8
# Only now: the text login on this line hangs up everything that was opened before it
exec > /dev/ttyS0
echo
echo "start: number $n, desktop: ${there:-no}"
echo "start: arguments: $(cat /proc/cmdline)"
echo "start: $(systemd-analyze 2>&1 | head -1)"
log=$(journalctl -b -k --no-pager -o cat)
if grep -i 'unpacking failed' <<< "$log"; then echo "start: FAIL the startup image couldn't be unpacked completely"; else echo "start: ok   the startup image was unpacked"; fi
grep -iE 'initramfs|initrd' <<< "$log" | sed 's/^/start: kernel: /'
journalctl -b --no-pager -o cat -u 'plymouth*' | tail -20 | sed 's/^/start: plymouth: /'
coredumpctl list --no-pager 2>/dev/null | grep -i plymouth | sed 's/^/start: FAIL crashed: /'
echo "start: failed services: $(systemctl --failed --no-legend --plain | cut -d' ' -f1 | tr '\n' ' ')"
echo "start: done $n"
sleep 6
if [ "$n" = 1 ] && ! grep -q kizz.once /proc/cmdline; then systemctl reboot; else systemctl poweroff; fi
