"""Skits: the job (pipeline/skit.py). Blender, the voices and the sound are stand-ins that write small files; ffmpeg is real where it's tested."""
import array
import contextlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import skit as K  # noqa: E402
import skit_beats as B  # noqa: E402

KEY = "skit_test_1"
VOICE = K.R.tts, K.R.prefetch_local          # the real ones: Job puts others in their place
CAKE = B.SHAPES["cake_heist"]
SMALL = {**CAKE, "gags": [g for g in CAKE["gags"] if g["id"] in ("clock", "peek", "lights")],
         "lines": {k: CAKE["lines"][k] for k in ("a1", "b1", "b7", "a7")}}
# stands in for Blender: <work> <part> <of>, as skit_film.py. work/limit: it hangs before that picture; work/broken: that part fails; work/lazy: one picture less
FAKE = '''
import json, sys, time
from pathlib import Path
work, part, of = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
last = json.loads((work / "film.json").read_text(encoding="utf-8"))["shots"][-1]
limit, broken = work / "limit", work / "broken"
if broken.exists():
    if broken.read_text() == str(part):
        sys.exit("the gag 'peek' failed: no such cup")
    time.sleep(60)
(work / "frames").mkdir(exist_ok=True)
numbers = range(round((last["start"] + last["dur"]) * 30))
if (work / "lazy").exists():
    numbers = numbers[1:]
if "--stills" in sys.argv:
    numbers = (0, 5, 10)
with open(work / f"rendered{part}.txt", "a") as log:
    for n in numbers[part::of]:
        file = work / "frames" / f"{n:04d}.png"
        if limit.exists() and n >= int(limit.read_text()):
            time.sleep(60)
        if not file.exists():
            file.write_bytes(b"png")
            print(n, file=log, flush=True)
'''


def tone(path, seconds, silence=0.0, rate=44100):
    a = array.array("h", (int(9000 * math.sin(i * .05)) for i in range(round(seconds * rate))))
    a.extend(array.array("h", bytes(2 * round(silence * rate))))
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(a.tobytes())
    return path


def spoken(path, *parts, rate=44100):
    """parts: (seconds, how loud 0 to 1) one after the other."""
    a = array.array("h", (int(9000 * loud * math.sin(i * .05)) for seconds, loud in parts for i in range(round(seconds * rate))))
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(a.tobytes())
    return path


