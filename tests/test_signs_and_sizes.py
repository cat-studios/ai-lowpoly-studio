"""Place and year signs ([sign: PRAGUE / 1601], and one where the story moves to a new place), captions sized by
importance (small words smaller, each line's key word bigger) and writing on things she holds up
([hold: paper "ETIQUETTE"], [show: permit "EIFFEL TOWER TEST"]) - from a history Reel the user sent (2026-12-04).
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import direct_story as DS  # noqa: E402
import overlays  # noqa: E402
import run_episode as RE  # noqa: E402
import settings as S  # noqa: E402


def events(shots, who=None):
    return [(k, e["who"], e["do"]) for k, s in enumerate(shots) for e in s.get("events") or []
            if who is None or e["who"] == who]


class Signs(unittest.TestCase):
    def test_parse(self):
        d, text = AD.parse_directions('[sign: "PRAGUE / 1601", happy] We made it.', [])
        self.assertEqual(d["sign"], "PRAGUE / 1601")
        self.assertEqual(d.get("expression"), "happy")
        self.assertEqual(text, "We made it.")
        self.assertNotIn("hud", AD.parse_directions("[sign: PRAGUE] Hi", [])[0])    # no longer a name-sign overlay
        self.assertEqual(overlays.parse("label: X-O-MATIC")[0][0]["kind"], "label")

    def test_sign_name(self):
        self.assertEqual(DS.sign_name("new:Prague old town - a misty square"), "PRAGUE")
        self.assertEqual(DS.sign_name("Ancient Rome"), "ANCIENT ROME")
        self.assertEqual(DS.sign_name("The Colosseum"), "COLOSSEUM")
        self.assertEqual(DS.sign_name("a busy market with stalls"), "")
        self.assertEqual(DS.sign_name("kitchen"), "")
        self.assertEqual(DS.sign_name("kitchen", plain_ok=True), "KITCHEN")

    def test_auto_and_asked(self):
        r = AD.direct("Time travel is real.\n[@ Prague old town] It is 1601 and it smells of soup.\nHats everywhere.\n"
                      "So many hats.\n[sign: SOUP / OPEN] This stall sells soup.\n[sign: off] Enough soup.", "cafe")
        shots, cast = r["shots"], r["cast"]
        self.assertEqual(cast["sign_prague_1601"]["sign_text"], "PRAGUE / 1601")
        self.assertTrue(cast["sign_prague_1601"]["place_sign"])
        ev = events(shots, "sign_prague_1601")
        self.assertEqual([x[2] for x in ev], ["appear", "vanish"])
        self.assertEqual(ev[1][0] - ev[0][0], 2)                       # it stays SIGN_LINES lines
        self.assertIn(shots[ev[0][0]]["camera"], ("wide", "medium"))
        soup = events(shots, "sign_soup_open")
        self.assertEqual([x[2] for x in soup], ["appear", "vanish"])
        self.assertEqual(shots[soup[0][0]]["action"], "point")          # "look at this"
        self.assertFalse(any("sign" in s or "_place" in s for s in shots))

    def test_no_name_no_sign(self):
        r = AD.direct("Hello there.\n[@ a busy market with stalls] Look at all this stuff.\nWow.", "cafe")
        self.assertFalse([w for w in r["cast"] if w.startswith("sign_")])
        r = AD.direct("Hello there.\n[@ Ancient Rome] Look at all this stuff.\nWow.", "cafe", story_fx=False)
        self.assertFalse([w for w in r["cast"] if w.startswith("sign_")])      # automatic ones only with story_fx

    def test_sign_def(self):
        d = RE.place_sign_def("sign_prague_1601", "PRAGUE / 1601")
        self.assertEqual(d["sign"]["text"], "PRAGUE / 1601")
        self.assertGreater(d["height"], 1.6)
        face = d["parts"][0]
        self.assertLess(d["sign"]["y"], face["pos"][1] - face["size"][1] / 2)          # in front of the face


class Labels(unittest.TestCase):
    def test_labelled(self):
        self.assertEqual(DS.labelled('paper "etiquette"'), ("paper", "ETIQUETTE"))
        self.assertEqual(DS.labelled('a permit saying “Eiffel Tower test”'), ("permit", "EIFFEL TOWER TEST"))
        self.assertEqual(DS.labelled('bag of "NUT"')[1], "NUT")
        self.assertEqual(DS.labelled('bag of "NUT"')[0], "bag")
        self.assertIsNone(DS.labelled("bag of nuts"))
        self.assertEqual(DS.package_kind("paper"), "sheet")
        self.assertEqual(DS.package_kind("diary"), "book")
        self.assertEqual(DS.package_kind("nuts_bag"), "bag")

    def test_direct(self):
        r = AD.direct('Welcome to Paris.\n[hold: paper "ETIQUETTE"] Rule number one.\nNext.\n'
                      '[show: permit "EIFFEL TOWER TEST"] I got a permit.\nBye now.', "cafe")
        cast = r["cast"]
        self.assertEqual(cast["paper"]["label"], "ETIQUETTE")
        self.assertEqual(cast["permit"]["label"], "EIFFEL TOWER TEST")
        self.assertFalse(cast["permit"].get("explainer"))               # held up, not an explainer model
        self.assertIn((1, "paper", "hold"), events(r["shots"]))

    def test_defs(self):
        for kind in ("sheet", "book", "bag"):
            d = RE.package_def("x", kind, "HELLO")
            self.assertEqual(d["sign"]["text"], "HELLO")
            self.assertLess(d["height"], 0.4)                            # hand-sized


SHOTS = [{"line": "What if the moon vanished tonight?", "talk": 2.0, "lead": 0.1, "camera": "medium"},
         {"line": "In 1601 the tides would stop for everyone", "talk": 3.0, "lead": 0.1, "camera": "medium"}]
TIMING = {"fps": 24, "total_frames": 120, "shots": [{"f0": 1, "n": 48}, {"f0": 49, "n": 72}]}


def ass(**extra):
    cap = S.deep_merge(S.DEFAULTS["captions"], {"group": 3, "mode": "words", "style": "pixel", **extra})
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "c.ass"
        RE.write_captions(p, {"title": ""}, SHOTS, TIMING, [216, 384], cap, {})
        return [l for l in p.read_text(encoding="utf-8").splitlines() if ",Caption," in l]


class Sizes(unittest.TestCase):
    def test_key(self):
        self.assertEqual(RE.line_key("IN 1601 THE TIDES".split()), 1)          # a year first
        self.assertEqual(RE.line_key("THE TIDES WOULD STOP".split()), 1)
        self.assertIsNone(RE.line_key("SO IT IS".split()))
        self.assertEqual(RE.size_of("THE", False), RE.FILLER_SIZE)
        self.assertEqual(RE.size_of("NOT", False), 1.0)
        self.assertEqual(RE.size_of("TIDES", True), RE.KEY_SIZE)

    def test_captions(self):
        base = max(4, round(384 * S.DEFAULTS["captions"]["size"]))
        lines = ass()
        first = [l for l in lines if "MOON" in l or "WHAT" in l]
        second = " ".join(l for l in lines if "1601" in l or "TIDES" in l)
        self.assertIn("\\fs" + str(round(base * RE.KEY_SIZE)), second)        # the year, bigger
        self.assertIn("\\fs" + str(round(base * RE.FILLER_SIZE)), second)     # "IN", "THE" smaller
        self.assertFalse(any("\\fs" + str(round(base * RE.KEY_SIZE)) in l for l in first))   # the hook keeps its pop
        off = ass(word_sizes=False)
        self.assertFalse(any("\\fs%d\\c" % round(base * RE.FILLER_SIZE) in l for l in off))

    def test_not_for_one_word_or_sentence_styles(self):
        base = max(4, round(384 * S.DEFAULTS["captions"]["size"]))
        for extra in ({"group": 1}, {"style": "boxed"}, {"style": "gradient"}):
            self.assertFalse(any("\\fs%d\\c" % round(base * RE.FILLER_SIZE) in l for l in ass(**extra)), extra)


if __name__ == "__main__":
    unittest.main()
