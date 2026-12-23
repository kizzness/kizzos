#!/usr/bin/env python3
"""Damages the parts of the new image that the old one doesn't have, in the test registry. Running it again repairs them.
   damage.py REGISTRY-FOLDER OLD-DIGEST NEW-DIGEST"""
import json
import pathlib
import sys


def blob(store, digest):
    kind, _, name = digest.partition(":")
    return pathlib.Path(store) / "docker/registry/v2/blobs" / kind / name[:2] / name / "data"


def layers(store, digest):
    found = json.loads(blob(store, digest).read_bytes())
    if "manifests" in found:  # a list for several kinds of computers, only one of them was copied
        return {layer for m in found["manifests"] if blob(store, m["digest"]).exists() for layer in layers(store, m["digest"])}
    return {layer["digest"] for layer in found["layers"]}


def flip(path):
    """Turns 4 KB in the middle around. Doing it twice gives the old content"""
    with open(path, "r+b") as f:
        size = f.seek(0, 2)
        f.seek(size // 2)
        part = f.read(4096)
        f.seek(size // 2)
        f.write(bytes(b ^ 0xFF for b in part))


def main(store, old, new):
    changed = sorted(layers(store, new) - layers(store, old))
    if not changed:
        sys.exit("The new image has no part of its own, so nothing can be damaged")
    for digest in changed:
        flip(blob(store, digest))
    print(f"Turned around a piece of {len(changed)} parts", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
