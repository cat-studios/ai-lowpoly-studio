"""Gameplay part 2, her in the corner: the see-through stage in Blender, her look at the game, her voice, her performance and the
finished video.
python -m unittest discover tests"""
import array
import ast
import contextlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import catalog  # noqa: E402
import gameplay_host as H  # noqa: E402
import run_episode as R  # noqa: E402

TREE = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))


def lifted(want, **ns):
    """These top-level pieces of blender_build (it only imports inside Blender): want(source of the piece) -> bool."""
    exec(compile(ast.Module([n for n in TREE.body if want(ast.unparse(n))], []), "blender_build", "exec"), ns)
    return ns


class Obj:
    def __init__(self, name, type="MESH", hidden=False):
        self.name, self.type, self.hide_render, self.keys = name, type, hidden, ["hide_render"]

    def animation_data_clear(self):
        self.keys = []


class SeeThroughStage(unittest.TestCase):
    def stage(self, ep):
        """blender_build's own render settings for this episode -> (render, {name: object})."""
        objs = [Obj("floor"), Obj("lamp0", hidden=True), Obj("sun", "LIGHT"), Obj("Face"), Obj("Hair"),
                Obj("blob_shadow"), Obj("shadow_mia")]
        r = types.SimpleNamespace(film_transparent=False, image_settings=types.SimpleNamespace(color_mode=None))
        lifted(lambda s: s.startswith(("def see_through(", "r.image_settings.color_mode =", "if EP.get('overlay')")),
               EP=ep, r=r, scene=types.SimpleNamespace(objects=objs), SET_OBJS=["floor", "lamp0", "sun"])
        return r, {o.name: o for o in objs}

    def test_only_she_is_left_and_the_lights(self):
        r, objs = self.stage({"overlay": True})
        self.assertEqual((r.image_settings.color_mode, r.film_transparent), ("RGBA", True))
        gone = {n for n, o in objs.items() if o.hide_render}
        self.assertEqual(gone, {"floor", "lamp0", "blob_shadow", "shadow_mia"})
        self.assertEqual({n for n, o in objs.items() if not o.keys}, gone)          # a key would bring them back
        self.assertEqual({n for n, o in objs.items() if o.keys}, {"sun", "Face", "Hair"})

    def test_any_other_video_is_untouched(self):
        r, objs = self.stage({})
        self.assertEqual((r.image_settings.color_mode, r.film_transparent), ("RGB", False))
        self.assertEqual({n for n, o in objs.items() if o.hide_render}, {"lamp0"})
        self.assertTrue(all(o.keys for o in objs.values()))

    def test_it_comes_after_all_that_hides_and_before_the_scene_is_saved(self):
        src = [ast.unparse(n) for n in TREE.body]
        at = next(i for i, s in enumerate(src) if s.startswith("if EP.get('overlay')"))
        for s in ("blender_void.apply(", "_pics = ", "_measured = ", "if EP.get('cast') and blender_cast.ACTS"):
            self.assertLess(max(i for i, x in enumerate(src) if x.startswith(s)), at, s)
        self.assertGreater(next(i for i, s in enumerate(src) if s.startswith("if BLEND_OUT:")), at)


class LookAtTheGame(unittest.TestCase):
    NS = lifted(lambda s: s.startswith(("def look_at_game(", "def smooth(", "def clamp(", "def lerp(", "EYE_MAX =")))

    def look(self, shots, i, t):
        p = {"turn": 0.1, "nod": 0.2, "yaw": 0.0}
        self.NS["look_at_game"](p, shots, i, t)
        return p

    def test_no_glance_is_todays_motion(self):
        for i in (0, 1):
            self.assertEqual(self.look([{}, {}], i, 0.2), {"turn": 0.1, "nod": 0.2, "yaw": 0.0})

    def test_head_and_eyes_go_to_the_left_of_the_picture(self):
        p = self.look([{"glance": 0.5}], 0, 1.0)
        self.assertAlmostEqual(p["turn"], 0.1 - 0.5)
        self.assertAlmostEqual(p["eye_side"], -self.NS["EYE_MAX"])
        self.assertEqual((p["nod"], p["yaw"]), (0.2, 0.0))
        self.assertGreater(self.look([{"glance": -0.5}], 0, 1.0)["turn"], 0.1)

    def test_it_eases_in_holds_over_a_cut_and_eases_out(self):
        shots = [{"glance": 0.4}, {"glance": 0.4}, {}]
        turn = lambda i, t: 0.1 - self.look(shots, i, t)["turn"]                    # noqa: E731
        self.assertAlmostEqual(turn(0, 0.0), 0.0)
        self.assertTrue(0.0 < turn(0, 0.1) < turn(0, 0.25) < 0.4)
        self.assertAlmostEqual(turn(0, 0.35), 0.4)
        self.assertAlmostEqual(turn(1, 0.0), 0.4)
        self.assertAlmostEqual(turn(2, 0.0), 0.4)
        self.assertAlmostEqual(turn(2, 0.35), 0.0)

    def test_it_is_called_after_every_other_look_and_before_the_springs(self):
        loop = next(s for s in map(ast.unparse, TREE.body)
                    if s.split("\n")[0].endswith(" in TRACKS.items():") and "SM.apply(p, s)" in s)
        at = loop.index("look_at_game(p, SHOTS, s['shot'], (fr - sf0) / FPS)")
        for other in ("look_at_lens(", "look_toward(", "listening("):
            self.assertLess(loop.rindex(other), at, other)
        self.assertLess(at, loop.index("SM.apply(p, s)"))


