#!/usr/bin/env python3
"""Tests for Set up Roblox Studio. Nothing is downloaded: the network, TuxBlox and Claude Code are stand-ins."""
import contextlib, hashlib, importlib.machinery, importlib.util, io, json, os, pathlib, signal, subprocess, sys, tempfile, time
import unittest, urllib.error
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
ROOT = next((p for p in HERE.parents if (p / "system_files/usr/bin/kizz-studio").exists()), HERE)
SCRIPT = os.environ.get("KIZZ_STUDIO_SCRIPT") or str(ROOT / "system_files/usr/bin/kizz-studio")
PINS = pathlib.Path(os.environ.get("KIZZ_STUDIO_PINS") or ROOT / "system_files/usr/share/kizz-studio")
sys.dont_write_bytecode = True
TUX, CLAUDE = b"pretend TuxBlox installer", b"pretend Claude Code"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name).resolve() / "home"
        self.home.mkdir()
        loader = importlib.machinery.SourceFileLoader("kizz_studio", SCRIPT)
        self.k = importlib.util.module_from_spec(importlib.util.spec_from_loader("kizz_studio", loader))
        loader.exec_module(self.k)
        k = self.k
        k.HOME, k.PINS, k.CACHE = self.home, self.home.parent / "pins", self.home / ".cache/kizz-studio"
        k.PINS.mkdir()
        files = {n: {"arch": {"x86_64": {"sha256": sha(n.encode()), "size": len(n)}}} for n in
                 ("launcher", "studio-mcp", "libtuxblox", "compat")}
        files["installer"] = {"arch": {"x86_64": {"sha256": sha(TUX), "size": len(TUX)}}}
        (k.PINS / "tuxblox.json").write_text(json.dumps({"release": "1.2.3.4", "channel": "stable", "components": files}))
        (k.PINS / "claude.json").write_text(json.dumps(
            {"version": "9.9.9", "platforms": {"linux-x64": {"checksum": sha(CLAUDE), "size": len(CLAUDE)}}}))
        self.net = {"TuxBloxInstaller": TUX, "claude": CLAUDE}
        self.urls, self.runs, self.mcp, self.entry = [], [], [], None
        self.use(k, "open_url", self.fake_open)
        self.use(k, "run", self.fake_run)
        self.use(k, "claude_mcp", self.fake_mcp)
        self.use(k.shutil, "which", lambda name: None)
        self.use(k.shutil, "disk_usage", lambda path: mock.Mock(free=10 ** 12))
        self.use(k.platform, "machine", lambda: "x86_64")
        patch = mock.patch.object(os, "geteuid", lambda: 1000, create=True)  # the tests may run as root in a container
        patch.start()
        self.addCleanup(patch.stop)

    def use(self, where, name, new):
        patch = mock.patch.object(where, name, new)
        patch.start()
        self.addCleanup(patch.stop)

    def fake_open(self, url, hosts):
        self.k.check_address(url, hosts)
        self.urls.append(url)
        data = self.net[url.rsplit("/", 1)[1]]
        if isinstance(data, BaseException):
            raise data
        return io.BytesIO(data)

    def make_tuxblox(self, launcher=b"launcher"):
        root = self.home / ".tuxblox"
        (root / "compat").mkdir(parents=True, exist_ok=True)
        (root / "libtuxblox").mkdir(exist_ok=True)
        for name, data in (("TuxBloxLauncher", launcher), ("TuxBloxInstaller", TUX), ("studio-mcp", b"studio-mcp"), ("compat/main", b"x")):
            (root / name).write_bytes(data)

    def make_claude(self):
        path = self.home / ".local/bin/claude"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")

    def fake_run(self, command, folder):
        words = [str(c) for c in command]
        self.runs.append(words)
        if words[0].endswith("TuxBloxInstaller"):
            listed = json.loads(pathlib.Path(words[words.index("--release-file") + 1]).read_text())
            self.assertEqual(listed["release"], "1.2.3.4")
            self.make_tuxblox()
        else:
            self.make_claude()
        return 0

    def fake_mcp(self, *words):
        self.mcp.append(words)
        if words[0] == "add":
            if self.entry:
                return 1, "MCP server roblox-studio already exists in user config"
            self.entry = words[-1]
            return 0, "Added stdio MCP server roblox-studio"
        if words[0] == "get":
            return 0, f"roblox-studio:\n  Scope: User config\n  Command: {self.entry}\n  Environment:\n    KEY=very-private\n"
        self.entry = None
        return 0, "Removed"

    def go(self, *answers):
        """Runs the whole tool. When the answers run out, the window counts as closed."""
        out, left = io.StringIO(), list(answers)

        def fake_input(prompt=""):
            print(prompt, file=out)
            if not left:
                raise EOFError
            reply = left.pop(0)
            if isinstance(reply, type):
                raise reply
            return reply
        handlers = {s: signal.getsignal(s) for s in (signal.SIGTERM, getattr(signal, "SIGHUP", signal.SIGTERM))}
        try:
            with mock.patch("builtins.input", fake_input), contextlib.redirect_stdout(out):
                self.code = self.k.main()
        finally:
            for number, handler in handlers.items():
                signal.signal(number, handler)
        self.assertEqual(list(self.k.CACHE.glob("part-*")), [], "a private folder was left behind")
        return out.getvalue()


