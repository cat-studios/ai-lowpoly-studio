"""Each kind's home places (2026-12-10; the title-based Auto kind went with the method, 2026-12-18)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import autopick  # noqa: E402
import templates  # noqa: E402


class Homes(unittest.TestCase):
    def test_auto_set_uses_a_home(self):
        sid, _ = autodirect.auto_set("Top 5 weirdest animals", template="top_five")
        self.assertIn(sid, templates.HOMES["top_five"])

    def test_least_used_home_first(self):
        with mock.patch("direct_places.recent_sets", return_value=["r_lab", "r_lab", "r_classroom"]):
            self.assertEqual(autodirect.auto_set("Why?", template="quick_facts")[0], "r_museum")


if __name__ == "__main__":
    unittest.main()
