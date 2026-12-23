#!/usr/bin/env python3
"""Refreshes or checks the two release lists in system_files/usr/share/kizz-studio. For the developer, needs gpg.

  update-pins.py check                       are the shipped lists still what the projects publish?
  update-pins.py write [TUXBLOX] [CLAUDE]    save new ones, newest stable versions unless named

TuxBlox: every checksum in its own list has to match GitHub's release page.
Claude Code: the list has to be signed with Anthropic's key.
Only lists are downloaded here, never the programs.
"""
import json, pathlib, re, subprocess, sys, tempfile, urllib.request

PINS = pathlib.Path(__file__).resolve().parent.parent / "system_files/usr/share/kizz-studio"
KEY = "31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE"  # https://code.claude.com/docs/en/setup
CLAUDE = "https://downloads.claude.ai/claude-code-releases"
TUXBLOX = "https://setup.tuxblox.net/client/releases/stable"
ON_GITHUB = {"installer": "TuxBloxInstaller", "launcher": "TuxBloxLauncher", "studio-mcp": "studio-mcp",
             "libtuxblox": "libtuxblox.tar.zst", "compat": "compat.tar.zst"}


def get(url):
    with urllib.request.urlopen(url, timeout=60) as answer:
        return answer.read(5_000_000)


def version(text, fields):
    text = text.strip()
    if not re.fullmatch(r"\d+(\.\d+){%d}" % (fields - 1), text):
        sys.exit(f"Not a version: {text[:40]!r}")
    return text


def tuxblox(wanted):
    raw = get(f"{TUXBLOX}/{wanted}.json")
    listed = json.loads(raw)
    release = json.loads(get(f"https://api.github.com/repos/tuxblox/tuxblox/releases/tags/{wanted}"))
    assets = {a["name"]: a for a in release["assets"]}
    if listed["release"] != wanted or release["prerelease"] or release["draft"]:
        sys.exit("This isn't a normal TuxBlox release.")
    for part, name in ON_GITHUB.items():
        file, asset = listed["components"][part]["arch"]["x86_64"], assets[name]
        if (f"sha256:{file['sha256']}", file["size"]) != (asset["digest"], asset["size"]):
            sys.exit(f"{name}: TuxBlox's list and GitHub don't agree. Don't use this release.")
        print(f"  {name}: {file['size']} bytes, {file['sha256']}")
    return raw


def claude(wanted):
    raw = get(f"{CLAUDE}/{wanted}/manifest.json")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name, data in (("list", raw), ("list.sig", get(f"{CLAUDE}/{wanted}/manifest.json.sig")),
                           ("key", get("https://downloads.claude.ai/keys/claude-code.asc"))):
            pathlib.Path(folder, name).write_bytes(data)
        # Relative names, because gpg from Git for Windows misreads D:\ paths
        gpg = ["gpg", "--homedir", ".", "--batch", "--no-autostart"]
        subprocess.run([*gpg, "--import", "key"], cwd=folder, check=True, capture_output=True)
        done = subprocess.run([*gpg, "--status-fd", "1", "--verify", "list.sig", "list"], cwd=folder, capture_output=True, text=True)
    good = [line for line in done.stdout.splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]
    if done.returncode != 0 or len(good) != 1 or good[0].split()[-1] != KEY:
        sys.exit("Claude Code's list isn't signed with Anthropic's key. Don't use it.")
    listed = json.loads(raw)
    if listed["version"] != wanted:
        sys.exit("Claude Code's list is for another version.")
    file = listed["platforms"]["linux-x64"]
    print(f"  signed by {KEY}\n  linux-x64: {file['size']} bytes, {file['checksum']}")
    return raw


def main():
    action, *names = sys.argv[1:] or [""]
    if action not in ("check", "write"):
        sys.exit(__doc__)
    newest = version(get(f"{TUXBLOX}/latest").decode(), 4), version(get(f"{CLAUDE}/stable").decode(), 3)
    if action == "check":
        names = [json.loads((PINS / "tuxblox.json").read_bytes())["release"], json.loads((PINS / "claude.json").read_bytes())["version"]]
    names = (names + list(newest)[len(names):])[:2]
    for file, make, fields, name, new in (("tuxblox.json", tuxblox, 4, names[0], newest[0]), ("claude.json", claude, 3, names[1], newest[1])):
        print(f"{file}: {name} (newest stable: {new})")
        raw = make(version(name, fields))
        if action == "write":
            (PINS / file).write_bytes(raw)
        elif json.loads(raw) != json.loads((PINS / file).read_bytes()):
            sys.exit("  The shipped list is different from the published one.")
    print("Saved." if action == "write" else "Both lists are right.")


if __name__ == "__main__":
    main()
