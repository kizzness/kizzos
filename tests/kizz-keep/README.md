# Going back a version without losing the desktop

- **`kizzos-keep-looks`** copies our looks, icons, wallpapers and the taskbar widget to `/usr/local/share` before the login screen.
  Fedora Atomic keeps `/usr/local` (`/var/usrlocal`) when another version starts, and programs look there before `/usr/share`.
  Without it, an older kizzOS or plain Fedora doesn't find the window frame the user's settings name, and KWin 6.8 then draws no title bars
  (`DecorationBridge::createDecoration` returns nothing). It also covers picking the old version in the startup menu.
  It copies only what changed. Side effect: KDE's own window frame settings may list our frames twice.
- **`plasma-setup.service.d/kizzos-existing-user.conf`** skips the first setup screen if there is already an account (user number 1000 to 59999).

## Merge
1. Copy `system_files`, and `tests/test_keep.sh` to `tests/kizz-keep/`.
2. `build.sh`: add `/usr/libexec/kizzos-keep-looks` to the `chmod` line and `kizzos-keep-looks.service` to `systemctl enable`.
3. Quick tests: `bash tests/kizz-keep/test_keep.sh`

Tested here: `test_keep.sh`, 8 checks with pretend folders and accounts. Not run on a real system yet: the service, `/usr/local` across versions, and systemd reading the `ExecCondition` line.
