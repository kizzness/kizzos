#!/usr/bin/env python3
"""A wrong password, then the right one, many times in a row. SIGNIN=retry upgrade.sh calls this instead of upgrade.py.
In the pictures of 0.95 the right password stayed in the field once and nobody got in. SCREEN=kde takes KDE's own screen.
HURRY=quick signs in again 8 seconds after signing out, HURRY=stubborn too, while a program of the session before doesn't want to end"""
import os

import compare
import signin
import upgrade
from upgrade import MINUTE, USER, must, system, wait

HURRY = os.environ.get("HURRY", "")
ROUNDS = 5 if HURRY else 8
PATIENCE = 200 if HURRY else 40
STUBBORN = "systemd-run --user --collect --unit=kizz-stubborn bash -c 'trap \"\" TERM HUP INT; while :; do sleep 1; done'"
OVER = "/etc/systemd/user/plasma-login.service.d"
JOURNAL = "journalctl --no-pager -o short-precise --since '{}' | grep -iE 'plasma-?login|kizzos-signin|kizzos-screens|pam|kwin|logind|qml|qt\\.' | tail -150"


def ready(m, report, args, v, state):
    upgrade.wait_started(m)
    report.check("It is exactly the image to test", compare.value_problem(args.old, system(m)["booted"]))
    signin.make_user(m)
    if os.environ.get("SCREEN") == "kde":
        must(m, "KDE's own screen", f"mkdir -p {OVER} && printf '[Service]\\nExecStart=\\nExecStart=/usr/libexec/plasma-login-greeter\\n' > {OVER}/99-test.conf")
    upgrade.restart(m)
    wait(m, "The sign-in screen", lambda: m.run("pgrep -f plasma-login-greeter")[0] == 0, 5 * MINUTE)
    m.sleep(30)
    report.note("The sign-in screen's program", m.run("ps -eo args | grep -E 'kizzos-signin|plasma-login-greeter' | grep -v grep")[1].strip())


def came_in(m, seconds):
    end = m.now() + seconds
    while m.now() < end:
        if upgrade.shell(m):
            return True
        m.sleep(2)
    return False


def still_closing(m):
    return m.run("loginctl list-sessions --no-legend; systemctl list-jobs --no-legend; systemctl show user@1000.service -p ActiveState -p SubState -p TimeoutStopUSec")[1].strip()


def leave(m):
    if HURRY == "stubborn":
        must(m, "A program that doesn't want to end", STUBBORN, USER)
    upgrade.log_out(m)
    m.sleep(8 if HURRY else 20)


def rounds(m, report, args, v, state):
    stuck, took = [], []
    if HURRY:  # someone has to be signed in before the first round
        m.screen.mouse(0.4, 0.4); m.sleep(0.3); m.screen.mouse(0.5, 0.45); m.sleep(2)
        m.screen.write(signin.PASSWORD); m.screen.keys("ret")
        if not came_in(m, 60):
            raise upgrade.Stop("The first sign-in didn't work")
        m.sleep(25)
        leave(m)
    for i in range(1, ROUNDS + 1):
        since = must(m, "The time", "date '+%F %T'")
        m.screen.mouse(0.4, 0.4); m.sleep(0.3); m.screen.mouse(0.5, 0.45); m.sleep(2)
        m.screen.write("wrong"); m.screen.keys("ret"); m.sleep(8)
        m.screen.shot(f"{i}-a-after-wrong")
        m.screen.write(signin.PASSWORD); m.screen.keys("ret")
        asked = m.now()
        if HURRY and not came_in(m, 5):
            m.screen.shot(f"{i}-b-waiting")
            (args.out / f"retry-{i}-waiting.txt").write_text(still_closing(m), encoding="utf-8")
        there = came_in(m, PATIENCE)
        took.append(round(m.now() - asked))
        print(f"round {i}: {took[-1]} seconds", flush=True)
        if HURRY:
            (args.out / f"retry-{i}-journal.txt").write_text(m.run(JOURNAL.format(since), limit=90)[1], encoding="utf-8")
        if not there:
            m.screen.shot(f"{i}-b-stuck")
            (args.out / f"retry-{i}-stuck.txt").write_text(m.run(JOURNAL.format(since), limit=90)[1], encoding="utf-8")
            m.screen.keys("ret")
            stuck.append(f"round {i}: " + ("Enter once more helped" if came_in(m, 25) else "Enter once more didn't help"))
            m.screen.shot(f"{i}-c-after-enter")
            print(stuck[-1], flush=True)
        else:
            print(f"round {i}: in", flush=True)
            if i == 1:
                (args.out / "retry-1-good.txt").write_text(m.run(JOURNAL.format(since), limit=90)[1], encoding="utf-8")
        if upgrade.shell(m):
            m.sleep(15)
            leave(m)
        else:
            must(m, "A new sign-in screen", "systemctl restart display-manager.service", limit=2 * MINUTE)
            m.sleep(20)
    report.note("Seconds from Enter to the desktop", ", ".join(map(str, took)))
    report.check(f"The right password works after a wrong one, {ROUNDS} times", "; ".join(stuck))


if __name__ == "__main__":
    upgrade.main((["1. The machine starts", "2. A wrong password, then the right one"], [ready, rounds]))
