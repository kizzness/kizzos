# Background Guard

Some apps leave copies running after you close their window. Background Guard sees that, and closes them if you want it to. It has no window of its own: the Background Guard page in Kizz Task Manager shows what it sees.

**A fresh install only reports.** An app is only closed if you set "close" for it, or said yes when asked.

| Choice | What happens when the last window closes |
|---|---|
| nothing set | It's only shown |
| `allow` | It may keep running |
| `ask` | A notification asks you |
| `close` | It's asked to quit after a wait of 60 seconds |

```
kizz-guard status [--json]
kizz-guard rules [--json]
kizz-guard set com.discordapp.Discord ask
kizz-guard remove com.discordapp.Discord
kizz-guard answer ID yes|no
kizz-guard reset-rules
```

The rules are in `~/.config/kizz-guard/rules.json`. The wait (`graceSeconds`) can be 15 to 3600. If anything in that file is wrong, none of it counts and nothing is closed.

## How it works

1. A small KWin script says which windows are open, each time one opens or closes. Titles are never passed on, only whether one had a mark for unsaved changes.
2. The window's process number leads to its systemd unit. Kizz Task Manager's own files decide which app that is, so both always agree.
3. When the app's last window closes and it has a rule, Guard waits. If the window was open for less than a minute (a splash or updater), it waits at least 5 minutes.
4. Then it checks everything again: no window came back, the unit is the same start of the same unit, nothing protected runs inside, no sound, no download, nothing keeps the PC awake. If one thing can't be checked, it does nothing.
5. It asks the main program to quit, the same way the task manager does. **It never forces an app to close.** If it stays, that's shown.

Without rules it does nothing but listen. There is no regular checking: it only wakes up when a wait is over, and a busy app is looked at again after 1, 2, 4, 8 and then every 15 minutes.

## Never closed, whatever the rules say

What the task manager protects, plus: Roblox Studio, Vinegar and Wine, Sober, Steam, games and launchers, terminals and anything with one, editors, office, drawing and mail apps, file managers, download and archive apps, recorders, EasyEffects, VPN apps, system settings and all kizz apps. The list is in `src/core/limits.cpp`.

Not while: it plays or records, a download is open, it keeps the PC awake, or its title had a mark for unsaved changes.

Only shown, never closed: apps that aren't installed properly, apps that share a unit with another app, and copies that never had a window since Guard started.

## For the task manager

`kizz-guard status --json`:

```json
{
  "version": 1,
  "watching": true,
  "windowsKnown": true,
  "rulesOk": true,
  "rulesProblem": "",
  "graceSeconds": 60,
  "rules": { "app:com.discordapp.discord": "ask" },
  "apps": [{
    "key": "app:com.discordapp.discord",
    "name": "Discord",
    "rule": "ask",
    "protected": false,
    "protectedReason": "",
    "state": "asking",
    "code": "",
    "text": "It has no window any more, but it's still running.",
    "secondsLeft": null,
    "ask": "5f0c…",
    "copies": 2,
    "processes": 9
  }],
  "recent": [{ "key": "app:com.spotify.client", "name": "Spotify", "time": 1790000000, "result": "asked" }]
}
```

`key` is the task manager's own key. `state` is `open`, `waiting`, `checking`, `asking`, `asked`, `background` or `unknown`. `code` is a fixed word for the reason and `text` says it in a sentence. `watching` is false if the background part isn't running. Exit codes: 0 done, 1 didn't work, 2 wrong command, 3 protected app.

## In the image

Needs `../kizz-taskmanager/src/core` next to it when building. When running: `pipewire-utils` (`pw-dump`), Plasma and systemd. In `build.sh`: `systemctl --global enable kizz-guard.service`.

## Not proven yet

Only the KWin script has been run, against a pretend KWin. The rest hasn't been compiled. The tests should answer that. These need a real PC:

- KWin loads the script and Guard hears from it, also after signing in again
- Discord, Spotify and Brave: is each window matched to the right unit, and does asking them to quit really close them
- The notification buttons
- How much memory it uses while waiting
- Apps running through X11 inside Flatpak
