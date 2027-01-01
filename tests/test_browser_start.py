"""Nothing in the studio starts Edge: many starts seem to have locked the user out of Windows (2027-01-01). Our own checks use
pipeline/test_browser.mjs, the small separate browser with one fixed profile. No browser is started here."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
