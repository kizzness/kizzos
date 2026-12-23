#!/usr/bin/env bash
# Checks the admin helper with pretend systemctl and bootc. Needs no admin rights.
set -euo pipefail
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/bin"
# Same script, with its two fixed paths pointed at the test folder
sed -e "s|^PATH=.*|PATH=$tmp/bin:/usr/bin|" -e "s|^paused=.*|paused=$tmp/state/updates-paused|" -e "s|^went_back=.*|went_back=$tmp/state/went-back|" "$1" > "$tmp/helper"
grep -q "$tmp/bin" "$tmp/helper"; [ "$(grep -c "$tmp/state" "$tmp/helper")" = 2 ]
for name in systemctl bootc; do
  printf '#!/usr/bin/env bash\necho "%s $*" >> "%s/log"\n[ ! -e "%s/fail-%s" ]\n' "$name" "$tmp" "$tmp" "$name" > "$tmp/bin/$name"
done
chmod +x "$tmp/bin/"*
go() { code=0; bash "$tmp/helper" "$@" 2>/dev/null || code=$?; }
is() { [ "$1" = "$2" ] || { echo "line ${BASH_LINENO[0]}: got '$1', wanted '$2'"; exit 1; }; }

go; is $code 2
go "check; id"; is $code 2
go check extra; is $code 2
[ ! -e "$tmp/log" ]

go check; is $code 0; is "$(tail -1 "$tmp/log")" "systemctl start kizzos-update.service"
touch "$tmp/fail-bootc"; go undo; is $code 4; [ ! -e "$tmp/state/updates-paused" ]
rm "$tmp/fail-bootc"
# If the updater can't be stopped, nothing is undone and updates aren't left paused
rm "$tmp/log"; touch "$tmp/fail-systemctl"; go undo; is $code 4; [ ! -e "$tmp/state/updates-paused" ]
is "$(cat "$tmp/log")" "systemctl stop kizzos-update.service"
rm "$tmp/fail-systemctl"; go undo; is $code 0; [ -e "$tmp/state/updates-paused" ]
is "$(tail -1 "$tmp/log")" "bootc rollback"
go check; is $code 3
go resume; is $code 0; [ ! -e "$tmp/state/updates-paused" ]

# The note about a version that didn't start goes when updates are turned on, and only then
echo '{}' > "$tmp/state/went-back"; touch "$tmp/state/updates-paused" "$tmp/state/starts.json"
go check; is $code 3; go undo; is $code 0; [ -e "$tmp/state/went-back" ]
go resume; is $code 0; [ ! -e "$tmp/state/went-back" ]; [ ! -e "$tmp/state/updates-paused" ]; [ -e "$tmp/state/starts.json" ]
# A link is removed, what it points to stays
echo keep > "$tmp/keep"; ln -s "$tmp/keep" "$tmp/state/went-back"
go resume; is $code 0; [ ! -L "$tmp/state/went-back" ]; [ ! -e "$tmp/state/went-back" ]; is "$(cat "$tmp/keep")" keep
# Something odd there: updates are still turned on
mkdir "$tmp/state/went-back"; echo keep > "$tmp/state/went-back/x"; touch "$tmp/state/updates-paused"
go resume; is $code 0; [ ! -e "$tmp/state/updates-paused" ]; [ -e "$tmp/state/went-back/x" ]
echo "helper: all checks passed"
