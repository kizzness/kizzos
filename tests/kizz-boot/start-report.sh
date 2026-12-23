#!/usr/bin/env bash
# Runs in the test machine. The first start ends with a restart, the second one with shutting down.
# With kizz.once in the kernel's arguments there is only one start. With kizz.menu there are three, and only the first one
# With kizz.key there are two: after the good one a key has to bring the hidden menu up. With kizz.menu only the first one
# is marked as good, so the startup menu has to be hidden in the second one and back in the third
count=/var/lib/kizz-test-starts
n=$(( $(cat $count 2>/dev/null || echo 0) + 1 )); echo $n > $count; sync
for _ in $(seq 120); do pgrep -u tester -x plasmashell > /dev/null && there=yes && break; sleep 1; done
# The second start with kizz.menu pretends that it went wrong: nothing marks it as good
if [ "$n" = 2 ] && grep -q kizz.menu /proc/cmdline; then systemctl stop kizzos-bootmenu.service; fi
sleep 8
# Only now: the text login on this line comes when the startup screen has ended, and hangs up everything opened before it
for _ in $(seq 40); do pgrep -x plymouthd > /dev/null || break; sleep 1; done; sleep 5
exec > /dev/ttyS0
echo
echo "start: number $n, desktop: ${there:-no}"
echo "start: arguments: $(cat /proc/cmdline)"
echo "start: $(systemd-analyze 2>&1 | head -1)"
log=$(journalctl -b -k --no-pager -o cat)
if grep -i 'unpacking failed' <<< "$log"; then echo "start: FAIL the startup image couldn't be unpacked completely"; else echo "start: ok   the startup image was unpacked"; fi
grep -iE 'initramfs|initrd' <<< "$log" | sed 's/^/start: kernel: /'
journalctl -b --no-pager -o cat -u 'plymouth*' | tail -20 | sed 's/^/start: plymouth: /'
journalctl -b --no-pager -o short-monotonic -u plymouth-quit -u plymouth-start -u kizzos-startscreen-end | grep -v ' Module ' | tail -12 | sed 's/^/start: when: /'
coredumpctl list --no-pager --since "@$(awk '/btime/ {print $2}' /proc/stat)" 2>/dev/null | grep -i plymouth | sed 's/^/start: FAIL crashed: /'
echo "start: failed services: $(systemctl --failed --no-legend --plain | cut -d' ' -f1 | tr '\n' ' ')"
echo "start: the startup menu: $(systemctl show -p Result --value kizzos-bootmenu.service), $(journalctl -b --no-pager -o cat -t kizzos-bootmenu | tail -1)"
echo "start: /boot: $(findmnt -n -o SOURCE,FSTYPE,OPTIONS /boot | tr -s ' ')"
echo "start: GRUB's notes: $(grub2-editenv /boot/grub2/grubenv list 2>&1 | tr '\n' ' ')"
last=2; grep -q kizz.once /proc/cmdline && last=1; grep -q kizz.repeat /proc/cmdline && last=8
if grep -qE 'kizz.(menu|key)' /proc/cmdline; then
  last=3; ! grep -q kizz.key /proc/cmdline || last=2
  env=/boot/grub2/grubenv
  # GRUB takes the mark of the start before away. Before that, the first start waits until it's there
  [ "$n" != 2 ] || grub2-editenv $env list | grep -qx kizz_good=0 || echo "start: FAIL GRUB didn't take the mark away"
  if [ "$n" = 1 ]; then
    for _ in $(seq 60); do grub2-editenv $env list | grep -qx kizz_good=1 && break; sleep 2; done
    grub2-editenv $env list | grep -qx kizz_good=1 || echo "start: FAIL the good start wasn't marked"
  fi
fi
pgrep -x plymouthd > /dev/null && echo "start: FAIL the startup screen's program is still running"
echo "start: end of the startup screen: $(systemctl show -p Result --value kizzos-startscreen-end.service)"
echo "start: done $n"
sleep 6
if [ "$n" -lt "$last" ]; then systemctl reboot; else systemctl poweroff; fi
