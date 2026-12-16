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
    return ST.plan(s, t, RES, "Arial Black", SMALL, 0.15)


def reach(w, at):
    """A word's rectangle (left, top, right, bottom) in pixels at time `at`: the pop and the stamp's landing included."""
    wide, high, age = fonts.text_width(w["text"], "Arial Black", w["size"]), w["size"], at - w["t"]
    cx, cy, grow = w["x"] + wide / 2, w["y"] + high / 2, 1.0
    if w["role"] == "big" and age < 0.24:
        grow = 1.12
    if w["role"] == "stamp":
        grow, wide = 1.6 if age < 0.12 else 1.0, wide + 10
        wide, high = wide + high * 0.07, high + wide * 0.07                    # tilted 4 degrees
    return (cx - wide * grow / 2 - 1, cy - high * grow / 2 - 1, cx + wide * grow / 2 + 1, cy + high * grow / 2 + 1)


def covered(words, boxes):
    """Every (word, time) where a word touches a face, checked each hundredth of a second."""
    W, H = RES
    out = []
    for w in words:
        for k in range(int(round((w["end"] - w["t"]) * 100))):
            at = w["t"] + k / 100
            x0, y0, x1, y1 = reach(w, at)
            out += [(w["text"], round(at, 2)) for t0, t1, l, _, top, r, chin in boxes
                    if t0 <= at < t1 and x0 < r * W and x1 > l * W and y0 < chin * H and y1 > top * H]
    return out


def tops(words):
    """Where the block's first row is, per block and shown place."""
    out = {}
    for w in words:
        out.setdefault(w["block"], w["y"])
    return list(out.values())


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
        s, t = shots_of("Security researchers gave several agents two whole hours to break into a fake cloud "
                        "setup they built to be hacked by everyone", talk=8.0)
        t["shots"][0]["n"] = 200
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15)
        blocks = {}
        for x in w:
            blocks.setdefault(x["block"], set()).add(x["y"])
        self.assertGreater(len(blocks), 1)
        self.assertTrue(all(len(ys) <= 4 for ys in blocks.values()))

    def test_word_times_from_the_voice(self):
        s, t = shots_of("Your nose picks your match")
        s[0]["word_t"] = [0.0, 0.3, 0.9, 1.2, 1.5]
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertAlmostEqual(w[2]["t"], 0.15 + 0.9, places=3)
        s[0]["word_t"] = [0.0, 0.3]                      # the wrong number: spread by length
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertEqual(len(w), 5)
        self.assertLess(w[-1]["t"], 0.15 + 2.0)

    def test_word_times_that_are_no_numbers(self):
        s, t = shots_of("Your nose picks")
        for bad in ([0.0, None, 0.9], [0.0, "x", 0.9]):
            s[0]["word_t"] = bad
            self.assertEqual(len(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())), 3)
            self.assertIn("nose", ass("phrase", s, t))

    def test_a_silent_shot_in_the_middle_keeps_the_line_whole(self):
        s, t = shots_of("Your nose picks", "", "your perfect match")
        for x in s:
            x["beat_group"] = 1
        self.assertEqual({w["line"] for w in ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())}, {0})
        self.assertEqual([(p["k0"], p["k1"]) for p in R.speech_spans({"shots": s}, t)], [(0, 2)])
        s[1]["beat_group"] = None                        # something else in between: two lines, as before
        self.assertEqual(len(R.speech_spans({"shots": s}, t)), 2)

    def test_the_last_big_word_brings_a_word_along(self):
        word = lambda t, role="plain": {"raw": t, "text": t, "role": role}                      # noqa: E731
        items = [word(f"wonderful{k}") for k in range(8)]
        n = next(n for n in range(2, 9) if len(ST._blocks(items[:n] + [word("today", "big")], *RES, "Arial Black")) == 2)
        for raw, last in ((items[n - 1]["raw"], 2), ("stop.", 1)):                   # not across a full stop
            items[n - 1]["raw"] = raw
            blocks = ST._blocks(items[:n] + [word("today", "big")], *RES, "Arial Black")
            self.assertEqual((len(blocks[-1]), sum(map(len, blocks))), (last, n + 1))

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


