#!/usr/bin/python3
"""A pretend app for the slowdown test. work.py cpu THREADS | memory MB | drive FILE   (anything after that is ignored)"""
import mmap, os, signal, sys, time

what, amount = sys.argv[1:3]
if what == "cpu":
    for _ in range(int(amount) - 1):
        if os.fork() == 0:
            break
    while True:
        pass
elif what == "memory":
    # Random, so it can't be squeezed together
    held = [os.urandom(1 << 20) for _ in range(int(amount))]
    signal.pause()
elif what == "drive":
    # Straight from the drive, past the copy in memory
    drive, block = os.open(amount, os.O_RDONLY | os.O_DIRECT), mmap.mmap(-1, 1 << 18)
    size, at = os.fstat(drive).st_size, 0
    while True:
        os.preadv(drive, [block], at)
        at = (at + (1 << 18)) % size
