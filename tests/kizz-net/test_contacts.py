#!/usr/bin/env python3
"""Makes small network recordings and checks what contacts.py reads from them"""
import ipaddress, pathlib, struct, sys, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import contacts as c

ME, DNS, FAR = "10.0.2.15", "10.0.2.3", "93.184.216.34"


def packet(proto, a, b, ports, body, at=0.0):
    head = struct.pack(">2H", *ports) + (struct.pack(">2H", 8 + len(body), 0) if proto == 17 else struct.pack(">2I2H2H", 0, 0, 5 << 12 | 24, 1000, 0, 0))
    a, b = ipaddress.ip_address(a), ipaddress.ip_address(b)
    if a.version == 4:
        ip = struct.pack(">2B3H2BH", 0x45, 0, 20 + len(head + body), 0, 0, 64, proto, 0) + a.packed + b.packed
        kind = b"\x08\x00"
    else:
        ip, kind = struct.pack(">IH2B", 6 << 28, len(head + body), proto, 64) + a.packed + b.packed, b"\x86\xdd"
    return at, b"\0" * 12 + kind + ip + head + body


def pcap(*frames):
    out = struct.pack("<I2H4I", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for at, frame in frames:
        out += struct.pack("<4I", int(1000 + at), int(at % 1 * 1e6), len(frame), len(frame)) + frame
    return out


def name(text):
    return b"".join(bytes([len(p)]) + p.encode() for p in text.split(".")) + b"\0"


def question(text, at=0.0):
    return packet(17, ME, DNS, (4000, 53), struct.pack(">6H", 1, 256, 1, 0, 0, 0) + name(text) + b"\0\1\0\1", at)


def answer(text, address, at=0.0):
    data = ipaddress.ip_address(address).packed
    body = struct.pack(">6H", 1, 0x8180, 1, 1, 0, 0) + name(text) + b"\0\1\0\1" + b"\xc0\x0c" + struct.pack(">2HIH", 28 if len(data) == 16 else 1, 1, 60, len(data)) + data
    return packet(17, DNS, ME, (53, 4000), body, at)


def hello(host):
    entry = b"\0" + struct.pack(">H", len(host)) + host.encode()
    more = struct.pack(">2H", 10, 2) + b"\0\0" + struct.pack(">3H", 0, len(entry) + 2, len(entry)) + entry
    body = b"\3\3" + b"r" * 32 + b"\4abcd" + b"\0\2\x13\1" + b"\1\0" + struct.pack(">H", len(more)) + more
    return b"\x16\3\1" + struct.pack(">H", len(body) + 4) + b"\1" + len(body).to_bytes(3, "big") + body


class Contacts(unittest.TestCase):
    def test_known_and_unknown_names(self):
        lines, unknown = c.report(pcap(question("dl.flathub.org"), answer("dl.flathub.org", FAR), question("ads.example.com", 5)))
        self.assertIn("App Store", lines[0])
        self.assertEqual(unknown, ["ads.example.com"])

    def test_a_name_that_only_looks_known(self):
        self.assertEqual(c.report(pcap(question("evilflathub.org"), question("flathub.org.example.com")))[1], ["evilflathub.org", "flathub.org.example.com"])

    def test_name_of_an_encrypted_connection(self):
        names, bare = c.contacts(pcap(packet(6, ME, FAR, (4000, 443), hello("tracker.example.com"))))
        self.assertEqual((list(names), bare), (["tracker.example.com"], {}))

    def test_plain_http(self):
        self.assertEqual(c.report(pcap(packet(6, ME, FAR, (4000, 80), b"GET / HTTP/1.1\r\nHost: a.example.com\r\n\r\n")))[1], ["a.example.com"])

    def test_address_without_a_name(self):
        self.assertEqual(c.contacts(pcap(packet(17, ME, FAR, (4000, 443), b"x" * 50)))[1], {FAR: {"udp 443"}})

    def test_address_with_a_name_counts_for_it(self):
        names, bare = c.contacts(pcap(question("a.example.com"), answer("a.example.com", FAR), packet(6, FAR, ME, (443, 4000), b"x" * 900)))
        self.assertGreater(names["a.example.com"][2], 900)
        self.assertEqual(bare, {})

    def test_ipv6(self):
        far = "2606:2800:220:1::1"
        names, bare = c.contacts(pcap(answer("a.example.com", far), packet(6, "fec0::2", far, (4000, 443), hello("a.example.com"))))
        self.assertEqual((list(names), bare), (["a.example.com"], {}))

    def test_another_name_for_the_same_place(self):
        other = name("server7.example.net")
        body = struct.pack(">6H", 1, 0x8180, 1, 1, 0, 0) + name("dl.flathub.org") + b"\0\1\0\1\xc0\x0c" + struct.pack(">2HIH", 5, 1, 60, len(other)) + other
        data = pcap(question("dl.flathub.org"), packet(17, DNS, ME, (53, 4000), body), question("server7.example.net"), answer("server7.example.net", FAR),
                    packet(6, FAR, ME, (443, 4000), b"x" * 900))
        lines, unknown = c.report(data)
        self.assertEqual((len(lines), unknown), (1, []))

    def test_own_address_in_the_test_machine(self):
        self.assertEqual(c.report(pcap(packet(17, "fec0::5dc6:acd8:9f14:acf8", "ff02::fb", (5353, 5353), b"x" * 20)))[0], [])

    def test_inside_the_house_and_local_names_are_left_out(self):
        self.assertEqual(c.report(pcap(question("printer.local"), question("15.2.0.10.in-addr.arpa"), packet(17, ME, "224.0.0.251", (5353, 5353), b"x" * 20)))[0], [])

    def test_only_a_part(self):
        data = pcap(question("early.example.com"), question("middle.example.com", 50), question("late.example.com", 90))
        self.assertEqual(c.report(data, 40, 60)[1], ["middle.example.com"])

    def test_cut_off_recording(self):
        data = pcap(question("a.example.com"), question("b.example.com", 1))
        self.assertEqual(c.report(data[:-5])[1], ["a.example.com"])

    def test_broken_packets_do_not_stop_it(self):
        good = packet(6, ME, FAR, (4000, 443), hello("a.example.com"))[1]
        ask = answer("a.example.com", FAR)[1]
        c.report(pcap(*[(0, frame[:n]) for frame in (good, ask) for n in range(len(frame))]))
        c.report(pcap(*[(0, frame[:n] + b"\xff" + frame[n + 1:]) for frame in (good, ask) for n in range(len(frame))]))


if __name__ == "__main__":
    unittest.main()