WIDE, CLOSE = (0.42, 0.3, 0.34, 0.58, 0.41), (0.2, 0.1, 0.2, 0.8, 0.58)
LOW_CAM, MEDIUM = (0.38, 0.2, 0.23, 0.62, 0.32), (0.36, 0.17, 0.25, 0.64, 0.37)


class Faces(unittest.TestCase):
    """The words never touch a face, and sit as near the middle as it lets them."""

    def placed(self, boxes, *lines, group=False, talk=2.0):
        s, t = shots_of(*lines, talk=talk)
        for x in s if group else ():
            x["beat_group"] = 1
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, boxes)
        self.assertEqual(covered(w, boxes), [])
        self.assertTrue({x["text"] for x in w} >= {x for ln in lines for x in ln.split()})          # nothing left out
        self.assertGreaterEqual(min(x["size"] for x in w), RES[1] * 0.042)
        return w

    def one_place(self, w):
        self.assertFalse([x for x in w if x["still"]])
        self.assertEqual(len(set(tops([x for x in w if x["line"] == 0]))), 1)

    def test_no_face_is_the_middle(self):
        w = self.placed((), "Your nose picks your perfect match")
        self.one_place(w)
        top, bottom = min(x["y"] for x in w), max(x["y"] + x["size"] for x in w)
        self.assertAlmostEqual((top + bottom) / 2, RES[1] / 2, delta=3)

    def test_every_row_is_centred(self):
        rows = {}
        for x in self.placed((), "Your nose picks your perfect match today because the toaster said so"):
            rows.setdefault((x["block"], x["y"]), []).append(x)
        self.assertGreater(len(rows), 2)
        for r in rows.values():
            right = r[-1]["x"] + fonts.text_width(r[-1]["text"], "Arial Black", r[-1]["size"])
            self.assertAlmostEqual((r[0]["x"] + right) / 2, RES[0] / 2, delta=RES[0] * 0.04)

    def test_push_in(self):
        grow = [(k / 10, k / 10 + 0.2, 0.4 - k * 0.008, 0.3 - k * 0.008, 0.34 - k * 0.006, 0.6 + k * 0.008, 0.42 + k * 0.006)
                for k in range(25)]
        self.one_place(self.placed(grow, "Your nose picks your perfect match"))

    def test_jump(self):
        up = [0.16 * max(0, 1 - abs(k - 12) / 6) for k in range(25)]
        self.one_place(self.placed([(k / 10, k / 10 + 0.2, 0.4, 0.3 - u, 0.34 - u, 0.6, 0.45 - u) for k, u in enumerate(up)],
                                   "Now it burns both sides and everything else"))

    def test_two_shot(self):
        self.one_place(self.placed([(0, 2.5, 0.1, 0.22, 0.3, 0.4, 0.42), (0, 2.5, 0.6, 0.15, 0.22, 0.9, 0.38)],
                                   "We both know that this toaster started everything"))

    def test_wide_to_close_cut(self):
        w = self.placed([(0, 2.5, *WIDE), (2.5, 5, *CLOSE)], "First you see everything from far", "then suddenly my face is here",
                        group=True)
        self.one_place(w)

    def test_four_rows_on_a_medium_shot(self):
        w = self.placed([(0, 2.5, *MEDIUM)], "Wait what why does my toaster always burn one side")
        self.assertEqual(len({x["y"] for x in w}), 4)
        self.one_place(w)
        self.assertEqual({x["size"] for x in w if x["role"] == "plain"}, {RES[1] * ST.WORD})
        self.assertGreater(min(x["y"] for x in w), 0.37 * RES[1])            # below her chin: nearest the middle

    def test_low_camera(self):
        self.one_place(self.placed([(0, 2.5, *LOW_CAM)], "It looked down at me like a tiny angry king"))

    def test_from_afar_it_sits_just_over_her_ears(self):
        w = self.placed([(0, 2.5, *WIDE)], "Seriously this toaster is being so dramatic")
        self.assertAlmostEqual(max(x["y"] + x["size"] for x in w), 0.3 * RES[1], delta=8)

    def test_the_stamp_lands_clear_of_her(self):
        lines = ("Birds are weird", "Nobody knows why they sing", "But here comes the twist", "So now you know")
        w = self.placed([(0, 10, *CLOSE)], *lines)
        self.assertIn("stamp", {x["role"] for x in w})

    def test_the_place_moves_only_at_a_cut_that_forces_it(self):
        up, down = (0.2, 0.05, 0.08, 0.8, 0.55), (0.2, 0.4, 0.42, 0.8, 0.95)
        w = self.placed([(0, 2.5, *up), (2.5, 5, *down)], "Your nose picks", "your perfect match", group=True)
        again = [x for x in w if x["still"]]
        self.assertEqual([x["text"] for x in again], ["Your", "nose", "picks"])
        self.assertEqual({x["t"] for x in again}, {2.5})
        self.assertEqual({x["end"] for x in w if x["t"] < 2.5}, {2.5})
        lines = ST.ass_lines(again, RES, "Arial Black")
        self.assertEqual(len(lines), 3)
        self.assertFalse([ln for ln in lines if r"\t(" in ln or r"\blur" in ln])           # already there: it doesn't land again
        self.assertEqual(len(ST.sparkles(w)), 1)

    def test_little_room_means_fewer_smaller_words_not_tiny_ones(self):
        w = self.placed([(0, 2.5, 0.05, 0.16, 0.17, 0.95, 0.9)], "Your nose picks your perfect match")
        self.assertGreater(len({x["block"] for x in w}), 1)

    def test_a_face_that_fills_the_frame_is_left_alone(self):
        s, t = shots_of("Your nose picks your perfect match")
        self.assertEqual(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, [(0, 2.5, 0, 0, 0, 1, 1)]), [])


