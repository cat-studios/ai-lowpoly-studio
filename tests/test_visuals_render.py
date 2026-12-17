"""Pictures on cue in the render: places, the file written back, the text beside them.  python -m unittest discover tests"""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import blender_visuals as BV  # noqa: E402
import review  # noqa: E402
import run_episode as R  # noqa: E402
import visuals  # noqa: E402
from test_sentence_text import RES, SMALL, shots_of, tops  # noqa: E402
import sentence_text as ST  # noqa: E402

MEDIUM = {"main": [[0, 0.35, 0.25, 0.27, 0.65, 0.48], [8, 0.36, 0.24, 0.26, 0.66, 0.47]]}


def pic(**more):
    return {"kind": "picture", "subject": "a volcano", "word": "volcano", "where": "auto", **more}


class FloatBox(unittest.TestCase):
    def box(self, faces, aspect=1.0, smallest=0.22, side=None):
        got = BV.float_box(faces, aspect, smallest, side)
        if got:
            left, top, right, bottom = got
            self.assertGreaterEqual(right - left, smallest - 1e-6)
            self.assertAlmostEqual((right - left) * 9 / ((bottom - top) * 16), aspect, 5)       # never stretched
            self.assertTrue(0 < left and right < 1 and 0 < top and bottom <= 0.5 + 1e-9, got)
            for pts in faces.values():
                for _, l, ears, _, r, chin in pts:
                    self.assertFalse(left < r and right > l and top < chin and bottom > ears, got)
        return got

    def test_one_face(self):
        for aspect, smallest in ((1, 0.22), (4 / 3, 0.22), (0.5, 0.22), (3, 0.4), (1.6, 0.4)):
            with self.subTest(aspect):
                self.assertTrue(self.box(MEDIUM, aspect, smallest))
        self.assertTrue(self.box({}))                                                   # nobody in the picture

    def test_the_side_with_more_room(self):
        left = {"main": [[0, 0.1, 0.2, 0.22, 0.4, 0.45]]}
        right = {"main": [[0, 0.6, 0.2, 0.22, 0.9, 0.45]]}
        self.assertGreater(self.box(left)[0], 0.4)
        self.assertLess(self.box(right)[2], 0.6)

    def test_forced_side(self):
        for faces in (MEDIUM, {"main": [[0, 0.3, 0.2, 0.22, 0.6, 0.45]]}, {"main": [[0, 0.1, 0.35, 0.37, 0.4, 0.6]]}):
            a, b = self.box(faces, side="left"), self.box(faces, side="right")
            self.assertLess(a[0] + a[2], b[0] + b[2])
        self.assertLessEqual(sum(self.box(MEDIUM, side="left")[::2]) / 2, 0.51)

    def test_a_guest(self):
        both = {"main": [[0, 0.1, 0.3, 0.32, 0.35, 0.5]], "Tom": [[0, 0.65, 0.25, 0.27, 0.9, 0.5]]}
        self.assertTrue(self.box(both))
        self.assertTrue(self.box({**both, "Ann": []}))

    def test_every_measured_frame_counts(self):
        walk = {"main": [[f, 0.05 + f / 20, 0.3, 0.32, 0.25 + f / 20, 0.5] for f in range(14)]}
        self.assertLessEqual(self.box(walk)[3], 0.3)                                     # she crosses: above her

    def test_smaller_until_it_fits_then_nothing(self):
        far, near = self.box({"main": [[0, 0.45, 0.3, 0.3, 0.55, 0.4]]}), self.box({"main": [[0, 0.3, 0.02, 0.1, 0.7, 0.6]]})
        self.assertGreater(far[2] - far[0], near[2] - near[0])
        self.assertIsNone(BV.float_box({"main": [[0, 0.1, 0.0, 0.05, 0.9, 0.8]]}, 1, 0.22))
        self.assertIsNone(BV.float_box({"main": [[0, 0.3, 0.02, 0.1, 0.7, 0.6]]}, 3, 0.4))


