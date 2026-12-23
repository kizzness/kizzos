# kizzOS: Fedora 45 with KDE Plasma, minus the junk, plus our look.
FROM scratch AS ctx
COPY build_files /
COPY system_files /system_files

# Our own apps, compiled and tested here so the build tools never end up in the system
FROM registry.fedoraproject.org/fedora:45 AS apps
RUN dnf5 install -y cmake ninja-build gcc-c++ extra-cmake-modules qt6-qtbase-devel qt6-qtdeclarative-devel \
    kf6-kio-devel kf6-kcoreaddons-devel kf6-kdbusaddons-devel dbus-daemon google-noto-sans-fonts
COPY apps /src
RUN set -e; for app in /src/*/; do \
      name=$(basename "$app"); \
      cmake -S "$app" -B "/build/$name" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_CXX_FLAGS="-include climits"; \
      cmake --build "/build/$name"; \
      ctest --test-dir "/build/$name" --output-on-failure; \
      DESTDIR=/out cmake --install "/build/$name" --strip; \
    done

# KDE's first setup screen with our name on it
FROM registry.fedoraproject.org/fedora:45 AS welcome
COPY build_files/welcome /welcome
RUN bash /welcome/build.sh /out || { echo "::warning::Welcome screen not built. This image keeps Fedora's"; mkdir -p /out/usr; }

FROM ghcr.io/ublue-os/kinoite-main:45

COPY --from=apps /out/usr /usr
COPY --from=welcome /out/usr /usr
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    bash /ctx/build.sh

RUN bootc container lint