class Job(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.work, self.shape, self.whole = self.root / "build" / KEY, json.loads(json.dumps(SMALL)), True
        (self.root / "fake.py").write_text(FAKE, encoding="utf-8")
        self.voice_py = self.root / "python.exe"
        self.voice_py.write_bytes(b"")
        self.said, self.out = [], io.StringIO()

        def who(ep, cfg):
            id = ep["character"]
            self.asked_to_wear[id] = (ep.get("outfits") or {}).get(id)
            return {"id": id, "name": id.title(), "model": self.model, "voice": {"engine": "local", "ref": f"{id}.wav"}, **self.dressed(id, self.asked_to_wear[id])}

        def tts(text, wav, voice, *_, **__):
            self.said.append((text, voice))
            tone(wav, 1.2, .8)
            wav.with_suffix(".words.json").write_text(json.dumps([[w, .15 * k, .15 * k + .1] for k, w in enumerate(text.split())]))

        def sound(work, *_):
            keys = [k for k, *_ in json.loads((work / "sound.json").read_text(encoding="utf-8"))["voices"]]
            return [{"key": k, "above_db": 14.0, "whole": self.whole or k != "a1"} for k in keys]

        def encode(work, *_):
            (work / "video.mp4").write_bytes(self.take)
            return work / "video.mp4"

        def picture(name):
            def make(work, *args):
                self.drawn[name] = args
                (work / name).write_bytes(self.take)
                return work / name
            return make
        self.model, self.take, self.drawn = "her.blend", b"first", {}
        self.asked_to_wear, self.dressed = {}, lambda id, outfit: {"outfit": outfit or "usual", "dressed": True}
        cfg = {"active_character": "catgirl", "voice": {"engine": "local", "shift": 1.2}, "branding": {"watermark": "@me"}}
        for thing, name, new in ((K.S, "load_settings", lambda: cfg), (K.S, "character_ids", lambda: ["catgirl", "puppygirl"]),
                                 (K.R, "resolve_character", who), (K.R, "prefetch_local", lambda *a: None), (K.R, "tts", tts),
                                 (K.R, "tool", lambda name, *a: name), (K, "vrm_of", lambda p: p["model"]),
                                 (K, "fetch", lambda p, root: Path(p["id"] + ".blend")), (K, "sound", sound), (K, "encode", encode),
                                 (K, "cover", picture("c.jpg")), (K, "sheet", picture("s.png")), (K, "stills_sheet", picture("t.png")),
                                 (K, "levels", lambda f: (-14.0, -1.4, 12.0, 12.0)), (K, "moves", lambda w: [1.0] * 359),
                                 (K, "film_command", lambda b, w, p, of, s: [sys.executable, str(self.root / "fake.py"), str(w), str(p), str(of)]
                                  + (["--stills", s] if s else []))):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)

    def run_make(self, stop_after=0, voice=True, whole=True, other="puppygirl", **more):
        self.whole = whole
        self.work.mkdir(parents=True, exist_ok=True)
        limit = self.work / "limit"

        def report(share, stage=""):
            if stop_after and len(list(self.work.glob("frames/*.png"))) >= stop_after:
                raise KeyboardInterrupt
        limit.write_text(str(stop_after)) if stop_after else limit.unlink(missing_ok=True)
        with mock.patch.dict(B.SHAPES, {"cake_heist": self.shape}), mock.patch.object(K, "report", report), \
                mock.patch.object(K.R, "VOICE_PY", self.voice_py if voice else self.root / "nothing.exe"), contextlib.redirect_stdout(self.out):
            if stop_after:
                with self.assertRaises(KeyboardInterrupt):
                    K.make(KEY, "cake_heist", other, self.root, **more)
            else:
                return K.make(KEY, "cake_heist", other, self.root, **more)

    @property
    def rendered(self):
        return [int(n) for f in self.work.glob("rendered*.txt") for n in f.read_text().split()]

    def check(self):
        return json.loads((self.root / "output" / f"{KEY}_check.json").read_text(encoding="utf-8"))

    def test_stopped_and_started_again_keeps_finished_frames(self):
        self.run_make(stop_after=40)
        self.assertEqual(self.rendered.count(10), 1)
        self.assertFalse((self.root / "output").exists())
        self.run_make()
        self.assertEqual(sorted(self.rendered), list(range(360)))

    def test_changed_line_throws_old_frames_away(self):
        self.run_make(stop_after=40)
        self.shape["lines"]["a1"]["show"] = ["Four", "in the morning One target"]
        self.run_make()
        self.assertEqual(self.rendered.count(10), 2)

    def test_changed_picture_code_throws_old_frames_away(self):
        self.run_make(stop_after=40)
        with mock.patch.object(K, "PICTURE_FILES", ("skit_beats.py",)):
            self.run_make()
        self.assertEqual(self.rendered.count(10), 2)

    def test_all_frames_there_starts_no_blender(self):
        self.run_make()
        with mock.patch.object(K, "film_command", side_effect=AssertionError("Blender was started")):
            self.run_make()

    def test_one_blender_that_fails_stops_the_others_and_says_why(self):
        self.work.mkdir(parents=True)
        (self.work / "broken").write_text("1")
        made, popen = [], subprocess.Popen

        def start(*a, **kw):
            made.append(popen(*a, **kw))
            return made[-1]
        with mock.patch.object(subprocess, "Popen", start), self.assertRaisesRegex(SystemExit, "no such cup"):
            self.run_make()
        self.assertEqual(len(made), 3)
        self.assertTrue(all(p.poll() is not None for p in made))
        self.assertFalse((self.root / "output" / f"{KEY}.mp4").exists())

    def test_no_voice_maker_stops_before_blender(self):
        with self.assertRaisesRegex(SystemExit, "voice"):
            self.run_make(voice=False)
        self.assertEqual((self.rendered, self.said), ([], []))
        self.assertFalse((self.root / "output" / f"{KEY}.mp4").exists())

    def test_a_voice_that_is_not_installed_never_becomes_the_online_one(self):
        batched = {"local": (lambda: self.root / "nothing.exe", None, "the local voice model")}
        with mock.patch.object(K.R, "BATCHED", batched), self.assertRaisesRegex(SystemExit, "voice"):
            self.run_make()
        self.assertEqual(self.said, [])

    def test_unknown_character_says_so(self):
        for other in ("nobody", "catgirl"):             # (she can't play both)
            with self.assertRaisesRegex(SystemExit, "character"):
                self.run_make(other=other)

    def test_a_character_without_a_model_says_so(self):
        self.model = "placeholder"
        with self.assertRaisesRegex(SystemExit, "model"):
            self.run_make()
        self.assertEqual(self.said, [])

    def test_a_key_that_is_no_file_name_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "name"):
            K.make("skit_../x", "cake_heist", "puppygirl", self.root)

    def test_bad_line_in_the_mix_is_in_the_check(self):
        self.run_make(whole=False)
        self.assertEqual([(i["kind"], i["shots"]) for i in self.check()["issues"]], [("voice", [])])
        self.assertIn("Three in the morning", self.check()["issues"][0]["what"])

    def test_voices_have_the_global_pitch_their_take_and_no_silence(self):
        self.run_make()
        voices = {text: v for text, v in self.said}
        self.assertEqual(voices["The last slice of cake!"], {"engine": "local", "shift": 1.2, "ref": "puppygirl.wav", "seed": 3})
        shots = json.loads((self.work / "film.json").read_text(encoding="utf-8"))["shots"]
        self.assertAlmostEqual(shots[0]["v"][0][1] - .5, 1.34, delta=.03)

    def test_the_finished_files(self):
        self.assertEqual(self.run_make(), self.root / "output" / f"{KEY}.mp4")
        self.take = b"second"
        self.run_make()                                 # again: the same name, the old video is kept with its pictures
        out = self.root / "output"
        self.assertEqual({f.name for f in out.iterdir() if not f.name.startswith(".")},
                         {KEY + x for x in (".mp4", "_shots.png", "_cover.jpg", "_check.json")} | {"labels.json", "previous"})
        self.assertEqual(json.loads((out / "labels.json").read_text(encoding="utf-8")), {KEY: "The 3 AM cake heist"})
        kept = {re.sub(r"-\d{8}-\d{6}", "", f.name): f.read_bytes() for f in (out / "previous").iterdir()}
        self.assertEqual(kept, {KEY + x: b"first" for x in (".mp4", "_shots.png", "_cover.jpg")})
        self.assertEqual(len({re.search(r"-(\d{8}-\d{6})", f.name)[1] for f in (out / "previous").iterdir()}), 1)
        self.assertEqual((out / f"{KEY}.mp4").read_bytes(), b"second")
        self.assertEqual(self.check(), {"issues": []})
        self.assertEqual(json.loads((self.work / "timing.json").read_text()), {"total_frames": 360, "fps": 30})
        self.assertEqual(json.loads((self.root / "skits" / f"{KEY}.json").read_text(encoding="utf-8")), {
            "title": "The 3 AM cake heist", "shape": "cake_heist", "characters": ["catgirl", "puppygirl"],
            "shots": [{"line": "Three in the morning. One target.", "speaker": "Catgirl"}, {"line": "The last slice of cake!", "speaker": "Puppygirl"},
                      {"line": "Why are we sneaking? We live here!", "speaker": "Puppygirl"}, {"line": "It's more fun this way.", "speaker": "Catgirl"}]})

    def test_an_open_video_changes_nothing_until_it_is_closed(self):
        self.run_make()
        out, self.take = self.root / "output", b"second"
        with (out / f"{KEY}.mp4").open("rb"), mock.patch.object(K, "PATIENCE", .3):
            for _ in range(2):
                with self.assertRaisesRegex(SystemExit, "Close it"):
                    self.run_make(whole=False)
        self.assertEqual({(out / f"{KEY}{x}").read_bytes() for x in (".mp4", "_shots.png", "_cover.jpg")}, {b"first"})
        self.assertEqual((self.check()["issues"], list((out / "previous").iterdir())), ([], []))
        self.assertEqual((self.work / "video.mp4").read_bytes(), b"second")
        self.run_make()
        self.assertEqual((out / f"{KEY}.mp4").read_bytes(), b"second")

    def test_a_damaged_list_of_names_does_not_spoil_the_video(self):
        (self.root / "output").mkdir()
        (self.root / "output" / "labels.json").write_text("{broken")
        self.assertTrue(self.run_make().exists())
        self.assertIn("the video is fine, but its name", self.out.getvalue())
        self.assertEqual((self.root / "output" / "labels.json").read_text(), "{broken")

    def test_a_missing_picture_stops_before_the_sound(self):
        self.work.mkdir(parents=True)
        (self.work / "lazy").write_text("")
        with self.assertRaisesRegex(SystemExit, "359 of 360"):
            self.run_make()
        self.assertFalse((self.work / "sound.json").exists())

    def test_what_blender_gets_follows_the_voice(self):
        self.run_make()
        film = json.loads((self.work / "film.json").read_text(encoding="utf-8"))
        self.assertEqual(film["at"]["a1"], [0, .6])     # "One" is the fifth word
        self.assertTrue(all(0 < max(x) <= 1 for x in film["loud"].values()))

    def test_captions_begin_with_the_voice(self):
        def tts(text, wav, *_, **__):
            spoken(wav, (.02, .3), (.32, 0), (.5, 1), (.3, .001), (.6, 1), (.5, 0))        # a click, quiet, voice, a pause, voice
            wav.with_suffix(".words.json").write_text(json.dumps([[w, .3 * k, .3 * k + .1] for k, w in enumerate(text.split())]))
        with mock.patch.object(K.R, "tts", tts):
            self.run_make()
        film = json.loads((self.work / "film.json").read_text(encoding="utf-8"))
        self.assertEqual(film["at"]["a1"], [.34, 1.14])         # "One" is said to come at 1.2
        self.assertIn("0:00:00.84,0:00:01.64", (self.work / "captions.ass").read_text(encoding="utf-8"))

    def test_the_cover_is_a_picture_of_its_own_gag(self):
        self.run_make()
        self.assertEqual(self.drawn["c.jpg"][0], 150)   # second 2 of the gag that starts at 3

    def test_stills_make_no_video(self):
        self.run_make(stills=True)
        self.assertEqual(sorted(self.rendered), [0, 5, 10])
        self.assertFalse((self.root / "output").exists() or (self.root / "skits").exists())

    def test_cues_and_voices_count_from_the_start_of_the_video(self):
        self.run_make()
        job = json.loads((self.work / "sound.json").read_text(encoding="utf-8"))
        self.assertEqual((job["seconds"], job["turn"]), (12, 6.5))
        self.assertIn(("click_high", 6.5), [(c["sound"], c["t"]) for c in job["cues"]])
        self.assertEqual([v[2] for v in job["voices"]], [.5, 3.9, 7.2, 9.04])


