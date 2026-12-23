# Startup trim

Keeps five programs from starting with the desktop. They stay installed. In the first 0.2 test they had about 550 MB of
RSS together. RSS counts shared memory more than once, so expect to win less than that.

| Program | What you lose while it's off | Turn it back on |
|---|---|---|
| On-screen keyboard (`plasma-keyboard`) | No keyboard on a touchscreen. The login screen has its own setup and isn't changed | Settings, Virtual Keyboard, pick Plasma Keyboard |
| `xwaylandvideobridge` | Old X11 apps can't share a Wayland window or screen. Discord's own Linux app doesn't need it | Task Manager, Startup, or start it from the menu when needed |
| `DiscoverNotifier` | No tray icon or message about updates. Updates still arrive: kizzOS through `kizzos-update.timer`, apps through ublue's Flatpak timers. Control Center shows when a restart is waiting | Task Manager, Startup |
| `kdeconnectd` | No phone link in the background. Opening KDE Connect still starts it until sign-out | Task Manager, Startup. Then also the tray icon (tray settings) and "Send via KDE Connect" (Dolphin, Context Menu settings) |
| `vmware-user` | Copy and paste with the host, only inside a VMware machine | Task Manager, Startup |

KDE's own Autostart page can't turn these on, because it only lists files in the user's own folder.

## build.sh
After all packages are installed and `system_files` is copied:
```bash
python3 /ctx/trim.py
```
It changes the image's own files on every build, so package updates don't undo it. A user's own choice lives in their home
folder and always wins. The build stops if a program is there but its switch has moved.

## How each one is stopped
- **Startup entries:** `Hidden=true` in `/etc/xdg/autostart`; systemd makes no service for those. The start phase is set to 2, since
  Kizz Task Manager locks system entries with an earlier phase and the user couldn't turn them back on.
- **Phone link:** the startup entry isn't enough. The tray icon and Dolphin's right-click menu both ask it for devices over D-Bus,
  and D-Bus then starts it. So both are off by default too.
- **Keyboard:** `[Wayland] InputMethod=` in `kwinrc`, KDE's documented way to turn it off. A line in Fedora's own
  `kde-settings` profile is emptied as well, because we couldn't read which file wins.

## Tests
```bash
python3 tests/test_trim.py
```

## Not proven yet
- It has only run on a pretend system folder, never on a real image.
- We didn't find what turns the keyboard on in Fedora 45. If it still runs, look for `InputMethod` or `--inputmethod`:
  `grep -rIl -i inputmethod /etc/xdg /usr/share/kde-settings /usr/lib/systemd/user`
- That the tray icon wakes the phone link comes from reading its code, not from a test.

In the startup test, this should print nothing:
```bash
ps -eo comm | grep -E 'plasma-keyboard|xwaylandvideob|DiscoverNotifie|kdeconnectd|vmware-user'
```
