#!/usr/bin/env bash
# Test machines only. drive.py clicks through the Backup windows, this says from the inside what really happened
file=/home/tester/Documents/backup-me.txt; text="Only a backup can bring this back"
until [ -d /run/media/tester/KIZZ ]; do sleep 1; done
echo "backup: stick done"
for _ in $(seq 300); do
  sleep 1
  list=$(ls /run/media/tester/KIZZ/"kizzOS Backup"/*/Lists/*.json.gz 2>/dev/null | head -1)
  # The list is written before the files move to Latest. It's finished when this file is there and the program said so
  if [ -n "$list" ] && [ -f /home/tester/.local/state/kizz-backup/last.json ]; then
    saved=$(cat /run/media/tester/KIZZ/"kizzOS Backup"/*/Latest/Documents/backup-me.txt 2>/dev/null)
    if [ "$saved" = "$text" ]; then echo "backup: saved done"; else echo "backup: FAIL the file isn't on the stick"; fi
    break
  fi
done
[ "$saved" = "$text" ] || exit 0
rm -f "$file"
for _ in $(seq 300); do
  sleep 1
  if [ "$(cat "$file" 2>/dev/null)" = "$text" ]; then
    [ "$(stat -c %U "$file")" = tester ] && echo "backup: back done" || echo "backup: FAIL the file came back with another owner"
    break
  fi
done
