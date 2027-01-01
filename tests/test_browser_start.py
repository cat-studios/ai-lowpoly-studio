"""Nothing in the studio starts Edge: many starts seem to have locked the user out of Windows (2027-01-01). Our own checks use
pipeline/test_browser.mjs, the small separate browser with one fixed profile. No browser is started here."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
CODE = {".py", ".mjs", ".js", ".cjs", ".ps1", ".bat", ".cmd", ".sh", ".json", ".html"}
NODE = shutil.which("node")


def files():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [ROOT / f for f in out.splitlines() if Path(f).suffix.lower() in CODE and (ROOT / f).is_file() and ROOT / f != Path(__file__).resolve()]


class NoEdge(unittest.TestCase):
    def test_no_file_starts_it(self):
        bad = re.compile(rb"msedge|microsoft-edge:|Microsoft[\\/]+Edge|channel\W+edge", re.I)
        self.assertEqual([str(f.relative_to(ROOT)) for f in files() if bad.search(f.read_bytes())], [])

    def test_only_one_file_starts_a_browser(self):
        starts = re.compile(rb"--user-data-dir|--remote-debugging|chrome\.exe", re.I)
        self.assertEqual([f.name for f in files() if starts.search(f.read_bytes())], ["test_browser.mjs"])

    def test_nothing_opens_the_browser_of_the_pc(self):
        opens = re.compile(rb"import webbrowser|webbrowser\.open|startfile\([^)\n]*http|(?<![\w-])start\W+(?:\"\"\W+)?https?:|Start-Process\W+https?:|explorer(?:\.exe)?\W+https?:|url\.dll", re.I)
        for bad in (b'webbrowser.open(u)', b'os.startfile("http://x")', b'start http://x', b'cmd /c start "" "http://x"', b"Start-Process 'https://x'"):
            self.assertRegex(bad, opens)
        self.assertEqual([str(f.relative_to(ROOT)) for f in files() if opens.search(f.read_bytes())], [])

    def test_the_lock_screens_keep_their_own_browser(self):
        import hyperphone
        seen = {}

        def run(cmd, **kw):
            seen.update(kw["env"])
            raise OSError("not run here")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, dict.fromkeys(hyperphone.BROWSERS, "C:/some/browser.exe")), \
                mock.patch.object(hyperphone.awake, "run", run), mock.patch.object(hyperphone.shutil, "which", lambda n: "npx"):
            self.assertIsNone(hyperphone.render("<html></html>", tmp, 30, log=lambda *a: None))
        self.assertIn("DO_NOT_TRACK", seen)
        self.assertEqual([n for n in hyperphone.BROWSERS if n in seen], [])

    @unittest.skipUnless(NODE, "needs node")
    def test_one_that_never_answers_is_stopped(self):
        code = f"""import {{ spawn }} from "node:child_process"; import {{ talk }} from {(ROOT / 'pipeline' / 'test_browser.mjs').as_uri()!r};
            const b = spawn(process.execPath, ["-e", "setInterval(() => 0, 1000)"], {{ stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] }});
            const t = talk(b, 500), a = await t.send("Target.getTargets"); await t.close(); const z = await t.send("x");
            console.log(a.error.message, "|", z.error.message, "|", b.exitCode !== null || b.signalCode !== null);"""
        out = subprocess.run([NODE, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(out.stdout.strip(), "the test browser didn't answer (Target.getTargets) | the test browser closed | true", out.stderr)

    def test_one_fixed_profile(self):
        src = (ROOT / "pipeline" / "test_browser.mjs").read_text(encoding="utf-8")
        self.assertIn('"build", "test_browser")', src)
        self.assertNotRegex(src, r"mkdtemp|tmpdir|Date\.now|Math\.random")
        self.assertEqual(subprocess.run(["git", "check-ignore", "-q", "build/test_browser/x"], cwd=ROOT).returncode, 0)

    @unittest.skipUnless(NODE, "needs node")
    def test_the_newest_or_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            for v in ("win64-9.0.1.2", "win64-158.0.8127.107", "win64-158.0.8127.20"):
                f = Path(tmp) / v / "chrome-headless-shell-win64" / "chrome-headless-shell.exe"
                f.parent.mkdir(parents=True)
                f.write_bytes(b"")
            (Path(tmp) / "win64-200.0.0.0").mkdir()          # (half downloaded: no browser in it)
            code = f"import({(ROOT / 'pipeline' / 'test_browser.mjs').as_uri()!r}).then((m) => console.log(m.find(process.argv[1]), m.find(process.argv[1] + '/no')))"
            out = subprocess.run([NODE, "-e", code, tmp], capture_output=True, text=True, encoding="utf-8", timeout=30).stdout
        self.assertIn("158.0.8127.107", out)
        self.assertTrue(out.strip().endswith("null"), out)


if __name__ == "__main__":
    unittest.main()