class Pieces(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_the_global_pitch_reaches_her(self):
        v = K.voice_of({"voice": {"engine": "local", "ref": "a.wav"}}, {"voice": {"engine": "local", "shift": 1.2}})
        self.assertEqual((v["shift"], v["ref"]), (1.2, "a.wav"))

    def test_silence_after_a_line_does_not_count(self):
        self.assertAlmostEqual(K.trimmed(tone(self.root / "a.wav", 1.0, 1.5)), 1.14, delta=.03)
        self.assertAlmostEqual(K.trimmed(tone(self.root / "b.wav", 1.0)), 1.14, delta=.03)      # (the sound's check needs that tail)
        self.assertAlmostEqual(K.R.wav_seconds(self.root / "a.wav"), 1.14, delta=.03)

    def test_where_the_voice_begins_again(self):
        self.assertEqual(K.sounds(spoken(self.root / "a.wav", (.5, 1), (.05, 0), (.3, .5), (.2, .01), (.4, .1))), [(0, 0), (1.05, .2)])

    def test_the_check_warns_about_the_sound(self):
        def kinds(levels=(-14.0, -1.4, 12.0, 12.0), db=14.0):
            with mock.patch.object(K, "levels", lambda f: levels), mock.patch.object(K, "moves", lambda w: []), mock.patch("builtins.print"):
                return [i["kind"] for i in K.look(self.root, None, [], SMALL, {}, [{"key": "a1", "above_db": db, "whole": True}])]
        self.assertEqual((kinds(), kinds(db=9.0), kinds(db=8.9)), ([], [], ["voice"]))
        self.assertEqual((kinds((-13.4, -1.4, 12.0, 12.0)), kinds((-14.6, -1.4, 12.0, 12.0)), kinds((-14.0, -.9, 12.0, 12.0))), (["loudness"],) * 3)
        self.assertEqual(kinds((-14.0, -1.4, 12.0, 11.95)), ["length"])

    def test_stills_after_a_full_run_show_only_the_picked_pictures(self):
        shots = [{"start": 0, "dur": 1}, {"start": 1, "dur": 2}]
        with mock.patch.object(K, "ffmpeg") as ffmpeg:
            K.stills_sheet(self.root, shots)
        self.assertEqual(re.findall(r"frames/(\d+)\.png", (self.root / "stills.txt").read_text()), ["0002", "0014", "0026", "0035", "0059", "0083"])
        self.assertIn("tile=9x1:", str(ffmpeg.call_args))

    def test_a_failed_encode_says_where_the_reason_stands(self):
        failed = subprocess.CalledProcessError(1, ["ffmpeg", "-y"])
        with mock.patch.object(K.R, "measure_lufs", return_value=-14.0), mock.patch.object(K.R, "encode_with_progress", side_effect=failed), \
                self.assertRaisesRegex(RuntimeError, r"encode\.log"):
            K.encode(self.root, 30)

    def test_a_take_without_sound_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, "no sound.*seed"):
            K.trimmed(tone(self.root / "a.wav", 0, 1))

    def test_only_what_went_wrong_is_shown(self):
        said = "Fra:1\nTraceback (most recent call last):\n  File x, line 7\n    ~~^^\nKeyError: 'moon'\nLocation: x\nError: script failed, file: 'x'\nBlender quit\n"
        self.assertEqual(K.last(said).splitlines()[-1], "KeyError: 'moon'")

    def test_no_vrm_says_so(self):
        with self.assertRaisesRegex(SystemExit, "no VRM"):
            K.fetch({"id": "nobody", "name": "Nobody", "model": str(self.root / "nobody.blend")}, self.root)

    def test_a_character_is_made_once_and_again_when_it_changes(self):
        vrm, made = self.root / "her.vrm", []

        def run(args, **_):
            made.append(args)
            Path(args[-1]).write_bytes(b"blend")
            return subprocess.CompletedProcess(args, 0, "", "")
        her = {"id": "her", "name": "Her", "model": str(self.root / "her.blend")}
        with mock.patch.object(K.awake, "run", run), mock.patch.object(K.R, "tool", lambda *a: "blender"), mock.patch.object(K.closet, "bare", lambda f: f.read_bytes() == b"bare"):
            vrm.write_bytes(b"one")
            first = K.fetch(her, self.root)
            self.assertEqual((K.fetch(her, self.root), len(made)), (first, 1))
            vrm.write_bytes(b"other")
            self.assertNotEqual(K.fetch(her, self.root), first)
            dressed = []
            for outfit in ("test_a-v1", "test_b-v1"):           # as big, sewn in the same second
                file = self.root / f"{outfit}.vrm"
                file.write_bytes(b"12345")
                os.utime(file, (10 ** 9,) * 2)
                dressed.append(K.fetch({**her, "model": str(file.with_suffix(".blend"))}, self.root))
            self.assertNotEqual(*dressed)
            keys = []
            for blend in dressed:                               # other clothes, other pictures: the old ones go
                (self.root / "frames").mkdir(exist_ok=True)
                (self.root / "frames" / "0000.png").write_bytes(b"")
                with contextlib.redirect_stdout(io.StringIO()):
                    K.fresh(self.root, {"people": [str(blend)]})
                keys.append((self.root / "film.key").read_text())
                self.assertFalse((self.root / "frames").exists())
            self.assertNotEqual(*keys)
            vrm.write_bytes(b"bare")                            # nobody is ever drawn without clothes, not out of the kept ones either
            with mock.patch.object(Path, "exists", lambda p: True), self.assertRaisesRegex(SystemExit, "nothing on"):
                K.fetch(her, self.root)
        self.assertEqual([f.name for f in first.parent.glob("*.part*")], [])

    def test_only_a_jump_that_is_not_a_cut_is_reported(self):
        shots = [{"id": "clock", "start": 0, "dur": 2, "v": [[.5, 1.5]], "keys": ["a1"]}, {"id": "laser", "start": 2, "dur": 4, "v": [], "keys": []}]
        at, moves = {"a1": [0, .58]}, [1.0] * 179       # moves[k] = from picture k to k + 1
        moves[29] = moves[59] = moves[89] = moves[134] = 50     # the target's cut, the cut between the shots, the laser's two
        moves[100:106] = [3, 6, 9, 9, 6, 3]                     # a quick hop
        self.assertEqual(K.jumps(moves, shots, at), [])
        moves[45] = 40                                          # she snaps into another pose
        moves[149] = moves[150] = 30                            # one wrong picture: there and back
        self.assertEqual(K.jumps(moves, shots, at), [46, 150])

    def test_only_the_kind_of_a_failure_is_said(self):
        self.assertEqual(K.kind("Zebra\nKeyError: 'zebra'\nTraceback (most recent call last):\nRuntimeError: the gag 's03' failed: KeyError('zebra')"), "KeyError in the scene s03")
        self.assertEqual(K.kind("heard 'zebra'\ntorch.cuda.OutOfMemoryError: CUDA zebra\nzebra"), "OutOfMemoryError")
        self.assertEqual(K.kind("zebra"), "it gave no reason")

    def test_the_title_goes_where_no_head_is(self):
        self.assertEqual(K.title_at(["a", "b"], 24, 98), [58, 86])
        for head in (97, 0, None):
            self.assertEqual(K.title_at(["a", "b"], 24, head), [290, 318])

    def test_every_title_fits_in_three_rows(self):
        for title in ("The hole", "W" * 60, "The very long story of the umbrella that wanted to be a boat", "Unbelievable", "猫" * 60, "Mum Mum " * 7):
            rows, size = K.title_rows(title)
            self.assertLessEqual(len(rows), 3)
            self.assertTrue(all(K.wide(r) * size + len(r) <= K.TITLE_WIDE for r in rows))
            self.assertEqual("".join(rows).replace(" ", ""), title.replace(" ", ""))
            self.assertGreaterEqual(size, 9)
        self.assertEqual(K.title_rows("The lamp has a lawyer"), (["The lamp has", "a lawyer"], 24))

    def test_long_titles_go_on_more_rows(self):
        text = K.cover_text("The 3 AM cake heist", "@me", 384)
        self.assertEqual(re.findall(r"\\pos\(108,(\d+)\)}(.*)", text), [("58", "The 3 AM"), ("86", "cake heist")])
        self.assertIn("Mark,,0,0,0,,@me", text)
        self.assertNotIn("Mark,,", K.cover_text("x", "", 384))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg isn't here")
