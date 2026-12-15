import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import fonts  # noqa: E402
import run_episode as R  # noqa: E402
import sentence_text as ST  # noqa: E402
import settings as S  # noqa: E402

SMALL = {"the", "a", "is", "of", "your", "that's", "only", "for", "and"}
RES = [216, 384]


def shots_of(*lines, camera="medium", talk=2.0):
    """One shot per line, 2.5 s each at 24 fps."""
    s = [{"line": ln, "talk": talk, "lead": 0.15, "camera": camera} for ln in lines]
    t = {"fps": 24, "total_frames": 60 * len(s), "shots": [{"f0": 1 + 60 * i, "n": 60} for i in range(len(s))]}
    return s, t


def plan(*lines, **kw):
    s, t = shots_of(*lines, **kw)
    return ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ("closeup",))


class Width(unittest.TestCase):
    def test_wider_text_is_wider(self):
        self.assertGreater(fonts.text_width("WWWW", "Arial Black", 20), fonts.text_width("iiii", "Arial Black", 20) * 2)

    def test_scales_with_size(self):
        a, b = (fonts.text_width("Hello", "Arial Black", s) for s in (10, 20))
        self.assertAlmostEqual(b, 2 * a, places=3)

    def test_unknown_font_falls_back(self):
        self.assertAlmostEqual(fonts.text_width("abcd", "No Such Font", 10), 0.68 * 10 * 4)


class Roles(unittest.TestCase):
    def test_power_word_wins(self):
        self.assertEqual(ST.roles("That's only half true".split(), SMALL)[2], "big")

    def test_number_wins(self):
        self.assertEqual(ST.roles("Only 46 percent kissed romantically".split(), SMALL)[1], "big")

    def test_last_strong_word(self):
        self.assertEqual(ST.roles("Your nose picks your perfect match".split(), SMALL)[-1], "big")

    def test_short_line_has_none(self):
        self.assertNotIn("big", ST.roles("Smell still matters".split(), SMALL))

    def test_turn_is_a_stamp(self):
        self.assertIn("stamp", ST.roles("But here comes the twist".split(), SMALL, turn=True))

    def test_small_words(self):
        self.assertEqual(ST.roles("the nose of a catgirl smells trouble".split(), SMALL)[0], "small")

    def test_no_big_when_not_allowed(self):
        self.assertNotIn("big", ST.roles("Your nose picks your perfect match".split(), SMALL, allow_big=False))

    def test_one_to_three_key_words_by_length(self):
        for line, n in (("Giant spiders hunt sleeping birds nightly", 1),
                        ("Giant spiders hunt sleeping birds nightly while curious scientists watch closely", 2),
                        ("Giant spiders hunt sleeping birds nightly while curious scientists watch closely behind "
                         "thick bulletproof glass", 3)):
            self.assertEqual(ST.roles(line.split(), SMALL).count("key"), n, line)

    def test_dull_words_are_never_coloured(self):
        words = "Several people came with many things going really into whole volcanoes".split()
        self.assertEqual([w for w, x in zip(words, ST.roles(words, SMALL)) if x in ("key", "big")], ["volcanoes"])

    def test_numbers_and_red_words_always_count(self):
        self.assertEqual(ST.roles("No cat has 9 lives".split(), SMALL)[0], "key")
        self.assertEqual(ST.roles("All 3 cats weigh 40".split(), SMALL)[1], "key")

    def test_a_dull_word_is_big_only_when_nothing_else_fits(self):
        self.assertEqual(ST.roles("Volcano ate the same things".split(), SMALL).index("big"), 4)
        self.assertEqual(ST.roles("The cats ate volcanoes with people".split(), SMALL).index("big"), 3)


