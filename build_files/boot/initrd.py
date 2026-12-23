#!/usr/bin/env python3
"""Adds a few pictures to a finished startup image (initramfs) without rebuilding it.

The Linux kernel unpacks every archive it finds in the file, one after the other. So ours goes behind the tested one,
which stays exactly as it was, byte for byte. If the kernel can't read ours, it says so in its log and starts
with everything the first archive had. See unpack_to_rootfs() and do_populate_rootfs() in Linux's init/initramfs.c.

initrd.py list FILE     what is in it, one line per file
"""
import hashlib
import os
import pathlib
import stat
import subprocess
import sys

# Same settings as dracut uses, because this kernel is known to read those. Each: first bytes, pack, unpack
KINDS = {
    "zstd": (b"\x28\xb5\x2f\xfd", ["zstd", "-q", "-15", "-c"], ["zstd", "-q", "-d", "-c"]),
    "gzip": (b"\x1f\x8b", ["gzip", "-n", "-9", "-c"], ["gzip", "-d", "-c"]),
}
THEME, CONF = "usr/share/plymouth/themes/kizz/", "etc/plymouth/plymouthd.conf"
# Without these our theme can't work, or there is nothing to fall back to
NEEDED = ("usr/share/plymouth/plymouthd.defaults", "usr/share/plymouth/themes/bgrt/bgrt.plymouth",
          "usr/share/plymouth/themes/text/text.plymouth", "*/plymouthd", "*/plymouth/two-step.so", "*/plymouth/text.so")


class Refused(Exception):
    """Something isn't as expected. Nothing was changed."""


# Reading

def pad(n):
    return -n % 4


def entries(read, what):
    """The files of every archive in an unpacked stream: (archive number, name, mode, content, names it goes by)."""
    archive, at = 0, 0

    def take(n):
        nonlocal at
        data = read(n)
        if len(data) != n:
            raise Refused(f"{what} ends in the middle of a file")
        at += n
        return data

    while True:
        start = read(1)
        at += len(start)
        if not start:
            return
        if start == b"\0":
            continue  # filling between two archives
        head = start + take(109)
        if head[:6] not in (b"070701", b"070702") or (at - 110) % 4:
            raise Refused(f"{what} has something in it that isn't an archive")
        try:
            field = [int(head[6 + 8 * i:14 + 8 * i], 16) for i in range(13)]
        except ValueError:
            raise Refused(f"{what} has a damaged file header")
        mode, size, length = field[1], field[6], field[11]
        name = take(length)[:-1].decode("utf-8", "surrogateescape")
        take(pad(110 + length))
        content = take(size)
        take(pad(size))
        if name == "TRAILER!!!":
            archive += 1
            continue
        yield archive, name[2:] if name.startswith("./") else name, mode, content, field[4]


def main_part(data):
    """Where the packed main archive starts, and how it is packed. In front of it is only the processor's microcode, not packed."""
    at = 0
    while data[at:at + 6] in (b"070701", b"070702"):
        while True:
            try:
                size, length = int(data[at + 54:at + 62], 16), int(data[at + 94:at + 102], 16)
            except ValueError:
                raise Refused("the microcode part is damaged")
            name = data[at + 110:at + 109 + length]
            at += 110 + length
            at += pad(at)
            at += size
            at += pad(at)
            if at >= len(data):
                raise Refused("there is no packed main part")
            if name == b"TRAILER!!!":
                break
        while data[at:at + 1] == b"\0":
            at += 1
    for kind, (magic, _, _) in KINDS.items():
        if data[at:at + len(magic)] == magic:
            return at, kind
    raise Refused("the main part is packed in a way this script doesn't know")


