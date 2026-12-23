#!/usr/bin/env bash
# With the real systemd: does it take our service, and does it ask again after "not a good moment" (exit code 75)?
# Needs root and a running systemd, so it's for GitHub's machine. It installs the service there under another name
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
unit=$here/../../system_files/usr/lib/systemd/system/kizzos-update-when.service
name=kizz-test-when; file=/etc/systemd/system/$name.service; tmp=$(mktemp -d); chmod 0755 "$tmp"
trap 'systemctl stop $name 2>/dev/null || true; rm -rf "$file" "$tmp"; systemctl daemon-reload' EXIT
fail() { echo "FAILED: $1"; systemctl status --no-pager $name || true; journalctl --no-pager -u $name | tail -20; exit 1; }
show() { systemctl show $name -p "$1" --value; }

# Says "not now" twice, then goes ahead
printf '#!/usr/bin/bash\necho x >> %s/tries\n[ "$(wc -l < %s/tries)" -ge 3 ] || exit 75\n' "$tmp" "$tmp" > "$tmp/when"; chmod 0755 "$tmp/when"
sed -e "s|^ExecStart=.*|ExecStart=$tmp/when|" -e '/^ConditionPathExists=/d' -e 's|^RestartSec=.*|RestartSec=4s|' "$unit" > "$file"
grep -q "^ExecStart=$tmp/when" "$file" && grep -q '^RestartSec=4s' "$file" || fail "the service file changed, so this test has to change too"
systemctl daemon-reload
[ "$(show LoadState)" = loaded ] || fail "systemd refuses the service: $(show LoadState)"

systemctl start $name || fail "it couldn't be started"
sleep 2
[ "$(wc -l < "$tmp/tries")" = 1 ] || fail "it didn't wait before the next try"
[ "$(show ActiveState) $(show SubState)" = "activating auto-restart" ] || fail "it doesn't wait for the next try"
systemctl is-failed --quiet $name && fail "waiting counts as a failure"
sleep 12
[ "$(wc -l < "$tmp/tries")" = 3 ] || fail "it tried $(wc -l < "$tmp/tries") times, wanted 3"
sleep 5
[ "$(wc -l < "$tmp/tries")" = 3 ] || fail "it goes on after it went ahead"
[ "$(show ActiveState) $(show Result)" = "inactive success" ] || fail "it didn't end well"
echo "update-when with the real systemd: all checks passed"