def tone(path, *parts, rate=44100):
    """A wav of (seconds, loud or not) parts."""
    a = array.array("h")
    for seconds, loud in parts:
        a.extend(int(12000 * loud * math.sin(k * 0.06)) for k in range(round(seconds * rate)))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(a.tobytes())


def said(*rows):
    return [{"at": at, "seconds": s, "line": f"line {k}", "feeling": "happy", "gesture": "clap", "wav": "x.wav", "words": []}
            for k, (at, s) in enumerate(rows)]


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def patch(self, *args, **kw):
        p = mock.patch.object(*args, **kw)
        self.addCleanup(p.stop)
        return p.start()


class HerVoice(Folder):
    LINES = [{"at": 1.0, "line": "okay then", "feeling": "angry", "gesture": "nod"},
             {"at": 7.0, "line": "secret words", "feeling": "happy", "gesture": "clap"}]

    def setUp(self):
        super().setUp()
        self.used, self.bad = [], ()
        self.patch(R, "ROOT", self.work)
        for engine in ("edge", "elevenlabs"):
            self.patch(R, f"_tts_{engine}", side_effect=AssertionError("online"))
            mock.patch.dict(R.ENGINES, {engine: mock.Mock(side_effect=AssertionError("online"))}).start()
        for engine in H.OFFLINE:
            mock.patch.dict(R.ENGINES, {engine: self.engine(engine)}).start()
        self.addCleanup(mock.patch.stopall)
        self.batches = []

    def engine(self, name):
        def speak(text, raw, voice):
            self.used.append((name, text, voice))
            print("heard:", text)
            if text in self.bad:
                raise SystemExit("no")
            tone(raw, (0.5, 1), (0.9, 0))
        return speak

    def speak(self, voice, installed=True, lines=LINES):
        py = self.work / "python.exe"
        if installed:
            py.touch()

        def batch(items):
            self.batches.append(len(items))
            for text, raw, v in items:                          # as run_episode._run_batch: what was spoken stays
                if text not in self.bad:
                    R.ENGINES[v["engine"]](text, raw, v)
            if any(text in self.bad for text, _, _ in items):
                raise SystemExit("batch")
        mock.patch.dict(R.BATCHED, {k: (lambda: py, batch, k) for k in ("local", "kokoro")}).start()
        self.patch(H.S, "load_settings", return_value={"voice": {"engine": "edge", "name": "x"}, "active_character": "a"})
        self.patch(R, "resolve_character", side_effect=lambda ep, cfg: ep["character"])
        self.out = io.StringIO()
        with contextlib.redirect_stdout(self.out):
            return H.speak(lines, {"voice": voice}, self.work / "build" / "v")

    def test_only_a_voice_on_this_pc_ever_speaks(self):
        for voice, installed, engine in (({"engine": "local"}, True, "local"), ({"engine": "kokoro", "name": "a"}, True, "kokoro"),
                                         ({"engine": "windows"}, True, "windows"), ({"engine": "edge", "name": "b"}, True, "windows"),
                                         ({"engine": "elevenlabs", "voice_id": "c"}, True, "windows"), ({}, True, "windows"),
                                         ({"engine": "local"}, False, "windows"), ({"engine": "kokoro"}, False, "windows"),
                                         ({"engine": "something"}, True, "windows")):
            with self.subTest(voice=voice, installed=installed), tempfile.TemporaryDirectory() as tmp:
                self.work, self.used = Path(tmp), []
                with mock.patch.object(R, "ROOT", self.work):
                    got, note = self.speak(voice, installed)
                self.assertEqual({e for e, _, _ in self.used}, {engine})
                self.assertEqual(len(got), 2)
                self.assertEqual(bool(note), voice.get("engine") != engine)

    def test_the_silence_at_the_end_of_a_take_goes(self):
        got, _ = self.speak({"engine": "windows"})
        self.assertAlmostEqual(got[0]["seconds"], 0.5, delta=0.1)
        self.assertAlmostEqual(R.wav_seconds(got[0]["wav"]), got[0]["seconds"])
        self.assertEqual((got[1]["at"], got[1]["line"], got[1]["gesture"], got[1]["words"]), (7.0, "secret words", "clap", []))

    def test_a_line_that_fails_is_dropped_and_all_failing_raises(self):
        self.bad = ("okay then",)
        got, _ = self.speak({"engine": "windows"})
        self.assertEqual([c["line"] for c in got], ["secret words"])
        self.bad = ("okay then", "other")
        with self.assertRaises(RuntimeError):
            self.speak({"engine": "windows"}, lines=[{**self.LINES[0]}, {**self.LINES[1], "line": "other"}])

    def test_a_line_her_own_voice_fails_at_is_left_out_and_she_keeps_her_voice(self):
        self.bad = ("okay then",)
        got, note = self.speak({"engine": "local"})
        self.assertEqual(([c["line"] for c in got], note, self.batches), (["secret words"], "1 of the 2 lines is missing: the voice couldn't say it.", [2]))
        self.assertEqual([(e, t) for e, t, _ in self.used], [("local", "secret words")])         # the bad one isn't tried once more

    def test_she_keeps_her_voice_when_it_can_say_half_of_the_lines(self):
        lines = [{**self.LINES[0], "line": f"line number {k}"} for k in range(4)]
        windows = "The Windows voice speaks: the character's own voice didn't work."
        for takes, engine, count, want in ((4, "local", 4, ""), (3, "local", 3, "1 of the 4 lines is missing: the voice couldn't say it."),
                                           (2, "local", 2, "2 of the 4 lines are missing: the voice couldn't say them."),
                                           (1, "windows", 4, windows), (0, "windows", 4, windows)):
            with self.subTest(takes=takes), tempfile.TemporaryDirectory() as tmp:
                self.work, self.used, self.batches = Path(tmp), [], []
                broken = {c["line"] for c in lines[takes:]}

                def local(text, raw, voice):
                    if text in broken:
                        raise SystemExit("no")
                    tone(raw, (0.5, 1))
                self.bad = broken
                with mock.patch.object(R, "ROOT", self.work), mock.patch.dict(R.ENGINES, {"local": local, "windows": self.windows}):
                    got, note = self.speak({"engine": "local"}, lines=lines)
                self.assertEqual((len(got), note, self.batches), (count, want, [4]))
                self.assertEqual(len(self.used), count if engine == "windows" else 0)

    def windows(self, text, raw, voice):
        self.used.append(text)
        tone(raw, (0.5, 1))

    def test_a_line_the_windows_voice_fails_at_is_told_too(self):
        self.bad = ("okay then",)
        _, note = self.speak({"engine": "edge"})
        self.assertRegex(note, "^The Windows voice speaks: .* 1 of the 2 lines is missing: the voice couldn't say it.$")

    def test_her_own_voice_failing_gives_all_lines_the_windows_voice(self):
        mock.patch.dict(R.ENGINES, {"local": mock.Mock(side_effect=SystemExit("the model is broken"))}).start()
        got, note = self.speak({"engine": "local"})
        self.assertEqual((len(got), self.batches), (2, [2]))
        self.assertEqual([e for e, _, _ in self.used], ["windows", "windows"])
        self.assertEqual(R.ENGINES["local"].call_count, 1)              # not once more for every line
        self.assertIn("Windows voice", note)

    def test_her_feeling_is_in_her_voice(self):
        self.speak({"engine": "local"})
        self.assertEqual([v["exaggeration"] for _, _, v in self.used], [R.EMOTION["angry"], R.EMOTION["happy"]])

    def test_an_empty_take_is_no_line(self):
        with mock.patch.dict(R.ENGINES, {"windows": lambda text, raw, voice: tone(raw, (0.8, 0))}):
            with self.assertRaises(RuntimeError):
                self.speak({"engine": "windows"})

    def test_what_she_says_is_in_no_log(self):
        self.bad = ("okay then",)
        trace = self.patch(R, "_trace")
        self.speak({"engine": "local"})
        self.assertNotIn("okay then", self.out.getvalue())
        self.assertNotIn("secret", self.out.getvalue())
        trace.assert_not_called()


