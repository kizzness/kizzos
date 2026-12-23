# Kizz Task Manager

Says in plain words what is using the PC, why, and what each app is doing.

C++20 and Qt 6 Quick. It runs as the normal user, without a root helper. Anything it can't read is shown as a dash, never as 0.

## Packages (Fedora 45)

Checked by `.github/workflows/taskmanager.yml`, which builds in a clean `fedora:45` container, then installs only the runtime list in a second one and runs the app there.

Build:

    cmake ninja-build gcc-c++ qt6-qtbase-devel qt6-qtdeclarative-devel

Runtime:

    qt6-qtbase-gui qt6-qtdeclarative qt6-qtsvg

Also needed at runtime, and part of any Plasma desktop: `qt6-qtwayland`, a font and an icon theme. CI doesn't use Wayland, so `qt6-qtwayland` is not checked there.

## Build

    cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
    cmake --build build
    ctest --test-dir build --output-on-failure
    DESTDIR=/somewhere cmake --install build --strip

Installs `/usr/bin/kizz-taskmanager` and `/usr/share/applications/org.kizzos.TaskManager.desktop`. Add `-DBUILD_TESTING=OFF` to skip the tests.

As a stage in a Containerfile:

    FROM registry.fedoraproject.org/fedora:45 AS taskmanager
    RUN dnf -y install --setopt=install_weak_deps=False cmake ninja-build gcc-c++ qt6-qtbase-devel qt6-qtdeclarative-devel
    COPY apps/kizz-taskmanager /src
    RUN cmake -S /src -B /build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
        && cmake --build /build && DESTDIR=/out cmake --install /build --strip

    # in the final stage
    COPY --from=taskmanager /out/usr /usr

## Options

| Option | What it does |
|---|---|
| `--tab apps\|guard\|startup\|history` | Opens on that tab |
| `--demo`, `--scene busy\|calm` | Shows sample data. Buttons change nothing |
| `--screenshot FILE` | Saves a picture of the window and quits. Fails if the interface reports a warning |
| `--size 960x600` | Window size |
| `--say 16` | Without a window: measures for 16 seconds and prints the answer at the top as JSON |

Keys: Ctrl+1 to Ctrl+4 switch tabs. In the app list, Up and Down choose, Right and Left unfold and fold, Delete asks to close.

## Where things are

- `src/core`: collector, grouping, verdict rules, actions, startup entries. No Qt. Reads any folder shaped like `/proc`, so tests use fake ones.
- `src/ui`: the window and what connects it to the core.
- `tests`: one file per part. `smoke_real` runs against the real `/proc`.

## What the signs mean

- A dash: the number could not be read.
- `~`: counted roughly. Memory shared between processes is included more than once.
- `+`: some parts are hidden, so the real number may be higher.

## Known limits

- Network use can't be split by app. That needs a root helper.
- It can't see windows, sound or unsaved work. Leftovers are recognised only when a known helper (browser tab, crash reporter, Wine service) runs without its main program.
- NVIDIA's own driver shares no numbers per app, so those stay a dash.
- Lowering priority can't be undone without special rights. It lasts until the app is opened again.
- History covers only the time the window is open.
- Background Guard only watches.
