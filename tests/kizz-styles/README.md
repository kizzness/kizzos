# kizzOS looks

Seven looks to switch between (Your mix, Bare, Current, Gummy, Glass, Aqua, Goo), round window buttons for "Your mix", and `kizz-style`, the
command Control Center calls. **Nothing here has run in Plasma yet.** See "Not proven yet".

## What a look consists of

| Look | Colors, Plasma theme, icons | Window frame | Wallpaper |
|---|---|---|---|
| Your mix (`org.kizzos.desktop`) | as before, Plasma theme `kizz-mix` from kizz-taskbar | **new:** KizzMix, round satin buttons | Flow, moving |
| Bare | KizzBare, `kizz-bare`, Kizz | Breeze with square corners | plain dark gray |
| Current | KizzCurrent, `kizz-current`, Kizz | Breeze | red hills, still |
| Gummy | KizzGummy, `kizz-gummy`, KizzGummy | KizzGummy, thick outline | blobs, still |
| Glass | KizzGlass, `kizz-glass`, KizzGlass | KizzGlass, see-through | red waves, still |
| Aqua | KizzAqua, `kizz-aqua`, KizzAqua | KizzAqua, see-through | meadow, bubbles move |
| Goo | KizzGoo, `kizz-goo`, KizzGoo | KizzGoo, see-through | smiling sun, bubbles and a fish move |

All drawings are ours, from `Mockups/desktop-styles.html`.

## The command
```
kizz-style list [--json]            the looks
kizz-style current [--json]         the one in use
kizz-style set LOOK [--wallpaper]   mix bare current gummy glass aqua goo
kizz-style effects full|light
kizz-style undo                     the look before this one. Again: forward
kizz-style refresh                  runs at login, see "People who already run kizzOS"
```
No admin rights. `--wallpaper` also replaces a wallpaper the user picked; `undo` brings it back.

**Exit codes:** 0 done. 1 not done, the old look is still there or back. 2 wrong use. 3 half done and going back failed too: offer Undo.
The sentence for the user is on standard output when it worked and on standard error when it didn't.

### For Control Center
`kizz-style list --json` (`current --json` is the same without `looks`):
```json
{
  "current": "mix",
  "name": "Your mix",
  "effects": "full",
  "wallpaper": "look",
  "canUndo": true,
  "unfinished": false,
  "looks": [
    {"id": "mix", "name": "Your mix", "note": "Dark and satin with red waves", "dark": true, "moves": true,
     "preview": "/usr/share/plasma/look-and-feel/org.kizzos.desktop/contents/previews/preview.png", "current": true}
  ]
}
```
- `current` is `null` and `name` is "Another theme" if the user chose a theme that isn't ours.
- `wallpaper`: `look` (comes with the look), `own` (picked by the user), `mixed` (differs per screen), `unknown` (desktop not answering).
  With `own` or `mixed`, offer a "Use this look's wallpaper" box that adds `--wallpaper`.
- `unfinished`: a switch was cut off. Offer Undo.
- **Give `set`, `effects` and `undo` 60 seconds.** Control Center's normal limit of 8 seconds could kill a switch halfway on a slow laptop.
  It also only reads standard output on success, so show its own sentence for codes 1 and 3.
- Never switch with `kizzos-look NAME` or `--resetLayout`: our looks have no taskbar layout, so Plasma would delete the user's taskbar and build KDE's.

## How the user's own things are kept
What Plasma 6.8.4 does, read at tag `v6.8.4`:

