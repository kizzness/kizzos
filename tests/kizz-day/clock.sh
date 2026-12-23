#!/usr/bin/bash
# Runs as root in a test machine: puts the clock ahead, so that things done once a day and once a week really happen
say() { echo "day: $((SECONDS / 60)) min: $*, the clock says $(date '+%a %F %R')"; }
say "started"
sleep 2h
systemctl stop chronyd.service # or it puts the clock back
date -s 'tomorrow 04:00' > /dev/null
say "one day later"
sleep 80m
date -s '+8 days' > /dev/null
say "a week later"
sleep 80m
say "these timers ran"
systemctl list-timers --all --no-pager --no-legend | cut -c1-220 | sed 's/^/day: timer: /'
user=$(id -u tester)
runuser -u tester -- env XDG_RUNTIME_DIR=/run/user/$user systemctl --user list-timers --all --no-pager --no-legend | cut -c1-220 | sed 's/^/day: user timer: /'
systemctl --failed --no-legend --plain | sed 's/^/day: failed: /'
echo "day: done"