class WhenSheSpeaks(unittest.TestCase):
    def fit(self, total, *rows):
        got = H.fit(said(*rows), total)
        for a, b in zip(got, got[1:]):
            self.assertGreaterEqual(b["at"] - a["at"] - a["seconds"], H.APART - 1e-6)
        if got:
            self.assertGreaterEqual(got[0]["at"], 0)
            self.assertLessEqual(got[0]["at"], max(2, rows[0][0] - 1) + 1e-6)
        for c in got:
            self.assertGreaterEqual(c["at"], rows[int(c["line"][5:])][0] - 1 - 1e-6)
            self.assertLessEqual(got[-1]["at"] + got[-1]["seconds"], total - 0.3 + 1e-6)
        if len(got) > 1:
            self.assertGreaterEqual(got[-1]["at"] + got[-1]["seconds"], total - 1.0 - 1e-6)
        return [c["line"] for c in got], [round(c["at"], 3) for c in got]

    def test_what_fits_stays_where_it_is(self):
        self.assertEqual(self.fit(20, (1, 2), (7, 2), (13, 1.5), (17.5, 2)), (["line 0", "line 1", "line 2", "line 3"], [1, 7, 13, 17.5]))

    def test_the_first_and_the_last_line_are_brought_to_their_places(self):
        self.assertEqual(self.fit(20, (2.8, 2), (12, 2)), (["line 0", "line 1"], [2, 17]))

    def test_nothing_is_said_before_it_is_shown(self):
        self.assertEqual(self.fit(20, (7, 2), (12, 2)), (["line 0", "line 1"], [6, 17]))          # (the first one had no voice)
        self.assertEqual(self.fit(20, (1, 2), (16.5, 5)), (["line 0"], [1]))

    def test_a_line_waits_for_what_it_talks_about(self):
        def fit(*rows):
            return [(c["line"], round(c["at"], 3)) for c in H.fit([{**c, "from": f} for c, (_, _, f) in zip(said(*(r[:2] for r in rows)), rows)], 30)]
        self.assertEqual(fit((1, 2, 0), (10, 2, 10), (27, 2, 26)), [("line 0", 1), ("line 1", 10), ("line 2", 27)])
        self.assertEqual(fit((4, 2, 3.5), (10, 2, 11), (27, 2, 26)), [("line 0", 3.5), ("line 1", 11), ("line 2", 27)])
        self.assertEqual(fit((1, 2, 0), (25, 2, 24.5), (27, 2, 26)), [("line 0", 1), ("line 2", 27)])       # no room left after "from"
        self.assertEqual(fit((1, 2, 0), (27, 2, 28)), [("line 0", 1)])

    def test_a_line_too_long_for_its_gap_moves_the_next_or_goes(self):
        self.assertEqual(self.fit(30, (1, 6), (7, 2), (13, 2), (27, 2)), (["line 0", "line 1", "line 2", "line 3"], [1, 7.8, 13, 27]))
        self.assertEqual(self.fit(30, (1, 9), (7, 2), (13, 2), (27, 2)), (["line 0", "line 2", "line 3"], [1, 13, 27]))

    def test_two_lines_at_one_moment(self):
        self.assertEqual(self.fit(30, (1, 2), (10, 1), (10, 1), (27, 2)), (["line 0", "line 1", "line 2", "line 3"], [1, 10, 11.8, 27]))

    def test_a_middle_line_goes_before_the_first_or_last(self):
        self.assertEqual(self.fit(8, (1, 3), (4, 1), (5.5, 3))[0], ["line 0", "line 2"])

    def test_a_video_of_five_seconds(self):
        self.assertEqual(self.fit(5, (1, 1.5), (2, 1.5))[0], ["line 0", "line 1"])
        self.assertEqual(self.fit(5, (1, 2.5), (2, 2.5))[0], ["line 0"])
        self.assertEqual(self.fit(5, (1, 9), (2, 1)), (["line 1"], [2]))
        self.assertEqual(self.fit(5, (1, 9)), ([], []))

    def test_what_it_was_given_is_unchanged(self):
        rows = said((5, 2), (12, 2))
        H.fit(rows, 20)
        self.assertEqual([c["at"] for c in rows], [5, 12])


