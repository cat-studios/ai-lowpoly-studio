"""Code check 2026-12-17, numbers 18, 19, 20 and 22: a remix is directed like its original, figures of speech start
no disaster, Story mode has only the weather a line says, notes and bare directions are never a shot of their own.
python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import autodirect as A  # noqa: E402
import direct_story  # noqa: E402
import llm_lines  # noqa: E402
import make_web  # noqa: E402


def direct(script, **more):
    return A.direct(script, set_name="park", title="t", **{"beat_words": 4, "simple": True, **more})["shots"]


def big(line, **more):
    return next((s["big"] for s in direct("Okay.\n" + line, **more) if s.get("big")), None)


def effects(line, **more):
    return sorted({p for s in direct("Okay.\n" + line, **more) for p in s.get("particles") or []})


class Figures(unittest.TestCase):                                      # 19
    def test_fire(self):
        for line in ("My brain is literally on fire?", "my head is so on fire", "I'm on fire today", "We're on fire!",
                     "Her career is totally in flames", "A burning sensation", "This song is fire!", "My DMs caught fire",
                     "The house is not on fire", "It feels like the room is on fire", "Two tents, a stove, and a fire!",
                     "That outfit is straight up on fire"):
            self.assertIsNone(A.fire_of(line), line)
        for line, what in (("The kitchen is on fire!", "kitchen"), ("The kitchen is literally on fire!", "kitchen"),
                           ("Wait... the windows are on fire!", "window"), ("Dad set the couch on fire", "couch"),
                           ("my toast caught fire", "toast"), ("Help! Fire!", "here"), ("There's a fire!", "here"), ("Help, there's a fire in the kitchen!", "here"), ("The house has been ablaze", "house"),
                           ("My brain is on fire, and the car is on fire too", "car")):
            self.assertEqual(A.fire_of(line), what, line)

    def test_a_bracket_always_burns(self):
        self.assertEqual(direct("[fire: lamp] My brain is on fire.")[0]["fire"], ["lamp"])

    def test_no_disaster(self):
        for line in ("Oxytocin floods in, cortisol drops way down.", "Gluttony means eating till you explode!",
                     "At 100 metres, you're a human-shaped meteor", "My hair just exploded!", "Memories flooded back.",
                     "Wait, why does my brain feel like it's exploding?", "My phone blew up with messages.",
                     "It releases oxytocin like a chemical flood.", "The size of a thimble, the drama of a flood.",
                     "Woah, looks like a sock explosion!", "I built the Quake-Damp-O-Matic.", "Anxiety engulfs me.",
                     "Can you handle a total social blackout?", "He is a real tsunami.", "The song blew up on TikTok.",
                     "I have to go before I explode!", "The stove is about to explode.", "Flames engulfed the house.",
                     "My social life is a total blackout.", "An earthquake of applause.", "A tsunami of spam.",
                     "Memories come flooding back."):
            self.assertIsNone(big(line), line)

    def test_real_ones_stay(self):
        for line, kind in (("The volcano explodes!", "blast"), ("A meteor hits the moon.", "meteor"), ("It exploded. Obviously.", "blast"),
                           ("Water floods the street.", "wave"), ("The whole basement is flooded.", "wave"),
                           ("The first coin falls and triggers the flood!", "wave"), ("A giant wave engulfed the city.", "wave"),
                           ("Then the ground under me literally exploded with a loud boom!", "blast"),
                           ("The ground is shaking.", "quake"), ("The power went out.", "blackout"),
                           ("My coffee cup exploded everywhere!", "blast"), ("The kitchen blew up.", "blast")):
            self.assertEqual(big(line), kind, line)


class Weather(unittest.TestCase):                                      # 20
    def test_said(self):
        for line, fx in (("Wait, it's snowing!", "snow"), ("It rains on my head.", "rain"), ("Soft snow falls on the street.", "snow"),
                         ("Confetti flies everywhere!", "confetti"), ("The leaves are falling.", "leaves"),
                         ("We stand here in the rain.", "rain"), ("It suddenly starts to rain again.", "rain"), ("I opened the window, and it's already snowing.", "snow"),
                         ("Wait, why is it raining inside?", "rain"),
                         ("I'm stuck in here when the rain starts really hard!", "rain")):
            self.assertEqual(effects(line), [fx], line)

    def test_not_said(self):
        for line in ("Right off the bat, I lost.", "That leaves blue light bouncing.", "It isn't trying to crush you.",
                     "Party chaos in my brain.", "It's my birthday.", "The star of the show.", "When it rains, worms come out.",
                     "It never snows here.", "I love you.", "The first coin falls down.", "Is it magic?", "I slept on a cloud.",
                     "A storm of feelings.", "Snow is frozen water.", "Fast as lightning strikes.", "Volcanoes help make it rain.", "Why does it rain so much?",
                     "Do you think it's snowing in Paris?", "Fun fact: it rains diamonds on Neptune."):
            self.assertEqual(effects(line), [], line)

    def test_off_and_brackets_as_before(self):
        self.assertEqual(effects("Right off the bat, I lost.", simple=False), ["bats"])
        self.assertEqual(effects("[snow] Right off the bat, I lost."), ["snow"])


class Notes(unittest.TestCase):                                        # 22
    def tidy(self, line):
        with mock.patch("builtins.print"):
            return llm_lines.tidy_writer_lines([line], {"name": "Lavender"})[0]

    def test_guests_talk_about_her(self):
        for line in ("Rosie: She sleeps all day!", "Mom: Lavender looks tired today.", "Mom: Oh dear. She eats socks now."):
            self.assertEqual(self.tidy(line), [line])

    def test_narration_goes(self):
        for line in ("Rusty: Rusty rustles the doorknob", "Lavender zooms over the couch.", "She sneaks to the fridge."):
            self.assertEqual(self.tidy(line), [], line)
        self.assertEqual(self.tidy("I win! Lavender turns red."), ["I win!"])
        self.assertEqual(self.tidy("Rosie: Lavender grabs the mic and runs"), [])

    def test_round_brackets_are_never_said(self):
        said = " ".join(s["line"] for s in direct("Okay.\nBees buzz all day long (on screen: a tiny buzzing lawnmower with a hat) and night.\n(sighs)\nBye."))
        self.assertEqual(said, "Okay. Bees buzz all day long and night. Bye.")
        s = direct("Okay.\nFinn ( adventure man ) : Mathematical!", cast={"finn": {"type": "person", "looks": "man"}})
        self.assertEqual((s[1]["line"], s[1].get("speaker")), ("Mathematical!", "finn"))
        said = " ".join(s["line"] for s in direct("Okay.\nThat's my cat. (It's actually just the lamp.)"))
        self.assertIn("actually just the lamp", said)                       # an aside is said, as before

    def test_square_brackets_keep_their_round_ones(self):
        self.assertEqual(direct("[texts: hi (lol) / ok] Look.")[0]["texts"], direct("[texts: hi (lol) / ok] Look at it.")[0]["texts"])

    def test_bare_directions_go_to_the_next_line(self):
        s = direct("Okay.\n[night, +dragon appear object, wide]\n[closeup, surprised] The dragon wakes tonight.")
        self.assertEqual([x["line"] for x in s], ["Okay.", "The dragon wakes tonight."])
        self.assertEqual((s[1]["light"], s[1]["expression"], s[1]["camera"]), ("night", "surprised", "closeup"))
        self.assertEqual([e["who"] for e in s[1]["events"]], ["dragon"])
        s = direct("Okay.\n[count: wins 1]\n[count: wins 2]\nBye.")
        self.assertEqual(len(s), 2)

    def test_silent_on_purpose(self):
        self.assertEqual([x["line"] for x in direct("Okay.\n[wide, wave]")], ["Okay.", ""])              # the last shot
        self.assertEqual(len(direct("Okay.\n[wave]\n[@ beach] We are here.")), 3)                        # another place
        self.assertEqual(len(direct("Okay.\n[texts: hello? / u up?]\nOh no.")), 3)                       # read on screen

    def test_her_gesture_is_not_the_guests(self):
        s = direct("Okay.\n[jump, night]\nMom: It is night.", cast={"mom": {"type": "person", "looks": "mom"}})
        self.assertEqual((len(s), s[1]["action"], s[2].get("speaker")), (3, "jump", "mom"))      # her own shot, as before


class Remix(unittest.TestCase):                                        # 18
    SCRIPT = "[+rosie enter] Hi Rosie.\nRosie: I brought a cake for you today!\nOkay. Cake time is now here, my friend."
    EP = {"script": SCRIPT, "set": "park", "title": "Cake", "character": "cat", "co_stars": ["rosie"], "brainrot": True,
          "template": "", "shots": [{"line": "x"}]}
    CFG = {"active_character": "cat", "story": {"simple": True}, "brainrot": {"beat_words": 2}}

    def run_route(self, parts, body):
        prof = lambda cid: {"id": cid, "name": cid.title(), "about": ""}       # noqa: E731
        with tempfile.TemporaryDirectory() as tmp:
            eps = Path(tmp)
            (eps / "ep1.json").write_text(json.dumps(self.EP), encoding="utf-8")
            sv = mock.Mock(EPISODES=eps)
            sv.stamp.return_value = "20261217-120000"
            sv.episode_path.return_value = eps / "ep1.json"
            h = mock.Mock(**{"body_json.return_value": body})
            with mock.patch.object(make_web, "SV", sv), mock.patch.object(make_web.S, "load_settings", return_value=self.CFG), \
                    mock.patch.object(make_web.S, "load_character", side_effect=prof), \
                    mock.patch.object(make_web.autodirect, "characters_named", return_value=[]), \
                    mock.patch.object(make_web, "MAX_BRAINROT_SHOTS", 9):
                make_web.handle(h, "POST", parts)
            made = [json.loads(f.read_text(encoding="utf-8")) for f in eps.glob("ep1_rmx*.json")]
        return made[0] if made else h.send_json.call_args[0][0]

    def test_a_remix_is_directed_like_the_original(self):
        page = self.run_route(["autodirect"], {**self.EP, "scene_ai": True, "cast_ai": True})
        remix = self.run_route(["remix"], {"episode": "ep1", "variants": [{"set": "cafe"}]})
        here = self.run_route(["autodirect"], {**self.EP, "set": "cafe"})
        self.assertEqual(remix["shots"], here["shots"])
        self.assertEqual((remix["set"], remix["co_stars"]), ("cafe", ["rosie"]))
        self.assertIn("rosie", {s.get("speaker") for s in remix["shots"]})
        self.assertNotIn("rosie", remix["cast"])
        self.assertLessEqual(len(remix["shots"]), 9)                 # brain rot's cutting, then its limit
        self.assertGreater(len(remix["shots"]), 3)


if __name__ == "__main__":
    unittest.main()
