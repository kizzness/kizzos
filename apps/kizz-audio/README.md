# Kizz Audio

The simple page: pick the output and the microphone, set their volume, and set the volume of each app. C++20 and Qt 6 Quick.

`--demo` shows sample data and changes nothing. `--screenshot FILE` saves a picture and quits.

## How it works
Everything runs as the user. There is no admin helper.

| Part | Program | Package |
|---|---|---|
| Reading devices, apps and volumes, every 2 seconds | `pw-dump` | `pipewire-utils` |
| Default device, volume, mute | `wpctl` | `wireplumber` |
| Reset | `systemctl --user` | `systemd` |
| Game and chat channels | `systemd-run --user`, `pw-loopback` | `systemd`, `pipewire-utils` |

- **Why not `pactl`:** version 17.0, the one in Fedora 45, can't write non-English letters in its JSON output. A headset called "Zoé" would lose its name.
  Later code fixes that; whether Fedora added the fix wasn't checked.
- An app that plays several sounds is one row. Changing it changes all of them.
- Setting a volume gives left and right the same loudness, because `wpctl` works that way.
- Names of apps and devices are shown as plain text. Commands only get numbers and device names from PipeWire's own list, never through a shell.

## Reset sound
Turns the game and chat channels off, clears failed starts, restarts `pipewire`, `wireplumber` and `pipewire-pulse`, waits up to
about 10 seconds for an output, unmutes it and raises it to 30% if it was lower. It deletes nothing. It can't fix a broken file in
`~/.config/pipewire` or `~/.config/wireplumber`. An app that is muted by itself stays muted, and shows it in the list.

## Game and chat
Two extra outputs made by `pw-loopback`, the way PipeWire's own loopback page describes. They play on the output that was in use when
they were turned on. They write no settings and are gone after "Turn off", a reset or signing out. Until sending apps to a device
is built, each app has to be pointed at Game or Chat in its own settings, so it only helps apps that have such a setting.

## Needed from RM
1. **Check in the image build:** `rpm -q pipewire-utils wireplumber`, and install `pipewire-utils` if it's missing.
2. Control Center's "Sound" button can open `kizz-audio` instead of the settings page, if wanted.

## Later
Equalizer, noise removal, sending apps to a device, sample rate and delay, live meters, profiles.

## Not proven yet
- **It has never been compiled.** There is no compiler on the PC it was written on. No tests have run.
- The sample in `tests/sample.json` is written by hand from `pw-dump`'s source, not recorded on a real computer.
- Whether the base image already has `pipewire-utils`. Its package list couldn't be read.
- Reset, and how apps behave after it. Some have to be closed and opened again.
- Game and Chat: their volume, the extra delay, and what happens when the headset is unplugged.
- How much processor time reading every 2 seconds costs on the weak laptop.
