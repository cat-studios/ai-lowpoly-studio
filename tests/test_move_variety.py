"""Moves and faces that change (direct_story.vary_moves): each mood used to be one pose, so nearly half the videos opened
on the same one. python -m unittest tests.test_move_variety"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import autodirect  # noqa: E402
import autopick  # noqa: E402
import catalog  # noqa: E402
import direct_story as DS  # noqa: E402
import sfx  # noqa: E402

LONG = """Why does my toaster hate me?
I bought it on a Tuesday from a man with one shoe.
It was AMAZING for about a week.
Then the toast came out with a tiny face on it!
Who would even do that to a slice of bread?
I put it back in the box and closed the lid.
It worked its way out again!
My landlord says that is a feature of the building.
Is it bad that I believed the man?
Now we eat breakfast together every single day!
It likes the window seat and the good butter.
So would you share your butter with a toaster?"""


def direct(script=LONG, title="My toaster", **kw):
    with mock.patch("llm.chat_json", side_effect=OSError("no AI")):
        return autodirect.direct(script, "cafe", title=title, **{"beat_words": 4, "simple": True, **kw})["shots"]


def lines(shots):
    return [[shots[k] for k in g] for g in DS._groups(shots)]


class Pools(unittest.TestCase):
    def test_built_in_and_off_her_eyes(self):
        for mood, pool in {**DS.MOVES, "quiet": DS.QUIET_MOVES, "opening": tuple(DS.OPENINGS)}.items():
            self.assertGreaterEqual(len(pool), 5, mood)
            self.assertLessEqual(set(pool), catalog.BUILTIN_ANIMS - catalog.MOVE_ANIMS, mood)
            self.assertLessEqual(set(pool) & catalog.FACE_HANDS, {"think", "scared"}, mood)
        self.assertEqual(set(DS.MOVES), set(autodirect.MOOD))

    def test_openings_that_read_close_up(self):
        self.assertFalse(set(DS.OPENINGS) & {*DS.ROOMY, *DS.FRAMED, "hands_on_hips"})
        close = lambda pool: [m for m in pool if DS._reads(m, {"camera": "closeup"}, False, False, False)]      # noqa: E731
        for pool in (close(DS.QUIET_MOVES), *(close(DS.MOVES[m]) for m in DS.FELT),
                     *([m for m, f in DS.OPENINGS.items() if f[k]] for k in (0, 1))):
            self.assertGreater(len(pool), 5, pool)                 # five taken: one is always left


class Openings(unittest.TestCase):
    HOOKS = ("Why does my toaster hate me?", "I bought a cursed toaster.", "THIS toaster is alive!", "I hate this toaster.",
             "I am so alone with this toaster.", "There is a ghost in my toaster.")

    def test_never_one_of_the_last_five(self):
        for hook in self.HOOKS:
            for calm in (False, True):
                last = []
                for n in range(12):
                    s = direct(hook + "\nIt is fine.", f"Toaster {n}", avoid=last, calm=calm)[0]
                    self.assertNotIn(s["action"], [*last, "point_self"], hook)          # (its raised hand is at the edge up close)
                    self.assertEqual((s["camera"], s["move"]), ("closeup", "push_in"))
                    last = [s["action"], *last][:5]

    def test_the_same_input_the_same_shots(self):
        self.assertEqual(direct(avoid=["think"]), direct(avoid=["think"]))
        self.assertGreater(len({direct(title=f"Toaster {n}")[0]["action"] for n in range(30)}), 5)     # without a history too

    def test_your_own_opening_stays(self):
        s = direct("[think] Why does it hate me?\nIt is fine.", avoid=["think"])[0]
        self.assertEqual(s["action"], "think")

    def test_a_selfie_has_few_left_the_oldest_comes_back(self):
        s = direct("Why is it so quiet?\nIt is fine.", camera="selfie", avoid=["think", "surprised", "shake_head", "nod", "look_around"])[0]
        self.assertEqual(s["action"], "look_around")

    def test_the_last_videos(self):
        with tempfile.TemporaryDirectory() as d:
            for n, (title, move) in enumerate([("a", "nod"), ("b", "peek"), ("c", "think"), ("d", "huff"), ("e", "sad"), ("f", "beckon"), ("g", "point_self")]):
                p = Path(d) / f"{title}.json"
                p.write_text(json.dumps({"title": title, "shots": [{"line": "", "action": "x"}, {"line": f"First of {title}", "action": move}]}), encoding="utf-8")
                os.utime(p, (10**9 + 60 * n, 10**9 + 60 * n))
            (Path(d) / "broken.json").write_text("{", encoding="utf-8")
            (Path(d) / "empty.json").write_text('{"shots": []}', encoding="utf-8")
            self.assertEqual(DS.used_openings("new", "", Path(d)), ["point_self", "beckon", "sad", "huff", "think"])
            self.assertEqual(DS.used_openings("g", "", Path(d)), ["beckon", "sad", "huff", "think", "peek"])         # not itself
            self.assertEqual(DS.used_openings("renamed", "First of g and on\nb", Path(d))[0], "beckon")              # nor renamed
            self.assertEqual(DS.used_openings(folder=Path(d) / "none"), [])
            old = Path(d) / "x_01010000 1.json".replace(" ", "")              # an auto-reply saved in an old one: not a new video
            old.write_text(json.dumps({"title": "x", "shots": [{"line": "Old", "action": "dodge"}]}), encoding="utf-8")
            os.utime(old, (10**9 + 6000, 10**9 + 6000))
            self.assertEqual(DS.used_openings("new", "", Path(d))[0], "point_self")
            p = Path(d) / "h.json"                                      # "Did you know" alone doesn't make it the same video
            p.write_text(json.dumps({"title": "h", "shots": [{"line": "Did you know", "beat_group": 0, "action": "nod"},
                                                             {"line": "cats nap?", "beat_group": 0}]}), encoding="utf-8")
            self.assertEqual(DS.used_openings("new", "Did you know dogs nap?", Path(d))[0], "nod")
            self.assertEqual(DS.used_openings("new", "[wide] Did you know cats nap?", Path(d))[0], "point_self")


class Moves(unittest.TestCase):
    def test_many_and_calm(self):
        old = []                                     # the share of the three poses nearly everything was
        for n in range(8):
            shots = direct(title=f"Toaster {n}")
            acts = [s["action"] for s in shots]
            self.assertGreaterEqual(len(set(acts)), 10, acts)
            old.append(sum(a in ("idle", "think", "surprised") for a in acts) / len(acts))
            self.assertLess(old[-1], 0.5)
            self.assertGreater(acts.count("idle") / len(acts), 0.15)                    # she stands too
            first = [next((s["action"] for s in ln if s["action"] != "idle"), None) for ln in lines(shots)]
            self.assertFalse([a for a, b in zip(first, first[1:]) if a and a == b], first)
        self.assertLess(sum(old) / len(old), 0.45)

    def test_the_cameras_are_the_same(self):
        with mock.patch.object(DS, "vary_moves", lambda shots, *a, **k: [s.pop("_auto", None) for s in shots]):
            before = direct()
        look = lambda shots: [(s["line"], s["camera"], s["move"], s.get("events")) for s in shots]      # noqa: E731
        self.assertEqual(look(before), look(direct()))
        self.assertFalse(any("_auto" in s for s in direct()))

    def test_what_the_script_asks_stays(self):
        script = "I got a toaster.\n[idle, neutral] It is quiet.\n[shrug, angry] Nobody knows why.\n[wave] It sits there.\nI pray for it."
        s = direct(script, beat_words=0)
        self.assertEqual([x["action"] for x in s[1:]], ["idle", "shrug", "wave", "kneel"])
        self.assertEqual([x["expression"] for x in s[1:3]], ["neutral", "angry"])

    def test_a_full_hand_a_seat_and_a_selfie(self):
        for kw in ({"events": [{"who": "cup", "do": "hold"}]}, {"seat": "sofa"}, {"stroll": True}, {"camera": "selfie"}):
            shots = [{"line": f"Why {n}?", "beat_group": n, "camera": "medium", "action": "think", "expression": "neutral",
                      "_auto": ["think", "neutral", "question"], **kw} for n in range(6)]
            DS.vary_moves(shots, "x")
            self.assertLessEqual({s["action"] for s in shots}, DS.STILL_MOVES, kw)

    def test_in_the_air_as_before(self):
        shots = direct("I float up in the air.\nWhy is it so quiet?\nI like it.", beat_words=0)
        self.assertEqual((shots[0]["action"], shots[1]["action"]), ("float_up", "think"))

    def test_no_more_sounds(self):
        count = lambda shots: sum(bool(s["sfx"] if "sfx" in s else sfx.suggest(s["line"], s["action"])) for s in shots)      # noqa: E731
        for n in range(6):
            with mock.patch.object(DS, "vary_moves", lambda shots, *a, **k: None):
                before = count(direct(title=f"T{n}"))
            self.assertLessEqual(count(direct(title=f"T{n}")), before + 1)
        s = [{"line": "OH NO", "beat_group": 0, "camera": "medium", "action": "surprised", "expression": "surprised", "sfx": "boing",
              "sfx_auto": auto, "_auto": ["surprised", "surprised", "surprised"]} for auto in (True, False)]
        for x in s:
            DS._resound(x, "surprised", "nod", True)
        self.assertEqual([x["sfx"] for x in s], ["", "boing"])                          # gone with its jump, yours stays


class Faces(unittest.TestCase):
    def test_not_mostly_blank(self):
        shots = [s for n in range(8) for s in direct(title=f"Toaster {n}")]
        self.assertLess(sum(s["expression"] == "neutral" for s in shots) / len(shots), 0.4)

    def test_never_a_smile_on_something_dark(self):
        dark = "Thousands of soldiers died here!\nIt was a cold day.\nWhy did nobody come?"
        for title, script in (("My toaster", dark.split("\n")[0]), ("How the war began", dark)):
            for s in direct("I read a book.\n" + script, title)[2:]:
                self.assertIn(s["expression"], ("neutral", "sad", "scared", "angry", "surprised"), s)
        for hook in ("Why did the soldiers die?", "My house is quiet."):
            self.assertNotIn(direct(hook + "\nIt was late.", calm=True)[0]["expression"], ("happy", "smug"))
        for calm_line in direct("I am so sad and alone.\nThe toaster is on the table.", beat_words=0)[1:]:
            self.assertEqual(calm_line["expression"], "neutral")                        # right after it, too

    def test_a_face_the_script_gave_lasts_its_line(self):
        self.assertEqual({s["expression"] for s in direct("Hi.\n[smug] I took the last slice of the bread and I ate it all.")[1:]}, {"smug"})


class Grim(unittest.TestCase):
    """Nothing to smile at: death, illness and accidents make the whole video calm, a scary line the ones around it."""
    CHEEKY = {"rub_hands", "ta_da", "hands_on_hips", "clap", "celebrate", "fist_pump", "beckon", "point_self", "groove", "laugh", "peek", "impatient", "huff"}

    def test_the_words(self):
        for yes in ("My dog passed away", "The crash took both his legs.", "More than 1,500 people drowned.", "She had a stroke.",
                    "Grandpa had a heart attack", "They buried him on a hill", "Blood on the floor", "The last war", "her cancer came back",
                    "My phone died the day my mom died", "I'm dying of cancer", "He is dead", "The killer was a victim too"):
            self.assertTrue(autopick.is_grim(yes), yes)
        for no in ("A dead battery", "My phone just died", "I died laughing", "She is killing it", "A crash course in tea", "I'm dead",
                   "I\u2019m so dead", "Dead serious", "I crashed on the couch", "A stroke of luck", "I was drowning in laundry",
                   "I'm dying to know", "The computer crashed again", "The question remains", "I missed the deadline", "", None):
            self.assertFalse(autopick.is_grim(no), no)

    def calm(self, shots):
        for s in shots:
            self.assertNotIn(s["action"], self.CHEEKY, s["line"])
            self.assertNotIn(s["expression"], ("happy", "smug"), s["line"])

    def test_one_grim_line_and_the_whole_video_is_calm(self):
        for n in range(12):
            for script in ("My dog passed away.\nHis bowl is still full.\nI like the park at noon!\nWould you go back?",
                           "It was a normal day.\nThe crash took both his legs.\nHe learned to swim!\nI finally did it too.",
                           "The ship was new.\nMore than 1,500 people drowned.\nThe band played on!\nWOW they were brave."):
                self.calm(direct(script, f"A day {n}"))

    def test_no_sulking_on_a_grim_line(self):
        for n in range(24):
            self.calm(direct("My dog was killed by a drunk driver.\nI hate that man so much!", f"A day {n}"))
            self.calm(direct("I hate the man who killed my dog.\nHe never said sorry.", f"A day {n}"))
            self.calm(direct("There was a knock from the empty room.\nWOW, the shadow moved!\nWhat?!", f"My room {n}"))

    def test_around_a_scary_line(self):
        script = ("There was a knock from the empty room.\nI live there by myself.\nThe door was open.\nSo I went to bed.\nI like my bed.\n"
                  "It has a blue blanket.\nThe pillow is new!\nI got it on sale.\nWould you buy one?")
        said = set()
        for n in range(12):
            shots = direct(script, f"My room {n}")
            self.calm([s for ln in lines(shots)[:2] for s in ln])
            said |= {s["expression"] for ln in lines(shots)[3:] for s in ln}
        self.assertIn("smug", said)                      # further on she smiles again


class FreeOpening(unittest.TestCase):
    """The AI's own feeling word on the first line goes when its script is cleaned up; what the user typed never does."""
    def first(self, line):
        import llm_lines
        out = llm_lines.free_opening([line, "[surprised] It hummed."])
        self.assertEqual(out[1], "[surprised] It hummed.")
        return out[0]

    def test_only_the_feeling_word(self):
        for line, want in {
            "[surprised] It moved!": "It moved!", "[closeup, think] It moved!": "[closeup] It moved!",
            "[Shocked] It moved!": "It moved!", "[laughing, wave] Hi!": "[wave] Hi!",
            "[+mom enter, sad] [@ old barn] Mom: Oh.": "[+mom enter] [@ old barn] Mom: Oh.",
            "[do:salute, happy, rain] Yes!": "[do:salute, rain] Yes!", "[hold: sad clown] Look!": "[hold: sad clown] Look!",
            "[scared, texts: hey, sad?] Who is it?": "[texts: hey, sad?] Who is it?",
            "[dance, hp: 80] Go!": "[dance, hp: 80] Go!", "No brackets here.": "No brackets here.",
        }.items():
            self.assertEqual(self.first(line), want)

    def test_the_first_spoken_line(self):
        import llm_lines
        self.assertEqual(llm_lines.free_opening(["[rain, sad]", "[sad] Oh no.", "[sad] Oh."]), ["[rain, sad]", "Oh no.", "[sad] Oh."])
        self.assertEqual(llm_lines.free_opening([]), [])

    def test_at_the_end_of_every_script_the_ai_writes(self):
        import llm_writer
        script = ["[closeup, surprised] It moved!", "[surprised] Again!"]
        for shape in ("", "story"):
            self.assertNotIn("surprised", llm_writer._shaped(list(script), shape)[0], shape)
            self.assertIn("[surprised]", llm_writer._shaped(list(script), shape)[1], shape)

    def test_one_your_note_asks_for_stays(self):
        import llm_lines
        script = ["[closeup, angry, think] It moved!"]
        self.assertEqual(llm_lines.free_opening(script, "open with [angry]"), ["[closeup, angry] It moved!"])
        self.assertEqual(llm_lines.free_opening(script, "open with [furious]"), ["[closeup, angry] It moved!"])
        self.assertEqual(llm_lines.free_opening(script, "she thinks it is angry"), ["[closeup] It moved!"])

    def test_a_typed_one_stays(self):
        import llm_lines
        import script_fix
        typed = ["[surprised] It moved!", "[wave] Hello there.", "[sad] It left again.", "[think] Why though?"]
        self.assertEqual(llm_lines.tidy_writer_lines(typed)[0], typed)
        self.assertEqual(script_fix.keep_brackets(typed, [ln.split("] ")[1] for ln in typed]), typed)
        self.assertEqual(direct("\n".join(typed))[0]["action"], "surprised")


if __name__ == "__main__":
    unittest.main()