| Fact | Where in plasma-workspace |
|---|---|
| `plasma-apply-lookandfeel -a` applies the appearance only. The layout needs `--resetLayout` | `kcms/lookandfeel/tool/lnftool.cpp` |
| `--resetLayout` deletes the whole panel file, pins included | `shell/shellcorona.cpp`, `loadLookAndFeelDefaultLayout` |
| Each value goes to `~/.config/kdedefaults`, and **the user's own value is removed**: colors, icons, Plasma theme, window frame, and cursor and app style if the theme names them. The startup picture always | `libklookandfeel/klookandfeelmanager.cpp` |
| It never sets the wallpaper, and it says "worked" even if a part failed | same file, `lnftool.cpp` |
| `kdedefaults` is only rewritten at login if the theme's name changed | `startkde/startplasma.cpp` |
| The user's accent color stays and is laid over the scheme | `kcms/colors/colorsapplicator.cpp` |
| `plasma-apply-colorscheme` and `plasma-apply-desktoptheme` write one setting each | `kcms/colors/`, `kcms/desktoptheme/` |
| `plasma-apply-wallpaperimage` overwrites every screen's wallpaper | `wallpapers/image/plasma-apply-wallpaperimage.cpp` |
| Plasma's own picture wallpaper with nothing chosen follows the look | `wallpapers/defaultwallpaper.cpp` |

So `kizz-style`:
- **Pins, taskbar, shortcuts:** never uses `--resetLayout`, never writes to a panel, and our looks contain no layout. Shortcuts aren't part of a theme.
- **Cursor, app style, startup picture:** puts the user's choice straight back.
- **Colors, icons, frame:** these are the look, so a switch replaces them. The user's own values are noted and `undo` restores them.
- **Wallpaper:** changes it per screen, and only if it is one of ours. Ours means: Plasma's picture wallpaper with nothing chosen, the current look's
  wallpaper, the one `kizz-style` last put on that screen, or Flow on a screen it never touched. Anything else was picked by the user, also another look's
  picture. The settings of other wallpapers are never written.
- **Failure:** it asks the desktop first and stops if there is no answer. Then it notes the old state, switches, and reads everything back. If something is
  wrong it goes back by itself. If it is killed or the power goes, the note is still there and `undo` works.

Notes are in `~/.local/state/kizz-style/state.json`. Switching also turns off Plasma's day/night theme change; the message says so.

## Effects: Light
Colors and shapes stay.

| Off | How |
|---|---|
| Blur | `kwinrc [Plugins] blurEnabled=false`, and KWin is told to stop it. See-through panels turn solid by themselves |
| Shadows | window frames change to their `...Light` version (solid, no shadow); Breeze gets `ShadowSize=ShadowNone` |
| Movement | `kdeglobals [KDE] AnimationDurationFactor=0`; our wallpapers stop |

Full puts back what was there before, including an animation speed or a still wallpaper the user chose. Nothing switches Light on by itself.
**The design says the laptop starts on Light, so first-time setup should run `kizz-style effects light` there.**

Moving wallpapers also stop when a maximized or full-screen window covers them, the same way as Flow. The still ones run no window watcher at all.

## Round window buttons
Right side: pin, minimize, maximize, close (`FIAX`), app icon on the left (`M`). Dark discs with white symbols. Pointing: lighter with a bright ring, and close turns
red. Pressed: darker. Window not in use: dimmer. **Pinned: light disc with a dark symbol**, because red is only for close.

**Aurorae is a good fit.** What the 6.8.4 source says:

| Question | Answer | Where |
|---|---|---|
| Still shipped? | Yes, in its own repository since KWin was split. Fedora 45 package `aurorae`, required by `kwin`, so **no new package** | Fedora's `kwin.spec`, `aurorae/v2/CMakeLists.txt` |
| Which version? | v2 (`org.kde.kwin.aurorae.v2`), plain C++. The old one ran QML for every window | `aurorae/v2/`, `aurorae/v1/qml/` |
| Pin | Own picture `keepabove.svg`. Plasma has no "pinned" state: a pinned button shows `pressed`, also while pointed at | `aurorae/v2/decorationbutton.cpp`, `states()` |
| Screen scaling | Redrawn from the SVG at the real scale, below 100% at 100%. Our sizes are multiples of 4, so whole pixels at 125, 150 and 175% | `aurorae/v2/util.h`, `decoration.cpp` |
| Maximized | Own flat picture, no side borders, no shadow, separate `restore.svg` | `aurorae/v2/decoration.cpp`, `decorationtheme.cpp` |
| Not moving | Nothing is redrawn. The frame is four strips on the graphics card | `kwin/src/scene/decorationitem.cpp` |
| Resizing | The processor redraws the frame at each step, and with a shadow also a picture as big as the window (about 4 MB at 1366x768). Breeze's shadow is one small shared picture | `aurorae/v2/decoration.cpp`, `updateShadow()` |
| Frame missing | KWin uses Breeze | `kwin/src/decorations/decorationbridge.cpp` |

