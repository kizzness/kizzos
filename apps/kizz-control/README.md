# Control Center

Win+A. Quick switches on top, then updates, storage, Kizz Scan and links. C++20 and Qt 6 Quick.

`--demo` shows sample data and changes nothing. `--screenshot FILE` saves a picture and quits.

## What runs as admin
Only `/usr/libexec/kizz-control-helper`, through `pkexec`. It takes one of three fixed words and nothing else.

| Word | What it does | Password |
|---|---|---|
| `check` | `systemctl start kizzos-update.service`. Refuses while updates are paused | No, when sitting at the computer |
| `undo` | Creates `/var/lib/kizzos/updates-paused`, stops the update service, runs `bootc rollback`. If that fails, the pause is taken back | Always |
| `resume` | Deletes `/var/lib/kizzos/updates-paused` and the note `/var/lib/kizzos/went-back` | No, when sitting at the computer |

Everything else runs as the user: `nmcli`, `bluetoothctl`, `wpctl`, `busctl --user`, `kwriteconfig6`, `rpm-ostree status`.

## Needed from RM
1. **Add to `kizzos-update.service`:** `ConditionPathExists=!/var/lib/kizzos/updates-paused`. Without it the daily update puts the
   undone version straight back. Going back to 0.1 stays unprotected, because its update service doesn't have this line.
2. Remove the `Meta+A` gap from the shortcuts README. The key is installed by this app.
3. "Startup apps" opens `kizz-taskmanager --tab startup`, so the list isn't built twice.

## Looks
The "Look" card uses `kizz-style`: `list --json`, `set`, `effects` and `undo`. A change runs on its own, so closing the window can't cut it in half.
After 60 seconds the window stops waiting, but the change goes on. The sentences for exit codes 0, 1 and 3 come from `kizz-style`.
`--looks` opens the window with the list shown.

## Storage and health
The card shows what `kizz-care` says (`storage`, `clean` and `health`, all with `--json`). It cleans only what was measured and
ticked, asks before deleting, and carries on when the window closes. `cleanup.cpp` is no longer used by the window.

## Not proven yet
- **It has never been compiled.** There is no compiler on the PC it was written on. Neither set of tests has run.
- The real switches: all commands come from documentation or source, none have run on Plasma.
- `kwriteconfig6 --notify` reaching KWin's night light, and the settings page names.
- It opens as a normal window. Sitting in the corner above the taskbar needs `layer-shell-qt`, which can come later.
