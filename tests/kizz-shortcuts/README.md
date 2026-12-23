# Windows shortcuts

For Plasma 6.8. Action names and options were checked against KDE's source.

**Plasma ignores `/etc/xdg/kglobalshortcutsrc`** (`kglobalacceld` opens the file as `SimpleConfig`). So:
1. `kizzos-shortcuts` fills in the user's own file once per version, at login before KWin starts, from
   `/etc/xdg/plasma-workspace/env/`. Shortcuts the user changed stay. The old file is kept as
   `kglobalshortcutsrc.before-kizzos`. Raise `VERSION` in the script when the list changes.
2. New commands are `.desktop` files in `/usr/share/kglobalaccel`.
3. Window keys KDE lacks are in a KWin script, on by default.

## build.sh lines
```bash
chmod 0755 /usr/libexec/kizzos-shortcuts /usr/bin/kizz-bios
```

## Tests
```bash
python3 tests/test_shortcuts.py
node tests/test_windows.js
```
On a running test machine, also check that `[kwin]` in the user's `kglobalshortcutsrc` still has our values after login.

## Set here
Alt+Tab, Win+Tab, Alt+Esc, Win+Up/Down, Win+M, Win+Shift+M, Win+Home, Win+comma, Win+Ctrl+D, Win+Ctrl+F4, Win+Ctrl+T,
Alt+Space, Win+R, Win+S, Win+I, Win+U, Win+K, Win+Pause, Ctrl+Shift+Esc, Win+Shift+S, PrtScn, Alt+PrtScn, Win+PrtScn.
"Restart to BIOS" is an app in the menu. It asks first, then uses Plasma's normal restart so open apps can ask about unsaved work.

## KDE's own defaults, left alone
Seen in the source: Alt+F4, Win+D, Win+E, Win+V, Win+Left/Right, Win+Shift+Left/Right, Win+Ctrl+Left/Right, Win+Plus/Minus,
Win+Alt+R (screen recording). **Not looked up, test these:** Win alone, Win+L, Win+P, Win+1 to 9, Win+period, Ctrl+Alt+Del.

## Missing, needs a feature first
Win+T, Win+X, Win+H (voice typing).

Win+A comes with Control Center, Win+G and Win+Alt+G with Game Mode. Version 2 takes Win+G away from KDE's Grid View,
so ship it together with Game Mode.

## For RM
- Ctrl+Shift+Esc opens KDE's System Monitor until Kizz Task Manager is in. Then change `APPS` and raise `VERSION`.
- Win+PrtScn saves wherever Spectacle is set to save.
- If the user cancels the restart after confirming, the next restart still goes to the BIOS.

## Not proven yet
Nothing here has run on Plasma. The tests cover the file editing and the window logic against a pretend desktop only.
`kizz-bios` hasn't run at all, and a virtual machine may not support it.