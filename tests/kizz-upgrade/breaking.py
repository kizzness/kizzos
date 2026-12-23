#!/usr/bin/env python3
"""Updates that go wrong on purpose. BREAK=1 upgrade.sh calls this instead of upgrade.py. See README.md"""
import os
import subprocess

import compare
import upgrade
from upgrade import MINUTE, NOTE, USER, Stop, must, system, wait

ROUNDS = 10
FILLER = "/var/kizz-test-filler"
ROOM = 40  # MB left on the full drive. An update shares most files with the version before, 200 were enough for one
# Seconds after the restart was asked for. After 3 the switch to the new version was already done once, so most come before that
RESTART_CUTS = (0.3, 0.8, 1.3, 1.8, 2.4, 3, 8, 15)


def power_cut(m):
    """Like pulling the plug: nothing is closed or saved. What the drive already took stays, see README.md"""
    before = upgrade.boot_id(m)
    m.screen.cmd("system_reset")
    upgrade.wait_started(m, before)


def still_fine(m, report, args, when, allowed=None):
    """The machine runs a whole version and its desktop works. Returns the version"""
    now = system(m)["booted"]
    report.check(f"It starts a whole version {when}", "" if now in (allowed or [args.old]) else f"it runs {now}")
    upgrade.wait_desktop(m)
    report.check(f"The desktop starts {when}", "")
    return now


def refused(m, report, args, what):
    """The update has to end with an error and leave everything as it was"""
    result = wait(m, f"kizzos-update.service finishes ({what})", upgrade.start_update(m), 25 * MINUTE, 10)
    now = system(m)
    if result == "success" and now["staged"] == args.new:
        raise Stop(f"The update went through in spite of this: {what}. So nothing was tested")
    report.check(f"The update says that it failed ({what})", "" if result != "success" else "it ended with success, but there is no new version")
    report.check(f"Nothing waits for the restart ({what})", "" if now["staged"] is None else f"{now['staged']} waits")
    report.note(f"What the update said ({what})", m.run("journalctl -b --no-pager -o cat -u kizzos-update.service | tail -6")[1].strip()[-1500:] or "nothing")


def download(m, report, args, when):
    result = wait(m, f"kizzos-update.service finishes ({when})", upgrade.start_update(m), 25 * MINUTE, 10)
    staged = system(m)["staged"]
    problem = "" if result == "success" and staged == args.new else f"it ended with {result} and {staged} waits"
    report.check(f"The update is ready {when}", problem)
    if problem:
        raise Stop("The update can't be downloaded any more")


def start(m, report, args, v, state):
    upgrade.released(m, report, args, v, state)
    must(m, "Making a file", f"mkdir -p ~/Documents && echo 'my own note' > {NOTE} && sync", USER)
    state["failed"] = upgrade.failed_services(m)
    m.offer()


def damaged(m, report, args, v, state):
    def swap():  # the same command damages and repairs
        subprocess.run(args.damage, shell=True, check=True, timeout=10 * MINUTE)
    swap()
    try:
        refused(m, report, args, "damaged")
    finally:
        swap()
    upgrade.restart(m)
    still_fine(m, report, args, "after a damaged update")


def full_drive(m, report, args, v, state):
    must(m, "Filling the drive", f"free=$(df --output=avail -BM /var | tail -1 | tr -dc 0-9) && fallocate -l $((free - {ROOM}))M {FILLER} && sync", limit=5 * MINUTE)
    report.note("Room on the full drive", m.run("df -BM /var | tail -1; btrfs filesystem usage -m /sysroot | head -12")[1].strip())
    refused(m, report, args, "full drive")
    upgrade.restart(m)
    still_fine(m, report, args, "with a full drive")
    must(m, "Making room again", f"rm {FILLER} && sync", limit=5 * MINUTE)


def received(m):
    """Bytes that came in over the network since the start, or None"""
    said = m.run("cat /sys/class/net/e*/statistics/rx_bytes")[1].split()
    return sum(map(int, said)) if said else None