class TheEpisodeForBlender(Folder):
    def stage(self, total, *rows, side="right"):
        rows = H.fit(said(*rows), total)
        for k, c in enumerate(rows):
            c["wav"] = str(self.work / f"{k}.wav")
            tone(c["wav"], (c["seconds"], 1), rate=8000)
        with contextlib.redirect_stdout(io.StringIO()):
            return rows, H.stage(rows, total, {"id": "nobody", "model": "placeholder"}, side)

    def test_as_many_frames_as_the_video(self):
        self.assertIn("ns[-1] = max(1, ns[-1] + (round(want * FPS) - sum(ns)))", ast.unparse(TREE))       # Blender's own rounding
        for total in (15.0, 30.0, 89.97, 5.0, 2.2):
            for shift in (0, 0.013, 0.31, 0.77):
                rows, ep = self.stage(total, *((k * 6 + shift, 1.37 + 0.31 * (k % 4)) for k in range(int(total / 6) + 1)))
                ns = [max(1, round(s["duration"] * 30)) for s in ep["shots"]]
                self.assertEqual(sum(ns), round(total * 30), (total, shift))
                starts = [sum(ns[:k]) / 30 for k in range(len(ns))]
                talking = [(t, s) for t, s in zip(starts, ep["shots"]) if s.get("line")]
                self.assertEqual(len(talking), len(rows))
                for c, (t, s) in zip(rows, talking):                       # her mouth moves when the line is heard
                    self.assertAlmostEqual(t + s["lead"], c["at"], delta=0.001)
                    self.assertGreaterEqual(s["duration"], s["lead"] + s["talk"])
                for k, s in enumerate(ep["shots"]):                        # a short one makes her eyes jump at the next
                    if s.get("glance") or k and ep["shots"][k - 1].get("glance"):
                        self.assertGreaterEqual(s["duration"], 0.59)

    def test_a_short_quiet_gap_belongs_to_the_line_before_it(self):
        _, ep = self.stage(12, (0.5, 3), (4.7, 2), (9, 2.2))
        self.assertEqual([s.get("line") for s in ep["shots"]], ["line 0", "line 1", None, "line 2"])

    def test_between_lines_she_watches_the_game_calmly(self):
        for side, sign in (("right", 1), ("left", -1)):
            _, ep = self.stage(60, (1, 2), (30, 2), (57, 2), side=side)
            quiet = [s for s in ep["shots"] if not s.get("line")]
            self.assertTrue(quiet and all(s["glance"] * sign > 0 for s in quiet))
            self.assertTrue(all(s["duration"] <= 4.01 and s["action"] in H.QUIET for s in quiet))
            self.assertGreater(len({s["action"] for s in quiet}), 2)
            self.assertTrue(all(a["action"] != b["action"] for a, b in zip(ep["shots"], ep["shots"][1:])))
            self.assertTrue(all("glance" not in s and s["action"] == "clap" and s["expression"] == "happy"
                                for s in ep["shots"] if s.get("line")))
        self.assertTrue(set(H.QUIET) <= catalog.BUILTIN_ANIMS - catalog.FACE_HANDS - catalog.MOVE_ANIMS)

    def test_her_mouth_lasts_as_long_as_the_take(self):
        rows, ep = self.stage(15, (1, 2.4), (12, 1.9))
        for c, s in zip(rows, (s for s in ep["shots"] if s.get("line"))):
            self.assertAlmostEqual(len(s["mouth"]), c["seconds"] * 30, delta=1.01)

    def test_the_look_and_nothing_that_could_not_be_hidden(self):
        rows = said((1, 1))
        rows[0].pop("gesture")
        rows[0]["words"] = [0.0, 0.4]
        tone(self.work / "a.wav", (1, 1), rate=8000)
        rows[0]["wav"] = str(self.work / "a.wav")
        with contextlib.redirect_stdout(io.StringIO()):
            ep = H.stage(rows, 6, {"id": "nobody", "model": "placeholder"})
        self.assertEqual({k: ep[k] for k in ("overlay", "render_res", "samples", "fps", "set", "soft_light")},
                         {"overlay": True, "render_res": [1000, 1200], "samples": 4, "fps": 30, "set": "cafe", "soft_light": True})
        self.assertFalse({"cast", "look", "light", "props"} & set(ep))
        self.assertLessEqual({k for s in ep["shots"] for k in s},
                             {"camera", "move", "sfx", "duration", "line", "expression", "action", "lead", "talk", "mouth", "word_t", "glance"})
        self.assertEqual({(s["camera"], s["move"], s["sfx"]) for s in ep["shots"]}, {("waist", "static", "")})
        line = next(s for s in ep["shots"] if s.get("line"))
        self.assertEqual((line["action"], line["word_t"]), ("idle", [0.0, 0.4]))


