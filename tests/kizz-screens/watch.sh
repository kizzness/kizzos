#!/usr/bin/env bash
# Test machines only. drive.py types and takes pictures, this says from the inside what really happened
declare -A told
tell() { [ -n "${told[$1]:-}" ] || { told[$1]=1; echo "screens: $1 done"; }; }
# grep without -q: it would end journalctl early
seen() { journalctl -b --no-pager -o cat "$1" 2>/dev/null | grep -- "$2" > /dev/null; }
module=org/kde/breeze/components/SessionManagementScreen.qml
lock=/usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen/kizz/SessionManagementScreen.qml
signin=/usr/share/kizzos/signin/$module
session() { loginctl show-session "$(loginctl show-user tester -p Display --value 2>/dev/null)" -p "$1" --value 2>/dev/null; }

for _ in $(seq 1800); do
  sleep 2
  # Process names in the journal are cut off after 15 letters
  if seen _COMM=kscreenlocker_g "kizzos-screens: ready"; then
    tell lock
    [ "$(session LockedHint)" = no ] && tell unlocked
  fi
  if seen _COMM=kizzos-signin "kizzos-screens: ready"; then tell signin; fi
  if [ -e /tmp/kizz-break-screens ] && [ -z "${told[broken]:-}" ]; then
    { cat "$lock"; echo "this is a mistake {"; } > /run/kizz-broken.qml && chmod 0644 /run/kizz-broken.qml &&
      chcon --reference="$lock" /run/kizz-broken.qml && mount --bind /run/kizz-broken.qml "$lock" && mount --bind /run/kizz-broken.qml "$signin" && tell broken
  fi
  if [ -n "${told[broken]:-}" ]; then
    if seen _COMM=kscreenlocker_g "falling back to built-in locker"; then tell lock-fallback; fi
    if seen _COMM=kizzos-signin "our screen failed"; then
      tell signin-fallback
      pgrep -u tester -x plasmashell > /dev/null && tell back
    fi
  fi
  [ -n "${told[back]:-}" ] && break
done