class Encode(unittest.TestCase):
    def test_picture_and_sound_are_equally_long_and_loud_enough(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), mock.patch.object(K.R, "_trace"):
            work = Path(folder)
            (work / "frames").mkdir()
            for args in (["testsrc2=s=216x384:r=30:d=3.5", "-start_number", "0", str(work / "frames" / "%04d.png")],
                         ["anoisesrc=d=3.5:c=pink:r=48000:a=.2", "-ac", "2", str(work / "mix.wav")]):
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", *args], check=True)
            (work / "captions.ass").write_text(B.HEAD, encoding="utf-8")
            video = K.encode(work, 105)
            lufs, peak, pictures, sound = K.levels(video)
            self.assertEqual((pictures, sound), (3.5, 3.5))
            self.assertAlmostEqual(lufs, -14, delta=.5)
            self.assertLessEqual(peak, -1)
            self.assertEqual(len(K.moves(work)), 104)
            for picture in (K.cover(work, 60, "A title", "@me", None), K.sheet(work, video, 3.5), K.stills_sheet(work, [{"start": 0, "dur": 3.5}])):
                self.assertGreater(picture.stat().st_size, 1000)


class Story(unittest.TestCase):
    """The same with a story of the page: skits/<key>.json, and an AI that isn't one."""
    KEY = "skit_260101_120000"

    def setUp(self):
        Job.setUp(self)
        self.file, self.work, self.take = self.root / "skits" / f"{self.KEY}.json", self.root / "build" / self.KEY, b"story"
        self.told = json.loads((Path(__file__).parent / "data" / "skits" / "the_brave_umbrella.json").read_text(encoding="utf-8"))
        self.asked, self.up, self.long = [], True, 1.2
        K.S.write_json(self.file, {"title": "", "idea": "a secret idea", "characters": ["catgirl", "puppygirl"], "seed": -77, "read": True})
        self.closet()                                       # (not this PC's)

        def write(idea, people, avoid, find, log, couple, texts, end):
            log(f"premise: {idea}")
            self.asked.append((idea, [p["name"] for p in people], [x["title"] for x in avoid]))
            self.couple, self.texts, self.people, self.end = couple, texts, people, end
            return {k: v for k, v in self.told.items() if k not in ("characters", "seed")}

        def tts(text, wav, voice, *_, **__):
            self.said.append((text, voice))
            tone(wav, self.long, self.long - .4)
        import llm
        for p in (mock.patch.dict(sys.modules, {"skit_writer": SimpleNamespace(write=write)}), mock.patch.object(llm, "writer_up", lambda: self.up),
                  mock.patch.object(K.R, "tts", tts), mock.patch.object(K.R, "VOICE_PY", self.voice_py), mock.patch.object(K, "render", lambda *a: None),
                  mock.patch.object(K.skit_things, "find", lambda name, looks="": {"name": name, "looks": looks, "face": [0, 0, 0, 1]}),
                  mock.patch.object(K.model3d, "free_card", lambda o: None), mock.patch.object(K, "moves", lambda w: [1.0] * 9000)):
            p.start()
            self.addCleanup(p.stop)

    def story(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def whole_way(self):
        with contextlib.redirect_stdout(self.out):
            return K.make(self.KEY, story=K.write_story(self.KEY, self.root), root=self.root)

    def test_from_the_idea_to_the_video(self):
        self.whole_way()
        film, sound = (json.loads((self.work / f).read_text(encoding="utf-8")) for f in ("film.json", "sound.json"))
        self.assertEqual((film["seed"], sound["seed"], sound["song"]), (77, 77, self.story()["song"]))      # (the sound takes no negative one)
        self.assertTrue(all(t["name"] in film["things"] for s in film["shots"] for t in s["scene"]["things"]))
        self.assertTrue(sound["cues"] and all(0 <= c["t"] <= sound["seconds"] for c in sound["cues"]))
        got = self.story()
        self.assertEqual((got["idea"], got["read"], got["title"]), ("a secret idea", True, self.told["title"]))
        self.assertIs(self.couple, False)
        self.assertIs(self.texts, False)
        self.assertEqual(len(got["shots"]), sum(len(s["lines"]) for s in got["scenes"]))
        self.assertNotIn("{", json.dumps([x["line"] for x in got["shots"]]))
        self.assertEqual(json.loads((self.root / "output" / "labels.json").read_text(encoding="utf-8")), {self.KEY: got["title"]})
        self.assertNotIn("secret", self.out.getvalue())

    def test_the_boxes_of_the_page_reach_the_writer(self):
        self.file.write_text(json.dumps({**self.story(), "couple": True, "texts": True}), encoding="utf-8")
        with contextlib.redirect_stdout(self.out):
            K.write_story(self.KEY, self.root)
        self.assertEqual((self.couple, self.texts), (True, True))
        self.assertEqual([p["about"] for p in self.people], [""] * 2)       # (a skit from before the relationships)

    def test_what_they_are_to_each_other_reaches_the_writer_and_stays(self):
        self.file.write_text(json.dumps({**self.story(), "couple": True, "relation": "wives"}), encoding="utf-8")
        with contextlib.redirect_stdout(self.out):
            story = K.write_story(self.KEY, self.root)
        a, b = self.people
        self.assertIn(f"What {a['name']} and {b['name']} are to each other: wives.", a["about"])
        self.assertNotIn("wives", b["about"])
        self.assertEqual((story["relation"], "wives" in self.out.getvalue()), ("wives", False))

    def test_only_a_pairs_own_words_say_that_they_are_related(self):
        two = [{"id": c, "name": c.title(), "about": f"{c}, her sister is loud"} for c in ("one", "two")]
        with mock.patch.object(K.S, "load_character", lambda c: {"sheet": {}}):
            for story, related in (({"relation": "wives", "couple": True}, False), ({"relation": "siblings", "couple": False}, True), ({"relation": "", "couple": True}, False),
                                   ({"relation": "", "couple": False}, True), ({"couple": True}, True)):       # (nothing said, or from before: the old check)
                self.assertEqual([p["related"] for p in K.described(two, story)], [related] * 2, story)
            self.assertIn("exes. They don't kiss.", K.described(two, {"relation": "exes", "couple": False})[0]["about"])

    def auto(self, do="make", **told):
        """A skit of auto-make's, as the job makes it. -> its exit code"""
        K.S.write_json(self.file, {"title": "", "idea": "", "characters": ["catgirl", "puppygirl"], "seed": 7, "read": False, "auto": True, "touch": "pat"})
        self.told.update(told)
        make, write_story, alone, thrown = K.make, K.write_story, K.alone, K.thrown_out
        with mock.patch.object(K, "make", lambda *a, **k: make(*a, **k, root=self.root)), mock.patch.object(K, "write_story", lambda key: write_story(key, self.root)), \
                mock.patch.object(K, "alone", lambda key: alone(key, self.root)), mock.patch.object(K, "thrown_out", lambda key, story: thrown(key, story, self.root)), \
                contextlib.redirect_stdout(self.out):
            return K.main([do, "--key", self.KEY])

    def test_auto_makes_skit(self):
        self.auto()
        self.assertEqual((self.end, self.story()["auto"], bool(self.story()["shots"])), ("pat", True, True))
        self.assertTrue((self.root / "output" / f"{self.KEY}.mp4").exists())
        self.whole_way()                                # made again: the same story
        self.assertEqual((len(self.asked), self.story()["auto"]), (1, True))

    def closet(self, *outfits, base=True, tried=("catgirl", "puppygirl")):
        """Made-up clothes."""
        for name, new in (("outfits", lambda: [{"id": o, "words": w.split(), "tried": list(tried)} for o, w in outfits]),
                          ("is_base", lambda id: base), ("default_for", lambda id: "test_usual")):
            p = mock.patch.object(K.closet, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_auto_make_picks_clothes_and_keeps_them(self):
        self.closet(("test_a", "everyday"), ("test_b", "everyday"), ("test_costume", "jungle"))
        K.S.write_json(self.file.with_name("skit_1.json"), {"characters": ["catgirl", "puppygirl"], "title": "", "outfits": {"catgirl": "test_a"}, "scenes": [1]})
        K.S.write_json(self.file.with_name("skit_2.json"), {"characters": ["puppygirl"], "title": "", "outfits": {"puppygirl": "test_b"}, "scenes": [1]})
        self.auto()
        want = {"catgirl": "test_b", "puppygirl": "test_a"}
        self.assertEqual((self.story()["outfits"], self.asked_to_wear), (want, want))
        with mock.patch.object(K.outfit_pick, "for_story", side_effect=AssertionError("picked again")):
            self.whole_way()
        self.assertEqual((self.story()["outfits"], self.asked_to_wear), (want, want))

    def test_clothes_are_kept_before_anything_slow(self):
        self.closet(("test_a", "everyday"))
        with mock.patch.object(K, "fetch", side_effect=KeyboardInterrupt), self.assertRaises(SystemExit):
            self.auto()
        self.assertEqual(self.story()["outfits"], {"catgirl": "test_a", "puppygirl": "test_a"})

    def test_clothes_are_kept_before_sewing(self):
        self.closet(("test_a", "everyday"))
        story = {**self.told, "auto": True, "characters": ["catgirl"], "seed": 7}
        with mock.patch.object(K, "players", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            K.make(self.KEY, story=story, root=self.root)
        self.assertEqual(self.story()["outfits"], {"catgirl": "test_a"})

    def test_one_that_cant_be_worn_isnt_claimed(self):
        self.closet(("test_a", "everyday"))
        self.dressed = lambda id, outfit: {"outfit": "usual"} if id == "catgirl" else {"outfit": outfit, "dressed": True}
        self.auto()
        self.assertEqual((self.story()["outfits"], self.story()["unworn"]), ({"puppygirl": "test_a"}, {"catgirl": "test_a"}))

    def test_one_that_cant_be_sewn_isnt_tried_in_every_skit(self):
        self.closet(("test_a", "everyday"), ("test_b", "everyday"))
        K.S.write_json(self.file.with_name("skit_1.json"), {"characters": ["catgirl"], "title": "", "outfits": {}, "unworn": {"catgirl": "test_a"}, "scenes": [1]})
        self.assertEqual(K.outfits_for(self.KEY, {"auto": True, "characters": ["catgirl"], "scenes": self.told["scenes"]}, self.root), {"catgirl": "test_b"})

    def test_indoor_rain_calls_for_nothing(self):
        self.closet(("test_a", "everyday"), ("test_rain", "rain"))
        def worn(place):
            scenes = [{**s, "place": place, "event": "rain", "lines": []} for s in self.told["scenes"]]
            return K.outfits_for(self.KEY, {"auto": True, "characters": ["catgirl"], "scenes": scenes}, self.root)["catgirl"]
        self.assertEqual((worn("garden"), worn("kitchen")), ("test_rain", "test_a"))

    def test_one_made_before_there_were_clothes_looks_the_same_again(self):
        self.closet(("test_a", "everyday"))
        self.assertEqual(K.outfits_for(self.KEY, {"auto": True, "characters": ["catgirl"], "scenes": self.told["scenes"], "shots": [1]}, self.root), {})

    def test_one_alone_gets_clothes_too(self):
        self.closet(("test_a", "everyday"))
        self.assertEqual(K.outfits_for(self.KEY, {"auto": True, "characters": ["catgirl"], "scenes": self.told["scenes"]}, self.root), {"catgirl": "test_a"})

    def test_the_users_own_wear_what_is_usual(self):
        self.closet(("test_a", "everyday"), ("test_rain", "rain"))
        self.whole_way()
        self.assertEqual((self.asked_to_wear, "outfits" in self.story()), ({"catgirl": None, "puppygirl": None}, False))
        alone = {"characters": ["catgirl"], "scenes": self.told["scenes"], "engine": "x"}                 # (a solo written by hand)
        self.assertEqual(K.outfits_for(self.KEY, alone, self.root), {})
        K.S.write_json(self.file, {**self.story(), "characters": ["catgirl"], "outfits": {"catgirl": "test_a"}})
        self.assertEqual(K.outfits_for(self.KEY, self.story(), self.root), {})

    def test_no_closet_no_base_or_an_error_is_what_is_usual(self):
        story = {"auto": True, "characters": ["catgirl"], "scenes": self.told["scenes"]}
        for what in ({"base": False}, {"base": None}, {"tried": ()}, {}):           # the last one: only the grey one for when another fails
            self.closet(("test_a", "everyday") if what else (K.closet.PLAIN, "everyday"), **what)
            self.assertEqual(K.outfits_for(self.KEY, story, self.root), {}, what)
        with mock.patch.object(K.closet, "outfits", side_effect=OSError("gone")), contextlib.redirect_stdout(self.out):
            self.assertEqual(K.outfits_for(self.KEY, story, self.root), {})
            self.auto()
        self.assertEqual(self.story()["outfits"], {})
        self.assertTrue((self.root / "output" / f"{self.KEY}.mp4").exists())

    def test_a_weak_one_of_auto_make_isnt_filmed(self):
        self.auto(title="Zebra", weak=True, why="zebra")
        self.assertFalse(self.file.exists() or (self.root / "output").exists())
        [kept] = (self.file.parent / ".trash").glob(f"{self.KEY}-*.json")
        self.assertEqual(json.loads(kept.read_text(encoding="utf-8"))["title"], "Zebra")
        self.assertIn("wasn't good enough", self.out.getvalue())
        self.assertNotIn("zebra", self.out.getvalue().lower())

    def test_a_weak_one_stopped_before_it_was_thrown_out(self):
        with mock.patch.object(K.os, "replace", side_effect=KeyboardInterrupt), self.assertRaises(SystemExit):
            with mock.patch.object(K.S, "write_json", lambda f, d: Path(f).write_text(json.dumps(d), encoding="utf-8")):
                self.auto(weak=True)
        self.assertTrue(self.story()["weak"])
        self.assertTrue(K.thrown_out(self.KEY, self.story(), self.root))

    def test_yours_is_filmed_even_when_it_is_weak(self):
        self.told.update(weak=True, why="flat")
        self.whole_way()
        self.assertFalse(K.thrown_out(self.KEY, self.story(), self.root))
        self.assertTrue((self.root / "output" / f"{self.KEY}.mp4").exists())

    def test_a_story_is_written_once(self):
        self.whole_way()
        first = self.story()
        self.up = False                                 # (and then needs no AI)
        self.whole_way()
        self.assertEqual((len(self.asked), self.story()), (1, first))

    def test_the_other_stories_are_known_to_the_writer(self):
        for n, title in enumerate(("Newest", "Older")):
            file = self.file.with_name(f"skit_other_{n}.json")
            K.S.write_json(file, {"title": title, "scenes": [1]})
            os.utime(file, (10 ** 9 - n,) * 2)
        K.S.write_json(self.file.with_name("skit_cake_heist_1.json"), {"title": "Cake", "shape": "cake_heist", "shots": []})
        self.whole_way()
        self.assertEqual(self.asked, [("a secret idea", ["Catgirl", "Puppygirl"], ["Older", "Newest"])])

    def solo(self, **more):
        """The umbrella's story with everything given to one."""
        scenes = [{**s, "b": None, "a": s["a"] or s["b"], "lines": [{"who": "a", "say": x["say"]} for x in s["lines"]]} for s in self.told["scenes"]]
        K.S.write_json(self.file, {"title": "Alone", "idea": "a secret idea", "characters": ["puppygirl"], "seed": 7, "scenes": scenes, **more})

    def test_one_character_makes_a_whole_video(self):
        self.solo()
        self.up = False                                 # (the story is written: no AI)
        self.whole_way()
        film, got = json.loads((self.work / "film.json").read_text(encoding="utf-8")), self.story()
        self.assertEqual((film["people"], got["characters"]), (["puppygirl.blend"], ["puppygirl"]))
        self.assertTrue(all(s["scene"]["b"] is None and {k[0] for k in s["keys"]} <= {"a"} for s in film["shots"]))
        self.assertEqual({x["speaker"] for x in got["shots"]}, {"Puppygirl"})
        self.assertEqual({v["ref"] for _, v in self.said}, {"puppygirl.wav"})
        self.assertGreaterEqual(film["shots"][-1]["start"] + film["shots"][-1]["dur"], 30)

    def sound_of(self):
        self.whole_way()
        return json.loads((self.work / "sound.json").read_text(encoding="utf-8"))

    def rainy(self):
        return [{**s, "place": "garden", "event": "rain", "things": []} if n in (3, 4) else s for n, s in enumerate(self.told["scenes"])]

    def test_one_alone_has_the_sound_of_the_places_and_no_music(self):
        self.solo(scenes=[{**s, "b": None, "a": s["a"] or s["b"], "lines": [{**x, "who": "a"} for x in s["lines"]]} for s in self.rainy()])
        sound = self.sound_of()
        self.assertEqual((sound["turn"], sound["song"]), (None, None))
        places = sound["places"]
        self.assertEqual((places[0][1], places[-1][2]), (0, sound["seconds"]))
        self.assertTrue(all(a[2] == b[1] for a, b in zip(places, places[1:])))
        self.assertIn("amb_rain", [p[0] for p in places])
        self.assertTrue(sound["cues"])
        self.assertNotIn("amb_rain", [c["sound"] for c in sound["cues"]])         # never both

    def test_two_keep_their_music(self):
        K.S.write_json(self.file, {**self.told, "characters": ["catgirl", "puppygirl"], "seed": 7, "scenes": self.rainy()})
        sound = self.sound_of()
        self.assertEqual(list(sound), ["seconds", "turn", "song", "seed", "cues", "voices"])
        self.assertEqual((sound["song"], sound["turn"] is None), (self.told["song"], False))
        self.assertIn("amb_rain", [c["sound"] for c in sound["cues"]])

    def test_a_story_for_one_has_its_own_writer(self):
        self.solo(title="", idea="Alone again", scenes=[])               # (its title is ours, it may be like the idea)
        self.up = False                                 # (it is written by hand: no AI needed)
        K.S.write_json(self.file.with_name("skit_other.json"), {"title": "Two", "characters": ["catgirl", "puppygirl"], "scenes": [1]})
        K.S.write_json(self.file.with_name("skit_before.json"), {"title": "One", "characters": ["catgirl"], "scenes": [1]})
        seen = []

        def write(idea, name, avoid, find, log):
            seen.append((idea, name, [x["title"] for x in avoid]))
            return {"title": "Alone", "scenes": [{**s, "b": None, "a": s["a"] or s["b"], "lines": [{**x, "who": "a"} for x in s["lines"]]} for s in self.told["scenes"]],
                    "weak": False, "why": "", "pattern": "museum", "things": {"one": "piano"}}
        with mock.patch.dict(sys.modules, {"skit_solo": SimpleNamespace(write=write)}):
            self.whole_way()
        self.assertEqual((seen, self.asked), ([("Alone again", "Puppygirl", ["One"])], []))
        got = self.story()
        self.assertEqual((got["title"], got["pattern"], got["things"], got["characters"]), ("Alone", "museum", {"one": "piano"}, ["puppygirl"]))

    def test_a_weak_one_of_auto_make_for_one_isnt_filmed(self):
        self.solo(auto=True)
        self.assertFalse(K.thrown_out(self.KEY, self.story(), self.root))       # (no "weak" in it: written by hand)
        scenes = self.story()["scenes"]
        self.solo(auto=True, scenes=[{**s, "lines": []} for s in scenes[:-1]] + [{**scenes[-1], "lines": [{"who": "a", "say": "Oh."}]}])
        self.assertTrue(K.thrown_out(self.KEY, self.story(), self.root))
        self.assertFalse(self.file.exists())

    def test_one_who_says_nothing_isnt_filmed(self):
        self.solo(scenes=[{**s, "lines": []} for s in self.told["scenes"]])
        with self.assertRaisesRegex(SystemExit, "Nobody says anything"):
            self.whole_way()
        self.assertFalse(self.work.exists() or self.said)

    def test_a_weak_one_for_one_says_so_without_an_ai(self):
        self.solo(weak=True, why="the end is flat")
        self.whole_way()
        self.assertIn("This story may be weak: the end is flat",
                      [i["what"] for i in json.loads((self.root / "output" / f"{self.KEY}_check.json").read_text(encoding="utf-8"))["issues"]])

    def test_who_plays(self):
        for ids in (["catgirl"], ["catgirl", "puppygirl"]):
            self.assertEqual([p["id"] for p in K.players(ids, K.S.load_settings())], ids)
        for ids in (["catgirl", "catgirl"], ["catgirl", "puppygirl", "foxgirl"]):
            with self.assertRaisesRegex(SystemExit, "two characters"):
                K.players(ids, K.S.load_settings())
        with mock.patch.object(K.S, "load_character", lambda c: {"sheet": {}}):
            one, = K.described([{"id": "one", "name": "One"}], {"relation": "wives", "couple": True})
        self.assertNotIn("wives", one["about"])

    def test_each_kind_knows_its_own_last_stories(self):
        for n in range(6):
            file = self.file.with_name(f"skit_other_{n}.json")
            K.S.write_json(file, {"title": str(n), "scenes": [1], "characters": ["catgirl", "puppygirl"][:1 + n % 2]})
            os.utime(file, (10 ** 9 + n,) * 2)
        with mock.patch.object(K, "REMEMBERED", 2):
            self.assertEqual([x["title"] for x in K.told(self.root, self.KEY)], ["3", "5"])
            self.solo()
            self.assertEqual([x["title"] for x in K.told(self.root, self.KEY)], ["2", "4"])

    def test_a_title_is_never_the_idea(self):
        self.told["title"] = "a secret"
        self.whole_way()
        self.assertNotIn("secret", self.story()["title"])

    def test_an_idea_with_signs_is_no_title_either(self):
        K.S.write_json(self.file, {**self.story(), "idea": "my “secret” lamp – it {hates} me"})
        self.told["title"] = K.Y._label(self.story()["idea"], 60)
        self.whole_way()
        self.assertEqual(self.story()["title"], "A small problem")

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg isn't here")
    def test_nothing_of_a_story_is_printed_or_traced(self):
        """Every line, the idea, the title and the AI's reason have a word that may only be in the files; the voice maker prints like local_tts."""
        import studiotrace
        said, traced, fails = io.StringIO(), [], []

        def engine(items):
            for n, (text, raw, _) in enumerate(items, 1):
                print(f"  [voice] {n}/{len(items)} match 90% after 1 take(s): {text!r} heard {text!r}")
                if fails:
                    print(f"RuntimeError: {text}")
                    raise fails[0]
                tone(raw, 6, .3)
        self.told.update(title="Zebra", weak=True, why="zebra", scenes=[{**s, "lines": [{**x, "say": "Zebra " + x["say"]} for x in s["lines"]]} for s in self.told["scenes"]])
        written = self.told["scenes"]

        def main(**more):
            K.S.write_json(self.file, {"title": "", "idea": "zebra", "characters": ["catgirl", "puppygirl"], "seed": 7, "read": False, **more})
            shutil.rmtree(self.root / "build", ignore_errors=True)
            with mock.patch.object(sys, "stdout", said), mock.patch.object(sys, "stderr", said):
                try:
                    K.main(["make", "--key", self.KEY])
                except SystemExit as exc:
                    print(exc.code)
                    return exc.code
        make, write_story, alone = K.make, K.write_story, K.alone
        with mock.patch.object(K.R, "tts", VOICE[0]), mock.patch.object(K.R, "prefetch_local", VOICE[1]), \
                mock.patch.object(K.R, "BATCHED", {"local": (lambda: self.voice_py, engine, "the local voice model")}), \
                mock.patch.object(studiotrace, "event", lambda *a, **k: traced.append(repr((a, k)))), \
                mock.patch.object(K, "make", lambda *a, **k: make(*a, **k, root=self.root)), \
                mock.patch.object(K, "write_story", lambda key: write_story(key, self.root)), mock.patch.object(K, "alone", lambda key: alone(key, self.root)):
            self.whole = False
            self.assertIsNone(main())                                               # slow voices: lines go; a line isn't whole; the story is weak
            self.assertIsNone(main(idea="", title="Zebra", scenes=written, typed=True))
            self.assertIn("weak", json.dumps(self.story()))
            for error, says in ((SystemExit("Local voice generation failed."), "Local voice generation failed. (RuntimeError)"), (KeyError("zebra"), "KeyError")):
                fails[:] = [error]
                self.assertIn(says, main())
            fails.clear()
            with mock.patch.object(K, "sheet", mock.Mock(side_effect=KeyError("zebra"))):
                self.assertIn("KeyError in ", main())
        heard = [x for x in said.getvalue().splitlines() if not x.startswith("TITLE ")]
        self.assertTrue([x for x in heard if "voice (see" in x])
        self.assertEqual([x for x in [*heard, *traced] if "zebra" in x.lower()], [])

    def test_the_cover_knows_where_the_heads_are(self):
        def head(*_):
            film = json.loads((self.work / "film.json").read_text(encoding="utf-8"))
            K.S.write_json(self.work / "cover.json", {"head": film["cover"] and 77})
        with mock.patch.object(K, "render", head):
            self.whole_way()
        self.assertEqual(self.drawn["c.jpg"][-1], 77)

    def test_without_an_ai_nothing_is_written(self):
        self.up = False
        with self.assertRaisesRegex(SystemExit, "No AI"):
            self.whole_way()
        self.assertNotIn("scenes", self.story())

    def test_a_weak_story_is_made_and_says_so(self):
        self.told.update(weak=True, why="the end is flat")
        self.whole_way()
        self.assertIn("the end is flat", " ".join(i["what"] for i in json.loads((self.root / "output" / f"{self.KEY}_check.json").read_text(encoding="utf-8"))["issues"]))

    def test_never_shorter_than_30_seconds_and_no_line_lost_when_longer(self):
        lines = [x["say"] for s in self.told["scenes"] for x in s["lines"]]
        for self.long, least, most in ((.5, 30, 31), (6, 70, 200)):
            with self.subTest(voice=self.long):
                self.whole_way()
                self.assertEqual([x["say"] for s in self.story()["scenes"] for x in s["lines"]], lines)
                seconds = json.loads((self.work / "sound.json").read_text(encoding="utf-8"))["seconds"]
                shots = json.loads((self.work / "film.json").read_text(encoding="utf-8"))["shots"]
                self.assertTrue(least <= seconds <= most, seconds)
                self.assertEqual(seconds, shots[-1]["start"] + shots[-1]["dur"])

    def test_one_key_runs_once(self):
        with K.alone(self.KEY, self.root):
            with self.assertRaisesRegex(SystemExit, "already"):
                with K.alone(self.KEY, self.root):
                    self.fail("twice")


if __name__ == "__main__":
    unittest.main()