class HerFrames(Folder):
    EP = {"set": "cafe", "shots": [{"duration": 0.1}, {"duration": 0.2}]}

    def setUp(self):
        super().setUp()
        self.runs = []
        self.made, self.said, self.code = 9, "[build] done", 0
        self.patch(R, "tool", return_value="blender")
        self.patch(R, "run_blender", side_effect=self.blender)
        self.patch(R, "picture_key", side_effect=lambda ep: json.dumps(ep, sort_keys=True))

    def blender(self, blender, ep_json, frames, log, *blend):
        self.runs.append((json.loads(ep_json.read_text(encoding="utf-8"))["_resume_frames"], len(list(frames.glob("f_*.png")))))
        frames.mkdir(parents=True, exist_ok=True)
        for k in range(1, self.made + 1):
            (frames / f"f_{k:04d}.png").touch()
        (ep_json.parent / "timing.json").write_text('{"total_frames": 9}', encoding="utf-8")
        return self.code, self.said

    def perform(self, ep=EP):
        self.out = io.StringIO()
        with contextlib.redirect_stdout(self.out):
            return H.perform(ep, self.work, 0.4, 0.8)

    def test_finished_frames_are_used_again(self):
        self.assertEqual(self.perform(), self.work.resolve() / "frames")
        self.assertIn("PROGRESS 0.400", self.out.getvalue())
        self.perform()
        self.assertIn("PROGRESS 0.800", self.out.getvalue())
        self.assertEqual(self.runs, [(False, 0)])
        self.perform({**self.EP, "set": "park"})                  # another picture: from the start
        self.assertEqual(self.runs, [(False, 0), (False, 0)])

    def test_a_stopped_render_goes_on_without_its_last_frame(self):
        self.made = 5
        with self.assertRaises(RuntimeError):
            self.perform()
        self.made = 9
        self.perform()
        self.assertEqual(self.runs, [(False, 0), (True, 4)])

    def test_the_frames_of_another_picture_are_never_carried_on(self):
        self.made = 5
        with self.assertRaises(RuntimeError):
            self.perform()
        self.made = 9
        self.perform({**self.EP, "set": "park"})
        self.assertEqual(self.runs, [(False, 0), (False, 0)])

    def test_nothing_of_the_last_render_can_pass_for_this_one(self):
        self.perform()
        R.run_blender.side_effect = lambda *a: self.left.extend(p.name for p in (self.work / "her").iterdir()) or (1, "")
        self.left = []
        with self.assertRaises(RuntimeError):
            self.perform({**self.EP, "set": "park"})
        self.assertFalse({"timing.json", "picture.key"} & set(self.left))
        self.assertIn("partial.key", self.left)

    def test_a_file_in_use_or_a_blender_that_does_not_start(self):
        R.run_blender.side_effect = FileNotFoundError("blender")
        with self.assertRaises(RuntimeError):
            self.perform()
        (self.work / "frames").mkdir()
        with mock.patch.object(H.shutil, "rmtree", side_effect=PermissionError("in use")), self.assertRaises(RuntimeError):
            self.perform({**self.EP, "set": "park"})

    def test_a_failed_blender_is_an_error_never_a_result(self):
        for self.code, self.said in ((1, ""), (0, "Traceback (most recent call last):")):
            with self.assertRaises(RuntimeError):
                self.perform()
        self.code, self.said = 0, ""
        R.tool.side_effect = SystemExit("Can't find blender.")
        with self.assertRaisesRegex(RuntimeError, "Can't find blender"):
            self.perform()


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-y", "-nostdin", "-v", "error", *map(str, args)], check=True, capture_output=True).stdout