class Boxes(unittest.TestCase):
    """run_episode.text_boxes: what Blender measured, else the camera."""

    def boxes(self, face=None, **shot):
        s, t = shots_of("Your nose picks your perfect match")
        s[0].update(shot)
        if face is not None:
            t["shots"][0]["face"] = face
        return R.text_boxes({}, s, t)

    def test_measured_faces_of_everyone(self):
        b = self.boxes({"main": [[0, 0.4, 0.2, 0.25, 0.6, 0.4], [30, 0.4, 0.3, 0.35, 0.6, 0.5]], "mom": [[0, 0.1, 0.2, 0.25, 0.2, 0.4]]})
        self.assertEqual(len(b), 3)
        self.assertEqual((b[0][0], b[1][1]), (0.0, 2.5))                         # no moment between two samples is left out
        self.assertGreaterEqual(b[0][1], b[1][0])
        self.assertLess(b[0][4], 0.25)
        self.assertGreater(b[0][6], 0.4)

    def test_a_held_last_frame_keeps_its_face(self):
        (b,) = self.boxes({"main": [[0, 0.4, 0.2, 0.25, 0.6, 0.4]]})        # measured up to frame 0, shown for 2.5 s
        self.assertEqual(b[1], 2.5)

    def test_nobody_in_the_picture(self):
        self.assertEqual(self.boxes({}), [])

    def test_an_older_render_goes_by_the_camera(self):
        for cam in R.FACE_AT:
            (b,) = self.boxes(camera=cam)
            self.assertEqual(b[:2], (0.0, 2.5))
            w = plan_with(b)
            self.assertTrue(w, cam)
            self.assertEqual(covered(w, [b]), [], cam)

    def test_a_cutaway_keeps_its_subject(self):
        for face in (None, {}):
            ((_, _, _, _, top, _, end),) = self.boxes(face, cutaway="a toaster")
            self.assertTrue(top < 0.5 < end)

    def test_the_fisheye_bulge_makes_the_face_bigger(self):
        face = {"main": [[0, 0.3, 0.25, 0.3, 0.7, 0.7]]}
        (a,), (b,) = self.boxes(face), self.boxes(face, camera="fisheye")
        self.assertTrue(b[2] < a[2] and b[4] < a[4] and b[5] > a[5] and b[6] > a[6])

    def test_her_texts_drop_in_at_the_top(self):
        ((a, b, *_, top, _, end),) = self.boxes({}, texts=["hey, you there?"])
        self.assertTrue(0 < a < b and top < 0.045 and end > 0.119)
        self.assertEqual(len(self.boxes({}, texts=["hey"], phone="lock")), 1)            # (stacked on the lock screen)

    def test_signs_phones_and_windows_have_their_place(self):
        self.assertEqual(len(self.boxes({}, hud=[{"kind": "label", "text": "MOO-3000"}])), 1)
        ((*_, top, _, end),) = self.boxes({"main": [[0, 0.4, 0.2, 0.25, 0.6, 0.4]]}, phone="home")      # she's behind it
        self.assertEqual((top, end), (0.0, 0.58))
        self.assertEqual(len(self.boxes({"main": [[0, 0.4, 0.2, 0.25, 0.6, 0.4]]}, desk=True)), 2)