So the price is resizing, on the processor and not the graphics chip. Light has no shadow and skips the biggest part. **Measure resizing on the i3 in both modes.** If it
stutters in Full, set the four `Padding` values and the shadow to 0 for KizzMix as well.

Aurorae windows have 4 px borders at the sides and bottom, where Breeze has none.

### People who already run kizzOS
Plasma copies a look's settings when it is applied, so a new frame in the look doesn't reach them. `kizz-style refresh` runs at each login
(`/etc/xdg/autostart/kizz-style.desktop`) and writes only the two frame values in `~/.config/kdedefaults/kwinrc`.
- Whoever chose a window frame themselves keeps it. Colors, wallpaper, pins and everything else aren't touched.
- When there is nothing to do it changes nothing.

**Two scripts, separate jobs:** `kizzos-look` owns the taskbar and its version mark. `kizz-style` owns the frame, uses no version number, and never reads or writes that mark.

| Look version / taskbar version | kizzos-look | kizz-style refresh |
|---|---|---|
| none or 1 | builds the desktop once, already with the new frame | writes the same two values, or nothing |
| 2 / none | updates the taskbar in place | brings the frame |
| 2 / 3 | nothing | brings the frame |

- **Never raise `look` in `kizzos-look`.** kizzOS 0.2 resets the desktop for any number but 2, so going back would lose the pins. Raise `bar` and add an in-place step.

## The taskbar from kizz-taskbar
It works with our looks unchanged. kizzOS sets `iconSpacing` -1, which only suits the margins of `kizz-mix`, so **our six Plasma themes have exactly the same
margins** in `tasks.svg` and `panel-background.svg`. `kizz-style` therefore has nothing to change or restore in the panel. A test checks the numbers.
If kizz-taskbar changes its margins, change `TASK_MARGINS` and the panel hints in `makethemes.py` too.

## Files
```
system_files/usr/bin/kizz-style
system_files/etc/xdg/autostart/kizz-style.desktop
system_files/etc/xdg/kwinrc                                          changed copy: frame
system_files/usr/share/plasma/look-and-feel/org.kizzos.desktop/contents/defaults    changed copy: frame
system_files/usr/share/plasma/look-and-feel/org.kizzos.{bare,current,gummy,glass,aqua,goo}/
system_files/usr/share/plasma/desktoptheme/kizz-{bare,current,gummy,glass,aqua,goo}/
system_files/usr/share/plasma/wallpapers/org.kizzos.scene/
system_files/usr/share/aurorae/themes/Kizz{Mix,Gummy,Glass,Aqua,Goo}{,Light}/
system_files/usr/share/color-schemes/, wallpapers/                   one per look
build_files/makestyles.py, scenes/, previews/                        used while the image is built
tools/makethemes.py, makepreviews.py                                 only for changing the drawings
tests/
```
`org.kizzos.desktop/contents/defaults` starts from kizz-taskbar's copy, so it has both changes: `kizz-mix` and the frame.

## Merge steps
1. **Merge kizz-taskbar first.** Then copy `system_files` and `build_files` over the ones in `kizzos`. Put `tests` in `tests/kizz-styles` and `tools` in `tools/kizz-styles`.
2. `build.sh`: add `/usr/bin/kizz-style` to the first `chmod 0755` line. Delete the line `dnf5 remove -y librsvg2-tools` under "Wallpaper", and after the `makeicons.py` line add:
   ```bash
   # The other looks: pictures, previews and icon colors
   python3 /ctx/makestyles.py
   dnf5 remove -y librsvg2-tools
   ```
   It has to come after `makeicons.py`, because it recolors those icons. It stops the build if the icons changed too much for that.