class Setup(Base):
    def test_everything(self):
        text = self.go("1", "yes", "y", "yes")
        self.assertEqual(self.code, 0)
        self.assertEqual(self.urls, ["https://github.com/tuxblox/tuxblox/releases/download/1.2.3.4/TuxBloxInstaller",
                                     "https://downloads.claude.ai/claude-code-releases/9.9.9/linux-x64/claude"])
        self.assertEqual(self.runs[0][1:7], ["--headless", "--nolaunch", "--dir", str(self.home / ".tuxblox"), "--channel", "stable"])
        self.assertEqual(self.runs[1][1:], ["install", "stable"])
        self.assertEqual(self.entry, str(self.home / ".tuxblox/studio-mcp"))
        for words in ("unofficial and may not work", "new, empty place", "ANY place", self.urls[0], self.urls[1]):
            self.assertIn(words, text)

    def test_details_come_before_the_question(self):
        text = self.go("1")
        question = text.index("Download and install TuxBlox?")
        for words in ("https://github.com/tuxblox", " MB", str(self.home / ".tuxblox"), "setup.tuxblox.net", "setup.rbxcdn.com"):
            self.assertLess(text.index(words), question)

    def test_anything_but_yes_means_no(self):
        for reply in ("", "n", "no", "maybe", "yes please", "1", " "):
            self.go("1", reply, reply, reply)
        self.go("1")   # the window is closed at the first question
        self.go()      # closed right away
        self.assertEqual((self.urls, self.runs, self.mcp), ([], [], []))
        self.assertFalse((self.home / ".tuxblox").exists())

    def test_ctrl_c_at_each_question(self):
        self.go("1", KeyboardInterrupt)
        self.assertEqual((self.code, self.urls), (1, []))
        self.go("1", "", KeyboardInterrupt)
        self.assertEqual(self.urls, [])
        self.make_tuxblox()
        self.make_claude()
        self.go("1", KeyboardInterrupt)
        self.assertEqual(self.mcp, [])

    def test_skip_one_step(self):
        self.go("1", "", "yes")
        self.assertEqual(len(self.runs), 1)
        self.assertIn("claude", self.runs[0][0])
        self.assertEqual(self.mcp, [])  # no TuxBlox, so no link

    def test_already_installed(self):
        self.make_tuxblox()
        self.make_claude()
        text = self.go("1", "")
        self.assertEqual((self.urls, self.runs, self.mcp), ([], [], []))
        self.assertEqual(text.count("Already installed"), 2)

    def test_second_run_changes_nothing(self):
        self.go("1", "yes", "yes", "yes")
        before = len(self.urls), len(self.runs), self.entry
        self.assertIn("already there", self.go("1", "yes"))
        self.assertEqual((len(self.urls), len(self.runs), self.entry), before)

    def test_unfinished_install_is_offered_again(self):
        (self.home / ".tuxblox/runtime").mkdir(parents=True)
        self.assertIn("can repair it", self.go("1", "yes", ""))
        self.assertEqual(self.k.tuxblox_state(), "ready")

    def test_never_as_administrator(self):
        with mock.patch.object(os, "geteuid", lambda: 0, create=True), self.assertRaises(SystemExit):
            self.k.main()

    def test_leftovers_are_deleted(self):
        old = self.k.CACHE / "part-old"
        old.mkdir(parents=True)
        self.go()
        self.assertFalse(old.exists())

    def test_little_space(self):
        self.use(self.k.shutil, "disk_usage", lambda path: mock.Mock(free=10 ** 9))
        self.assertIn("free space", self.go("1", "yes"))
        self.assertEqual(self.urls, [])


