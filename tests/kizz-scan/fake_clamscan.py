"""Stand-in for clamscan in tests: same options and output shape, one harmless made-up threat."""
import os, sys

listing = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--file-list="))
code = 0
for raw in open(listing, "rb").read().splitlines():
    data = open(raw, "rb").read()
    if b"KIZZ-HARMLESS-TEST-THREAT" in data:
        verdict, code = b"Kizz.Test.UNOFFICIAL FOUND", 1
    else:
        verdict = b"OK" if data else b"Empty file"
    os.write(1, raw + b": " + verdict + b"\n")
sys.exit(code)
