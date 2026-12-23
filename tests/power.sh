#!/usr/bin/env bash
# Runs as root in a test machine: do the power modes answer, and can they be switched? Prints "power: ..." lines.
# First word: "new" for a version with power-profiles-daemon, "any" for one that may still have tuned.
# Second word "leave": another mode stays chosen at the end, to see what an update does with it.
want=${1:-any} leave=${2:-}
name=org.freedesktop.UPower.PowerProfiles path=/org/freedesktop/UPower/PowerProfiles
bad=0
fail() { echo "power: FAIL $*"; bad=1; }
ask() { busctl --system --json=short get-property "$name" "$path" "$name" "$1"; }
active() { ask ActiveProfile | sed -n 's/.*"data":"\([^"]*\)".*/\1/p'; }
choose() {
  busctl --system set-property "$name" "$path" "$name" ActiveProfile s "$1" || return 1
  for _ in $(seq 15); do [ "$(active)" = "$1" ] && return 0; sleep 1; done
  return 1
}

if [ "$want" = new ]; then # before asking anything, because a question would start the service
  systemctl is-enabled --quiet power-profiles-daemon.service || fail "power-profiles-daemon isn't enabled"
  systemctl is-active --quiet power-profiles-daemon.service || fail "power-profiles-daemon isn't running"
  for old in tuned tuned-ppd; do
    if systemctl cat "$old.service" >/dev/null 2>&1; then fail "$old is still there"; fi
  done
  left=$(find /etc/systemd/system -name 'tuned*')
  [ -z "$left" ] || fail "left over: $left"
fi

modes=$(ask Profiles | grep -o '"Profile":{"type":"s","data":"[^"]*"' | sed 's/.*"data":"//; s/"$//' | tr '\n' ' ')
first=$(active)
echo "power: modes: ${modes:-none}"
echo "power: mode at the start: ${first:-unknown}"
[ -n "$first" ] || fail "the active mode couldn't be read"
for mode in balanced power-saver; do # its makers say every computer has these two
  [[ " $modes" == *" $mode "* ]] || fail "$mode isn't offered"
done
for service in power-profiles-daemon tuned tuned-ppd; do
  pid=$(systemctl show -p MainPID --value "$service.service")
  [ "${pid:-0}" = 0 ] || echo "power: memory of $service: $(awk '/^Pss:/{printf "%.1f", $2 / 1024}' "/proc/$pid/smaps_rollup") MB"
done

other=
for mode in performance power-saver; do
  [[ " $modes" == *" $mode "* ]] && [ "$mode" != "$first" ] && [ -n "$first" ] || continue
  other=${other:-$mode}
  if choose "$mode"; then echo "power: switched to $mode"; else fail "switching to $mode didn't work"; fi
  choose "$first" || fail "switching from $mode back to $first didn't work"
done
if [ "$leave" = leave ] && [ -n "$other" ]; then choose "$other" || fail "$other didn't stay chosen"; fi

failed=$(systemctl --failed --no-legend --plain | awk '{print $1}' | grep -E '^(tuned|power-profiles)' | tr '\n' ' ')
[ -z "$failed" ] || fail "failed services: $failed"
[ $bad = 0 ] && echo "power: ok, now $(active)"
exit $bad