class BadDownloads(Base):
    def stops(self, part, data, words):
        self.net[part] = data
        answers = ("1", "yes", "yes", "yes") if part == "TuxBloxInstaller" else ("1", "", "yes", "yes")
        text = self.go(*answers)
        self.assertIn(words, text)
        self.assertEqual((self.code, self.runs, self.mcp), (1, [], []))
        self.assertEqual(len(self.urls), 1, "it has to stop, not go on to the next step")

    def test_wrong_checksum(self):
        self.stops("TuxBloxInstaller", TUX[:-1] + b"X", "checksum")

    def test_wrong_checksum_claude(self):
        self.stops("claude", CLAUDE[:-1] + b"X", "checksum")

    def test_too_short(self):
        self.stops("TuxBloxInstaller", TUX[:-1], "wrong size")

    def test_too_long(self):
        self.stops("claude", CLAUDE + b"more", "wrong size")

    def test_empty(self):
        self.stops("claude", b"", "wrong size")

    def test_no_network(self):
        self.stops("TuxBloxInstaller", urllib.error.URLError("no route"), "internet connection")

    def test_connection_lost_half_way(self):
        class Lost(io.BytesIO):
            def read(self, n=-1):
                raise TimeoutError("timed out")
        self.use(self.k, "open_url", lambda url, hosts: self.urls.append(url) or Lost())
        self.stops("claude", b"", "internet connection")

    def test_ctrl_c_while_downloading_then_again(self):
        self.net["TuxBloxInstaller"] = KeyboardInterrupt()
        self.go("1", "yes")
        self.assertEqual((self.code, self.runs), (1, []))
        self.net["TuxBloxInstaller"] = TUX
        self.go("1", "yes", "")
        self.assertEqual(self.k.tuxblox_state(), "ready")

    def test_installer_fails(self):
        self.use(self.k, "run", lambda command, folder: 1)
        self.assertIn("wasn't installed completely", self.go("1", "yes", "yes"))
        self.assertEqual(len(self.urls), 1)

    def test_installed_file_is_not_the_expected_one(self):
        self.use(self.k, "run", lambda command, folder: self.make_tuxblox(b"changed!") or 0)
        self.assertIn("Don't open TuxBlox", self.go("1", "yes"))

    def test_addresses(self):
        hosts = ("github.com", "release-assets.githubusercontent.com")
        self.k.check_address("https://release-assets.githubusercontent.com/x?y=1", hosts)
        for bad in ("http://github.com/x", "https://example.com/x", "https://github.com.example.com/x", "file:///etc/passwd",
                    "https://github.com:8443/x", "https://github.com@example.com/x", "https://me@github.com/x"):
            with self.assertRaises(self.k.Problem, msg=bad):
                self.k.check_address(bad, hosts)
            with self.assertRaises(self.k.Problem, msg=bad):
                self.k.SafeRedirects(hosts).redirect_request(None, None, 302, "Found", {}, bad)


class Link(Base):
    def setUp(self):
        super().setUp()
        self.make_tuxblox()
        self.make_claude()

    def test_other_link_is_kept_by_default(self):
        self.entry = "/home/me/my-own-server"
        text = self.go("1", "yes", "")
        self.assertEqual(self.entry, "/home/me/my-own-server")
        self.assertIn("/home/me/my-own-server", text)
        self.assertNotIn("very-private", text)
        self.assertNotIn("remove", [m[0] for m in self.mcp])

    def test_other_link_is_replaced_after_a_yes(self):
        self.entry = "/home/me/my-own-server"
        self.go("1", "yes", "yes")
        self.assertEqual(self.entry, str(self.home / ".tuxblox/studio-mcp"))

    def test_not_saved(self):
        self.use(self.k, "claude_mcp", lambda *words: (1, 'MCP server "roblox-studio" was not saved to x'))
        self.assertIn("didn't save the link", self.go("1", "yes"))

    def test_private_text_from_claude_is_never_shown(self):
        self.use(self.k, "claude_mcp", lambda *words: (1, "already exists" if words[0] == "add" else "very-private"))
        self.assertNotIn("very-private", self.go("1", "yes", ""))


