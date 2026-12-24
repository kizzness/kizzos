#!/usr/bin/env bash
# Test machines only. drive.py types and takes pictures, this says from the inside what really happened
declare -A told
tell() { [ -n "${told[$1]:-}" ] || { told[$1]=1; echo "screens: $1 done"; }; }
# grep without -q: it would end journalctl early. Process names in the journal are cut off after 15 letters
seen() { journalctl -b --no-pager -o cat "$1" 2>/dev/null | grep -- "$2" > /dev/null; }
lock=/usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen/kizz/SessionManagementScreen.qml
signin=/usr/share/kizzos/signin/org/kde/breeze/components/SessionManagementScreen.qml
hint() { loginctl show-session "$(loginctl show-user tester -p Display --value 2>/dev/null)" -p LockedHint --value 2>/dev/null; }

was_locked=; stuck=0; forced=; desktop=
for _ in $(seq 1200); do
  sleep 2
  now=$(hint)
  [ "$now" = yes ] && was_locked=1
  if [ -z "${told[broken]:-}" ]; then
    if seen _COMM=kscreenlocker_g "kizzos-screens: ready"; then tell lock; fi
    [ -n "${told[lock]:-}" ] && [ -n "$was_locked" ] && [ "$now" = no ] && tell unlocked
    # A desktop with another process number than before the sign-in screen: the password really got someone in
    pid=$(pgrep -o -u tester -x plasmashell)
    if [ -z "${told[signin]:-}" ]; then desktop=${pid:-$desktop}; elif [ -n "$pid" ] && [ "$pid" != "$desktop" ]; then tell signed-in; fi
    if seen _COMM=kizzos-signin "kizzos-screens: ready"; then tell signin; fi
    if [ -e /tmp/kizz-break-screens ]; then
      was_locked=
      { cat "$lock"; echo "this is a mistake {"; } > /run/kizz-broken.qml && chmod 0644 /run/kizz-broken.qml &&
        chcon --reference="$lock" /run/kizz-broken.qml && mount --bind /run/kizz-broken.qml "$lock" && mount --bind /run/kizz-broken.qml "$signin" && tell broken
    fi
    continue
  fi
  if seen _COMM=kscreenlocker_g "our lock screen failed"; then tell lock-fallback; fi
  if [ -z "${told[unlocked-again]:-}" ] && [ -z "$forced" ] && [ -n "$was_locked" ]; then
    if [ "$now" = no ]; then
      tell unlocked-again
    elif ((++stuck > 20)); then
      # The password didn't work. Opened from outside, so the sign-in screen still gets its test. This run fails anyway
      echo "screens: FAIL the lock screen didn't take the password"
      forced=1; loginctl unlock-sessions
    fi
  fi
  if seen _COMM=kizzos-signin "our screen failed"; then
    tell signin-fallback
    pgrep -u tester -x plasmashell > /dev/null && { tell back; break; }
  fi
done
