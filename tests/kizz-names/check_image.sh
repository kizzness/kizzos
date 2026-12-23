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
# Text opens in Notepad, code in the Code Editor, each by its real file and with the same folders of settings as at login
opens() { XDG_CURRENT_DESKTOP=KDE XDG_CONFIG_DIRS=/usr/share/kde-settings/kde-profile/default/xdg:/etc/xdg xdg-mime query default "$1"; }
printf 'Hello\n' > "$HOME/a.txt"; printf 'print("Hello")\n' > "$HOME/a.py"; printf '{"a": 1}\n' > "$HOME/a.json"
printf 'print("Hello")\n' > "$HOME/a.lua"; printf 'int main(void) { return 0; }\n' > "$HOME/a.c"; printf '#!/bin/sh\necho\n' > "$HOME/a.sh"
for pair in a.txt=kwrite a.py=kate a.json=kate a.lua=kate a.c=kate a.sh=kate; do
  kind=$(kmimetypefinder "$HOME/${pair%%=*}" | head -1); app=$(opens "$kind")
  echo "${pair%%=*}: $kind opens in $app"
  [ "$app" = "org.kde.${pair#*=}.desktop" ]
done
mkdir -p "$HOME/.config"; printf '[Default Applications]\ntext/plain=org.kde.kate.desktop\n' > "$HOME/.config/mimeapps.list"
[ "$(opens text/plain)" = org.kde.kate.desktop ] || { echo "someone's own choice doesn't win"; exit 1; }
rm "$HOME/.config/mimeapps.list"
test -x /usr/libexec/kizzos-windows-program
command -v kdialog plasma-discover konsole flatpak xdg-open
echo "plain names: ok"
