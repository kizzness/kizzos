#!/usr/bin/env python3
"""Who did a test machine talk to? Reads the recording QEMU makes of its network (a pcap file) and lists the names.
  contacts.py FILE.pcap [START UNTIL]      seconds since the first packet, to look at only a part

Names come from DNS questions, from the start of encrypted connections (SNI) and from plain HTTP. An address nobody asked
a name for is listed too. What was said inside of encrypted connections can't be seen."""
import collections, ipaddress, pathlib, struct, sys

# What is known, and why. The longest ending that fits counts
KNOWN = {
    "fedoraproject.org": "Fedora: checks if there is internet (login pages of hotspots), and packages",
    "flathub.org": "App Store: apps and their updates", "flatpak.org": "App Store",
    "ghcr.io": "kizzOS updates", "pkg-containers.githubusercontent.com": "kizzOS updates",
    "clamav.net": "Kizz Scan: the threat list", "pool.ntp.org": "the clock",
    "brave.com": "the browser", "bravesoftware.com": "the browser", "brave.software": "the browser",
    "ecb.europa.eu": "Search in Start: exchange rates, for questions like 5 usd in eur",
    "kde.org": "KDE: add-on lists of the App Store", "fwupd.org": "firmware updates", "odrs.gnome.org": "App Store: ratings",
}
LOCAL = (".local", ".arpa", ".lan", ".home", ".internal", "localdomain")


