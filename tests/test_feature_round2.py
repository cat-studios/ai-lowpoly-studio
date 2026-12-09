"""Director slips found by the 2026-12-09 feature-test round (directed in dev, before rendering)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import catalog  # noqa: E402
import direct_lines  # noqa: E402
import pet  # noqa: E402
import templates  # noqa: E402


class Words(unittest.TestCase):
    def test_moods(self):
        self.assertEqual(direct_lines.mood_of("In 1876 the first call was made."), "neutral")
        self.assertEqual(direct_lines.mood_of("Wipe it and you're fine."), "neutral")
        self.assertEqual(direct_lines.mood_of("Fine, but I'm hiding behind you."), "neutral")
        self.assertEqual(direct_lines.mood_of("Fine."), "angry")
        self.assertEqual(direct_lines.mood_of("I'm so mad"), "angry")

    def test_sit_needs_someone(self):
        rx = dict(direct_lines.ACTION_WORDS)["sit"]
        for t in ("First, the magma sits deep down", "the box is sitting on the shelf"):
            self.assertFalse(rx.search(t), t)
        for t in ("I sit down on my chair", "Sit with me", "take a seat", "let me sit here"):
            self.assertTrue(rx.search(t), t)

    def test_pressure_isnt_pressing(self):
        self.assertFalse(direct_lines.HANDLING.search("the pressure builds"))
        self.assertTrue(direct_lines.HANDLING.search("I press the button"))


class Directing(unittest.TestCase):
    def shots(self, sc, set_name="r_living_room", **kw):
        return autodirect.direct(sc, set_name, "front", {}, "reuse", beat_words=4, title="t", **kw)["shots"]

    def test_bracket_light_on_whole_line(self):
        sh = self.shots("A lazy afternoon in here.\n[sunset] The sun is going down already.")
        self.assertIn("sunset", [s.get("light") for s in sh])

    def test_count_off_only_at_line_start(self):
        sh = self.shots("Let me pick my cat up for a second.\nSecond, the pressure builds up.")
        counts = [s["line"] for s in sh if s.get("action") == "count_off"]
        self.assertTrue(all(c.lower().startswith("second,") for c in counts), counts)

    def test_exact_place_name(self):
        self.assertEqual(autodirect.match_set("kitchen", catalog.all_sets()), "r_kitchen")

    def test_hold_never_head_shot(self):
        sh = self.shots("These are my things, look.\n[hold: coffee mug] Coffee, obviously, every single morning "
                        "before I do anything at all.\nAnd that's it, really.")
        k = next(i for i, s in enumerate(sh) if any(e.get("do") == "hold" for e in s.get("events") or []))
        group = [s for s in sh if s.get("beat_group") == sh[k].get("beat_group")]
        self.assertGreater(len(group), 1)
        self.assertFalse([s["camera"] for s in group if s["camera"] in ("closeup", "dramatic", "macro")])

    def test_desktop_brings_nothing_on(self):
        self.assertFalse(templates.pacing("desktop")["topic"])
        self.assertIn("topic", templates.pacing("desktop", beats_on=False))


class ThingsStayInTheirPlace(unittest.TestCase):
    def test_demo_thing_not_carried_into_next_place(self):
        import direct_story
        shots = [{"line": "a", "beat_group": 0, "events": [{"who": "house", "do": "appear"}]},
                 {"line": "b", "beat_group": 1, "set": "r_pastel_poolrooms",
                  "events": [{"who": "house", "do": "vanish"}]},
                 {"line": "c", "beat_group": 2, "set": "r_pastel_poolrooms"}]
        direct_story.settle_things(shots, {"house": {"type": "thing", "demo": True}})
        self.assertEqual(shots[1]["events"], [{"who": "house", "do": "vanish"}])


class Pet(unittest.TestCase):
    def test_pick_up_with_words_between(self):
        self.assertTrue(pet.PICK_RX.search("Let me pick my cat up"))

    def test_demo_cat_in_her_room_is_her_cat(self):
        shots = [{"line": "This is my cat", "set": "home", "action": "point", "at": [1, 1],
                  "events": [{"who": "cat", "do": "appear"}]}, {"line": "Bye", "set": "home"}]
        ep = {"set": "home", "shots": shots, "cast": {"cat": {"type": "thing", "looks": "cat", "demo": True}}}
        pet.add_to_episode(ep, {"pet": {"on": True, "name": "Mochi"}}, log=lambda *a: None)
        self.assertNotIn("cat", ep["cast"])
        self.assertFalse(any(e.get("who") == "cat" for s in ep["shots"] for e in s.get("events") or []))


if __name__ == "__main__":
    unittest.main()