def during_download(m, report, args, v, state):
    before = received(m)
    if before is None:
        raise Stop("The network counter couldn't be read")
    finished = upgrade.start_update(m)

    def far_enough():
        if finished():
            raise Stop("The download ended before the power could go out, so this wasn't tested")
        return (received(m) or 0) - before > 100_000_000
    wait(m, "The download is under way", far_enough, 15 * MINUTE, 1)
    power_cut(m)
    still_fine(m, report, args, "after a power cut during the download")


def while_waiting(m, report, args, v, state):
    download(m, report, args, "after the power cut during the download")
    power_cut(m)
    still_fine(m, report, args, "after a power cut before the restart", [args.old, args.new])


def during_restart(m, report, args, v, state):
    for seconds in RESTART_CUTS:
        now = system(m)
        if now["booted"] == args.new:
            break
        if now["staged"] != args.new:
            download(m, report, args, f"before the cut {seconds} seconds into the restart")
        must(m, "Asking for a restart", "systemd-run --on-active=1 --timer-property=AccuracySec=100ms systemctl reboot")
        m.sleep(1 + seconds)
        power_cut(m)
        now = still_fine(m, report, args, f"after a power cut {seconds} seconds into the restart", [args.old, args.new])
        report.note(f"Cut {seconds} seconds into the restart", "it came back with the " + ("new" if now == args.new else "old") + " version")


def ten_rounds(m, report, args, v, state):
    """Ten updates and ten times back, like the Roadmap asks for. The drive must not fill up on the way"""
    used = lambda: int(must(m, "Reading the used space", "df --output=used -BM /sysroot | tail -1").strip(" M"))
    sizes = []
    for i in range(1, ROUNDS + 1):
        download(m, report, args, f"in round {i}")
        upgrade.restart(m)
        if still_fine(m, report, args, f"after update {i}", [args.new]) != args.new:
            raise Stop("It didn't start the new version, so the next rounds would show nothing")
        must(m, "Going back", "bootc rollback", limit=5 * MINUTE)
        upgrade.restart(m)
        if still_fine(m, report, args, f"after going back {i}") != args.old:
            raise Stop("It didn't start the version before, so the next rounds would show nothing")
        sizes.append(used())
    grown = sizes[-1] - sizes[0]
    report.note("Used space after each round, in MB", ", ".join(map(str, sizes)))
    report.check("The drive doesn't fill up", "" if grown < 500 else f"{grown} MB more than after the first round")

def in_the_end(m, report, args, v, state):
    if system(m)["booted"] != args.new:
        if system(m)["staged"] != args.new:
            download(m, report, args, "after everything")
        upgrade.restart(m)
    still_fine(m, report, args, "in the end", [args.new])
    report.check("The file is still there", compare.value_problem("my own note", m.run(f"cat {NOTE}")[1].strip()))
    upgrade.services(m, report, upgrade.failed_services(m), state["failed"], args.allow_failed)
    code, said, err = m.run("ostree fsck --quiet", limit=15 * MINUTE)
    report.check("Every file of the system is whole", "" if code == 0 else (err or said).strip()[-500:] or f"exit code {code}")
    code, said, _ = m.run("btrfs device stats --check /sysroot")
    report.check("The drive has no errors", "" if code == 0 else said.strip()[-500:] or f"exit code {code}")
    upgrade.evidence(m, args.out, "7-in-the-end")


TITLES = {
    start: "The released version starts and has its look",
    damaged: "The new version arrives damaged",
    full_drive: "The drive is full",
    during_download: "The power goes out during the download",
    while_waiting: "The power goes out when the new version waits for the restart",
    during_restart: "The power goes out during the restart",
    ten_rounds: "Ten updates, and ten times back",
    in_the_end: "After all that, the update works and nothing is lost",
}
# A machine for each, so a problem in one part doesn't hide the other
PARTS = {
    "drive": [start, damaged, full_drive, in_the_end],
    "power": [start, during_download, while_waiting, during_restart, in_the_end],
    "many": [start, ten_rounds, in_the_end],
}

if __name__ == "__main__":
    chosen = PARTS[os.environ.get("PART", "power")]
    upgrade.main(([f"{i}. {TITLES[step]}" for i, step in enumerate(chosen, 1)], chosen))
