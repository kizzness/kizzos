# Update test: from plain Fedora or the released kizzOS to a new image

Starts a virtual machine with the released kizzOS (now 0.3), sets it up like a user would, updates it the way the laptop does, and checks
that nothing of the user's is lost. Then it goes back a version and checks again.

Written against `kizzos` at commit `0eea01d` (build.yml with separate build, startup and publish jobs).

## Two routes, run as separate jobs
- **`fedora`**, the laptop's own route: plain Fedora Kinoite 45 with a user, `bootc switch`, restart, back to Fedora, forward again.
- **`released`**: the kizzOS that computers have now, with a user's own settings, updated by `kizzos-update.service`, back again, forward again.

### Route `fedora`
| Part | What happens | What is checked |
|---|---|---|
| 1 | Installs `quay.io/fedora/fedora-kinoite:45`, makes the user, who signs in and writes a file | It is Fedora |
| 2 | `bootc switch ghcr.io/kizzness/kizzos:testing` | The new image waits for the restart |
| 3 | Restart, nothing is typed | Exactly the new image and the right update source. Account, password entry, groups and file are the same. No first setup screen. Taskbar, theme, colours, window frame, pins, shortcuts, services. A real window has a title bar |
| 4 | Logs out and in | Nothing changed a second time |
| 5 | Control Center's "undo" helper, restart | Fedora's image runs, the user is signed in, account and file are the same, windows have title bars, no error boxes |
| 6 | `bootc rollback`, restart | kizzOS as it was in part 4 |

### Route `released`
| Part | What happens | What is checked |
|---|---|---|
| Before | Copies both images into a registry on the runner, prints both digests | The digests differ and didn't change on the way |
| 1 | Installs the released version and starts it. Makes the test user, restarts, logs in | It has the right name, is exactly the pinned image, and follows `ghcr.io/kizzness/kizzos:testing`. Its look is set up |
| 2 | Removes one pinned app, adds one, changes the order; adds a widget; sets two shortcuts, a wallpaper from the home folder, a colour scheme, an app for text files; writes a file. Logs out and in | All of that stayed on the released version. If not, the test stops |
| 3 | Moves the tag to the new image and starts `kizzos-update.service` | The service worked and the new image waits for the restart |
| 4 | Logs out, restarts, waits for the look update | Exactly the new image runs. Pins and order, widgets, shortcuts, wallpaper, colours, file and installed apps are the same. Look version, taskbar parts, theme and window frame are the new ones. No failed services |
| 5 | Logs out and in | Nothing changed a second time |
| 6 | Control Center's "undo" helper (pauses updates, then `bootc rollback`), restart | Exactly the released image runs, the desktop starts, the user's settings are still there. Windows have title bars, no error boxes |
| 7 | Forward, switch to Aqua, back, forward again | Title bars, no error boxes, pins, widgets, theme, frame and colours each time |

Every result is `passed`, `FAILED` or `NOT CHECKED`. If the test has to stop, the parts after it are `NOT CHECKED` and the run fails.
A run with only `NOT CHECKED` gaps ends with "PASSED, BUT INCOMPLETE". A setting that can't be read counts as failed.

Both routes also run `tests/power.sh` in every version: the power modes answer and can be switched, and nothing of `tuned` is left in
the new one. If the chosen mode changes with the update, the end of the result file says so.

## How to run it
As root on Linux with KVM, podman, skopeo, QEMU, OVMF and Python, from the top folder of the repository:
```bash
sudo bash tests/kizz-upgrade/upgrade.sh ghcr.io/kizzness/kizzos@sha256:... fedora   # an image in a registry
sudo bash tests/kizz-upgrade/upgrade.sh localhost/kizzos:new released               # an image on this machine
sudo ROLLBACK=0 bash tests/kizz-upgrade/upgrade.sh ...                       # without going back
sudo ALLOW_FAILED="name.service" bash tests/kizz-upgrade/upgrade.sh ...      # accept a known failed service (reported as NOT CHECKED)
```
Results are in `shots/`: `upgrade-result.txt`, and for each part a screenshot, the settings as text and JSON, and the journal's errors.
Start with `upgrade-2-before-settings.txt` and `upgrade-4-after-settings.txt`.

