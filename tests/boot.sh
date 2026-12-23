#!/usr/bin/env bash
# Installs an image on a virtual disk, starts it, takes screenshots. Usage: boot.sh IMAGE NAME [desktop]
set -euo pipefail
image=$1; name=$2; mode=${3:-setup}
out="$PWD/shots"; mkdir -p "$out"
. "$(dirname "$0")/machine.sh"
make_disk "$image" "$name" 24G
start_machine "$name" "$out"

python3 tests/drive.py "$PWD/$name.sock" "$out" "$name" "$mode" || result=$?
stop_machine "$name"
chmod -R a+rX "$out" # made by root, read by the upload step
exit "${result:-0}"
