#!/usr/bin/env bash
# Runs inside the built image, with KDE's own tools. Changes nothing but a temporary folder.
set -euo pipefail
apps=/usr/share/applications
for pair in org.kde.dolphin=Files org.kde.discover='App Store' org.kde.konsole=Terminal systemsettings=Settings \
            org.kde.spectacle='Snipping Tool' org.kde.gwenview=Photos org.kde.haruna='Video Player' org.kde.kamoso=Camera \
            org.kde.kwrite=Notepad org.kde.ark='Zip Files'; do
  grep -qxF "Name=${pair#*=}" "$apps/${pair%%=*}.desktop" || { echo "wrong name: $pair"; exit 1; }
done
grep -q '^Keywords=.*Dolphin' "$apps/org.kde.dolphin.desktop"
if command -v desktop-file-validate >/dev/null; then
  desktop-file-validate "$apps"/org.kizzos.{windows-program,help}.desktop
fi

export HOME; HOME=$(mktemp -d)
export QT_QPA_PLATFORM=offscreen
# Must be our type for a program, a file with nothing in it, and capital letters
printf 'MZ%0100d' 0 > "$HOME/a.exe"; : > "$HOME/b.exe"; cp "$HOME/a.exe" "$HOME/C.EXE"
for file in a.exe b.exe C.EXE; do
  kind=$(kmimetypefinder "$HOME/$file")
  echo "$file: $kind"
  [[ $kind == application/x-kizzos-windows-program* ]]
done
for kind in application/x-kizzos-windows-program application/x-msi; do
  [ "$(XDG_CURRENT_DESKTOP=KDE xdg-mime query default $kind)" = org.kizzos.windows-program.desktop ]
done
test -x /usr/libexec/kizzos-windows-program
command -v kdialog plasma-discover konsole flatpak xdg-open
echo "plain names: ok"
