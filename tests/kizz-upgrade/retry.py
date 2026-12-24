#!/usr/bin/env python3
"""A wrong password, then the right one, many times in a row. SIGNIN=retry upgrade.sh calls this instead of upgrade.py.
In the pictures of 0.95 the right password stayed in the field once and nobody got in. SCREEN=kde takes KDE's own screen"""
import os

import compare
import signin
import upgrade
from upgrade import MINUTE, must, system, wait

ROUNDS = 8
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


def rounds(m, report, args, v, state):
    stuck = []
    for i in range(1, ROUNDS + 1):
        since = must(m, "The time", "date '+%F %T'")
        m.screen.mouse(0.4, 0.4); m.sleep(0.3); m.screen.mouse(0.5, 0.45); m.sleep(2)
        m.screen.write("wrong"); m.screen.keys("ret"); m.sleep(8)
        m.screen.shot(f"{i}-a-after-wrong")
        m.screen.write(signin.PASSWORD); m.screen.keys("ret")
        if not came_in(m, 40):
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
            upgrade.log_out(m)
        else:
            must(m, "A new sign-in screen", "systemctl restart display-manager.service", limit=2 * MINUTE)
        m.sleep(20)
    report.check(f"The right password works after a wrong one, {ROUNDS} times", "; ".join(stuck))


if __name__ == "__main__":
    upgrade.main((["1. The machine starts", "2. A wrong password, then the right one"], [ready, rounds]))