def packets(data):
    order = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">", b"\x4d\x3c\xb2\xa1": "<", b"\xa1\xb2\x3c\x4d": ">"}.get(data[:4])
    if not order:
        raise SystemExit("This isn't a pcap file")
    small, at = (1e9 if data[:4] in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d") else 1e6), 24
    while at + 16 <= len(data):
        sec, part, size, full = struct.unpack(order + "4I", data[at:at + 16])
        if at + 16 + size > len(data):
            return  # cut off at the end, because the machine was switched off
        yield sec + part / small, data[at + 16:at + 16 + size], full
        at += 16 + size


def layers(frame):
    """(protocol, from, to, from port, to port, content) or None"""
    kind, rest = int.from_bytes(frame[12:14], "big"), frame[14:]
    if kind == 0x0800 and len(rest) >= 20:
        if int.from_bytes(rest[6:8], "big") & 0x1FFF:
            return None  # a later piece of a split packet has no ports
        proto, a, b, body = rest[9], rest[12:16], rest[16:20], rest[(rest[0] & 15) * 4:int.from_bytes(rest[2:4], "big") or None]
    elif kind == 0x86DD and len(rest) >= 40:
        proto, a, b, body = rest[6], rest[8:24], rest[24:40], rest[40:]
    else:
        return None
    if proto not in (6, 17) or len(body) < 8:
        return None
    skip = 8 if proto == 17 else (body[12] >> 4) * 4 if len(body) > 12 else 20
    return ("tcp" if proto == 6 else "udp", ipaddress.ip_address(a), ipaddress.ip_address(b),
            int.from_bytes(body[:2], "big"), int.from_bytes(body[2:4], "big"), body[skip:])


def dns_name(data, at):
    parts, jumps = [], 0
    while at < len(data) and data[at]:
        if data[at] >= 0xC0:
            jumps += 1
            if jumps > 20 or at + 1 >= len(data):
                break
            at = (data[at] & 0x3F) << 8 | data[at + 1]
            continue
        parts.append(data[at + 1:at + 1 + data[at]].decode("ascii", "replace"))
        at += 1 + data[at]
    return ".".join(parts).lower()


def dns_answers(data):
    """(name asked for, addresses in the answer, other names for it)"""
    asked, answers = struct.unpack(">2H", data[4:8])
    name, at, found, others = dns_name(data, 12), 12, [], []

    def skip(at):
        while at < len(data) and data[at]:
            if data[at] >= 0xC0:
                return at + 2
            at += 1 + data[at]
        return at + 1
    for _ in range(asked):
        at = skip(at) + 4
    for _ in range(answers):
        at = skip(at)
        if at + 10 > len(data):
            break
        kind, _, _, size = struct.unpack(">2HIH", data[at:at + 10])
        address = data[at + 10:at + 10 + size]
        if kind in (1, 28) and len(address) == size and size in (4, 16):
            found.append(ipaddress.ip_address(address))
        elif kind == 5 and len(address) == size:
            others.append(dns_name(data, at + 10))
        at += 10 + size
    return name, found, others


def sni(data):
    """The name at the start of an encrypted connection"""
    try:
        if data[0] != 22 or data[5] != 1:
            return None
        at = 43 + 1 + data[43]
        at += 2 + int.from_bytes(data[at:at + 2], "big")
        at += 1 + data[at]
        end, at = at + 2 + int.from_bytes(data[at:at + 2], "big"), at + 2
        while at + 4 <= end:
            kind, size = struct.unpack(">2H", data[at:at + 4])
            if kind == 0:
                return data[at + 9:at + 4 + size].decode("ascii").lower()
            at += 4 + size
    except (IndexError, struct.error, UnicodeDecodeError):
        pass
    return None


def why(name):
    parts = name.split(".")
    return next((KNOWN[end] for i in range(len(parts)) if (end := ".".join(parts[i:])) in KNOWN), None)


def contacts(data, start=0, until=float("inf")):
    """({name: [first time, how often, bytes to and from it]}, {address nobody asked for: ports})"""
    names, owner, bare, first, real = {}, {}, collections.defaultdict(set), None, {}

    def seen(name, at, count=1, size=0):
        entry = names.setdefault(name, [at, 0, 0])
        entry[1] += count
        entry[2] += size
    for at, frame, full in packets(data):
        first = at if first is None else first
        at -= first
        try:
            got = layers(frame)
        except (IndexError, ValueError):
            continue  # cut short
        if not got:
            continue
        proto, a, b, from_port, to_port, body = got
        counts = start <= at <= until
        if proto == "udp" and from_port == 53 and len(body) > 12:
            name, found, others = dns_answers(body)
            name = real.get(name, name)
            real.update({other: name for other in others if other != name})
            for address in found:
                owner[address] = name
        elif proto == "udp" and to_port == 53 and len(body) > 12:
            if counts and (name := dns_name(body, 12)):
                seen(real.get(name, name), at)
        else:
            other = next((x for x in (b, a) if x.is_global and not x.is_multicast and not getattr(x, "is_site_local", False)), None)
            if not other or not counts:
                continue
            name = proto == "tcp" and to_port == 443 and sni(body) or None
            if proto == "tcp" and to_port == 80 and b"\r\nHost: " in body[:2000]:
                name = body.partition(b"\r\nHost: ")[2].partition(b"\r\n")[0].decode("ascii", "replace").lower()
            if name:
                seen(name, at)
                owner[other] = name
            if other in owner:
                seen(owner[other], at, 0, full)
            else:
                bare[str(other)].add(f"{proto} {to_port if other == b else from_port}")
    return names, {a: ports for a, ports in bare.items() if ipaddress.ip_address(a) not in owner}


def report(data, start=0, until=float("inf")):
    names, bare = contacts(data, start, until)
    lines, unknown = [], []
    for name, (at, count, size) in sorted(names.items(), key=lambda n: n[1][0]):
        if name.endswith(LOCAL) or "." not in name:
            continue
        reason = why(name)
        lines.append(f"net: {at:6.0f} s  {name}  ({count} times, {size / 1e6:.1f} MB)  {reason or 'UNKNOWN'}")
        if not reason:
            unknown.append(name)
    for address, ports in sorted(bare.items()):
        lines.append(f"net: no name  {address}  ({', '.join(sorted(ports))})  UNKNOWN")
        unknown.append(address)
    return lines, unknown


if __name__ == "__main__":
    lines, unknown = report(pathlib.Path(sys.argv[1]).read_bytes(), *map(float, sys.argv[2:4]))
    print(*lines, sep="\n")
    print(f"net: {len(lines)} contacts, {len(unknown)} of them unknown")
