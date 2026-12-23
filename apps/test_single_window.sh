#!/usr/bin/env bash
# Runs inside dbus-run-session: starting the app twice must leave exactly one running.
set -euo pipefail
export HOME=$(mktemp -d)
export XDG_CONFIG_HOME=$HOME/config XDG_DATA_HOME=$HOME/data XDG_STATE_HOME=$HOME/state XDG_CACHE_HOME=$HOME/cache
first=
trap '[ -z "$first" ] || kill "$first" 2>/dev/null || true; rm -rf "$HOME"' EXIT
name="org.kizzos.$(basename "$1")"
owned() { dbus-send --session --print-reply=literal --dest=org.freedesktop.DBus / org.freedesktop.DBus.NameHasOwner "string:$name" | grep -q true; }

"$1" & first=$!
for _ in $(seq 40); do owned && break; sleep 0.25; done
owned || { echo "the first one never registered $name"; exit 1; }
sleep 2

code=0; timeout 20 "$1" || code=$?
[ "$code" = 0 ] || { echo "the second one should end by itself with 0, got $code"; exit 1; }
kill -0 "$first" || { echo "the first one is gone"; exit 1; }
echo "single window: passed"
