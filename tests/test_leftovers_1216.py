"""The small leftovers of part 1 (2026-12-16).  python -m unittest discover tests"""
import json
import os
import re
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import autodirect  # noqa: E402
import blender_faces  # noqa: E402
import direct_story  # noqa: E402
import feature_tests  # noqa: E402
import imported  # noqa: E402
import llm_writer as LW  # noqa: E402
import pet  # noqa: E402
import propgen  # noqa: E402
import run_episode as R  # noqa: E402
import server as SV  # noqa: E402
import studiotrace  # noqa: E402
import videos_web  # noqa: E402


class JobNames(unittest.TestCase):
    """The user, 2026-12-16: "renders are showing as zz_test_pov"."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for obj, name, val in ((SV, "EPISODES", self.dir), (videos_web, "LABELS_FILE", self.dir / "labels.txt")):
            p = mock.patch.object(obj, name, val)
            p.start()
            self.addCleanup(p.stop)
        self.ep = self.dir / "zz_test_pov.json"
        self.ep.write_text(json.dumps({"title": "POV: you had a long day"}), encoding="utf-8")

    def test_the_scripts_title_then_your_own_name(self):
        self.assertEqual(videos_web.video_title("zz_test_pov"), "POV: you had a long day")
        self.assertEqual(videos_web.video_title("previous/zz_test_pov-20261216-101500"), "POV: you had a long day")
        self.assertEqual(videos_web.video_title("gone_script"), "gone_script")
        videos_web.LABELS_FILE.write_text(json.dumps({"zz_test_pov": "Long day"}), encoding="utf-8")
        self.assertEqual(videos_web.video_title("zz_test_pov"), "Long day")
        videos_web.LABELS_FILE.write_text("[1]", encoding="utf-8")               # a broken list: no labels
        self.assertEqual(videos_web.video_title("zz_test_pov"), "POV: you had a long day")

    def test_the_log_names_the_file_too(self):
        for args, want in ((["x/zz_test_pov.json", "--no-render"], " [zz_test_pov.json]"), (["draft", "zz_a"], " [draft zz_a]"),
                           (["--idea", "my secret bakery"], "")):
            job = SimpleNamespace(id="1", kind="render", title="Render Long day", ip="", cmd=["python", "-u", "run.py", *args])
            with mock.patch.object(SV.logs, "event") as said:
                SV.logs.job_started(job)
            self.assertEqual(said.call_args.args[0], "JOB 1 render started: Render Long day" + want)

    def test_the_render_job(self):
        with mock.patch.object(SV, "remember_look"), mock.patch.object(SV, "submit", side_effect=lambda j: j), \
                mock.patch.object(SV, "OUTPUT", self.dir), mock.patch.object(SV.logs, "job_created"):
            job = SV.queue_render(self.ep, reuse_frames=True)
        self.assertEqual(job.title, "Render POV: you had a long day (look only)")
        self.assertEqual(job.result["episode"], "zz_test_pov")


class FeatureTests(unittest.TestCase):
    def test_an_earlier_test_is_never_overwritten(self):
        put = []

        def call(base, method, path, body=None, timeout=0):
            if method == "GET":
                return [{"id": "zz_test_pov"}, {"id": "zz_test_pov_2"}]
            if method == "PUT":
                put.append(path)
            return {"set": "home", "start": "front", "shots": []}
        with mock.patch.object(feature_tests, "call", call):
            feature_tests.make("pov", feature_tests.TESTS["pov"], "", None, (None, None), render=False)
            feature_tests.make("hug", dict(feature_tests.TESTS["hug"], co_star=False), "", None, (None, None), render=False)
        self.assertEqual(put, ["/api/episodes/zz_test_pov_3", "/api/episodes/zz_test_hug"])


class Prune(unittest.TestCase):
    def test_only_its_own_old_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "trace"
            old = time.time() - 40 * 86400
            files = {"trace/app-2026-01-01.jsonl": 0, "trace/jobs/a.jsonl": 0, "trace/img/a.png": 0,
                     "trace/notes.txt": 1, "server-2026-01-01.log": 1, "jobs/a.log": 1}
            for f in files:
                (Path(tmp) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / f).write_text("x")
                os.utime(Path(tmp) / f, (old, old))
            (d / "jobs" / "new.jsonl").write_text("x")
            with mock.patch.object(studiotrace, "DIR", d), mock.patch.object(studiotrace, "IMG", d / "img"):
                self.assertEqual(studiotrace.prune(), 3)
            self.assertEqual({f: int((Path(tmp) / f).exists()) for f in files}, files)
            self.assertTrue((d / "jobs" / "new.jsonl").exists())


class SheIsSomeoneElse(unittest.TestCase):
    def same(self, *lines):
        self.assertEqual(LW.first_person(list(lines), "Lavender"), list(lines))

    def test_someone_else_stays_she(self):
        self.same("She texted me.", "So she calls me back.")
        self.same("She is my boss, and she texted me.")
        self.same("My boss is a vampire.", "So she sleeps all day.", "Then she yells.")     # this line or the last, and on
        self.same("Anna texted.", "She was mad.")
        self.same("I met Anna today.", "Then she left.")
        self.same("Mom: You forgot lunch.", "So she drove back.")
        self.same("[do:taps] [+pip enter] Pip: Because she is a mess of fur!")               # two brackets before a name
        self.assertEqual(LW.third_person_lines(["She texted me."]), [])                       # costs a draft nothing

    def test_a_her_before_she_is_someone_else(self):
        self.same("It's named after her because she helped build it.")                       # became "after my because I helped" (2026-12-17)
        self.same("They asked her, so she came.")
        for line, want in (("So she saw a light above her.", "So I saw a light above me."), ("Then she let it chase her and fell.", "Then I let it chase me and fell."),
                           ("So she lost her to-do list and her in-laws.", "So I lost my to-do list and my in-laws."),
                           ("Her tail broke, so she cried.", "Her tail broke, so I cried.")):
            self.assertEqual(LW.first_person([line], "Lavender"), [want])

    def test_she_herself_still_becomes_i(self):
        self.assertEqual(LW.first_person(["But the goo dragged on, so she invented a sled for her paws!", "I love it.",
                                          "She's been ready since noon.", "She hasn't moved.",
                                          "Lavender is tired, and she sleeps."], "Lavender"),
                         ["But the goo dragged on, so I invented a sled for my paws!", "I love it.",
                          "I've been ready since noon.", "I haven't moved.", "Lavender is tired, and I sleep."])

    def test_she_is_herself(self):
        for line, want in (
                ("So she grabbed the Shadow-Sucker Plus.", "So I grabbed the Shadow-Sucker Plus."),
                ("Then she invented the Mega-Monster Masher!", "Then I invented the Mega-Monster Masher!"),
                ("She's been awake since Monday.", "I've been awake since Monday."),
                ("So she moved to Paris.", "So I moved to Paris."),
                ("She learned English.", "I learned English."),
                ("Then she watched TikTok.", "Then I watched TikTok."),
                ("So the catgirl balanced on the mat.", "So I balanced on the mat."),
                ("The catgirl hates my boss.", "I hate my boss."),
                ("So the catgirl grabbed my sword.", "So I grabbed my sword."),
                ("So she opens the box, and it bites me.", "So I open the box, and it bites me."),
                ("Then she looks at her paws and I scream.", "Then I look at my paws and I scream."),
                ("So she yelled at her boss.", "So I yelled at my boss."),
                ("The Trap expanded, so she mounted the Expand-A-Lot.", "The Trap expanded, so I mounted the Expand-A-Lot.")):
            self.assertEqual(LW.first_person([line], "Lavender"), [want])
        for before in ("Coffee is gone.", "Science says no.", "So the Chef arrived.", "Pip: The chair is too small."):      # both readings: herself
            self.assertEqual(LW.first_person([before, "So she grabs tea."], "Lavender"), [before, "So I grab tea."])

    def test_a_name_or_a_person_word_is_someone_else(self):
        self.same("Pip is here. She is loud.")
        self.same("Emma has a secret.", "Then she told everyone.")
        self.same("My ex called.", "So she wants her hoodie back.")
        self.same("Zorbla is my neighbour.", "So she sings all night.")
        self.same("Quill: I'm bored.", "Quill is late.", "So she runs.")                     # a speaker of the script
        self.same("The boss called. She is mad.")


class Cast(unittest.TestCase):
    def play(self, lib, kind="toaster"):
        ep = {"set": "park", "shots": [{"line": "Look.", "events": [{"who": kind, "do": "appear"}]}],
              "cast": {kind: {"type": "thing"}}}
        with mock.patch.object(propgen, "library", return_value=lib), mock.patch.object(propgen, "imported_def", return_value=None), \
                mock.patch.object(propgen, "_save"):
            R.resolve_cast(ep, {"comfy": {"mode": "off"}}, log=lambda *a: None)
        return ep["cast"][kind]

    def test_your_verified_prop_beats_the_stock_one(self):
        for kind in ("toaster", "tree"):                     # a stock prop, a set's built-in kind
            mine = {"kind": kind, "name": "Mine", "parts": [{"shape": "box", "size": [1, 1, 1]}], "height": 1.0,
                    "verified": True, "checked": True, "size_checked": True, "check_v": 99}
            self.assertEqual((self.play({kind: mine}, kind).get("def") or {}).get("name"), "Mine", kind)
        self.assertTrue(self.play({"toaster": dict(mine, kind="toaster", verified=False)})["def"].get("stock"))

    def test_a_dress_is_not_the_woman_in_it(self):
        pack = {"id": "p", "name": "P", "models": [{"id": "1", "name": "Female Dress", "folder": "Woman in Dress", "file": "a",
                                                    "format": "glb", "status": "ok", "category": "People",
                                                    "tags": ["dress", "female", "woman"]}]}
        with mock.patch.object(imported, "packs", return_value=[pack]):
            self.assertIsNone(imported.match("dress"))
            self.assertIsNone(imported.match("red_dresses"))
            pack["models"][0]["name"] = "Woman"
            self.assertIsNotNone(imported.match("woman"))
        man = {"id": "2", "name": "Male Suit", "folder": "Man in Suit", "file": "a", "format": "glb", "status": "ok",
               "category": "People", "tags": ["in", "male", "man", "suit"]}
        with mock.patch.object(imported, "packs", return_value=[{"id": "q", "name": "Q", "models": [man]}]):
            self.assertIsNone(imported.match("suit"))
            self.assertIsNotNone(imported.match("man_in_suit"))              # the person was asked for


class Pointing(unittest.TestCase):
    def shots(self, *later):
        d = autodirect.direct("I found something.\n[+cactus appear object] Look, a cactus!\n" + "\n".join(later), set_name="park",
                              title="t", beat_words=0, simple=True)
        to = next(e["to"] for s in d["shots"] for e in s.get("events") or [] if e["who"] == "cactus")
        return to, [s for s in d["shots"] if s.get("action") == "point" and any(s["line"] in ln for ln in later)]

    def test_she_points_at_the_thing_on_stage(self):
        to, pts = self.shots("[point] That cactus judges me.", "[point] And it never blinks.")
        self.assertEqual([s.get("at") for s in pts], [to, to])

    def test_not_at_it_when_it_is_gone_or_not_meant(self):
        self.assertEqual([s.get("at") for s in self.shots("[point] You know who you are.")[1]], [None])
        self.assertEqual([s.get("at") for s in self.shots("Bye cactus, I said.", "So long to you.",
                                                          "[+cactus vanish, point] It was nice.")[1]], [None])


class OwnSounds(unittest.TestCase):
    """A sound the director chose by itself is marked, so a fall still thuds beside it; yours isn't."""
    def test_vibe_couch_and_montage(self):
        for make in (direct_story.vibe, direct_story.couch_date):
            shots = [{"line": "Watch me fall", "action": "idle", "camera": "medium"},
                     {"line": "Boing", "action": "idle", "camera": "medium", "sfx": "boing"}]
            make(shots)
            self.assertEqual([s.get("sfx_auto") for s in shots], [True, None], make.__name__)
        shots = [{"line": "one two three four", "action": "idle", "camera": "medium"}]
        direct_story.montage_end(shots)
        self.assertEqual([s.get("sfx_auto") for s in shots], [None, True, True, True])

    def test_her_cat(self):
        for shot, auto in (({}, True), ({"sfx": "", "sfx_auto": True}, True), ({"sfx": "boing"}, None), ({"sfx": ""}, None)):
            pet._sfx(shot)
            self.assertEqual(shot.get("sfx_auto"), auto)