class Remove(Base):
    def test_link(self):
        self.make_claude()
        self.entry = "x"
        self.go("2", "1", "")
        self.assertEqual(self.entry, "x")
        self.go("2", "1", "yes")
        self.assertIsNone(self.entry)

    def test_tuxblox(self):
        self.make_tuxblox()
        root = self.home / ".tuxblox"
        calls = []

        def uninstall(command, folder):
            calls.append([str(c) for c in command][1:])
            self.k.shutil.rmtree(root)
            return 0
        self.use(self.k, "run", uninstall)
        self.go("2", "3", "")
        self.assertTrue(root.exists())
        self.assertIn("can't be undone", self.go("2", "3", "yes"))
        self.assertEqual(calls, [["--uninstall", "--headless", "--dir", str(root)]])

    def test_claude_from_elsewhere_is_left_alone(self):
        self.make_claude()  # a plain file, not what Anthropic's installer makes
        self.assertIn("can remove safely", self.go("2", "2", "yes"))
        self.assertTrue(self.k.claude_path().exists())

    @unittest.skipIf(os.name == "nt", "needs Linux links")
    def test_claude(self):
        version = self.home / ".local/share/claude/versions/9.9.9"
        version.parent.mkdir(parents=True)
        version.write_bytes(b"x")
        program = self.home / ".local/bin/claude"
        program.parent.mkdir(parents=True)
        program.symlink_to(version)
        self.go("2", "2", "")
        self.assertTrue(program.exists())
        self.go("2", "2", "yes")
        self.assertFalse(program.is_symlink() or (self.home / ".local/share/claude").exists())


class Real(unittest.TestCase):
    """The shipped files, and real programs instead of stand-ins."""

    def test_pins(self):
        tuxblox = json.loads((PINS / "tuxblox.json").read_text(encoding="utf-8"))
        claude = json.loads((PINS / "claude.json").read_text(encoding="utf-8"))
        for name in ("installer", "launcher", "studio-mcp", "libtuxblox", "compat"):
            file = tuxblox["components"][name]["arch"]["x86_64"]
            self.assertRegex(file["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(file["size"], 10 ** 6)
        self.assertRegex(tuxblox["release"], r"^\d+(\.\d+){3}$")
        self.assertRegex(claude["version"], r"^\d+(\.\d+){2}$")
        self.assertRegex(claude["platforms"]["linux-x64"]["checksum"], r"^[0-9a-f]{64}$")

    @unittest.skipIf(os.name == "nt", "needs Linux signals")
    def test_closed_window_stops_the_program_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = f"""
import importlib.machinery, importlib.util, pathlib, signal, sys
loader = importlib.machinery.SourceFileLoader("k", {SCRIPT!r})
k = importlib.util.module_from_spec(importlib.util.spec_from_loader("k", loader)); loader.exec_module(k)
k.CACHE = pathlib.Path({tmp!r}) / "cache"
signal.signal(signal.SIGHUP, lambda *_: sys.exit(1))
with k.private_folder() as folder:
    k.run(["sh", "-c", "echo $$ > {tmp}/pid; exec sleep 60"], folder)
"""
            tool = subprocess.Popen([sys.executable, "-B", "-c", code])
            pid = pathlib.Path(tmp, "pid")
            for _ in range(100):
                if pid.exists() and pid.read_text().strip():
                    break
                time.sleep(0.1)
            child = int(pid.read_text())
            tool.send_signal(signal.SIGHUP)
            self.assertEqual(tool.wait(20), 1)
            self.assertEqual(list(pathlib.Path(tmp, "cache").iterdir()), [])
            with self.assertRaises(ProcessLookupError):
                os.kill(child, 0)


if __name__ == "__main__":
    unittest.main()