def contents(path):
    """name -> (mode, checksum, names it goes by), one dictionary for each archive in the main part."""
    data = pathlib.Path(path).read_bytes()
    at, kind = main_part(data)
    # From a file and not through a second pipe, so neither side can wait for the other
    with open(path, "rb") as source:
        os.lseek(source.fileno(), at, os.SEEK_SET)
        unpack = subprocess.Popen(KINDS[kind][2], stdin=source, stdout=subprocess.PIPE)
        out = []
        try:
            for archive, name, mode, content, links in entries(unpack.stdout.read, "the main part"):
                while len(out) <= archive:
                    out.append({})
                out[archive][name] = (mode, hashlib.sha256(content).hexdigest(), links)
        finally:
            unpack.stdout.close()
            code = unpack.wait()
    if code:
        raise Refused(f"{KINDS[kind][2][0]} couldn't unpack it")
    return out, kind


# Writing

def archive(files, folders):
    """An archive in the kernel's own format. Always the same bytes for the same files."""
    out = bytearray()

    def add(name, mode, content, number):
        raw = name.encode() + b"\0"
        out.extend(b"070701" + b"".join(b"%08X" % n for n in (
            number, mode, 0, 0, 1 if stat.S_ISREG(mode) else 2, 0, len(content), 0, 0, 0, 0, len(raw), 0)) + raw)
        out.extend(b"\0" * pad(len(out)))
        out.extend(content)
        out.extend(b"\0" * pad(len(out)))

    number = 0
    for number, name in enumerate(sorted(folders), 1):
        add(name, stat.S_IFDIR | 0o755, b"", number)
    for number, name in enumerate(sorted(files), number + 1):
        add(name, stat.S_IFREG | 0o644, files[name], number)
    add("TRAILER!!!", 0, b"", 0)
    return bytes(out)


def missing_folders(names, there):
    """Folders that have to be made. One that exists isn't mentioned at all, so nothing about it can change."""
    new = set()
    for name in names:
        parts = name.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            folder = "/".join(parts[:i])
            if folder not in there:
                new.add(folder)
            elif not stat.S_ISDIR(there[folder][0]):
                raise Refused(f"{folder} isn't a normal folder in there")
    return new


def add(path, files):
    """Puts the files (name -> content) behind what is in the startup image. All or nothing."""
    path = pathlib.Path(path)
    for name in files:
        if not (name.startswith(THEME) or name == CONF) or ".." in name.split("/"):
            raise Refused(f"{name} is not a file this script may add")
    before, kind = contents(path)
    if len(before) != 1:
        raise Refused(f"it has {len(before)} archives instead of 1. Was this already done?")
    there = before[0]
    for need in NEEDED:
        if not (need in there or need[0] == "*" and any(n.endswith(need[1:]) for n in there)):
            raise Refused(f"{need} isn't in it")
    for name in files:
        if name in there and not stat.S_ISREG(there[name][0]):
            raise Refused(f"{name} isn't a normal file in there")
        # dracut links equal files to each other. Writing one would then change the other too
        if name in there and there[name][2] > 1:
            raise Refused(f"{name} shares its content with another file in there")
    folders = missing_folders(files, there)
    ours = subprocess.run(KINDS[kind][1], input=archive(files, folders), stdout=subprocess.PIPE, check=True).stdout

    old = path.read_bytes()
    part = path.with_name(".kizz-initramfs")
    try:
        part.write_bytes(old + ours)
        os.chmod(part, stat.S_IMODE(path.stat().st_mode))
        # Now read the result from the start, the way the kernel will
        after, _ = contents(part)
        wanted = {n: hashlib.sha256(c).hexdigest() for n, c in files.items()}
        if len(after) != 2 or after[0] != there:
            raise Refused("the first archive didn't stay as it was")
        if {n: c for n, (m, c, _) in after[1].items() if stat.S_ISREG(m)} != wanted or {n for n, (m, _, _) in after[1].items() if stat.S_ISDIR(m)} != folders:
            raise Refused("our archive can't be read back")
        with open(part, "rb") as f:
            if f.read(len(old)) != old:
                raise Refused("the first archive didn't stay as it was")
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)
    return len(old), len(ours)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "list":
        sys.exit(__doc__)
    for number, group in enumerate(contents(sys.argv[2])[0]):
        for name, (mode, _, _) in group.items():
            print(number, stat.filemode(mode), name)