class Plan(unittest.TestCase):
    def test_words_in_order_inside_the_line(self):
        w = plan("Your nose picks your perfect match", "Men wore the same shirt for two nights")
        self.assertEqual([x["t"] for x in w], sorted(x["t"] for x in w))
        self.assertTrue(all(x["t"] < x["end"] for x in w))

    def test_everything_fits_the_frame(self):
        w = plan("Supercalifragilisticexpialidocious nonsense happens because nobody measured SUPERCALIFRAGILISTIC")
        for x in w:
            self.assertLessEqual(x["x"] + fonts.text_width(x["text"], "Arial Black", x["size"]), 216 * 0.95 + 1, x)

    def test_long_line_makes_blocks_of_four_lines(self):
        w = plan("Security researchers gave several agents two whole hours to break into a fake cloud "
                 "setup they built to be hacked by everyone", talk=8.0)
        blocks = {}
        for x in w:
            blocks.setdefault(x["block"], set()).add(x["y"])
        self.assertGreater(len(blocks), 1)
        self.assertTrue(all(len(ys) <= 4 for ys in blocks.values()))

    def test_close_shot_in_the_middle_keeps_one_place(self):
        s, t = shots_of("Your nose picks", "your perfect", "match today")
        for x, cam in zip(s, ("medium", "closeup", "medium")):
            x.update(beat_group=1, camera=cam)
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ("closeup",))
        self.assertEqual({x["low"] for x in w if x["block"] == w[0]["block"]}, {True})

    def test_word_times_from_the_voice(self):
        s, t = shots_of("Your nose picks your match")
        s[0]["word_t"] = [0.0, 0.3, 0.9, 1.2, 1.5]
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertAlmostEqual(w[2]["t"], 0.15 + 0.9, places=3)
        s[0]["word_t"] = [0.0, 0.3]                      # the wrong number: spread by length
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertEqual(len(w), 5)
        self.assertLess(w[-1]["t"], 0.15 + 2.0)

    def test_no_big_word_twice_in_a_row_on_short_lines(self):
        w = plan("Nobody expected this strange result today", "That is completely wrong again")
        self.assertEqual({x["line"] for x in w if x["role"] in ("big", "stamp")}, {0})

    def test_silent_shots_and_nothing(self):
        self.assertEqual(plan("", ""), [])
        s, t = shots_of("— hello there everybody listening")
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, (), clean=lambda x: x.replace("—", ""))
        self.assertEqual(w[0]["text"], "hello")

    def test_emoji_are_not_drawn(self):
        s, t = shots_of("Wow \U0001F63B\u200d\U0001F525 \u2764\ufe0f caf\u00e9 \u0161uniukas\U0001F436 "
                        "\u017eaid\u017eia !! today")
        s[0]["word_t"] = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4]
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertEqual([x["text"] for x in w], ["Wow", "caf\u00e9", "\u0161uniukas", "\u017eaid\u017eia", "today"])
        self.assertAlmostEqual(w[-1]["t"], 0.15 + 1.4, places=3)        # the skipped words keep their time

    def test_the_turn_line_keeps_its_stamp(self):
        w = plan("Birds are weird", "Nobody knows why they sing", "But here comes the twist", "So now you know")
        self.assertIn(2, {x["line"] for x in w if x["role"] == "stamp"})


def ass(style, shots=None, timing=None, hud=None, brand=None, stickers=(), **cap):
    if shots is None:
        shots, timing = shots_of("Your nose picks your perfect match", "Men wore the same shirt for two nights")
    if hud:
        shots[0]["hud"] = hud
    cap = S.deep_merge(S.DEFAULTS["captions"], {"style": style, **cap})
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "c.ass"
        R.write_captions(p, {"title": "My title"}, shots, timing, RES, cap, brand or {}, stickers)
        return p.read_text(encoding="utf-8")


def built(text):
    """The sentence text's Dialogue lines: [(start, end, text)] in seconds."""
    sec = lambda t: sum(float(x) * m for x, m in zip(t.split(":"), (3600, 60, 1)))
    rows = [ln.split(",", 9) for ln in text.splitlines() if ln.startswith("Dialogue:") and ",Build," in ln]
    return [(sec(r[1]), sec(r[2]), r[9]) for r in rows]


