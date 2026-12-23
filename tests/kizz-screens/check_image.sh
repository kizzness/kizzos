#!/usr/bin/env bash
# Runs inside the finished image: are our lock and sign-in screens in place, and can the image's own Qt and Plasma load them?
#   podman run --rm -v "$PWD/tests/kizz-screens:/t:ro,z" -v "$PWD/shots:/out:z" IMAGE bash /t/check_image.sh
set -euo pipefail
fail() { echo "FAILED: $*"; exit 1; }
lock=/usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen
grep -q 'source: "kizz/LockScreenUi.qml"' "$lock/LockScreen.qml" || fail "the lock screen is KDE's"
test -s "$lock/kizz/SessionManagementScreen.qml" || fail "the lock screen's files"
grep -qx 'ExecStart=/usr/libexec/kizzos-signin' /usr/lib/systemd/user/plasma-login.service.d/50-kizzos.conf || fail "the sign-in screen is KDE's"
test -x /usr/libexec/kizzos-signin || fail "the program that watches the sign-in screen"
# rpm always reports LockScreen.qml, so its result says nothing. The dates are all the same in these images
changed=$(rpm -V --nomtime plasma-desktop | grep /lockscreen/ | grep -v '/LockScreen.qml$' || true)
[ -z "$changed" ] || fail "KDE's own lock screen was changed too: $changed"
rpm -q plasma-desktop plasma-login-manager qt6-qtdeclarative
dnf5 install -y -q qt6-qtdeclarative-devel # qmltestrunner, only for this test
export QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software HOME=/tmp/home; mkdir -p "$HOME"
/usr/lib64/qt6/bin/qmltestrunner -import /usr/share/kizzos/signin -input /t/tst_screens.qml
ls -l /out
