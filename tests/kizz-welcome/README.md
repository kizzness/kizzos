# Welcome screen

The first screen on a new kizzOS computer says "Welcome to **kizzOS**" on our red wallpaper, instead of "Welcome to
**Plasma Desktop**" on Fedora's. The account setup behind it stays Fedora's.

| Part | Where | What it does |
|---|---|---|
| `build_files/welcome/welcome.patch` | build only | Changes one line of the first screen |
| `build_files/welcome/build.sh`, `check.py` | build only | Builds Fedora's own `plasma-setup` source with that line, in a throwaway stage |
| `build_files/welcome/install.sh` | build only | Swaps in the one program that holds the screen, `/usr/libexec/plasma-setup` |
| `system_files/usr/lib/tmpfiles.d/kizz-welcome.conf` | `/usr/lib/tmpfiles.d/` | Makes the screen find our wallpaper |
| `tests/test_welcome.py` | `tests/kizz-welcome/` | Tests |

## Merge steps
1. Copy `build_files/welcome` and `system_files` into the project, and `tests/test_welcome.py` to `tests/kizz-welcome/`.
2. `Containerfile`: add this stage after the `apps` stage:
   ```dockerfile
   # KDE's first setup screen with our name on it
   FROM registry.fedoraproject.org/fedora:45 AS welcome
   COPY build_files/welcome /welcome
   RUN bash /welcome/build.sh /out || { echo "::warning::Welcome screen not built. This image keeps Fedora's"; mkdir -p /out/usr; }
   ```
   and this line after `COPY --from=apps /out/usr /usr`:
   ```dockerfile
   COPY --from=welcome /out/usr /usr
   ```
3. `build_files/build.sh`: at the very end, so after the wallpaper and the name:
   ```bash
   bash /ctx/welcome/install.sh || echo "::warning::This image keeps Fedora's welcome screen"
   ```
   The `||` parts matter: one line of text must never hold back a system update. `install.sh` replaces Fedora's program only
   after all its checks have passed. After a failure an unused copy can stay in `/usr/libexec/kizz-welcome`; it does no harm.
4. `.github/workflows/build.yml`, under "Quick tests":
   ```bash
   python3 tests/kizz-welcome/test_welcome.py
   ```
5. Look at the `fresh-*.png` screenshots from "Start it fresh and look for the setup screen".

## Where KDE's version comes from
plasma-setup 6.8.4, the version in Fedora 45.
- **Text:** fixed in `src/qml/LandingComponent.qml`, lines 134-136, as a translatable sentence. No setting or os-release value
  changes it. The file is compiled into `/usr/libexec/plasma-setup` (`src/CMakeLists.txt`, lines 45-59).
- **"Powered by" at the bottom** and the last page use `NAME` from os-release (`src/initialstartutil.cpp`, line 27), so they already
  say kizzOS.
- **Wallpaper:** a fixed file name in the same QML file, lines 52-69. Fedora's `plasma-setup-load-default-wallpaper.patch` points it
  at `wallpapers/Default/contents/images/5120x2880.jxl`. It is searched for in the user's data folder first, then the system's.
- **User:** a temporary `plasma-setup` user with its home in `/run/plasma-setup` (`files/plasma-setup-sysuser.conf` and
  `files/plasma-setup-tmpfiles.conf.in`), signed in automatically by `src/bootutil/bootutil.cpp`, lines 82-87.

## Why it's done this way
- **Wallpaper: only links.** They live in the temporary user's own data folder. No Fedora file changes and no picture is added.
  The links are named `.jxl` but point to our PNG. Qt checks the content when the name is wrong.
- **Text: a build-time change,** because nothing else covers English. Edited translation files would work for other languages, but
  KDE's translation code never opens one for American English (`klocalizedstring.cpp`, `translateRaw`).
- **Languages:** the sentence stays KDE's, and only the bold name in it is replaced, with `NAME` from os-release. Languages without a
  translation show English, as before.
- **Updates:** every image build starts again from Fedora's current source. If the line has moved, a
  picture name changed, versions differ or the program doesn't start, the build warns and the image keeps Fedora's screen.

## Tests
```bash
python3 tests/test_welcome.py
```
With the real source, this also tries the patch and all its translations:
```bash
KIZZ_SETUP_SRC=/path/to/plasma-setup KIZZ_SETUP_SPEC=/path/to/plasma-setup.spec python3 tests/test_welcome.py
```

## Known limits
- **With Plasma 6.9 the old text will probably come back,** with a warning in the build log. KDE's development version already moves the sentence to `modules/prepareutil/prepareutil.cpp`
  (`welcomeGreetings`) and rotates it through all languages. The patch has to be redone then.
- The same happens while the base image is behind Fedora's newest plasma-setup version. The next build after it catches up has our text again.
- Catalan keeps an article made for the old name: "a l'kizzOS". Turkish and a few others can have a slightly wrong ending.

## Not proven yet
- The new screen has never been seen. The compile, the program and the links have not run on Fedora or in Plasma.
- **Our line and the picture names in the finished image.** No output means they are there:
  ```bash
  podman run --rm -v "$PWD/build_files/welcome:/w:ro,z" IMAGE python3 /w/check.py /usr/libexec/plasma-setup
  ```
- **The links.** This should list four links:
  ```bash
  podman run --rm IMAGE bash -c 'systemd-sysusers; systemd-tmpfiles --create --prefix=/run/plasma-setup; find /run/plasma-setup/.local -type l -ls'
  ```
- **Creating an account with our build.** Go through the whole setup once in the test machine and sign in.
- **Another language.** Pick German, go back to the first screen, and check that it says "Willkommen bei kizzOS".

## Sources
- https://invent.kde.org/plasma/plasma-setup, tag v6.8.4
- https://src.fedoraproject.org/rpms/plasma-setup, branch f45, version 6.8.4-2
- https://invent.kde.org/frameworks/ki18n, tag v6.33.0, `src/i18n/klocalizedstring.cpp`
- https://github.com/qt/qtbase, tag v6.11.0, `src/gui/image/qimagereader.cpp` and `src/corelib/io/qstandardpaths_unix.cpp`
- https://github.com/systemd/systemd, tag v260, `src/tmpfiles/tmpfiles.c`
