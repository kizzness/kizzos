#!/bin/sh
# Test machines only: opens the pretend USB stick the way Files does, then the Backup window
mkdir -p "$HOME/Documents"
printf 'Only a backup can bring this back' > "$HOME/Documents/backup-me.txt"
[ -d /run/media/tester/KIZZ ] || udisksctl mount --no-user-interaction -b /dev/disk/by-label/KIZZ
exec /usr/bin/kizz-backup
