# kizzOS

A light, clean desktop system built on Fedora 45 and KDE Plasma. Early test version.

- `Containerfile`: the base and the build
- `build_files/`: build script and wallpaper source
- `system_files/`: files copied into the system as they are
- `.github/workflows/build.yml`: builds and checks the image, then uploads it as `testing`

kizzOS is not affiliated with or endorsed by the Fedora Project.

## Convert a test machine

**This takes over the whole computer.** Only use it on a freshly installed Fedora with nothing to keep. Untested so far.

```bash
sudo podman run --rm --privileged --pid=host \
  -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v /:/target \
  --security-opt label=type:unconfined_t \
  ghcr.io/kizzness/kizzos:testing \
  bootc install to-existing-root
```