class WriteBack(unittest.TestCase):
    FILE = "assets/visuals/abc.png"

    def run_it(self, disk, meanwhile=None, bookend=False, kind="picture", give=None, write=True):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(visuals, "draw") as draw:
            path = Path(d) / "ep.json"
            path.write_text(json.dumps(disk), encoding="utf-8-sig")
            ep = copy.deepcopy(disk)
            if bookend:
                ep["shots"].insert(0, {"line": "", "bookend": True, "duration": 1.3})

            def drawn(visual, line, *a, **k):
                if meanwhile:
                    path.write_text(json.dumps(meanwhile), encoding="utf-8")
                visual["kind"] = kind
                return give(line) if give else self.FILE
            draw.side_effect = drawn
            with contextlib.redirect_stdout(io.StringIO()):
                R.make_visuals(ep, path if write else None)
            return ep, json.loads(path.read_text(encoding="utf-8-sig"))

    def test_lands_on_its_own_shot_past_a_bookend(self):
        disk = {"shots": [{"line": "Hi there."}, {"line": "A volcano sleeps.", "visual": pic()}, {"line": "Bye."}]}
        ep, got = self.run_it(disk, bookend=True)
        self.assertEqual(ep["shots"][2]["visual"]["file"], self.FILE)
        self.assertTrue(ep["shots"][2]["visual_on"]["pop"])
        self.assertEqual(got, {"shots": [disk["shots"][0], {**disk["shots"][1], "visual": pic(file=self.FILE)}, disk["shots"][2]]})

    def test_the_new_kind_goes_along(self):
        got = self.run_it({"shots": [{"line": "A volcano sleeps.", "visual": pic(kind="icon")}]})[1]
        self.assertEqual(got["shots"][0]["visual"], pic(file=self.FILE))

    def test_an_edit_made_meanwhile_is_kept(self):
        disk = {"title": "a", "shots": [{"line": "A volcano sleeps.", "visual": pic()}, {"line": "The volcano woke.",
                                                                                          "visual": pic(subject="lava")}]}
        now = {"title": "b", "shots": [{"line": "New."}, {"line": "The volcano woke.", "visual": pic(subject="ash")},
                                       {"line": "A volcano sleeps.", "visual": pic(side="left")}]}
        got = self.run_it(disk, now)[1]
        now["shots"][2]["visual"]["file"] = self.FILE
        self.assertEqual(got, now)
        mine = {"shots": [{"line": "A volcano sleeps.", "visual": pic(file="assets/visuals/mine.png")}]}        # uploaded meanwhile
        self.assertEqual(self.run_it(disk, mine)[1], mine)

    def test_words_and_removals_stay_out(self):
        for subject, word in (("a volcano", "volcano"), ("a sea", "sea")):
            disk = {"shots": [{"line": f"The {word} is calm.", "visual": pic(subject=subject, word=word)}]}
            ep, got = self.run_it(disk, give=lambda line: None)
            self.assertEqual(got, disk)
            self.assertNotEqual(ep["shots"][0].get("visual"), disk["shots"][0]["visual"])

    def test_one_refused_for_its_sentence_isnt_given_the_others_file(self):
        disk = {"shots": [{"line": "A volcano sleeps.", "visual": pic()}, {"line": "No volcano here.", "visual": pic()}]}
        got = self.run_it(disk, give=lambda line: None if "No" in line else self.FILE)[1]
        self.assertNotIn("file", got["shots"][1]["visual"])

    def test_not_in_a_preview(self):
        disk = {"shots": [{"line": "A volcano sleeps.", "visual": pic()}]}
        ep, got = self.run_it(disk, write=False)
        self.assertEqual((got, ep["shots"][0]["visual"]["file"]), (disk, self.FILE))

    def test_odd_visuals_and_a_broken_file_never_end_a_render(self):
        for odd in ("x", [1], None, {}, pic(kind=["icon"]), pic(kind="number", file=["a"], word="none")):
            self.assertNotIn("visual_on", self.run_it({"shots": [{"line": "A volcano.", "visual": odd}]})[0]["shots"][0])
        ep = {"shots": [{"line": "A volcano.", "visual": pic()}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(visuals, "draw", return_value=self.FILE), \
                contextlib.redirect_stdout(io.StringIO()):
            (Path(d) / "e.json").write_text("{half", encoding="utf-8")
            R.make_visuals(ep, Path(d) / "e.json")
            self.assertEqual((Path(d) / "e.json").read_text(encoding="utf-8"), "{half")
        self.assertIn("visual_on", ep["shots"][0])

    def test_timing_that_fails_shows_nothing(self):
        def half(shots):
            shots[0]["visual_on"] = {}
            raise TypeError("odd")
        with mock.patch.object(visuals, "set_times", half):
            ep, got = self.run_it({"shots": [{"line": "A volcano sleeps.", "visual": pic()}]})
        self.assertNotIn("visual_on", ep["shots"][0])
        self.assertEqual(got["shots"][0]["visual"]["file"], self.FILE)

    def test_an_old_visual_on_goes(self):
        ep = {"shots": [{"line": "Hi.", "visual_on": {"t0": 0}}]}
        R.make_visuals(ep)
        self.assertEqual(ep, {"shots": [{"line": "Hi."}]})

    def test_without_a_visual_nothing_changes(self):
        ep = {"shots": [{"line": "Hi there.", "duration": 2.0}, {"line": "", "duration": 1.0}]}
        was = copy.deepcopy(ep)
        R.make_visuals(ep, "nowhere.json")
        self.assertEqual(ep, was)


class Text(unittest.TestCase):
    def words(self, shots, timing, boxes=()):
        return ST.plan(shots, timing, RES, "Arial Black", SMALL, 0.15, boxes)

    def test_no_big_word_and_no_stamp_beside_a_picture(self):
        s, t = shots_of("The volcano sleeps under seven frozen mountains.", "But nothing there is ever asleep.",
                        "It wakes every single morning hungry.")
        roles = lambda: {n: {w["role"] for w in self.words(s, t) if w["line"] == n} for n in range(3)}     # noqa: E731
        self.assertIn("big", roles()[0])
        self.assertIn("stamp", roles()[1])
        for k in range(3):
            s[k]["visual_on"] = {}
            self.assertTrue(roles()[k] & {"big", "stamp"})
            s[k]["visual_on"] = {"t0": 1}
        self.assertFalse(set().union(*roles().values()) & {"big", "stamp"})

    def test_any_shot_of_the_sentence_counts(self):
        s, t = shots_of("The volcano sleeps under", "seven frozen mountains.")
        s[0]["beat_group"] = s[1]["beat_group"] = 1
        self.assertIn("big", {w["role"] for w in self.words(s, t)})
        s[1]["visual_on"] = {"t0": 0}
        self.assertNotIn("big", {w["role"] for w in self.words(s, t)})
        s, t = shots_of("The volcano sleeps under seven frozen mountains.", "")          # a silent last beat
        s[0]["beat_group"] = s[1]["beat_group"] = 1
        s[1]["visual_on"] = {"t0": 0}
        self.assertNotIn("big", {w["role"] for w in self.words(s, t)})

    def boxes(self, visual, camera="medium", **more):
        s, t = shots_of("The volcano sleeps.", camera=camera)
        s[0].update(more)
        t["shots"][0].update(face={}, visual={"shown": 1, "boxes": visual})
        return R.text_boxes({"shots": s}, s, t), s, t

    def test_text_keeps_off_the_box(self):
        got, s, t = self.boxes([[0, 0.1, 0.35, 0.9, 0.5], [12, 0.1, 0.35, 0.9, 0.55]])
        self.assertEqual(got[-1][1], 2.5)                                                # to the shot's end
        self.assertTrue(got[-1][0] <= 0.5 and got[-1][6] > 0.55 and got[-1][3] < 0.35)
        free, words = tops(self.words(s, t)), self.words(s, t, got)
        self.assertNotEqual(free, tops(words))
        self.assertTrue(all(w["y"] >= 0.55 * RES[1] or w["y"] + w["size"] <= 0.35 * RES[1] for w in words))

    def test_a_small_box_is_no_head(self):
        """A head filmed from afar sends the words over it; a picture doesn't."""
        got = self.boxes([[0, 0.1, 0.45, 0.9, 0.5]])[0]
        self.assertTrue(all(ears == top for _, _, _, ears, top, _, _ in got))

    def test_bent_with_the_fisheye(self):
        box = [[0, 0.1, 0.1, 0.3, 0.2]]
        flat, bent = self.boxes(box)[0][0], self.boxes(box, "fisheye")[0][0]
        self.assertNotAlmostEqual(flat[2], bent[2], 2)
        self.assertAlmostEqual(bent[2] + R.FACE_GAP[0], min(R._bulge(0.1, y)[0] for y in (0.1, 0.15, 0.2)))
        self.assertEqual(bent[3], bent[4])

    def test_an_hp_bar_grows_heads_only(self):
        flat, hp = self.boxes([[0, 0.1, 0.3, 0.4, 0.4]])[0][0], self.boxes([[0, 0.1, 0.3, 0.4, 0.4]], hud=[{"kind": "hp"}])[0][0]
        self.assertEqual(flat, hp)


class Overlays(unittest.TestCase):
    """What stays up past its own sentence makes way for a picture on cue."""
    LEFT, RIGHT, BOARD = [0.05, 0.1, 0.33, 0.3], [0.66, 0.2, 0.96, 0.4], [0.1, 0.05, 0.9, 0.3]

    def up(self, style, hud, box, floats=True, head=None, n=3):
        """[(from, to)] an overlay put up in the first of n shots of 2 s is seen in; the second shot has a picture from 0.5 s on."""
        shots = [{"line": "one two", "camera": "waist", "talk": 1.0, "lead": 0.1, "duration": 2.0} for _ in range(n)]
        shots[0]["hud"] = hud
        shots[1]["visual_on"] = {"t0": 0.5, "t1": 2.0}
        timing = {"fps": 24, "total_frames": 48 * n, "shots": [{"f0": 1 + 48 * k, "n": 48, "face": {}} for k in range(n)]}
        timing["shots"][1]["visual"] = {"shown": 1, "boxes": [[f, *box] for f in (*range(12, 48, 2), 47)], **({"side": "left"} if floats else {})}
        if head:
            for tm in timing["shots"]:
                tm["head"] = {"main": [[0, *head]]}
        with tempfile.TemporaryDirectory() as d:
            R.write_captions(Path(d) / "c.ass", {"title": "", "shots": shots}, shots, timing, (216, 384),
                             {**R.S.DEFAULTS["captions"], "hud": True, "hud_kinds": {h["kind"]: True for h in hud}}, {})
            text = (Path(d) / "c.ass").read_text(encoding="utf-8")
        secs = lambda x: sum(float(v) * k for v, k in zip(x.split(":"), (3600, 60, 1)))              # noqa: E731
        spans = sorted((secs(ln.split(",")[1]), secs(ln.split(",")[2])) for ln in text.splitlines()
                       if ln.startswith("Dialogue") and f",{style}," in ln)
        out = []
        for a, b in spans:
            if out and a <= out[-1][1] + 0.02:
                out[-1][1] = max(b, out[-1][1])
            else:
                out.append([a, b])
        return out

    def check(self, got, away):
        self.assertTrue(got)
        self.assertEqual(any(a < 3.0 < b for a, b in got), not away, got)
        self.assertTrue(any(a < 2.0 < b for a, b in got) and any(a < 4.5 < b for a, b in got), got)          # before and after it

    def test_a_header(self):
        head = [{"kind": "header", "text": "STEP 1", "sub": "the big question"}]
        self.check(self.up("Header", head, self.LEFT), True)
        self.check(self.up("Header", head, [0.66, 0.3, 0.96, 0.45]), True)                  # any floating one
        self.check(self.up("Header", head, self.BOARD, floats=False), True)
        self.check(self.up("Header", head, [0.1, 0.2, 0.9, 0.5], floats=False), False)      # a board under it

    def test_the_column_on_the_left_only_when_they_touch(self):
        for style, hud in (("Hud", {"kind": "meter", "name": "STRESS", "value": 40.0}), ("Hud", {"kind": "count", "name": "PATS", "value": 3}),
                           ("Tag", {"kind": "tag", "text": "BOSS: ME"})):
            with self.subTest(hud["kind"]):
                self.check(self.up(style, [hud], self.LEFT), True)
                self.check(self.up(style, [hud], self.RIGHT), False)

    def test_a_battery_in_the_middle(self):
        hud = [{"kind": "meter", "look": "battery", "name": "YOU", "value": 40.0}]
        self.check(self.up("Hud", hud, self.BOARD, floats=False), True)
        self.check(self.up("Hud", hud, [0.75, 0.2, 0.96, 0.4]), False)

    def test_over_a_head(self):
        for hud in ({"kind": "hp", "who": None, "name": "HP", "value": 80.0}, {"kind": "gauge", "who": None, "name": "RISK", "value": 80.0}):
            self.check(self.up("Hud", [hud], self.LEFT, head=(0.3, 0.2)), True)
            self.check(self.up("Hud", [hud], self.RIGHT, head=(0.3, 0.2)), False)

    def test_no_picture_changes_nothing(self):
        import overlays
        lines = ["Dialogue: 6,0:00:01.00,0:00:05.00,Header,,0,0,0,,x"]
        self.assertIs(overlays._off(lines, [(0, 0, 1, 1)], []), lines)


class Title(unittest.TestCase):
    CFG = {"captions": {**R.S.DEFAULTS["captions"], "style": "phrase", "title_seconds": 3.0}}

    def shots(self, secs, **more):
        n = int(secs)                                               # a sentence of n seconds, "volcano" is said at once
        return [{"line": "Volcano " + "goes on " * n, "lead": 0.1, "talk": secs - 0.3, "duration": secs, "camera": "waist",
                 "beat_group": 1, "visual": {"kind": "words", "text": "volcano", "word": "volcano", "where": "float"}, **more},
                {"line": "Bye now.", "lead": 0.1, "talk": 1.0, "duration": 2.0, "camera": "waist", "beat_group": 2}]

    def on(self, shots, title="A title", **ep):
        ep = {"title": title, "fps": 24, "set": "r_kitchen", "shots": shots, **ep}
        logged = []
        R.make_visuals(ep, None, logged.append, title=R.title_time(ep, self.CFG))
        return shots[0].get("visual_on"), logged

    def test_it_waits_for_the_title(self):
        on, _ = self.on(self.shots(5.0))
        self.assertEqual((on["t0"], on["t1"], on["pop"]), (3.0, 5.0, True))

    def test_too_little_left(self):
        on, logged = self.on(self.shots(4.0))
        self.assertIsNone(on)
        self.assertIn("isn't shown", logged[-1])

    def test_no_title_no_wait(self):
        self.assertLess(self.on(self.shots(5.0), title="")[0]["t0"], 1)
        self.assertLess(self.on(self.shots(5.0), captions={"style": "build"})[0]["t0"], 1)

    def test_a_pov_card_too(self):
        on = self.on(self.shots(6.0, hud=[{"kind": "pov", "text": "you", "sub": ""}]), title="",
                     captions={"hud": True, "hud_kinds": {"pov": True}})[0]
        self.assertEqual(on["t0"], R.overlays.POV_SECONDS)

    def test_a_later_sentence_while_the_title_is_up(self):
        shots = self.shots(4.5)[::-1]
        shots[0]["duration"] = 1.5
        self.on(shots)
        self.assertEqual(shots[1]["visual_on"]["t0"], 1.5)

    def test_not_under_a_phone_screen(self):
        for screen in ("lock", "home", "call"):
            shots = self.shots(5.0)[::-1]
            shots[0]["phone"] = screen                              # it stays on
            self.on(shots, title="")
            self.assertNotIn("visual_on", shots[1])
            shots[1]["phone"] = ""
            self.on(shots, title="")
            self.assertIn("visual_on", shots[1])


class Translated(unittest.TestCase):
    def run_it(self, words, visual, line="We sleep eight hours and eat 5 km of noodles."):
        """The visual of a Lithuanian render when the model knows these words."""
        ep = {"title": "", "shots": [{"line": line[:20], "beat_group": 1, "visual": visual}, {"line": line[20:].strip(), "beat_group": 1}]}

        def lines(url, model, todo, name):
            if any(t not in words and t in visuals.texts(visual) for t in todo):
                raise ValueError("couldn't")
            return [words.get(t, "Mes miegame 5 km per nakti") for t in todo]
        import llm
        with tempfile.TemporaryDirectory() as d, mock.patch.object(llm, "translate_lines", lines), mock.patch.object(R, "ROOT", Path(d)):
            (Path(d) / "build").mkdir()
            R.translate_episode(ep, {"branding": {}, "ollama": {"url": "", "model": "m"}}, "lt", lambda m: None)
        self.assertTrue(ep["shots"][0]["line"].startswith("Mes"))                # the video is made either way
        return ep["shots"][0].get("visual")

    BARS = {"kind": "bars", "word": "eight", "bars": [{"label": "men", "value": 1}, {"label": "women", "value": 2}]}
    HOURS = {"kind": "number", "value": 8, "word": "eight", "unit": "hours"}

    def test_words_labels_and_units(self):
        self.assertEqual(self.run_it({"no bones": "be kaulu"}, {"kind": "words", "word": "sleep", "text": "no bones"})["text"], "be kaulu")
        self.assertEqual([b["label"] for b in self.run_it({"men": "vyrai", "women": "moterys"}, self.BARS)["bars"]], ["vyrai", "moterys"])
        self.assertEqual(self.run_it({"hours": "valandos"}, self.HOURS)["unit"], "valandos")

    def test_never_in_english(self):
        for words in ({}, {"hours": "Hours"}):
            got = self.run_it(words, self.HOURS)
            self.assertEqual((got["value"], got.get("unit")), (8, None))                     # the number stays
        self.assertIsNone(self.run_it({}, {"kind": "words", "word": "sleep", "text": "no bones"}))
        self.assertIsNone(self.run_it({"men": "vyrai", "women": "women"}, self.BARS))
        self.assertEqual(self.run_it({"km": "km"}, {**self.HOURS, "unit": "km"})["unit"], "km")      # she says that

    def test_signs_and_drawings_need_none(self):
        for v in ({**self.HOURS, "unit": "%"}, {**self.HOURS, "unit": "percent"}, {**self.HOURS, "unit": "$"}, pic(word="hours"),
                  {"kind": "words", "word": "eight", "text": "1601"}):
            self.assertEqual((visuals.texts(v), self.run_it({}, dict(v))), ([], v))

    def test_they_can_be_checked_on_the_page(self):
        ep = {"title": "men", "shots": [{"line": "Men and women.", "visual": self.BARS}]}
        self.assertEqual(R.translation_units(ep, {"branding": {}}), [("Men and women.", [0]), ("men", []), ("women", [])])


class After(unittest.TestCase):
    def test_scenes_put_together_keep_it(self):
        tm = {"f0": 5, "n": 9, "cam": "x", "visual": {"shown": 1, "boxes": []}, "face": {}}
        self.assertEqual(R.measured(tm), {"visual": tm["visual"], "face": {}})

    def still(self, on, n=10):
        with tempfile.TemporaryDirectory() as d:
            frames = Path(d) / "frames"
            frames.mkdir()
            for f in range(1, 31):
                (frames / f"f_{f:04d}.png").write_text(str(f))
            shot = {"line": "x", **({"visual_on": on} if on else {})}
            R.write_storyboard({"shots": [{"line": "a"}, shot]}, {"fps": 2, "shots": [{"f0": 1, "n": 4}, {"f0": 5, "n": n}]},
                               frames, Path(d) / "out")
            return int((Path(d) / "out" / "shot_02.png").read_text()) - 5

    def test_storyboard_waits_for_the_picture(self):
        self.assertEqual(self.still(None), 5)
        self.assertEqual(self.still({"t0": 1.0, "pop": True}), 5)
        self.assertEqual(self.still({"t0": 3.1, "pop": True}), 7)                        # 3.35 s = the 8th frame
        self.assertEqual(self.still({"t0": 4.9, "pop": True}), 9)                        # its last one at the latest

    def issues(self, *shown):
        ep = {"shots": [{"visual_on": {"t0": 0, "t1": 1}} for _ in shown] + [{}]}
        timing = {"shots": [{"f0": 1, "n": 9, **({} if s is None else {"visual": {"shown": s, "boxes": []}})} for s in shown] + [None]}
        out = []
        review.visual_issues(ep, timing, out)
        return ep, out

    def test_a_hidden_picture_is_a_warning_without_a_redo(self):
        ep, out = self.issues(1, 0.49, 0.5, None, 0)
        self.assertEqual([(i["level"], i["shots"]) for i in out], [("warn", [2, 5])])
        self.assertEqual(review.fix_plan(ep, out), {})
        self.assertEqual(self.issues(1, 1)[1], [])

    def test_part_of_the_check(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(review, "visual_issues", wraps=review.visual_issues) as v, \
                contextlib.redirect_stdout(io.StringIO()):
            review.check({"shots": []}, {"fps": 24, "shots": [], "total_frames": 0}, d, Path(d) / "x.mp4", {})
            v.assert_called_once()


if __name__ == "__main__":
    unittest.main()
