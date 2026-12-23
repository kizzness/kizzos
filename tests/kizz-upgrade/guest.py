"""Runs inside the test machine as a system service. Runs the commands that upgrade.py sends and returns what they said."""
import json, os, subprocess, time

PORT = "/dev/virtio-ports/org.kizzos.test"


def as_user(name):
    """The user's own settings from the running desktop, so a command acts like one typed there"""
    import pwd
    who = pwd.getpwnam(name)
    pid = subprocess.run(["pgrep", "-o", "-x", "-u", name, "plasmashell"], capture_output=True, text=True).stdout.strip()
    if not pid:
        raise LookupError(f"{name} has no running desktop")
    with open(f"/proc/{pid}/environ", "rb") as f:
        env = dict(line.split(b"=", 1) for line in f.read().split(b"\0") if b"=" in line)
    return {"user": who.pw_uid, "group": who.pw_gid, "extra_groups": os.getgrouplist(name, who.pw_gid), "cwd": who.pw_dir, "env": env}


def answer(line):
    """One JSON request in, one JSON answer out. None for a line that isn't a request"""
    try:
        ask = json.loads(line)
        number, command = ask["id"], ask["run"]
    except (ValueError, KeyError, TypeError):
        return None
    try:
        extra = as_user(ask["user"]) if ask.get("user") else {}
        done = subprocess.run(["bash", "-c", command], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                              errors="replace", timeout=ask.get("limit", 60), **extra)
        said = {"code": done.returncode, "out": done.stdout, "err": done.stderr}
    except Exception as e:
        said = {"code": -1, "out": "", "err": f"{type(e).__name__}: {e}"}
    return json.dumps({"id": number, **said}).encode() + b"\n"


def main():
    port, waiting = os.open(PORT, os.O_RDWR), b""
    while True:
        new = os.read(port, 65536)
        if not new:
            time.sleep(0.5)
            continue
        *lines, waiting = (waiting + new).split(b"\n")
        for line in lines:
            reply = answer(line) or b""
            while reply:
                reply = reply[os.write(port, reply[:4096]):]


if __name__ == "__main__":
    main()