class GrowingIn(unittest.TestCase):
    def test_only_the_samples_of_someone_popping_up_are_left_out(self):
        g = blender_faces._growing
        self.assertEqual(g([0, 0, 0.2, 0.7, 1.1, 1.0, 1.0]), 4)      # pops up mid-shot, a little too big at first
        self.assertEqual(g([0.1, 0.6, 1.0, 1.0]), 2)                 # ... right at the cut
        self.assertEqual(g([1.0, 1.0, 1.0, 0.5, 0.0]), 0)            # there, then gone
        self.assertEqual(g([1.0, 1.0, 1.5, 2.0]), 0)                 # there, then grows (a ghost, "it grows")
        self.assertEqual(g([0.0, 0.0]), 0)
        self.assertEqual(g([1.0]), 0)


class InBlender(unittest.TestCase):
    """blender_build can't be imported here: one function by itself, the rest was looked at in built scenes."""
    def test_a_camera_is_behind_neither_the_seat_nor_the_fall(self):
        from types import SimpleNamespace as V
        src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        ns = {}
        exec(re.search(r"def _behind_seat\(.*?\n\n\n", src, re.S).group(0), ns)
        seat, fall = V(x=0, y=-1), V(x=1, y=0)
        self.assertFalse(ns["_behind_seat"](V(x=2, y=2), []))
        self.assertTrue(ns["_behind_seat"](V(x=2, y=2), [seat, fall]))        # behind her seat
        self.assertTrue(ns["_behind_seat"](V(x=-2, y=-2), [seat, fall]))      # at the faller's feet
        self.assertFalse(ns["_behind_seat"](V(x=2, y=-2), [seat, fall]))

    def test_nothing_is_placed_by_a_hash_that_changes_every_run(self):
        for f in (ROOT / "pipeline").glob("blender_*.py"):
            self.assertIsNone(re.search(r"(?<![\w.])hash\((?!\) )", f.read_text(encoding="utf-8")), f.name)


class CallScreen(unittest.TestCase):
    def test_captions_stay_above_the_is_speaking_band(self):
        import settings as S
        shots = [{"line": "Hello there", "talk": 1.5, "lead": 0.1, "camera": "closeup", "phone": "call"}]
        timing = {"fps": 30, "total_frames": 60, "shots": [{"f0": 1, "n": 60}]}
        margins = {}
        for style in R.CAPTION_STYLES:
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "c.ass"
                R.write_captions(p, {"title": ""}, shots, timing, [216, 384],
                                 S.deep_merge(S.DEFAULTS["captions"], {"style": style}), {})
                text = p.read_text(encoding="utf-8")
            margins[style] = {r.split(",")[7] for r in text.splitlines() if r.startswith("Dialogue:") and ",Caption," in r}
        self.assertEqual(margins["gradient"], {"65"})            # 0.17 of 384: the band is 0.15
        self.assertEqual((margins["phrase"], margins["boxed"]), ({"0"}, {"0"}))      # already higher: as they were


if __name__ == "__main__":
    unittest.main()
