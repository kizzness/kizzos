# Set up Roblox Studio

A guided setup in a terminal window, started from the Start menu. It installs three things in the user's own home folder and never
uses admin rights:

1. **TuxBlox**, which runs Roblox Studio through Wine. Unofficial, and it may not work.
2. **Claude Code**, from Anthropic.
3. **The link** between them: one entry called `roblox-studio` in Claude Code's settings.

Each step shows what it downloads, from where, how big and where it goes, and then waits for the word `yes`. Enter, any other
answer, Ctrl+C or a closed window means no. Steps can be skipped and repeated. A problem stops everything; starting it again
continues with what is missing. It never asks for a password, code or key: the user signs in inside Studio and in the browser.

It is a Python script and not a Qt window because it could be tested on the PC it was written on, and because TuxBlox's installer
already shows its progress as text.

## Files
| File | Goes to |
|---|---|
| `system_files/usr/bin/kizz-studio` | the tool |
| `system_files/usr/share/applications/org.kizzos.studio.desktop` | Start menu entry |
| `system_files/usr/share/kizz-studio/tuxblox.json` | TuxBlox's own release list, unchanged: version, sizes, checksums |
| `system_files/usr/share/kizz-studio/claude.json` | Anthropic's own release list, unchanged |
| `tests/test_studio.py` | tests with stand-ins |
| `tools/update-pins.py` | for the developer: checks or refreshes the two lists |
| `.github/workflows/studio-setup.yml` | runs the tests on Fedora 45. Not needed after merging |

## Merge
1. Copy `system_files/` over `kizzos/system_files/`, `tests/test_studio.py` to `kizzos/tests/kizz-studio/` and `tools/` to
   `kizzos/tools/`.
2. `build_files/build.sh`: add `/usr/bin/kizz-studio` to the `chmod 0755` line near the top.
3. `.github/workflows/build.yml`: add `python3 tests/kizz-studio/test_studio.py` to "Quick tests".
4. `Containerfile`: nothing. There is nothing to compile, so it isn't in `apps/`.

**No new packages.** It needs `python3` and a terminal (`konsole`). `rpm -q python3 konsole` in `build.sh` would make sure.

## How the downloads are checked
- **TuxBlox:** `TuxBloxInstaller` comes from GitHub and has to match the size and SHA256 in `tuxblox.json`. On its own, that installer
  then fetches **whatever release is newest** from TuxBlox's servers. So the tool hands it `tuxblox.json` with `--release-file`, which
  makes it use the listed checksums for every part. Afterwards the launcher, the installer and `studio-mcp` are checked again.
- **Claude Code:** the same steps as Anthropic's `install.sh`, but with a fixed checksum and no script. The program has to match
  `claude.json`, whose signature was checked when it was added here. Then it runs `claude install stable`, which sets up
  `~/.local/bin/claude` and later updates.
- HTTPS only, and only to the expected addresses. GitHub's redirect is allowed only to `release-assets.githubusercontent.com`.
- Files go to a private folder in `~/.cache/kizz-studio`, deleted after every try. Not `/tmp`, because that is kept in memory.

**Not covered:** Roblox's own setup files, which TuxBlox downloads, have no checksum here. TuxBlox says it only runs files signed by Roblox.
Once installed, TuxBlox and Claude Code update themselves without this tool.

## The link
It runs `claude mcp add --scope user roblox-studio -- /home/NAME/.tuxblox/studio-mcp`. Claude Code refuses if that name exists. Then the
tool shows which program the old entry starts and asks before replacing it. It doesn't open Claude's settings file itself, because that
file also holds account details. That is why the first screen can't say whether the link exists.

Roblox's MCP server is now **built into Studio**, so nothing else has to be installed. It only has to be turned on: Assistant > ... >
Manage MCP Servers > Enable Studio as MCP server. TuxBlox's page still describes a separate install.

## Remove
Start it and choose 2:
- **Link:** `claude mcp remove --scope user roblox-studio`. Do this before removing Claude Code.
- **Claude Code:** deletes `~/.local/bin/claude` and `~/.local/share/claude`, as Anthropic's page says. `~/.claude` stays.
- **TuxBlox:** runs `~/.tuxblox/TuxBloxInstaller --uninstall --headless`. This deletes Studio **and any place file saved inside `~/.tuxblox`**.

## New versions
```bash
python3 tools/update-pins.py check                     # are the lists still right, and is there something newer?
python3 tools/update-pins.py write                     # newest stable of both
python3 tools/update-pins.py write 3.12.15.4 2.1.352   # or exact versions
```
Needs `gpg`. It refuses a TuxBlox list that differs from GitHub's own checksums, and a Claude Code list not signed with Anthropic's key
`31DD DE24 DDFA B679 F42D 7BD2 BAA9 29FF 1A7E CACE`. Look at TuxBlox's changes before taking a new version: matching checksums show the
file is the published one, not that it is safe.

## Security
- TuxBlox is young: its GitHub page dates from June 2026, and one account uploads the releases. Its files aren't signed, and it runs with full access to
  the user's files. A checksum can't protect against a bad release.
- TuxBlox asks its own servers for updates and feature switches at every start.
- **An empty test place doesn't limit Claude.** Roblox says a connected client can read and change any place the user can open. Using
  a separate Roblox account without access to the real game is the only real separation.
- Don't use the `z:` workaround from TuxBlox issue 13 lightly: it lets Studio and everything in it reach all files.

## Tests
`python3 tests/test_studio.py -v`. Ran on Windows with Python 3.12: 30 passed, 2 skipped because they need Linux.
In the built image: `KIZZ_STUDIO_SCRIPT=/usr/bin/kizz-studio KIZZ_STUDIO_PINS=/usr/share/kizz-studio python3 test_studio.py -v`

## Not proven yet
- **Anything on Linux.** No installer was downloaded or run, and the workflow hasn't run.
- The TuxBlox installer accepting our `--release-file`. Read in its source for 3.12.15.4 and listed in its `--help`, but its web page
  doesn't mention it.
- `claude install stable` from this folder, and whether it downloads the program a second time.
- The wording of Claude's "already exists" and of the `Command:` line in `claude mcp get`. The first is in Anthropic's docs, the second is
  an assumption. If it differs, the tool says it couldn't read the old entry and still asks.
- The Start menu entry opening Konsole, closing that window in the middle of a step, and the lock against a second window.
- Studio on the i3-7100U with 8 GB: starting, signing in (TuxBlox issue 17 reports a blank sign-in page on 3.12.15.4), and the link.
- Uploading files through the link. TuxBlox issue 13 says it fails without a workaround.

## Sources (checked 2026-12-22)
- TuxBlox: https://github.com/tuxblox/tuxblox/releases/tag/3.12.15.4 , https://api.github.com/repos/tuxblox/tuxblox/releases ,
  https://setup.tuxblox.net/client/releases/stable/3.12.15.4.json , https://tuxblox.net/docs/advanced/command-line/installer ,
  https://tuxblox.net/docs/getting-started/installing-tuxblox , https://tuxblox.net/docs/using-tuxblox/studio-mcp ,
  https://tuxblox.net/privacy , issues https://github.com/tuxblox/tuxblox/issues/13 and https://github.com/tuxblox/tuxblox/issues/17
- Claude Code: https://code.claude.com/docs/en/setup , https://code.claude.com/docs/en/mcp , https://code.claude.com/docs/en/cli-reference ,
  https://claude.ai/install.sh (read, not run)
- Roblox: https://create.roblox.com/docs/studio/mcp
