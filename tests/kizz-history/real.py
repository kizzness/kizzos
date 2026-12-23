#!/usr/bin/env python3
"""Runs the real helper on the test drive of real.sh: real.py WORK ACTION [PERSON [QUESTION]]

Only the places and the two pretend accounts are replaced. btrfs, mounts and giving up admin rights are real.
"""
import importlib.machinery, importlib.util, io, json, os, pathlib, sys, time, types

work, action, *rest = sys.argv[1:]
assert os.path.basename(work).startswith("kizz-history-real."), work
source = pathlib.Path(__file__).resolve().parents[2] / "system_files/usr/libexec/kizz-history-helper"
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("helper", str(source))
h = importlib.util.module_from_spec(importlib.util.spec_from_loader("helper", loader))
loader.exec_module(h)

h.HOME = os.environ.get("KIZZ_TEST_HOME") or f"{work}/home"
h.STORE, h.STATE, h.LOCK = h.HOME + "/.kizz-history", f"{work}/state", f"{work}/lock"
h.RUNTIME, h.POWER, h.PROC = f"{work}/run", f"{work}/none", f"{work}/none"
PEOPLE = {40001: "ann", 40002: "bob"}
h.pwd = types.SimpleNamespace(getpwuid=lambda uid: types.SimpleNamespace(
    pw_name=f"kizz-test-{PEOPLE[uid]}", pw_uid=uid, pw_gid=uid, pw_dir=f"{h.HOME}/{PEOPLE[uid]}"))

if action.startswith("tick+"):  # some seconds from now
    h.tick(int(time.time()) + int(action[5:]))
elif action == "rights":  # what somebody's process can do with the folders it was given
    who = h.pwd.getpwuid(int(rest[0]))
    past = h.open_past(who, PEOPLE[who.pw_uid])
    h.become(who)
    want = os.ST_RDONLY | os.ST_NOSUID | os.ST_NODEV | os.ST_NOEXEC
    with open("/proc/thread-self/status") as f:
        powers = [int(line.split()[1], 16) for line in f if line.startswith(("CapEff", "CapPrm"))]
    print(json.dumps({"flags": os.fstatvfs(past[0].handle).f_flag & want == want,
                      "admin": os.geteuid() == 0 or any(powers), "groups": os.getgroups()}))
else:
    if rest:
        os.environ["PKEXEC_UID"] = rest[0]
        sys.stdin = io.StringIO(rest[1])
    sys.exit(h.main([action]))
