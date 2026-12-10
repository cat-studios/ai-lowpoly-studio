"""Looped data animations vary from cycle to cycle (animlib.sample), the first cycle is the one that was checked."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import animlib  # noqa: E402

LOOP = {"name": "t", "length": 1.0, "loop": True,
        "keys": [{"t": 0.0, "R": "rest", "head": ""}, {"t": 0.5, "R": "wave_up", "head": "head_tilt"},
                 {"t": 1.0, "R": "rest"}],
        "shake": [{"channel": "turn", "amount": 0.1, "speed": 6}]}


def old_sample(a, t):
    return animlib.sample(dict(a, loop=False), t % a["length"])


class Loops(unittest.TestCase):
    def test_first_cycle_as_made(self):
        for t in (0.0, 0.2, 0.5, 0.9):
            self.assertEqual(animlib.sample(LOOP, t, seed=3), old_sample(LOOP, t))

    def test_later_cycles_not_exact_repeats(self):
        a = animlib.sample(LOOP, 0.3, seed=3)
        later = [animlib.sample(LOOP, 0.3 + n, seed=3) for n in range(1, 8)]
        self.assertTrue(any(x != a for x in later))

    def test_seed_changes_it_and_is_steady(self):
        self.assertEqual(animlib.sample(LOOP, 5.3, seed=1), animlib.sample(LOOP, 5.3, seed=1))
        self.assertNotEqual(animlib.sample(LOOP, 5.3, seed=1), animlib.sample(LOOP, 5.3, seed=2))

    def test_cycles_cover_time_smoothly(self):
        prev = None
        for i in range(400):                    # 20 s at 20 fps: inside a cycle time moves forward, a little
            n, u = animlib._cycle(LOOP, i / 20, 7)
            self.assertTrue(0.0 <= u <= LOOP["length"] + 1e-9)
            if prev and prev[0] == n:
                self.assertGreaterEqual(u, prev[1])
                self.assertLess(u - prev[1], 0.07)
            prev = (n, u)
        self.assertGreater(prev[0], 10)

    def test_arm_poses_kept(self):
        for n in range(1, 6):
            v = animlib.sample(LOOP, n + 0.5, seed=4)
            self.assertAlmostEqual(v["armR"], old_sample(LOOP, 0.5)["armR"], delta=0.5)

    def test_one_shot_untouched(self):
        a = dict(LOOP, loop=False)
        self.assertEqual(animlib.sample(a, 3.0, seed=9), animlib.sample(a, 3.0))


if __name__ == "__main__":
    unittest.main()


class Polish(unittest.TestCase):
    def test_elbow_bends_first_straightens_last(self):
        self.assertGreater(animlib.joint_u("elbowR", 0.1, 2.0, 0.3), 0.3)     # bending: ahead
        self.assertLess(animlib.joint_u("elbowR", 2.0, 0.1, 0.3), 0.3)        # straightening: behind
        self.assertEqual(animlib.joint_u("armR", 0.1, 2.0, 0.3), 0.3)         # other joints: as they were

    def test_hugs_hold_gestures_settle(self):
        lib = animlib.library()
        self.assertTrue(lib["hug"].get("hold") and lib["hug_you"].get("hold"))
        self.assertFalse(lib["show_big"].get("hold"))

    def test_hug_open_is_not_a_t_pose(self):
        arm, raise_, rot, elbow = animlib.ARM["hug_open"]
        self.assertLess(raise_, 1.0)            # arms forward to the lens, not straight out to the sides


class NewGestures(unittest.TestCase):
    NEW = ["shrug", "giggle", "hands_on_hips", "impatient", "scratch_head", "phew", "fist_pump", "beckon", "shy",
           "rub_hands"]

    def test_in_the_catalog(self):
        import catalog
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"I don't know, who knows?": "shrug", "Phew, that was close": "phew",
                 "Wait, what? That makes no sense": "scratch_head", "Let's go!": "fist_pump", "Hehe, gotcha": "giggle",
                 "Come here, I'll show you": "beckon", "Okay I confess, a crush": "shy",
                 "My evil plan is simple": "rub_hands", "Obviously I was right": "hands_on_hips",
                 "Hurry up already": "impatient", "No, that's wrong": "shake_head", "Yes, exactly": "nod"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)


class ClipCheckParts(unittest.TestCase):
    """clipcheck sorts her vertex groups into the hands that test, the forearms, and the body they must stay out of."""

    def test_parts(self):
        import clipcheck as C
        self.assertEqual(C.part_of("J_Bip_R_Index2"), "R_hand")
        self.assertEqual(C.part_of("J_Bip_L_Hand"), "L_hand")
        self.assertEqual(C.part_of("J_Bip_L_LowerArm"), "L_fore")
        self.assertEqual(C.part_of("J_Bip_R_UpperArm"), "arm")
        self.assertEqual(C.part_of("J_Sec_Hair1_03"), "hair")
        self.assertEqual(C.part_of("J_Bip_C_Head"), "body")
        self.assertEqual(C.part_of("J_Bip_L_UpperLeg"), "body")


class MoreGestures(unittest.TestCase):
    """The second ten (2026-12-10): in the catalog, built in, and picked by the director from their words."""
    NEW = ["fan_self", "hand_on_heart", "giddy", "curtsy", "cup_ear", "hold_up", "heart_hands", "ta_da", "beg",
           "check_watch"]

    def test_in_the_catalog(self):
        import catalog
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)
            self.assertNotIn(n, catalog.CAST_VERBS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"It's so hot in here": "fan_self", "I promise, I mean it": "hand_on_heart", "I can't wait!": "giddy",
                 "Pleased to meet you, my lady": "curtsy", "What did you say?": "cup_ear",
                 "Hold up, not so fast": "hold_up", "I love you all": "heart_hands", "Ta-da, behold": "ta_da",
                 "Pretty please with a cherry": "beg", "Look at the time": "check_watch"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)

    def test_please_alone_is_no_begging(self):
        import direct_story as D
        shots = [{"action": "idle", "line": "Please subscribe for more"}]
        D.gestures(shots)
        self.assertNotEqual(shots[0]["action"], "beg")


class ThirdTen(unittest.TestCase):
    NEW = ["wave_big", "overwhelmed", "look_far", "sigh", "groove", "neck_rub", "jazz_hands", "bored", "air_guitar",
           "swoon"]

    def test_in_the_catalog_and_built_in(self):
        import catalog
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"Over here!": "wave_big", "This is too much": "overwhelmed", "Far away on the horizon": "look_far",
                 "Sigh, here we go again": "sigh", "This song is my jam": "groove", "Well, that was awkward": "neck_rub",
                 "Jazz hands, showtime": "jazz_hands", "I am so bored": "bored", "Rock on, guitar solo": "air_guitar",
                 "I think I'm in love": "swoon"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)


class BuiltinFirst(unittest.TestCase):
    """Built-in gestures take priority; an animation is made on demand only when none fits (the user, 2026-12-10)."""

    def test_other_words_find_the_built_in(self):
        import catalog
        for word, want in {"cheering": "celebrate", "chuckles": "giggle", "pleading": "beg", "waving": "wave",
                           "clapping": "clap", "startled": "surprised", "twirling": "spin", "shrug": "shrug",
                           "faint": "swoon"}.items():
            self.assertEqual(catalog.builtin_for(word), want, word)
        self.assertIsNone(catalog.builtin_for("juggle"))
        self.assertIsNone(catalog.builtin_for("watching"))

    def test_made_one_a_built_in_covers_plays_the_built_in(self):
        import catalog
        self.assertEqual(catalog.prefer_builtin("cheer"), "celebrate")
        self.assertEqual(catalog.prefer_builtin("wave"), "wave")
        self.assertEqual(catalog.prefer_builtin("juggle"), "juggle")

    def test_ensure_never_makes_what_a_built_in_covers(self):
        import animgen
        from unittest import mock
        with mock.patch.object(animgen, "_ollama", side_effect=AssertionError("asked the AI to make one")):
            self.assertEqual(animgen.ensure("cheering"), "celebrate")
            self.assertEqual(animgen.ensure("plead"), "beg")

    def test_director_uses_built_ins_for_other_words(self):
        import autodirect as A
        shots = A.direct("Hello there everyone today\n[do:plead] Give it back now\n[chuckles] okay fine then")["shots"]
        self.assertEqual([s.get("action") for s in shots[1:]], ["beg", "giggle"])
        self.assertFalse(any(s.get("want") for s in shots))

    def test_render_swaps_gone_animations(self):
        import run_episode as R
        ep = {"shots": [{"action": "cheer"}, {"action": "zz_gone_made_one"}, {"action": "idle", "listen": "chuckles"}]}
        import animgen
        from unittest import mock
        with mock.patch.object(animgen, "ensure", return_value=None):
            R.resolve_animations(ep, log=lambda m: None)
        self.assertEqual(ep["shots"][0]["action"], "celebrate")
        self.assertEqual(ep["shots"][1]["action"], "idle")
        self.assertEqual(ep["shots"][2]["listen"], "giggle")


class FourthTen(unittest.TestCase):
    NEW = ["salute", "yawn", "peek", "duck_down", "dodge", "kick", "shoo", "push", "reach_up", "tantrum"]

    def test_in_the_catalog_and_built_in(self):
        import catalog, animlib
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"Yes sir, reporting for duty": "salute", "I am so sleepy": "yawn", "Let me peek": "peek",
                 "Get down, take cover": "duck_down", "Missed me, dodged it": "dodge", "I kicked it": "kick",
                 "Shoo, go away": "shoo", "It won't budge, push harder": "push", "I can't reach the top shelf": "reach_up",
                 "It's not fair": "tantrum"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)

    def test_loose_words_are_not_gestures(self):
        import direct_story as D
        for line in ["We kicked off the show", "Turn on push notifications"]:
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertNotIn(shots[0]["action"], ("kick", "push"), line)

    def test_made_salute_and_yawn_give_way(self):
        import catalog
        self.assertEqual(catalog.prefer_builtin("salute"), "salute")
        self.assertEqual(catalog.builtin_for("sleepy"), "yawn")


class FifthTen(unittest.TestCase):
    NEW = ["nom", "stir", "march", "knee_slap", "boxing", "swim", "flap", "zombie", "airplane", "shake_fist"]

    def test_in_the_catalog_and_built_in(self):
        import catalog, animlib
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"Mmm, delicious": "nom", "Stir it slowly": "stir", "Left, right, left, we march": "march",
                 "Stop, I'm dying, this is hilarious": "knee_slap", "Put 'em up, fight me": "boxing",
                 "I swam all the way": "swim", "Bawk bawk, chicken": "flap", "The zombies want brains": "zombie",
                 "Zoom zoom, I'm flying like a plane": "airplane", "Curse you, moon": "shake_fist"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)

    def test_other_words(self):
        import catalog
        self.assertEqual(catalog.builtin_for("munching"), "nom")
        self.assertEqual(catalog.builtin_for("swimming"), "swim")
        self.assertEqual(catalog.builtin_for("punch"), "boxing")


class SixthTen(unittest.TestCase):
    NEW = ["disco", "robot", "yoga_tree", "doze", "air_drums", "dj", "golf", "hula", "rock_baby", "sob"]

    def test_in_the_catalog_and_built_in(self):
        import catalog, animlib
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"Let's boogie, disco time": "disco", "Beep boop, I am a robot": "robot", "Namaste, yoga time": "yoga_tree",
                 "I keep nodding off": "doze", "Ba dum tss": "air_drums", "I am the DJ tonight": "dj", "A hole in one": "golf",
                 "Aloha from Hawaii": "hula", "Shh, the baby is sleeping": "rock_baby", "Boo-hoo, I'm crying": "sob"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)

    def test_sob_is_its_own_gesture_cry_stays_sad(self):
        import catalog
        self.assertEqual(catalog.builtin_for("sobbing"), "sob")
        self.assertEqual(catalog.builtin_for("cry"), "sad")


class SeventhTen(unittest.TestCase):
    NEW = ["lasso", "jump_rope", "wipe", "rawr", "kayak", "climb", "surf", "tug", "brush_teeth", "texting"]

    def test_in_the_catalog_and_built_in(self):
        import catalog, animlib
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"Yeehaw, partner": "lasso", "Time for jump rope": "jump_rope", "Wax on, wax off": "wipe",
                 "Rawr, I'm a monster": "rawr", "We went kayaking": "kayak", "Climb the ladder": "climb",
                 "Cowabunga, surf's up": "surf", "Heave ho, tug of war": "tug", "Go brush your teeth": "brush_teeth",
                 "He never texted me back": "texting"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)


class EighthTen(unittest.TestCase):
    NEW = ["surrender", "side_stretch", "squat", "penguin", "sweep", "cast_spell", "pat_belly", "jumping_jacks",
           "dizzy", "karate_chop"]

    def test_in_the_catalog_and_built_in(self):
        import catalog, animlib
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"Okay, I surrender": "surrender", "Let me warm up first": "side_stretch", "Leg day means squats": "squat",
                 "Waddle like a penguin": "penguin", "Grab a broom and sweep": "sweep", "Abracadabra, be gone": "cast_spell",
                 "I'm stuffed after that pizza": "pat_belly", "Ten jumping jacks": "jumping_jacks",
                 "The room is spinning, so dizzy": "dizzy", "Hi-yah, karate time": "karate_chop"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)


class CameraPace(unittest.TestCase):
    def test_one_reframe_a_line_after_eight_words(self):
        import direct_story as D
        shots = [{"beat_group": 0, "line": "one two three", "camera": c, "action": "idle"}
                 for c in ("waist", "closeup", "dramatic", "medium", "closeup", "dramatic")]
        D.steady_cameras(shots)
        cams = [s["camera"] for s in shots]
        self.assertLessEqual(sum(a != b for a, b in zip(cams, cams[1:])), 1, cams)
        self.assertEqual(cams[0], cams[2])           # 6 words in: too soon

    def test_a_far_shot_is_one_beat_then_in_to_her(self):
        import direct_story as D
        shots = [{"beat_group": 0, "line": "intro words"}] + \
                [{"beat_group": 1, "line": "one two", "camera": "wide", "move": "pull_out", "action": "idle"}
                 for _ in range(3)]
        shots += [{"beat_group": g, "line": "x"} for g in (2, 3)]
        D.steady_cameras(shots)
        self.assertEqual([s["camera"] for s in shots[1:4]], ["wide", "waist", "waist"])
        self.assertEqual(shots[1]["move"], "static")

    def test_walk_and_talk_one_camera_a_line_and_pauses_for_guests(self):
        import direct_story as D
        shots = [{"beat_group": g, "line": "hi there", "action": "idle"} for g in (0, 0, 0, 1, 1)]
        shots[3]["events"] = [{"who": "mom", "do": "enter"}]
        D.walk_and_talk(shots, {"mom"})
        self.assertEqual(len({s["camera"] for s in shots[:3]}), 1)
        self.assertTrue(shots[0].get("stroll"))
        self.assertFalse(shots[3].get("stroll") or shots[4].get("stroll"))


class GuestGestures(unittest.TestCase):
    def test_a_guest_line_gets_a_gesture(self):
        import direct_story as D
        shots = [{"action": "idle", "line": "I don't know, honestly", "speaker": "mom"}]
        D.gestures(shots)
        self.assertEqual(shots[0]["action"], "shrug")


class LastThirtyFour(unittest.TestCase):
    NEW = ["hammer", "throw", "bow_arrow", "fishing", "sprinkler", "drive", "ride_horse", "arm_circles", "bunny_hop",
           "peekaboo", "high_five", "huff", "point_self", "shimmy", "lift_weights", "shoot_hoop", "air_violin", "dab",
           "headbang", "gorilla", "stinky", "jog", "hula_hoop", "shush", "tightrope", "ballet", "macarena", "dig",
           "itchy", "air_piano", "raise_roof", "superhero", "pom_poms", "tennis"]

    def test_in_the_catalog_and_built_in(self):
        import catalog, animlib
        self.assertEqual(len(self.NEW), 34)
        self.assertGreaterEqual(len(catalog.BUILTIN_ANIMS), 160)
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"Hammer it in": "hammer", "Throw it to me": "throw", "A bow and arrow": "bow_arrow",
                 "Gone fishing today": "fishing", "Do the sprinkler": "sprinkler", "Road trip!": "drive",
                 "Ride a horse": "ride_horse", "Time to loosen up": "arm_circles", "Hop like a bunny": "bunny_hop",
                 "Peekaboo!": "peekaboo", "High five!": "high_five", "Hmph.": "huff", "Who, me?": "point_self",
                 "Shimmy shimmy": "shimmy", "Time to pump iron": "lift_weights", "Slam dunk": "shoot_hoop",
                 "The world's smallest violin": "air_violin", "Time to dab": "dab", "Headbanging all night": "headbang",
                 "Like a gorilla": "gorilla", "It stinks in here": "stinky", "Morning run": "jog",
                 "Hula hoop time": "hula_hoop", "Shh, it's our secret": "shush", "Walking a tightrope": "tightrope",
                 "I did ballet": "ballet", "Do the macarena": "macarena", "Start digging": "dig", "So itchy": "itchy",
                 "Play the piano": "air_piano", "Raise the roof": "raise_roof", "A superhero": "superhero",
                 "A cheerleader": "pom_poms", "Tennis, anyone?": "tennis"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)

    def test_old_synonyms_kept(self):
        import catalog
        for w, a in {"sulk": "sad", "pirouette": "spin", "rock_out": "air_guitar", "balance": "yoga_tree",
                     "hop": "jump"}.items():
            self.assertEqual(catalog._SYN.get(w), a, w)
