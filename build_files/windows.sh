#!/usr/bin/env bash
# Double-clicking a Windows program opens our small explanation. Runs while the image is built, after
# system_files is copied and after build.sh has written /etc/xdg/mimeapps.list.
# These are only the defaults of the system. What a user picks under "Open with" is in their own folder and wins.
# Usage: windows.sh [folder to treat as /]
set -euo pipefail
root="${1:-}"
id=org.kizzos.windows-program.desktop
entry="$root/usr/share/applications/$id"
list="$root/etc/xdg/mimeapps.list"

chmod 0755 "$root/usr/libexec/kizzos-windows-program"
mkdir -p "${list%/*}"
[ -e "$list" ] || printf '[Default Applications]\n' > "$list"
grep -qxF '[Default Applications]' "$list"

# The desktop entry has the list of file types, so there is only one list to look after
kinds=$(sed -n 's/^MimeType=//p' "$entry" | tr ';' '\n' | sed '/^$/d')
[ -n "$kinds" ]
new="$(while read -r kind; do
  grep -qF "$kind=" "$list" || echo "$kind=$id"
done <<< "$kinds")"
if [ -n "$new" ]; then
  # Right under the heading, so it is also correct if the file gets a second part one day
  part=$(mktemp)
  while IFS= read -r line || [ -n "$line" ]; do
    printf '%s\n' "$line"
    if [ "$line" = '[Default Applications]' ]; then printf '%s\n' "$new"; fi
  done < "$list" > "$part"
  cat "$part" > "$list"
  rm -f "$part"
fi

# Makes the system read our file type. Skipped in the tests, which run on a pretend folder
if [ -z "$root" ]; then
  update-mime-database /usr/share/mime
  grep -qx '100:application/x-kizzos-windows-program:\*\.exe' /usr/share/mime/globs2
fi
