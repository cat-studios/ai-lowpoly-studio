"""llm shows every function of its parts, whichever of them is imported first (each in a fresh Python).
python -m unittest discover tests"""
import subprocess
import sys
import unittest
from pathlib import Path

PIPE = Path(__file__).resolve().parent.parent / "pipeline"
LOOK = """import sys; sys.path.insert(0, sys.argv[1]); __import__(sys.argv[2]); import llm
print(*(n for m in ("llm_lines", "llm_sets", "llm_writer") for n in vars(sys.modules[m]) if not n.startswith("__") and not hasattr(llm, n)))
try:
    llm.no_such_thing
except AttributeError:
    print("ok")"""


class Imports(unittest.TestCase):
    def test_any_of_them_first(self):
        runs = {m: subprocess.Popen([sys.executable, "-c", LOOK, str(PIPE), m], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for m in ("llm", "llm_lines", "llm_sets", "llm_writer")}
        for m, p in runs.items():
            out, err = p.communicate(timeout=120)
            self.assertEqual(out.split(), ["ok"], (m, err[-400:]))


if __name__ == "__main__":
    unittest.main()