3. `Containerfile`: no change. New packages: none.
4. `build.yml`, in "Quick tests":
   ```bash
   python3 tests/kizz-styles/test_style.py
   python3 tests/kizz-styles/test_themes.py
   ```
   and after "Check the result":
   ```bash
   sudo podman run --rm -v "$PWD/tests/kizz-styles:/t:ro,z" "${IMAGE}:${TAG}" bash /t/check_image.sh
   ```
5. First-time setup on weak computers: `kizz-style effects light`.
6. Control Center: see above.

## Tests
| Test | Needs | Result |
|---|---|---|
| `test_style.py` | Python | 24 passed here, on Windows, with a stand-in for Plasma. It fails and kills a switch at every single step and compares before and after |
| `test_themes.py` | Python | 13 passed here. Lowest text contrast: 4.60 in color schemes, 4.82 in window titles, 5.07 in panels and popups, the last two also over pure black and white |
| `check_image.sh` | the finished image | **not run**, only `bash -n`. Uses Plasma's real tools, but no desktop |

The frames, buttons, panels, scenes and previews were put together in headless Edge and looked at. Edge is not Qt, and `rsvg-convert` hasn't drawn them yet.

## Not the same as the mockup
**All looks**
- The taskbar's shape, position and Start menu stay those of the user's panel. Only colors, edge and corners change. So: no text taskbar in Bare, no big orb in Glass, no Start with eyes in Goo.
- No clock or other gadgets on the desktop. No special fonts: a look would replace the font size the user chose.
- Buttons don't grow when pointed at. A pinned window gets no colored border or title, only its button changes.
- Menus, buttons and boxes inside apps are Breeze's shapes in our colors.

**Single looks**
- Your mix: title bar isn't see-through (blur is off in kizzOS).
- Current and Bare: Breeze's window buttons.
- Gummy: outline 3 px, shadow 6 instead of 7 px. Panel has no hard shadow.
- Glass, Aqua, Goo: one color along the sides instead of a gradient, because KWin stretches them. Glass buttons float instead of hanging from the top edge.
- Goo: no jelly windows and no bubbles that pop when clicked. The sun doesn't move.
- Glass: panel and popups are dark red with white text; app windows are light.

**Light**
- The taskbar's shadow in Your mix stays (it is part of `kizz-mix`), and taskbar icons still get bigger when pointed at, but without movement.
- Apps that draw their own window frame, such as many GNOME apps, keep their shadow.

**Other**
- "Reset layout" in KDE's settings together with one of our six looks gives KDE's standard taskbar.
- An accent color the user chose stays and replaces the look's highlight. That mix isn't covered by the contrast test.

## A wallpaper that can't be loaded
Plasma accepts it, shows black and only says so in the log. So after changing a wallpaper, `kizz-style` waits a second and looks for
"loading the wallpaper" in the user's journal. If it's there, the switch is undone and says so. If the journal can't be read, nothing is reported.

## Not proven yet
On a test computer or in the CI virtual machine:
1. `check_image.sh` passes in the built image.
2. Every look appears completely without logging out: colors in open apps, icons, panel, frame, wallpaper.
3. `kizz-style` can read and write the wallpaper through Plasma (`evaluateScript` with `busctl`), with two screens too.
4. The round buttons: all states, pin on and off, maximize and restore, at 100, 125 and 150%. No thin lines between the pieces, corners clean.
5. Blur starts with Glass, Aqua and Goo and only covers the window's shape. It stops with Light.
6. Resizing, memory and processor use on the i3-7100U, Full and Light, compared with Breeze.
7. The two QML files of `org.kizzos.scene` load, move, and stop behind a maximized window. `journalctl --user -b | grep scene`.
8. Panel and popups with each theme, icons at the same size as in Your mix, text readable in the tray and calendar.
9. Pins, shortcuts, an own wallpaper and an own cursor survive all seven looks, Undo, and a logout.
10. An update from look version 2 and from 3 brings the round buttons, also with the desktop on Light.
11. The lock and login screens. We changed nothing there.