Without a virtual machine: `python3 tests/kizz-upgrade/test_upgrade.py`.

## Test-only additions
Neither image is changed. An update replaces everything that came with the old image, so a user built into the image, as in
`Containerfile.boot`, would disappear with the update. The additions are made on the machine instead, where the laptop's own user lives too:
1. **A helper service** that runs the test's commands as root or as the test user. The virtual hardware hands it over at each start (systemd
   credentials), so it isn't stored on the disk. It listens only on a line to the test program.
2. **The user `tester`**, in the wheel group, without a password, logged in automatically. The setup screen is off. Same commands as the startup test.
3. **`/etc/containers/registries.conf.d/zz-kizz-test.conf`**, which sends requests for `ghcr.io/kizzness/kizzos` to the runner's registry.
4. Two start options that send messages to the serial port, as in `boot.sh`.

## Where it differs from the laptop
- The registry is on the runner, over plain HTTP. The tag's name and the image's own signature rules stay the same, but the download from GitHub and its certificate aren't tested.
- The machine is installed from Fedora's image. The laptop was installed from the USB stick, which can record its source differently, and has a longer history. `bootc switch` refuses if packages were added with `rpm-ostree install`.
- The test starts the update service itself instead of waiting for the daily timer.
- Login is automatic. After logging out, the login screen is restarted to log in again. Password and wallet aren't tested.
- Virtual hardware: no graphics driver, Wi-Fi, battery or Secure Boot.

## In build.yml
The matrix job `update` runs `upgrade.sh "$TESTED" released` (it was `0.2`). After a release only `versions.json` has to change.

## Changing the "from" version after a release
Edit `versions.json`:
1. `from`, `released`: name, image with its digest, commit and look version of the version that computers have now. The digest is the one given to `release.yml`.
2. `to`: what the next version should have. `name` has to match PRETTY_NAME in `build_files/build.sh`. `widgets` are the taskbar parts that
   have to be there once. `new_widgets` are only those the released version doesn't have yet, with the
    widget each one takes over from (`null`: none).

Always write the digest, never a tag.

The look version is read from `kizzos-taskbar-version` (3). `kizzos-look-version` has to stay 2: 0.2 and 0.3 rebuild the desktop for any other number.

## Known failures of the test machine
`mcelog.service` and `grub-boot-success.service` are accepted, but only with the exact reason in `compare.py` (`VM_ONLY`).
Nothing is accepted for `bootloader-update.service`. Going back from 0.3 to 0.2 fails there, because 0.2's older bootupd can't read the
newer one's state file. From 0.3 on both sides have the newer one, so going back has to be clean.

## Seen in real runs (23 December 2026)
- `fedora` to 0.3: passed, 54 checks and one accepted failure.
- 0.2 to 0.3: 87 checks passed, 3 failed, all three about services: `mcelog` and `grub-boot-success` as above, and `bootloader-update` in 0.2 after going back.

## Not proven yet
0.3 as the starting version: tested only with the pretend laptop (`test_upgrade.py`). The machine is still not the laptop, see above.

## Updates that go wrong
`BREAK=1 PART=drive upgrade.sh NEW released` (or `PART=power`) runs `breaking.py` instead: a damaged download, a full drive, and power cuts during the download, before the restart and at three moments of the restart. After each one the machine has to start a whole version with a working desktop, and in the end the update has to work. `.github/workflows/break-update.yml` does it for any image that was built.

Not covered: a drive that lost data it had already confirmed. A power cut here is a reset of the virtual machine, so everything the drive took is kept. A version that starts badly is stage 8 of the normal test.
