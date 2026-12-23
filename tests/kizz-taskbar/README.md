# kizzOS taskbar

The floating, hiding bottom taskbar from the "Your mix" mockup: a 60 px bar with round icons that pop out when pointed at.

## Route: KDE's own taskbar, a theme, and one small helper
KDE's Icons-Only Task Manager (`org.kde.plasma.icontasks`) stays the taskbar. We don't copy or replace it, so grouping, previews,
pinning, badges, Win+1 to 9, keyboard use and screen reader names all remain KDE's code.

| Part | Does |
|---|---|
| Settings (layout script) | bottom, floating, hidden until the mouse gets there, 60 px high, 50 px per app, a click on a group shows its windows |
| Plasma theme `kizz-mix` | bar, edge, shadow, the pill behind the active app, slanted marks, 10 px of space around the bar |
| Helper widget `org.kizzos.taskbarpop` | the pop, the big round Start button, icons at 37 px instead of 32 |

**Why a helper at all:** neither settings nor a theme can move or enlarge an icon. A theme only supplies background pictures, and
KDE's button has no size setting for hover (`Task.qml`).

**Why not our own copy of the taskbar:** in 6.8 it is compiled into a plugin with private C++ parts, so a copy would have to be
rebuilt for every Plasma update, and a mismatch means no taskbar at all. The helper is about 260 lines of QML, sits hidden in the
panel, finds KDE's buttons and enlarges the icon inside them. **The price:** it relies on names inside KDE's widget, which KDE may change.
Then icons stop popping and Start turns into a plain, smaller button, but the taskbar keeps working.

**Upkeep:** run `tests/test_upstream.py` against KDE's source for the Plasma version in the image. It names what changed.

## What Plasma 6.8.4's source says
Read at tag `v6.8.4` of plasma-desktop, plasma-workspace and libplasma, plus ksvg and kirigami 6.33.0-rc1.

| Fact | Where |
|---|---|
| Icons-only is the same plugin with another ID | `plasma-desktop/applets/icontasks/metadata.json` (`X-Plasma-RootPath`) |
| All settings; none for icon size or hover size | `plasma-desktop/applets/taskmanager/main.xml` |
| Width = bar height + theme margins x `iconSpacing` | `.../taskmanager/qml/code/LayoutMetrics.js` |
| States and hover looks a theme can draw | `.../taskmanager/qml/Task.qml`, `qml/code/TaskTools.js` |
| Win+1 to 9 | `.../taskmanager/backend.cpp` |
| Space around a floating bar comes from the theme and belongs to the panel's window, so a popped icon isn't cut off | `plasma-desktop/desktoppackage/contents/views/Panel.qml`, `plasma-workspace/shell/panelview.cpp` |
| A hiding bar always floats | same `Panel.qml` |
| Hidden widgets take no room and don't keep the bar open | `plasma-desktop/containments/panel/AppletContainer.qml`, `libplasma/src/plasma/private/containment_p.cpp` |
| Resetting a layout deletes the old one, pins included | `plasma-workspace/shell/shellcorona.cpp`, `loadLookAndFeelDefaultLayout` |
| Animations off is reported as 1 ms | `libplasma/src/declarativeimports/kirigamiplasmastyle/units.cpp` |

## Files
Copy `system_files` over the one in `kizzos`. Under `usr/share/plasma` unless the path says otherwise:

- new: `desktoptheme/kizz-mix/`, `plasmoids/org.kizzos.taskbarpop/`
- new: `/usr/share/kizzos/taskbar-keep-pins.js` and `taskbar-update.js`

**Changed copies of existing files:**

| File | Change |
|---|---|
| `look-and-feel/org.kizzos.desktop/contents/defaults` | Plasma theme `default` is now `kizz-mix` |
| `look-and-feel/org.kizzos.desktop/contents/layouts/org.kde.plasma.desktop-layout.js` | height 52 to 60, `iconSpacing` -1, group click shows windows, the helper, pins carried over |
| `/usr/libexec/kizzos-look` | version 3, keeps pins, updates version 2 in place, can switch looks |

## Merge steps
1. Copy `system_files`, put `tests` in `tests/kizz-taskbar` and `tools/make_theme.py` in `build_files`. The drawings are already made; the script is only for changing them.
2. `build.sh` and `Containerfile`: no change. The existing `chmod` line covers `kizzos-look`. No new packages.
3. `build.yml`, in "Quick tests":
   ```bash
   python3 tests/kizz-taskbar/test_theme.py
   node tests/kizz-taskbar/test_layout.js
   bash tests/kizz-taskbar/test_look.sh
   ```