class Draw(unittest.TestCase):
    def test_other_styles_unchanged(self):
        for style in ("phrase", "pixel", "boxed"):
            t = ass(style)
            self.assertNotIn("Style: Build", t)
            self.assertIn(",Title,", t)

    def test_build_replaces_captions_and_title(self):
        t = ass("build")
        self.assertIn("Style: Build", t)
        self.assertNotIn(",Title,,", t)
        self.assertFalse([ln for ln in t.splitlines() if ln.startswith("Dialogue:") and ",Caption," in ln])
        said = " ".join(re.sub(r"\{[^}]*\}", "", x) for _, _, x in built(t))
        for w in "Your nose picks your perfect match".split():
            self.assertIn(w, said)

    def test_same_video_same_text(self):
        self.assertEqual(ass("build"), ass("build"))

    def test_ass_characters_are_safe(self):
        s, t = shots_of(r"She wrote {\b1} backwards \N everywhere today")
        for ln in ST.ass_lines(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ()), RES, "Arial Black"):
            self.assertNotIn(r"\b1", ln)
            self.assertNotIn(r"\N", ln)

    def test_a_word_of_only_ass_characters_is_skipped(self):
        s, t = shots_of("She wrote \\ backwards")
        lines = ST.ass_lines(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ()), RES, "Arial Black")
        self.assertFalse([ln for ln in lines if ln.endswith("}")])

    def test_the_stamp_has_a_box(self):
        s, t = shots_of("Everybody believed this story completely", "Nobody checked the old story again",
                        "But here comes the twist", "So now you know everything")
        lines = ST.ass_lines(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ()), RES, "Arial Black")
        self.assertTrue(any(r"\p1" in ln and r"\frz4" in ln for ln in lines))

    def test_the_big_word_splits_and_sparkles(self):
        s, t = shots_of("Your nose picks your perfect match")
        lines = ST.ass_lines(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ()), RES, "Arial Black")
        self.assertEqual(len([ln for ln in lines if ln.endswith("}match")]), 3)      # the word, a red and a cyan copy
        self.assertEqual(len([ln for ln in lines if r"\p1" in ln]), 8)
        self.assertTrue(all(20 <= int(ln.split(":")[1].split(",")[0]) <= 29 for ln in lines))

    def test_headers_make_room(self):
        t = ass("build", hud=[{"kind": "header", "text": "STEP 2", "sub": ""}])
        self.assertNotIn("STEP 2", t)

    def test_name_signs_stay_and_sound_words_go(self):
        t = ass("build", hud=[{"kind": "label", "text": "MOO-3000"}], stickers=[("KABOOM", 1.0)])
        self.assertIn("MOO-3000", t)
        self.assertNotIn("KABOOM", t)

    def test_no_name_sign_where_the_words_sit_low(self):
        for extra, shown in (({"camera": "medium"}, True), ({"camera": "closeup"}, False), ({"phone": "call"}, False),
                             ({"desk": True}, False)):
            s, t = shots_of("Your nose picks your perfect match")
            s[0].update(extra)
            hud = [{"kind": "label", "text": "MOO-3000"}]
            self.assertEqual("MOO-3000" in ass("build", s, t, hud=hud), shown, extra)
            self.assertIn("MOO-3000", ass("phrase", s, t, hud=hud))

    def test_captions_off_stays_off(self):
        self.assertEqual(built(ass("build", mode="off")), [])

    def test_the_end_card_clears_the_words(self):
        rows = built(ass("build", brand={"end_text": "follow me", "end_seconds": 2.0}))      # 5 s video: from 3.0 s
        self.assertTrue(rows)
        self.assertTrue(all(a < b <= 3.0 for a, b, _ in rows), rows)

    def test_no_word_stays_after_the_cut(self):
        s, t = shots_of("Your nose picks your perfect match", "Men wore the same shirt")
        t["shots"], t["total_frames"] = [{"f0": 1, "n": 64}, {"f0": 65, "n": 64}], 128       # the cut: 2.6667 s
        first = [r for r in built(ass("build", s, t)) if r[0] < 64 / 24]
        self.assertTrue(first)
        self.assertTrue(all(b < 64 / 24 for _, b, _ in first), first)

    def test_an_eyes_only_shot_keeps_the_words_at_the_top(self):
        cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})
        for camera in R.CLOSE_CAPTION_CAMS:
            s, t = shots_of("Your nose picks your perfect match", camera=camera)
            low = {x["low"] for x in R.sentence_words({}, s, t, RES, cap, {})}
            self.assertEqual(low, {camera != "macro"}, camera)
            hud = [{"kind": "label", "text": "MOO-3000"}]
            self.assertEqual("MOO-3000" in ass("build", s, t, hud=hud), camera == "macro", camera)

    def test_phone_and_desktop_shots_put_the_words_low(self):
        cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})
        for extra in ({"phone": "lock"}, {"desk": True}):
            s, t = shots_of("Your nose picks your perfect match", "Men wore the same shirt")
            s[1].update(extra)
            w = R.sentence_words({}, s, t, RES, cap, {})
            self.assertEqual([{x["low"] for x in w if x["line"] == n} for n in (0, 1)], [{False}, {True}])


if __name__ == "__main__":
    unittest.main()
