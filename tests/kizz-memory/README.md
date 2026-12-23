# Memory of our own desktop parts

Measures `plasmashell` with our Start menu, background, taskbar effect and theme, and with KDE's own in their place, one at a time and all
together. Each version runs three times in a different order. "saves" is the difference between the middle values. Look at the single
rounds too: if they overlap with those of `ours`, the difference is noise.

It isn't part of the normal build. As root on Linux with KVM, podman, QEMU and OVMF, from the top folder of the repository:
```bash
sudo podman build --build-arg IMAGE=ghcr.io/kizzness/kizzos:testing -t localhost/kizz-memory -f tests/kizz-memory/Containerfile tests
sudo bash tests/boot.sh localhost/kizz-memory memory memory
```
It takes about half an hour. The table is at the end of the output, and `shots/` has a picture of each version. Without a machine:
`python3 tests/kizz-memory/test_measure.py`.

For our background, compare `ours` with `plain-colour` from the same run. In 0.5 that was 55 MB. `flow-no-pictures` shows how much of it
isn't the pictures.

## Limits
- The test machine has no graphics card, so it draws with the processor and keeps pictures in normal memory. The laptop's numbers differ.
- The Start menu is never opened here. Opening it uses more, with ours and with KDE's.
- `no-taskbar-pop` puts KDE's small spacer in its place, so the taskbar keeps the same number of parts.
