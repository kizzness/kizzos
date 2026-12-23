#!/usr/bin/env python3
"""Runs with Python 3 and bash, on pretend folders and pretend Fedora tools. Nothing is installed.

The sentence test needs node, or Edge on Windows.
KIZZ_SETUP_SRC=folder with the real plasma-setup source also tries the patch and every translation in it.
KIZZ_SETUP_SPEC=Fedora's real plasma-setup.spec is used instead of the small one below."""
import importlib.util, json, os, pathlib, re, shutil, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
# Next to the package here, or in tests/kizz-welcome of the kizzos project
TOP = next(p for p in (HERE.parent, HERE.parent.parent) if (p / "build_files/welcome").is_dir())
WELCOME = TOP / "build_files/welcome"
spec = importlib.util.spec_from_file_location("check", WELCOME / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

GIT_BASH = pathlib.Path(r"C:\Program Files\Git\bin\bash.exe")
BASH = str(GIT_BASH) if GIT_BASH.exists() else shutil.which("bash")
EDGE = pathlib.Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
SPEC = "Name: plasma-setup\nSource0: x.tar.xz\nPatch1001: a.patch\nPatch1002: b.patch\n\n%prep\n%autosetup -p1\n"
GOOD = "".join(check.WANTED).encode("utf-16-le")

TOOLS = {
    "dnf5": '[ "$1" != download ] || : > "$4/plasma-setup-6.8.4-2.fc45.src.rpm"',
    "rpm": 'case $1 in\n'
           '-i) top=${3#_topdir }; mkdir -p "$top/SPECS" "$top/SOURCES"; cp "$T/spec" "$top/SPECS/plasma-setup.spec";;\n'
           '-q) printf %s "$HAVE";;\n-qp) echo 6.8.4;;\nesac',
    "rpmbuild": 'top=${3#_topdir }; cp "$top/SPECS/plasma-setup.spec" "$T/spec.used"; test -s "$top/SOURCES/kizz-welcome.patch"\n'
                '[ "$1" != "$FAIL" ] || exit 1\n'
                '[ "$1" != -bb ] || { mkdir -p "$top/RPMS/x86_64"; : > "$top/RPMS/x86_64/plasma-setup-6.8.4-2.fc45.x86_64.rpm"; }',
    "rpm2cpio": "true",
    "cpio": 'cat > /dev/null; mkdir -p usr/libexec; cp "$T/program" usr/libexec/plasma-setup',
}


def run_js(code):
    """Runs JavaScript that sets `result` and gives it back"""
    if shutil.which("node"):
        done = subprocess.run(["node", "-e", code + ";console.log(JSON.stringify(result))"], capture_output=True, check=True)
        return json.loads(done.stdout.decode("utf-8"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page = pathlib.Path(tmp, "page.html")
        page.write_text(f"<meta charset=utf-8><pre></pre><script>{code};document.querySelector('pre').textContent="
                        "encodeURIComponent(JSON.stringify(result))</script>", encoding="utf-8")
        done = subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profile", "--dump-dom", page.as_uri()],
                              capture_output=True, timeout=90)
        from urllib.parse import unquote
        return json.loads(unquote(re.search(r"<pre>(.*?)</pre>", done.stdout.decode("utf-8"), re.S).group(1)))


class Files(unittest.TestCase):
    def test_every_picture_name_is_linked(self):
        lines = (TOP / "system_files/usr/lib/tmpfiles.d/kizz-welcome.conf").read_text(encoding="utf-8").splitlines()
        links = dict((l.split()[1], l.split()[-1]) for l in lines if l.startswith("L "))
        folders = [w for w in check.WANTED if w.startswith("wallpapers/")]
        names = [w for w in check.WANTED if w.endswith(".jxl")]
        self.assertEqual(set(links), {f"/run/plasma-setup/.local/share/{f}{n}" for f in folders for n in names})
        self.assertEqual(set(links.values()), {"/usr/share/wallpapers/KizzFlow/contents/images/2560x1440.png"})

    def test_text_files_are_plain(self):
        for path in TOP.rglob("*") if TOP == HERE.parent else WELCOME.iterdir():
            if path.is_file():
                data = path.read_bytes()
                self.assertNotIn(b"\r", data, path)
                self.assertFalse(data.startswith(b"\xef\xbb\xbf"), path)

    def test_check_names_what_is_missing(self):
        self.assertEqual(check.missing(GOOD), [])
        self.assertIn("our change", check.missing(GOOD.replace("<b>.*<".encode("utf-16-le"), b""))[0])


class Sentence(unittest.TestCase):
    def setUp(self):
        text = (WELCOME / "welcome.patch").read_text(encoding="utf-8")
        added = [l[1:] for l in text.splitlines() if l.startswith("+") and not l.startswith("+++")]
        self.assertEqual(len(added), 1)
        self.code = added[0].strip().removeprefix(": ")

    def show(self, sentences):
        if not (shutil.which("node") or EDGE.exists()):
            self.skipTest("needs node or Edge")
        return run_js('const InitialStartUtil={distroName:"kizzOS"};const result=%s.map(s=>{const i18n=()=>s;return %s})'
                      % (json.dumps(sentences), self.code))

    def test_languages(self):
        self.assertEqual(self.show([
            "Welcome to<br/><b>Plasma Desktop</b>",
            "Willkommen bei<br/><b>Plasma Desktop</b>",
            "<b>Plasma デスクトップ</b>へ<br/>ようこそ",
            "مرحبًا بك في <br/><b>سطح مكتب البلازما</b>",
            "No bold name here",
        ]), [
            "Welcome to<br/><b>kizzOS</b>",
            "Willkommen bei<br/><b>kizzOS</b>",
            "<b>kizzOS</b>へ<br/>ようこそ",
            "مرحبًا بك في <br/><b>kizzOS</b>",
            "No bold name here",
        ])

    @unittest.skipUnless(os.environ.get("KIZZ_SETUP_SRC"), "KIZZ_SETUP_SRC isn't set")
    def test_real_source(self):
        src = pathlib.Path(os.environ["KIZZ_SETUP_SRC"])
        subprocess.run([BASH, "-c", 'cd "$1" && patch -p1 --fuzz=0 --dry-run < "$2"', "-", src.as_posix(), (WELCOME / "welcome.patch").as_posix()],
                       check=True, capture_output=True)
        found = {}
        for po in sorted(src.glob("po/*/org.kde.plasmasetup.po")):
            hit = re.search(r'msgid "Welcome to<br/><b>Plasma Desktop</b>"\nmsgstr "(.*)"', po.read_text(encoding="utf-8"))
            if hit and hit[1]:
                found[po.parent.name] = hit[1]
        self.assertGreater(len(found), 30)
        shown = dict(zip(found, self.show(list(found.values()))))
        for language, text in shown.items():
            self.assertEqual(text.count("<b>kizzOS</b>"), 1, (language, text))
            self.assertNotRegex(text, "(?i)plasma|kde|плазм|plazm")
        print(f"\n{len(shown)} translations now say kizzOS")


@unittest.skipUnless(BASH, "needs bash")
class Scripts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = pathlib.Path(tmp.name).resolve()
        for name, body in {**TOOLS, "python3": f'exec "{pathlib.Path(sys.executable).as_posix()}" "$@"'}.items():
            self.put("bin/" + name, "#!/usr/bin/env bash\nset -e\n" + body + "\n")
            (self.t / "bin" / name).chmod(0o755)
        real = os.environ.get("KIZZ_SETUP_SPEC")
        self.put("spec", pathlib.Path(real).read_text(encoding="utf-8") if real else SPEC)
        (self.t / "program").write_bytes(GOOD)

    def put(self, name, text):
        path = self.t / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def run_script(self, name, where, **env):
        code = 'T=$(cd "$1" && pwd); export T; export PATH="$T/bin:$PATH"; exec bash "$2" "$T/$3"'
        return subprocess.run([BASH, "-c", code, "-", self.t.as_posix(), (WELCOME / name).as_posix(), where],
                              env={**os.environ, "FAIL": "", "HAVE": "6.8.4", **env}, capture_output=True, text=True, encoding="utf-8")

    def test_build(self):
        done = self.run_script("build.sh", "out")
        self.assertEqual(done.returncode, 0, done.stderr)
        used = [l for l in (self.t / "spec.used").read_text(encoding="utf-8").splitlines() if re.match(r"Patch\d", l)]
        self.assertEqual(used[-1], "Patch9001: kizz-welcome.patch")
        self.assertEqual(len(used), 3)
        self.assertEqual((self.t / "out/usr/libexec/kizz-welcome/version").read_text().strip(), "6.8.4")
        self.assertEqual((self.t / "out/usr/libexec/kizz-welcome/plasma-setup").read_bytes(), GOOD)

    def test_build_stops(self):
        for env, words in (({"FAIL": "-bp"}, "a patch no longer fits"), ({"FAIL": "-bb"}, "didn't compile")):
            done = self.run_script("build.sh", "out", **env)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn(words, done.stderr)
        (self.t / "program").write_bytes(b"stock")
        done = self.run_script("build.sh", "out")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("our change to the welcome line", done.stderr)
        for text, words in ((SPEC.replace("%autosetup -p1", "%setup"), "%autosetup"),
                            ("%autosetup -p1\n", "no Source or Patch")):
            self.put("spec", text)
            done = self.run_script("build.sh", "out")
            self.assertNotEqual(done.returncode, 0)
            self.assertIn(words, done.stderr)
        self.assertFalse((self.t / "out").exists())

    def image(self, program='echo "Usage: plasma-setup --remove-autologin"'):
        self.put("img/usr/libexec/plasma-setup", "fedora")
        self.put("img/usr/libexec/kizz-welcome/plasma-setup", f"#!/usr/bin/env bash\n{program}\n")
        self.put("img/usr/libexec/kizz-welcome/version", "6.8.4\n")
        self.put("img/usr/share/wallpapers/KizzFlow/contents/images/2560x1440.png", "png")
        self.put("img/usr/lib/os-release", 'NAME="kizzOS"\nID=fedora\n')

    def test_install(self):
        self.image()
        done = self.run_script("install.sh", "img")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("--remove-autologin", (self.t / "img/usr/libexec/plasma-setup").read_text())
        self.assertFalse((self.t / "img/usr/libexec/kizz-welcome").exists())

    def test_install_stops_and_keeps_fedoras(self):
        cases = [
            ({"HAVE": "6.9.0"}, None, None, "this image has 6.9.0"),
            ({}, "usr/lib/os-release", 'NAME="Fedora Linux"\n', "isn't named kizzOS"),
            ({}, "usr/share/wallpapers/KizzFlow/contents/images/2560x1440.png", "", "wallpaper isn't there"),
            ({}, "usr/libexec/kizz-welcome/plasma-setup", "#!/usr/bin/env bash\nexit 127\n", "doesn't start"),
            ({}, "usr/libexec/kizz-welcome/plasma-setup", "#!/usr/bin/env bash\necho hi\n", "isn't the program"),
            ({}, "usr/libexec/kizz-welcome/version", "", "is missing"),
        ]
        for env, name, text, words in cases:
            self.image()
            if name:
                self.put("img/" + name, text)
            done = self.run_script("install.sh", "img", **env)
            self.assertNotEqual(done.returncode, 0, words)
            self.assertIn(words, done.stderr)
            self.assertEqual((self.t / "img/usr/libexec/plasma-setup").read_text(), "fedora")


if __name__ == "__main__":
    unittest.main()
