#!/usr/bin/env python3
"""Signs in by typing a password, before and after an update from an older version. SIGNIN=1 upgrade.sh calls this instead of
upgrade.py. The user of 0.9 couldn't get in on 24 December 2026, and every other update test signs in by itself"""
import os

import compare
import upgrade
from upgrade import MINUTE, USER, Stop, must, system, wait

PASSWORD = "kizz-test1"
LOGS = {
    "Signing in": "journalctl -b --no-pager -o short-precise | grep -iE 'plasma-?login|kizzos-signin|kizzos-screens|pam|chkpwd|faillock|logind|kwallet|avc.*denied' | tail -120",
    "The desktop": f"journalctl -b --no-pager -o short-precise _UID=$(id -u {USER}) | tail -120",
    "What runs": "ps -eo pid,user,etimes,args | grep -iE 'plasma|kwin|greeter|signin|plymouth' | grep -v grep",
    "Failed services": "systemctl --failed --no-legend --plain",
    "Files": "ls -lZ /etc/shadow /etc/passwd /usr/bin/unix_chkpwd /var/lib/plasmalogin; getent passwd plasmalogin; ls -ldZ /home/tester/ /var/home/tester; faillock --user tester",
    "PAM": "ls -l /etc/pam.d | grep -iE 'plasma|system-auth|password-auth|kde'; cat /etc/pam.d/system-auth /etc/pam.d/plasmalogin /usr/lib/pam.d/plasmalogin 2>/dev/null",
}


def logs(m, args, label):
    text = "\n\n".join(f"=== {name}\n{m.run(command, limit=90)[1]}" for name, command in LOGS.items())
    (args.out / f"signin-{label}.txt").write_text(text, encoding="utf-8")


def sign_in(m, report, args, when, label):
    """Types the password like a person. Three tries, because that's what someone would do"""
    wait(m, "The sign-in screen", lambda: m.run("pgrep -f plasma-login-greeter")[0] == 0, 5 * MINUTE)
    m.sleep(40)
    if upgrade.shell(m):
        raise Stop("Someone is signed in already, so no password was tested")
    for i in range(1, 4):
        m.screen.mouse(0.4, 0.4); m.sleep(1); m.screen.mouse(0.5, 0.45); m.sleep(3)
        m.screen.shot(f"{label}-try{i}-a-before")
        m.screen.write(PASSWORD)
        m.screen.shot(f"{label}-try{i}-b-typed")
        m.screen.keys("ret")
        for seconds in (3, 10, 30):
            m.sleep(seconds); m.screen.shot(f"{label}-try{i}-c-after{seconds}")
        if upgrade.shell(m):
            break
    logs(m, args, label)
    report.check(f"The password gets the user in {when}", "" if upgrade.shell(m) and i == 1 else f"tries: {i}, desktop: {upgrade.shell(m) or 'none'}")
    if not upgrade.shell(m):
        raise Stop("Nobody gets in")


def make_user(m):
    # Made while it runs, like the first setup does it. The setup screen stays off
    must(m, "Making the user", f"useradd -m -G wheel {USER} && echo '{USER}:{PASSWORD}' | chpasswd && systemctl disable plasma-setup.service; systemctl mask plasma-setup.service; "
         "touch /etc/plasma-setup-done; grep -rlsE '^User=plasma-setup' /etc/plasmalogin.conf /etc/plasmalogin.conf.d /etc/sddm.conf /etc/sddm.conf.d | xargs -r rm -fv")


def before(m, report, args, v, state):
    upgrade.wait_started(m)
    report.check("It is exactly the older image", compare.value_problem(args.old, system(m)["booted"]))
    make_user(m)
    upgrade.use_test_registry(m, args, v)
    upgrade.restart(m)
    sign_in(m, report, args, "in the older version", "1-old")


def after(m, report, args, v, state):
    m.offer()
    result = wait(m, "kizzos-update.service finishes", upgrade.start_update(m), 25 * MINUTE, 10)
    report.check("The update is ready", "" if result == "success" and system(m)["staged"] == args.new else f"it ended with {result}")
    upgrade.restart(m)
    report.check("It runs the new image", compare.value_problem(args.new, system(m)["booted"]))
    sign_in(m, report, args, "after the update", "2-new")


def again(m, report, args, v, state):
    upgrade.restart(m)
    sign_in(m, report, args, "after one more restart", "3-again")


if __name__ == "__main__":
    upgrade.main((["1. The older version takes the password", "2. So does the new one, right after the update", "3. And after another restart"], [before, after, again]))