def lufs(path):
    said = subprocess.run(["ffmpeg", "-nostdin", "-i", str(path), "-af", "ebur128=peak=sample", "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8").stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", said)[-1])


def volume(path, at, seconds, hz):
    """How loud one tone is in a stretch of it, dB."""
    raw = array.array("h", ffmpeg("-i", path, "-af", f"atrim={at}:{at + seconds}", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"))
    a, b = (sum(x * f(math.tau * hz * k / 48000) for k, x in enumerate(raw)) for f in (math.sin, math.cos))
    return 20 * math.log10(max(1e-9, 2 * math.hypot(a, b) / len(raw) / 32768))


FACE = {"face": {"main": [[0, 0.4, 0.2, 0.25, 0.6, 0.4], [2, 0.41, 0.17, 0.24, 0.61, 0.39]]}}


class HerPlace(Folder):
    def test_a_box_of_her_picture_in_the_video(self):
        box = (0.4, 0.2, 0.6, 0.4)
        for side, size, want in (("right", "normal", (690, 1080, 900, 1332)), ("left", "normal", (180, 1080, 390, 1332)),
                                 ("right", "small", (768, 1248, 936, 1449.6)), ("left", "small", (144, 1248, 312, 1449.6))):
            for got, pixel in zip(H.placed(box, side, size), want):
                self.assertAlmostEqual(got, pixel, msg=(side, size))

    def test_captions_stay_above_her_ears_in_every_style(self):
        path = self.work / "captions.ass"
        rows = said((1, 2), (5, 1.5))
        rows[0].update(line="well that is one unbelievably extraordinary decision", words=[0, 0.2, 0.4, 0.6, 0.8, 1.2, 1.7])
        for style in R.CAPTION_STYLES:
            for side in ("right", "left"):
                for size in H.SIZES:
                    H._captions(path, rows, {"shots": [FACE, {}]}, 240, side, size, {"style": style, "mode": "words"})
                    text = path.read_text(encoding="utf-8")
                    look = next(x for x in text.splitlines() if x.startswith("Style: Caption")).split(",")
                    bottom = 1920 - 5 * int(look[-2])
                    ears = min(H.placed(f[1:3] + f[4:], side, size)[1] for f in FACE["face"]["main"])
                    self.assertTrue(ears - 80 < bottom <= ears - (50 if style == "boxed" else 10), (style, side, size, bottom, ears))
                    self.assertEqual(look[-4:-2], ["22", "22"])                    # (216 - 44) x 5 = 860 pixels
                    events = [x.split(",", 9) for x in text.splitlines() if x.startswith("Dialogue")]
                    self.assertTrue(events)
                    self.assertEqual({(e[3], e[7]) for e in events}, {("Caption", "0")})    # no title, sign or mark, none placed lower
                    self.assertEqual(events[0][1], "0:00:01.00")
                    self.assertIn("0:00:05.00", {e[1] for e in events})

    def test_captions_come_with_their_words(self):
        path = self.work / "captions.ass"
        rows = [{**said((1.01, 3))[0], "line": "nope. okay then", "words": [0.0, 1.5, 2.2]}]
        H._captions(path, rows, {"shots": [FACE]}, 150, "right", "normal", {"style": "phrase", "mode": "words"})
        starts = [x.split(",")[1] for x in path.read_text(encoding="utf-8").splitlines() if x.startswith("Dialogue")]
        self.assertEqual(starts, ["0:00:01.01", "0:00:02.51"])


class TheFinishedVideo(Folder):
    N = 180

    def setUp(self):
        super().setUp()
        self.patch(H.S, "load_settings", return_value={"captions": {**H.S.DEFAULTS["captions"], "mode": "off"}})
        self.frames = self.work / "frames"
        self.frames.mkdir()

    def cut(self, sound="sine=f=3000:r=48000,volume=6dB", n=N, tags=()):
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30", "-f", "lavfi", "-i", sound, "-t", n / 30, "-pix_fmt", "yuv420p",
               "-c:v", "libx264", "-preset", "ultrafast", "-crf", "8", *tags, "-c:a", "aac", "-ac", "2", self.work / "cut.mp4")
        return self.work / "cut.mp4"

    def draw(self, grey="mod(floor(X*0.21)*83+floor(Y*0.21)*47,200)+20", inside="between(X,300,499)*between(Y,440,839)"):
        """Her, in every frame: a box of grey squares in columns 300-500 and rows 440-840 of a see-through picture."""
        ffmpeg("-f", "lavfi", "-i", "color=black:s=1000x1200", "-vf",
               f"format=rgba,geq=r='{grey}':g='{grey}':b='{grey}':a='255*{inside}'", "-frames:v", "1", self.frames / "f_0001.png")
        self.repeat()

    def repeat(self):
        for k in range(2, self.N + 1):
            shutil.copyfile(self.frames / "f_0001.png", self.frames / f"f_{k:04d}.png")

    def lay(self, cut, rows=((2, 1.5),), out="out.mp4", **kw):
        spoken = said(*rows)
        for k, c in enumerate(spoken):
            c["wav"] = str(self.work / f"v{k}.wav")
            tone(c["wav"], (c["seconds"], 1))
        with contextlib.redirect_stdout(io.StringIO()):
            return H.lay_over(cut, self.frames, spoken, self.work / "o" / out, {"shots": [FACE]}, **kw)

    def grey(self, video, x, y, w, h, fmt="gray"):
        return ffmpeg("-i", video, "-vf", f"select='eq(n,3)',crop={w}:{h}:{x}:{y}:exact=1", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", fmt, "-")

    def test_big_square_pixels_at_her_place_and_the_game_untouched(self):
        self.draw()
        for tags in ((), ("-colorspace", "bt709"), ("-colorspace", "smpte170m")):
            cut = self.cut(n=10, tags=tags)
            for side, size, x0, y0, px in (("right", "normal", 270, 975, 5), ("left", "small", -192, 1164, 4)):
                with self.subTest(side=side, size=size, tags=tags):
                    out = self.lay(cut, rows=((0, 0.3),), side=side, size=size)
                    x, y = x0 + 65 * px, y0 + 65 * px                 # the 65th pixel each way is inside the box
                    got = self.grey(out, x, y, 30 * px, 60 * px)
                    row = lambda k: got[k * 30 * px:(k + 1) * 30 * px]                           # noqa: E731
                    squares = [[v for r in range(b * px, b * px + px) for v in row(r)[a * px:a * px + px]] for b in range(60) for a in range(30)]
                    self.assertLess(sum(max(q) - min(q) for q in squares) / len(squares), 14)
                    self.assertGreater(sum(abs(sum(q) - sum(r)) / px ** 2 for q, r in zip(squares, squares[1:])) / len(squares), 40)
                    # her left edge, one pixel of hers further out: the game's picture as it was, brightness and colour
                    edge = x0 + 63 * px
                    self.assertGreater(edge, 0)
                    for area in ((max(0, edge - 90) // 2 * 2, y0 + 80, 80, 200), (100, 100, 800, 600)):
                        a, b = self.grey(cut, *area, "yuv420p"), self.grey(out, *area, "yuv420p")
                        self.assertLess(sum(abs(i - j) for i, j in zip(a, b)) / len(a), 2.5)

    def test_her_picture_starts_at_its_row_and_ends_at_the_videos_last(self):
        self.draw("if(between(Y,140,1039),0,255)", "1")                # white is what gets cut off
        cut = self.cut(n=10)
        out = self.lay(cut, rows=((0, 0.3),))
        her = self.grey(out, 300, 976, 700, 944)
        self.assertLess(max(her[:700 * 8] + her[-700 * 8:]), 40)
        a, b = self.grey(cut, 300, 960, 700, 14, "yuv420p"), self.grey(out, 300, 960, 700, 14, "yuv420p")
        self.assertLess(sum(abs(i - j) for i, j in zip(a, b)) / len(a), 4)

    def test_her_pixels_are_picked_not_mixed(self):
        self.draw("255*mod(X+Y,2)")                                     # finer than her pixels: mixed it would be grey
        got = self.grey(self.lay(self.cut(n=10), rows=((0, 0.3),)), 600, 1310, 150, 300)
        self.assertLess(sum(min(v, 255 - v) for v in got) / len(got), 30)
        self.assertTrue(60 < sum(got) / len(got) < 195)

    def test_the_captions_are_in_the_picture_while_she_talks(self):
        self.draw()
        H.S.load_settings.return_value = {"captions": H.S.DEFAULTS["captions"]}
        cut = self.cut()
        out = self.lay(cut, rows=((2, 1.5),))
        x, w, h = 400, 280, 60
        y = round(H.placed((0, 0.17, 0, 0))[1]) - 85
        changed = []
        for n in (30, 75, 150):
            a, b = (ffmpeg("-i", v, "-vf", f"select='eq(n,{n})',crop={w}:{h}:{x}:{y}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-")
                    for v in (cut, out))
            changed.append(sum(abs(i - j) > 60 for i, j in zip(a, b)) / len(a))
        self.assertGreater(changed[1], 0.05)
        self.assertLess(max(changed[0], changed[2]), 0.005)

    def test_her_colours_are_right(self):
        ffmpeg("-f", "lavfi", "-i", "color=0xC83C64:s=1000x1200", "-vf", "format=rgba", "-frames:v", "1", self.frames / "f_0001.png")
        self.repeat()
        for tag, matrix in (("bt709", "bt709"), ("smpte170m", "bt601"), (None, "bt709")):
            cut = self.cut(n=10, tags=("-colorspace", tag) if tag else ())
            out = self.lay(cut, rows=((0, 0.3),))
            a, b = self.grey(cut, 100, 100, 800, 600, "yuv420p"), self.grey(out, 100, 100, 800, 600, "yuv420p")
            self.assertLess(sum(abs(i - j) for i, j in zip(a, b)) / len(a), 2.5)
            low = self.grey(out, 700, 1916, 100, 4)                     # down to the last row
            self.assertLess(max(low) - min(low), 12)
            rgb = ffmpeg("-i", out, "-vf", f"crop=20:20:700:1500,scale=in_color_matrix={matrix}:in_range=tv,format=rgb24", "-frames:v", "1", "-f", "rawvideo", "-")
            for got, want in zip(rgb[:3], (0xC8, 0x3C, 0x64)):
                self.assertAlmostEqual(got, want, delta=6)

    def test_the_game_is_quieter_while_she_talks(self):
        self.draw()
        out = self.lay(self.cut())
        before, during, after = (volume(out, at, 0.4, 3000) for at in (1.2, 2.6, 4.0))
        self.assertGreater(before - during, 9)
        self.assertLess(before - during, 14)                            # still there
        self.assertGreater(volume(out, 2.6, 0.4, 0.06 * 44100 / math.tau), during + 8)
        self.assertAlmostEqual(before, after, delta=1)
        loud, peak = lufs(out)
        self.assertAlmostEqual(loud, -14, delta=1)
        self.assertLessEqual(peak, -1)
        said = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=duration,nb_read_packets",
                                          "-of", "json", str(out)], capture_output=True).stdout)["streams"]
        self.assertEqual(int(said[0]["nb_read_packets"]), self.N)
        for stream in said:
            self.assertAlmostEqual(float(stream["duration"]), 6.0, delta=1 / 30)
        self.assertEqual([p.name for p in out.parent.iterdir()], ["out.mp4"])
        self.assertFalse({"mix.wav", "laid.mp4"} & {p.name for p in (self.work / "her").iterdir()})

    def test_her_voice_alone_is_as_loud(self):
        self.draw()
        out = self.lay(self.cut("anullsrc=r=48000:cl=stereo"), rows=((0.5, 0.9), (4.6, 0.8)))
        loud, peak = lufs(out)
        self.assertAlmostEqual(loud, -14, delta=1)
        self.assertLessEqual(peak, -1)
        dry = array.array("h", ffmpeg("-i", out, "-af", "atrim=1.47:2.5", "-ac", "1", "-f", "s16le", "-"))       # nothing rings on
        self.assertLess(max(map(abs, dry)), 60)

    def test_a_game_made_quiet_stays_quiet(self):
        self.draw()
        cut = self.cut("sine=f=3000:r=48000,volume=-6dB")
        out = self.lay(cut, rows=((1, 0.6),))
        self.assertLessEqual(volume(out, 4, 0.4, 3000), volume(cut, 4, 0.4, 3000) + 3.5)
        self.assertGreater(volume(out, 1.1, 0.4, 0.06 * 44100 / math.tau), volume(out, 1.1, 0.4, 3000) + 10)

    def test_what_goes_wrong_leaves_the_old_video(self):
        cut = self.cut(n=60)
        (self.work / "o").mkdir()
        (self.work / "o" / "out.mp4").write_bytes(b"old")

        def fails(cut, error=RuntimeError):
            with self.assertRaises(error):
                self.lay(cut, rows=((0, 0.3),))
        fails(cut)                                                      # there are no frames of her
        self.draw()
        (self.frames / "f_0060.png").rename(self.work / "kept.png")
        for k in range(61, self.N + 1):
            (self.frames / f"f_{k:04d}.png").unlink()
        fails(cut)                                                      # one too few
        (self.work / "kept.png").rename(self.frames / "f_0060.png")
        fails(self.work / "nothing.mp4")
        ffmpeg("-i", cut, "-c", "copy", "-movflags", "+faststart", self.work / "whole.mp4")
        data = (self.work / "whole.mp4").read_bytes()
        (self.work / "half.mp4").write_bytes(data[:len(data) // 2])
        fails(self.work / "half.mp4")
        with self.assertRaisesRegex(RuntimeError, "frames are missing"):
            H.lay_over(cut, self.frames, said((0, 0.3)), self.work / "o" / "out.mp4", {})
        with mock.patch.object(H.os, "replace", side_effect=PermissionError("in use")):
            fails(cut, OSError)
        with mock.patch.object(H.shutil, "move", side_effect=PermissionError("in use")):
            fails(cut, OSError)
        self.assertEqual([(p.name, p.read_bytes()) for p in (self.work / "o").iterdir()], [("out.mp4", b"old")])
        self.assertFalse((self.work / "her" / "laid.mp4").exists())


if __name__ == "__main__":
    unittest.main()