4. `build.yml`, a new step after "Build". These lines haven't run yet:
   ```bash
   v=$(sudo podman run --rm "${IMAGE}:${TAG}" rpm -q --qf '%{VERSION}' plasma-desktop)
   mkdir kde
   for r in plasma-desktop plasma-workspace libplasma; do git clone -q --depth 1 -b "v$v" "https://github.com/KDE/$r" "kde/$r"; done
   python3 tests/kizz-taskbar/test_upstream.py kde
   sudo podman run --rm "${IMAGE}:${TAG}" bash -c 'command -v qdbus-qt6 kreadconfig6 plasma-apply-desktoptheme plasma-apply-lookandfeel'
   # The pop with real Qt and Kirigami
   cp -r system_files/usr/share/plasma/plasmoids/org.kizzos.taskbarpop/contents/ui tests/kizz-taskbar/ui
   sudo podman run --rm -v "$PWD/tests/kizz-taskbar:/t:ro,z" registry.fedoraproject.org/fedora:45 bash -c '
     dnf5 install -y qt6-qtdeclarative-devel kf6-kirigami breeze-icon-theme
     QT_QPA_PLATFORM=offscreen /usr/lib64/qt6/bin/qmltestrunner -input /t/tst_pop.qml'
   ```

## For the other looks
**This taskbar:** in the layout script, on a bottom panel with height 60:
```js
var tasks = bar.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("iconSpacing", -1);
tasks.writeConfig("groupedTaskVisualization", 1);
bar.addWidget("org.kizzos.taskbarpop");
```
and `[plasmarc][Theme] name=kizz-mix` in `defaults`. With another theme the pop still works; -1 is only right for `kizz-mix`, so leave
`iconSpacing` out there.

**A plain one:** the same `org.kde.plasma.icontasks` without `org.kizzos.taskbarpop`, with any theme. For text buttons, as in Bare, use
`org.kde.plasma.taskmanager`.

**Keeping pins:** copy the `pins`/`kept` block from our layout script into each look's layout script, and switch with
`/usr/libexec/kizzos-look org.kizzos.NAME`. Switching in KDE's own settings with "desktop layout" ticked still resets the pins, as it does in any Plasma.

## What happens to someone who already runs kizzOS
- **Look version 2:** the desktop isn't rebuilt. Pins, order, extra widgets and hiding stay. The bar goes from 52 to 60 px, the helper is added, and the theme changes only if it was still KDE's default. Spacing and group click change only if the user never set them. A bar with a height the user picked keeps it, but `kizz-mix` can't go below 58 px.
- **Plain Fedora or look version 1:** the layout is still rebuilt once, as before, but changed pins now carry over. If they can't be read, nothing is reset and it tries again at the next login.
- Pins come from the first taskbar that has changed ones. Other panels and widgets are lost in a rebuild, as before.

## Cost, speed and access
- No timers of ours. A pop is one animation of an icon's size, about 170 ms at normal speed and half that at kizzOS's current setting. With animations off it jumps straight there.
- No blur. The shadow is a fixed picture.
- For Light effects without any pop: remove the helper widget from the panel.
- Moving through the panel by keyboard (KDE: Win+Alt+P, then arrows) pops the focused icon and draws a ring on Start. Names and actions for screen readers are KDE's, untouched.

## Not the same as the mockup
- Pops grow from the bottom edge, so an icon rises about 8 px instead of 9.
- Apps start about 4 px further left. Tray and clock use KDE's own spacing and symbols, and there is a "show desktop" strip at the right end as in Windows 10.
- The bar's color follows the color scheme (#21171a instead of #1c1416), so text stays readable with other schemes.
- An icon with a number badge pops slightly less sharp.
- Apps outside our icon theme show their own icon without the dark disc. That belongs in the icon theme, not here.
- Added because the mockup doesn't cover them: amber mark when an app wants attention, second small mark for several windows, thin progress line.
- The pop and round Start only happen on a bottom bar. The mark sits at the bottom of the button on side and top bars too.
- KDE's spacing setting shows no choice for -1. Picking one there spreads the icons out.

## Tests
| Test | Needs | Result |
|---|---|---|
| `test_theme.py` | Python | 6 passed here |
| `test_look.sh` | bash, pretend KDE commands | 7 passed here, in Git Bash |
| `test_layout.js` | node, pretend Plasma | 7 passed here, in Edge because there is no node. The node start-up lines haven't run |
| `test_upstream.py` | KDE's source | all 34 found in 6.8.4; also fails as it should when a name is changed |
| `tst_pop.qml` | Qt and Kirigami | **not run** |

The drawings were put together in Edge at the sizes Plasma should use and compared with the mockup by eye. Edge is not Qt.

## Not proven yet
Nothing here has run in Plasma, and the QML has never been loaded by Qt, not even for a syntax check. On a test machine:
1. The bar looks right, also at 125% and 150% screen scaling, with no gaps between the pieces.
2. Icons pop, return, and stay sharp. Open and close apps quickly while pointing at them.
3. Start is round, opens on click and on the Windows key, and shows a ring while open.
4. `journalctl --user -b | grep taskbarpop` shows no errors.
5. Previews, drag to reorder, pin and unpin, a badge, a download's progress, Win+1 to 9.
6. `iconSpacing` -1 gives 50 px per app. If KDE ever refuses it, icons are only further apart.
7. A user of version 2 with changed pins still has them after the update, and so does someone coming from plain Fedora.
8. Orca reads the same names as before. Win+Alt+P, then arrows.
9. Processor use with the bar hidden and shown is the same as with the helper removed.
