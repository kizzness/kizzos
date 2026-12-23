# Update test: from plain Fedora or the released kizzOS to a new image

Starts a virtual machine with the released kizzOS 0.2, sets it up like a user would, updates it the way the laptop does, and checks
that nothing of the user's is lost. Then it goes back a version and checks again.

Written against `kizzos` at commit `0eea01d` (build.yml with separate build, startup and publish jobs).

## Two routes, run as separate jobs
- **`fedora`**, the laptop's own route: plain Fedora Kinoite 45 with a user, `bootc switch`, restart, back to Fedora, forward again.
- **`0.2`**: the released kizzOS with a user's own settings, updated by `kizzos-update.service`, back to 0.2, forward again.

### Route `fedora`
| Part | What happens | What is checked |
|---|---|---|
| 1 | Installs `quay.io/fedora/fedora-kinoite:45`, makes the user, who signs in and writes a file | It is Fedora |
| 2 | `bootc switch ghcr.io/kizzness/kizzos:testing` | The new image waits for the restart |
| 3 | Restart, nothing is typed | Exactly the new image and the right update source. Account, password entry, groups and file are the same. No first setup screen. Taskbar, theme, colours, window frame, pins, shortcuts, services. A real window has a title bar |
| 4 | Logs out and in | Nothing changed a second time |
| 5 | Control Center's "undo" helper, restart | Fedora's image runs, the user is signed in, account and file are the same, windows have title bars, no error boxes |
| 6 | `bootc rollback`, restart | kizzOS as it was in part 4 |

### Route `0.2`
| Part | What happens | What is checked |
|---|---|---|
| Before | Copies both images into a registry on the runner, prints both digests | The digests differ and didn't change on the way |
| 1 | Installs 0.2 and starts it. Makes the test user, restarts, logs in | It is 0.2, exactly the pinned image, and follows `ghcr.io/kizzness/kizzos:testing`. Its look is set up |
| 2 | Removes one pinned app, adds one, changes the order; adds a widget; sets two shortcuts, a wallpaper from the home folder, a colour scheme; writes a file. Logs out and in | All of that stayed on 0.2. If not, the test stops |
| 3 | Moves the tag to the new image and starts `kizzos-update.service` | The service worked and the new image waits for the restart |
| 4 | Logs out, restarts, waits for the look update | Exactly the new image runs. Pins and order, widgets, shortcuts, wallpaper, colours, file and installed apps are the same. Look version, new taskbar parts, theme and window frame are the new ones. No failed services |
| 5 | Logs out and in | Nothing changed a second time |
| 6 | Control Center's "undo" helper (pauses updates, then `bootc rollback`), restart | Exactly the 0.2 image runs, the desktop starts, the user's settings are still there. Windows have title bars, no error boxes |
| 7 | Forward, switch to Aqua, back to 0.2, forward again | Title bars, no error boxes, pins, widgets, theme, frame and colours each time |

Every result is `passed`, `FAILED` or `NOT CHECKED`. If the test has to stop, the parts after it are `NOT CHECKED` and the run fails.
A run with only `NOT CHECKED` gaps ends with "PASSED, BUT INCOMPLETE". A setting that can't be read counts as failed.

## How to run it
As root on Linux with KVM, podman, skopeo, QEMU, OVMF and Python, from the top folder of the repository:
```bash
sudo bash tests/kizz-upgrade/upgrade.sh ghcr.io/kizzness/kizzos@sha256:... fedora   # an image in a registry
sudo bash tests/kizz-upgrade/upgrade.sh localhost/kizzos:new 0.2                    # an image on this machine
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

## Merge steps
1. Copy `tests/machine.sh`, `tests/screen.py`, `tests/test-user.sh` and the folder `tests/kizz-upgrade` into the repository's `tests`.
2. `git apply merge/shared-functions.patch`. `boot.sh`, `drive.py` and `Containerfile.boot` then use the shared files instead of their own copies.
   The code was moved, not changed. The update test also works without this patch; there would just be two copies.
3. `git apply merge/build.yml.patch`. It does this:
   - Quick tests: adds `python3 tests/kizz-upgrade/test_upgrade.py`
   - `startup`: adds `fedora` and `update` to the matrix, with a limit of 130 minutes for these two
   - doesn't fetch the image with podman for these two, because they fetch both images themselves
   - adds the steps that run `upgrade.sh "$TESTED" fedora` and `upgrade.sh "$TESTED" 0.2`
4. `release.yml` needs no change: it only takes the digest of an image that passed.

If a patch no longer fits, make the same changes by hand; both are short.

**When to run it:** for every image that is built, as this does. The image that gets released is one of those, unchanged, so a run only
"before a release" could be forgotten. It runs beside the other startup tests. If it turns out too slow, set `ROLLBACK=0` for pushes, but
then run it in full before each release.

**Needs on the runner:** 40 GB free (checked at the start) and KVM (also checked). The machine's disk can grow to 40 GB. The driver stops itself
after 95 minutes. How long a run really takes and how much space it uses hasn't been measured.

## Changing the "from" version after a release
Edit `versions.json`:
1. `from`, `0.2`: name, image with its digest, commit and look version of the version that computers have now. The digest is the one given to `release.yml`, or:
   `skopeo inspect --format '{{.Digest}}' docker://ghcr.io/kizzness/kizzos:testing`
2. `to`: what the next version should have. If the look version doesn't change, use the same numbers and an empty `new_widgets` list.

Always write the digest, never a tag. Keep a lasting tag such as `0.2` on each released image, so a clean-up of old images can't remove it.

**Where the 0.2 digest comes from:** the build's owner gave it. On 23 December 2026 (UTC) the registry listed it as `testing`, `next` and
`45-20261223`. The image was made at 05:47 UTC, during the successful build of commit `afe3936`, whose build script writes "kizzOS 0.2".
The registry's own labels don't say 0.2, so the test also checks the name inside the running machine.

## Needs these changes in 0.3
Without them, going back fails: `kizzos-look` from `kizz-taskbar` (keeps the look version at 2) and `kizz-keep` (keeps the looks for older versions).

## Tested here
On Windows, without a virtual machine: 22 tests of the comparison, the helper's messages and the order of the parts with a pretend laptop,
including lost pin, changed order, reset colour, lost shortcut, unreadable settings, failed service, failed download and missing update.
`upgrade.sh` ran with pretend podman, skopeo and QEMU. The two Plasma scripts ran in Edge with pretend panels. Shell and Python syntax is fine
and both patches apply.

## Not proven yet
**The virtual machine part has never run.** The first real run has to show:
1. The helper service starts from the credentials, and SELinux lets it work.
2. bootc installs the released image with exactly its registry digest. If podman changes it, "exactly the released image" fails.
3. The redirect to the runner's registry works for `bootc upgrade`.
4. The test user can be made on the running system, and logging in again works by restarting the login screen.
5. The commands for shortcuts, wallpaper and colours work from the helper. They were checked against KDE's source, not run.
6. Reading the settings works in real Plasma, and widgets keep their numbers after logging in again.
7. 0.2 has no failed services in a virtual machine. If it has, the check fails and says so.
8. The time limits, 40 GB and the starter apps' 15 minutes are enough. These are guesses.
9. GitHub accepts `build.yml` after the patch. There was no YAML checker here.
10. The new version's window frame has the name in `versions.json`. It was read from the source.
11. The title bar check: a KWin script writes the height to the journal. Never run in real KWin.
12. `bootc switch` from the Fedora image, and `/usr/local` staying the same between Fedora and kizzOS.