def plan_with(*boxes):
    s, t = shots_of("Your nose picks your perfect match")
    return ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, boxes)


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

    def test_words_keep_off_a_name_sign(self):
        s, t = shots_of("Your nose picks your perfect match")
        s[0]["hud"] = [{"kind": "label", "text": "MOO-3000"}]
        t["shots"][0]["face"] = {"main": [[0, 0.36, 0.17, 0.25, 0.64, 0.37]]}
        cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})
        for w in R.sentence_words({}, s, t, RES, cap, {}):
            self.assertFalse(0.41 * RES[1] < w["y"] + w["size"] and w["y"] < 0.53 * RES[1], w)

    def test_switched_off_overlays_take_no_room(self):
        hud = [{"kind": "label", "text": "MOO-3000"}, {"kind": "dialog", "title": "Oh", "text": "no"},
               {"kind": "hp", "value": 50, "who": "main"}]
        cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build", "hud": False})
        got = []
        for h in ([], hud):
            s, t = shots_of("Your nose picks your perfect match")
            s[0]["hud"] = h
            t["shots"][0]["face"] = {"main": [[0, 0.45, 0.5, 0.51, 0.55, 0.55]]}
            got.append([w["y"] for w in R.sentence_words({}, s, t, RES, cap, {})])
        self.assertEqual(*got)

    def test_an_hp_bar_keeps_its_place_over_her_head(self):
        s, t = shots_of("Your nose picks your perfect match")
        t["shots"][0]["face"] = {"main": [[0, 0.45, 0.5, 0.51, 0.55, 0.55]]}
        cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})
        for hud, above in (([], True), ([{"kind": "hp", "value": 50, "who": "main"}], False)):
            s[0]["hud"] = hud
            words = R.sentence_words({}, s, t, RES, cap, {})
            self.assertEqual(any(w["y"] + w["size"] > 0.41 * RES[1] and w["y"] < 0.5 * RES[1] for w in words), above, hud)

    def test_no_word_stays_after_the_cut(self):
        s, t = shots_of("Your nose picks your perfect match", "Men wore the same shirt")
        t["shots"], t["total_frames"] = [{"f0": 1, "n": 64}, {"f0": 65, "n": 64}], 128       # the cut: 2.6667 s
        first = [r for r in built(ass("build", s, t)) if r[0] < 64 / 24]
        self.assertTrue(first)
        self.assertTrue(all(b < 64 / 24 for _, b, _ in first), first)

    def test_phone_and_desktop_shots_put_the_words_low(self):
        cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})
        for extra in ({"phone": "lock"}, {"desk": True}):
            s, t = shots_of("Your nose picks your perfect match", "Men wore the same shirt")
            s[1].update(extra)
            w = R.sentence_words({}, s, t, RES, cap, {})
            self.assertGreaterEqual(min(x["y"] for x in w if x["line"] == 1), 0.58 * RES[1])


if __name__ == "__main__":
    unittest.main()
