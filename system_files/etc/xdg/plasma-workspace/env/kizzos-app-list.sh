# Read by Plasma at login. KDE remembers names and defaults of apps in a cache, and only looks at file dates to see
# if something changed. In this kind of system all dates are the same, so after an update the old names would stay.
# If the system's own list is different from last time, the cache is removed and KDE makes a new one by itself.
(
  cache="${XDG_CACHE_HOME:-$HOME/.cache}"
  mark="$cache/kizzos-app-list"
  now=$(cat /usr/share/applications/*.desktop /usr/share/mime/mime.cache /etc/xdg/mimeapps.list 2>/dev/null | cksum)
  if [ -n "$now" ] && [ "$(cat "$mark" 2>/dev/null)" != "$now" ]; then
    mkdir -p "$cache"
    rm -f "$cache"/ksycoca6_*
    printf '%s\n' "$now" > "$mark"
  fi
) || true
