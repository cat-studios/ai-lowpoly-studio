"""The 47 auto-made videos of 2026-12-15: wrong Wikipedia facts, explicit lines, stage directions read aloud, guests who
talk before they come on, "[show: x]" objects that failed their check, captions shrunk to nothing.
python -m unittest discover tests"""
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import actors  # noqa: E402
import autodirect as AD  # noqa: E402
import llm_lines as L  # noqa: E402
import llm_writer as W  # noqa: E402
import propgen  # noqa: E402
import run_episode as R  # noqa: E402
import settings  # noqa: E402

HER = {"name": "Lavender"}


def tidy(*lines):
    return L.tidy_writer_lines(list(lines), HER)[0]


class Facts(unittest.TestCase):
    def test_wrong_pages_are_refused(self):
        for title, page in (("What if you hatched but don't know your name?", "Orrin_Hatch"),
                            ("How big is the husband who acts like a wife?", "The_Good_Wife"),
                            ("What Created This Fake Gold?", "Fake_nude_photography"),
                            ("How Does A Tiny Foot Balance?", "Foot_binding"),
                            ("What if time runs backwards?", "Backwards_%28Red_Dwarf_episode%29")):
            self.assertFalse(W.about_title(page, title), page)

    def test_right_pages_stay(self):
        for title, page in (("Giant Sperm Whale vs. Human Diver: Who Wins?", "Sperm whale"),
                            ("Why Do Bananas Make Heavy Cake?", "Banana"), ("Why do cats purr?", "Purring")):
            self.assertTrue(W.about_title(page, title), page)


class Lines(unittest.TestCase):
    def test_explicit_lines_go_innuendo_stays(self):
        self.assertEqual(tidy("[think] It's a fake nude photo of my teacher.", "I put him in horny jail, damn."),
                         ["I put him in horny jail, damn."])

    def test_slashes_are_not_read_aloud(self):
        self.assertEqual(tidy("Pip: Squeak / squeak-snap / crinkle-bite."), ["Pip: Squeak, squeak-snap, crinkle-bite."])
        self.assertEqual(tidy("Silly Dragon: RAWR XD... / do I need a seat?"), ["Silly Dragon: RAWR XD... do I need a seat?"])

    def test_stage_directions_are_not_said(self):
        self.assertEqual(tidy("Rusty: Rusty rustles the doorknob and sighs loudly.", "Okay, fine!"), ["Okay, fine!"])
        self.assertEqual(tidy("Twist - Lavender pulls back her hair to show rabbit feet.", "Oh no."), ["Oh no."])
        self.assertEqual(tidy('[+cactus appear] Cactus: "Blast!" he yelled as his needle poked a hole.'),
                         ["[+cactus appear] Cactus: Blast!"])
        self.assertEqual(tidy("Is it real? Exactly 12 lines of pure chaos ensues."), ["Is it real?"])

    def test_a_guest_who_enters_is_not_narrated(self):
        got = tidy("[jump, happy] Aunt enters and screams for applause!", "[+aunt enter] Aunt: You're acting like an idol!")
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0].endswith("Aunt: You're acting like an idol!"))


class OnStage(unittest.TestCase):
    def test_they_come_on_at_their_first_line(self):
        got = AD.enter_before_talking(["Hi.", "[sad] Rusty: Hello.", "[+rusty enter, happy] Rusty: Coffee."])
        self.assertEqual(got, ["Hi.", "[+rusty enter, sad] Rusty: Hello.", "[happy] Rusty: Coffee."])

    def test_the_usual_order_is_untouched(self):
        ls = ["[+rusty enter] Rusty: Hello.", "Bye.", "[+mom enter] Look who's here.", "Mom: Hi."]
        self.assertEqual(AD.enter_before_talking(ls), ls)


class Show(unittest.TestCase):
    def ep(self):
        return {"shots": [{"line": "a", "show": {"who": "finger", "open": False}, "action": "point", "at": [1.5, 0.3],
                           "events": [{"who": "finger", "do": "appear", "to": [1.5, 0.3]}]},
                          {"line": "b", "show": {"who": "finger", "open": True}, "action": "nod"}]}

    def test_nothing_to_show_frames_her_alone(self):
        ep, info = self.ep(), {"explainer": True, "def": propgen.nothing_def("finger")}
        R.plain_show(ep, "finger", info, log=lambda *a: None)
        self.assertEqual(ep["shots"], [{"line": "a", "action": "idle", "events": []}, {"line": "b", "action": "nod"}])

    def test_an_ordinary_model_stands_beside_her(self):
        ep, info = self.ep(), {"explainer": True, "def": {"parts": [1]}}
        R.plain_show(ep, "finger", info, log=lambda *a: None)
        self.assertTrue(info["demo"])
        self.assertNotIn("show", ep["shots"][1])
        self.assertEqual(ep["shots"][0]["action"], "point")

    def test_failed_explainers_are_not_shown(self):
        q = dict(ollama=None, log=lambda *a: None)
        with mock.patch.object(propgen, "library", return_value={}), mock.patch.object(propgen, "imported_def", return_value=None), \
                mock.patch.object(propgen, "stock_for", return_value=None), \
                mock.patch.object(propgen, "design_explainer", return_value={"explainer": True, "checked": False}):
            self.assertTrue(propgen.show_def("volcano", title="How does a volcano work?", **q)["nothing"])
        with mock.patch.object(propgen, "design_explainer", side_effect=AssertionError("not designed")), \
                mock.patch.object(propgen, "library", return_value={}):
            self.assertTrue(propgen.show_def("finger", **q).get("nothing"))        # a body part

    def test_underscores_and_describing_words(self):
        shots = AD.direct("[show: glass_open] They grab the view.", "cafe", beat_words=0)
        self.assertIn("glass", shots["cast"])
        self.assertNotIn("glass_open", shots["cast"])


class Captions(unittest.TestCase):
    def test_wide_groups_are_split_not_shrunk(self):
        ws = "acts as a tiny trampoline for shock absorption".split()
        got = R.fit_chunks(ws, [range(0, 5), range(5, 8)], 18)
        self.assertEqual([k for c in got for k in c], list(range(8)))
        self.assertTrue(all(len(" ".join(ws[k] for k in c)) <= 18 for c in got))


class Files(unittest.TestCase):
    def test_two_writers_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            p, bad = Path(tmp) / "x.json", []

            def go(n):
                try:
                    for _ in range(20):
                        settings.write_json(p, {"n": n})
                except Exception as exc:
                    bad.append(exc)
            ts = [threading.Thread(target=go, args=(n,)) for n in range(4)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertEqual(bad, [])

    def test_a_regulars_beats_are_one_line(self):
        saved = {}
        ep = {"title": "T", "cast": {"d": {"actor": "d"}}, "shots": [
            {"speaker": "d", "line": "do I need", "beat_group": 3}, {"speaker": "d", "line": "a seat?", "beat_group": 3}]}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "d.json").write_text('{"name": "D", "kind": "generic", "regular": true}', encoding="utf-8")
            with mock.patch.object(actors, "DIR", Path(tmp)):
                actors.remember(ep, log=lambda *a: None)
                saved = actors.get("d")
        self.assertEqual(saved["history"][-1]["lines"], ["do I need a seat?"])


if __name__ == "__main__":
    unittest.main()
