"""From production "Who Wins in an Identity Tie?" (2026-12-11): "+meow" with its own "Meow:" lines speaks (she read
"Meow: RAWR XD" aloud), and a bare "pack" isn't a crowd of people.  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import imported  # noqa: E402
import llm_lines  # noqa: E402


class IdentityTie(unittest.TestCase):
    def test_a_brought_on_name_with_its_own_lines_speaks(self):
        r = autodirect.direct("Who wins a tie?\n[+meow enter] Meow: Cause I have a name.\nOh, well then!\n"
                              "Meow: RAWR XD.", title="tie")
        said = [(s.get("speaker"), s["line"]) for s in r["shots"]]
        self.assertIn(("meow", "RAWR XD."), said)
        self.assertFalse(any(t.startswith("Meow:") for _, t in said))
        self.assertEqual(r["cast"]["meow"]["type"], "person")

    def test_a_thing_brought_on_without_lines_stays_a_thing(self):
        r = autodirect.direct("Look at this!\n[+lamp appear] It glows.", title="lamp")
        self.assertEqual(r["cast"]["lamp"]["type"], "thing")

    def test_hate_slogans_are_dropped(self):
        out, _ = llm_lines.tidy_writer_lines(["Hi there!", "[high] The 'You will not replace us' masterpiece!",
                                              "Bye now!"], {"name": "Lavender"})
        self.assertEqual(out, ["Hi there!", "Bye now!"])
        self.assertFalse(llm_lines.is_hate("Kill all the bugs! The great pyramid replaced us."))

    def test_a_bare_pack_is_no_crowd_of_people(self):
        self.assertIsNone(imported.crowd_def("pack", "pack", "cafe"))


if __name__ == "__main__":
    unittest.main()
