#!/usr/bin/env bash
# Updates a machine from the released kizzOS to a new image. Needs root, KVM, podman, skopeo, QEMU and OVMF.
# Usage: upgrade.sh NEW ROUTE     ROUTE is released (the kizzOS that computers have now) or fedora (plain Kinoite, like the laptop)
# NEW is NAME@sha256:... in a registry, or the name of an image on this machine
# Settings: BREAK=1 lets the update go wrong in several ways instead (breaking.py), with PART=drive, power or many (ten updates and ten times back), ROLLBACK=0 leaves out going back, ALLOW_FAILED="a.service b.service", MIN_FREE_GB
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../machine.sh"
new=$1; route=$2; name=upgrade
out="$PWD/shots"; store="$PWD/$name-registry"; mkdir -p "$out" "$store"
registry_image=quay.io/libpod/registry@sha256:e642e8604d305a3b82c8c1807b5df7a1a84cc650d57a60f9c5c2b78efec54b3f
port=5000; local_repo=localhost:$port/kizzos

fail() { echo "FAILED: $1" | tee "$out/upgrade-result.txt"; exit 1; }
clean_up() {
  stop_machine "$name"
  podman rm -f kizz-test-registry >/dev/null 2>&1 || true
  rm -rf "$store"
  chmod -R a+rX "$out" # made by root, read by the upload step
}
trap clean_up EXIT
echo "FAILED: the test was cut off before it had a result" > "$out/upgrade-result.txt"

from() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["from"][sys.argv[2]][sys.argv[3]])' "$here/versions.json" "$route" "$1"; }
digest() { skopeo inspect --raw --tls-verify=false "docker://$1" | sha256sum | sed 's/^\([0-9a-f]*\).*/sha256:\1/'; }
copy() { # a connection that drops halfway isn't tried again by skopeo itself
  for try in 1 2 3; do
    timeout 20m skopeo copy --retry-times 3 --preserve-digests --src-tls-verify="$3" --dest-tls-verify=false "docker://$1" "docker://$2" && return
    echo "Copying $1 failed, try $try"; sleep 10
  done
  return 1
}

[ -w /dev/kvm ] || fail "this machine can't run virtual machines fast enough (no KVM). Nothing was checked"
free=$(df --output=avail -BG "$PWD" | tail -1 | tr -dc 0-9)
[ "$free" -ge "${MIN_FREE_GB:-40}" ] || fail "only $free GB of disk space is free, ${MIN_FREE_GB:-40} are needed. Nothing was checked"

source=$(from image) && follows=$(from follows) || fail "versions.json doesn't know the route $route"
[[ "$source" == *@sha256:* || "$route" = fedora ]] || fail "versions.json has no digest for the released image"

echo "== Test registry"
podman rm -f kizz-test-registry >/dev/null 2>&1 || true
for try in 1 2 3; do timeout 5m podman pull -q "$registry_image" && break; echo "The test registry couldn't be fetched, try $try"; sleep 10; done
podman image exists "$registry_image" || fail "the test registry couldn't be fetched. Nothing was checked"
podman run -d --name kizz-test-registry -p "127.0.0.1:$port:5000" -v "$store:/var/lib/registry" "$registry_image"
for _ in $(seq 30); do curl -fs "http://localhost:$port/v2/" >/dev/null && break; sleep 1; done
curl -fs "http://localhost:$port/v2/" >/dev/null || fail "the test registry didn't start. Nothing was checked"

echo "== Images"
copy "$source" "$local_repo:old" true || fail "the released image couldn't be fetched. Nothing was checked"
if [[ "$new" == *@sha256:* ]]; then
  copy "$new" "$local_repo:new" true || fail "the new image couldn't be fetched. Nothing was checked"
else
  timeout 30m podman push --tls-verify=false "$new" "docker://$local_repo:new" || fail "there is no image $new to test. Nothing was checked"
fi
new_digest=$(digest "$local_repo:new"); old=$(digest "$local_repo:old")
echo "Old image:      $old ($source)"; echo "New image:      $new_digest"
if [[ "$source" == *@sha256:* ]]; then [ "$old" = "${source##*@}" ]; fi || fail "the released image changed while it was copied"
if [[ "$new" == *@sha256:* ]]; then [ "$new_digest" = "${new##*@}" ] || fail "the new image changed while it was copied"; fi
[ "$new_digest" != "$old" ] || fail "both images are the same ($old), so this would test nothing"

echo "== Disk with the released version"
copy "$local_repo:old" "$local_repo:testing" false
podman pull -q --tls-verify=false "$local_repo@$old"
make_disk "$local_repo@$old" "$name" 40G --target-imgref "$follows" || fail "the released version couldn't be installed. Nothing was checked"
podman rmi -f "$local_repo@$old" >/dev/null || true # its space is needed for the update

echo "== Start"
# The helper is handed over by the virtual hardware (systemd credentials), so neither image is changed
credential() { printf 'type=11,value=io.systemd.credential.binary:%s=%s' "$1" "$(base64 -w0)"; }
start_machine "$name" "$out" \
  -device virtio-serial-pci -chardev "socket,id=helper,path=$PWD/$name.helper,server=on,wait=off" \
  -device virtserialport,chardev=helper,name=org.kizzos.test \
  -smbios "$(credential kizz-test-helper < "$here/guest.py")" \
  -smbios "$(credential systemd.extra-unit.kizz-test-helper.service < "$here/guest.service")" \
  -smbios "$(printf '[Unit]\nWants=kizz-test-helper.service\n' | credential systemd.unit-dropin.multi-user.target)"

more=(); [ "${ROLLBACK:-1}" = 1 ] || more+=(--no-rollback)
script=upgrade.py
if [ "${BREAK:-0}" = 1 ]; then script=breaking.py; more+=(--minutes 125 --damage "python3 '$here/damage.py' '$store' $old $new_digest"); fi
if [ "${SIGNIN:-0}" = 1 ]; then script=signin.py; fi # types a password, before and after
if [ "${SIGNIN:-0}" = retry ]; then script=retry.py; fi # a wrong password and then the right one, many times, in the older version
# shellcheck disable=SC2086
python3 "$here/$script" --folder "$PWD" --name "$name" --route "$route" --out "$out" --old "$old" --new "$new_digest" \
  --registry "10.0.2.2:$port/kizzos" "${more[@]}" --allow-failed ${ALLOW_FAILED:-} \
  --offer "skopeo copy --preserve-digests --src-tls-verify=false --dest-tls-verify=false docker://$local_repo:new docker://$local_repo:testing"
