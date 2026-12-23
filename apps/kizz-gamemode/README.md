# Game Mode

Win+G. Power profile, clips, FPS overlay and frame cap. C++20 and Qt 6 Quick. Win+Alt+G saves a clip without opening a window.

`--demo` shows sample data and changes nothing. `--screenshot FILE` saves a picture and quits. `--save-clip` is what Win+Alt+G runs.

Nothing runs as admin, and nothing goes through a shell. The window has no timer: it reads the state when it opens, when you
come back to it and after a click.

## What each control does
| Control | What it runs |
|---|---|
| Power | `busctl --system` on `org.freedesktop.UPower.PowerProfiles`. Shows only the profiles the computer reports |
| Instant replay | `flatpak run --command=gsr-ui-cli com.dec05eba.gpu_screen_recorder start-replay` or `stop-replay` |
| Save clip, Win+Alt+G | The same with `replay-save`. The key then checks `recording-status` and shows a message if replay was off |
| Open | Starts `gsr-ui` from the Flatpak if needed, then `gsr-ui-cli toggle-show` |
| Show FPS and temperatures | `no_display` in `~/.config/MangoHud/MangoHud.conf` |
| Frame cap | `fps_limit` in the same file. Works with the overlay hidden too |
| Copy | Puts `mangohud %command%` on the clipboard, for a game's Launch Options in Steam |

Other lines in `MangoHud.conf` are kept. MangoHud watches this file, so a running game should follow. A game's own file in that
folder wins over it. The first time, the file is new, so Steam and the game have to be reopened once.

**Why the overlay is per game:** MangoHud has to be loaded when the game starts. Turning it on for everything would also load it
into launchers and desktop apps. The same launch option is meant for both kinds of Steam: the Flatpak adds MangoHud's folder to its path.

## Needed from RM
1. **`build.sh`:** `dnf5 install -y mangohud`, for native Steam and other native games. Power needs
   `power-profiles-daemon`, which `build.sh` puts in place of Fedora's `tuned-ppd` to save memory. Both use the same bus name.
2. **First-start script**, next to the recorder:
   ```bash
   flatpak install --system --noninteractive --or-update flathub com.dec05eba.gpu_screen_recorder
   flatpak install --system --noninteractive --or-update flathub org.freedesktop.Platform.VulkanLayer.MangoHud//26.08
   ```
   The second is for Flatpak Steam. `26.08` has to match Steam's runtime and changes about once a year.
3. **`/usr/libexec/kizzos-shortcuts`:** KDE's Grid View owns Win+G. Add this to `KWIN` and raise `VERSION` by one:
   ```python
   "Grid View": ([], ["Meta+G"], "Toggle Grid View"),
   ```
   Then remove Win+G and Win+Alt+G from the "Missing" list in the shortcuts README. Both keys are installed by this app.

## Good to know
- The recorder asks for the admin password when it starts recording a whole screen. That is its own window, not ours.
- `gsr-ui` takes over all keyboards by default for its own shortcuts. In its settings, pick "Yes, but don't grab devices" if keys act strangely.
- MangoHud can't read the temperature of Intel graphics built into the processor, so the laptop shows only the processor's.
- Power modes go through `busctl`, not `powerprofilesctl`: that works with `tuned-ppd` too and doesn't start Python.

## Later
Background Guard boost, restart to Windows, "Needs Windows" marks, settings per game, the overlay in Sober.

## Not proven yet
- **It has never been compiled.** There is no compiler on the PC it was written on. The tests haven't run either.
- **Controlling the recorder from outside its Flatpak.** `gsr-ui-cli` is documented, and so is `flatpak run --command`, but no source
  shows the two together. Try this first, with the recorder open:
  `flatpak run --command=gsr-ui-cli com.dec05eba.gpu_screen_recorder recording-status`
- Whether `start-replay` and `replay-save` report failure in their exit code. The manual only promises that for the two status commands.
- Replay on Plasma's Wayland, its cost on the i3, and how much Win+Alt+G lags on it.
- The overlay following changes in a running game, above all inside Flatpak Steam.
- Win+G over a full-screen game. It opens a normal window, and pressing it twice opens two.
