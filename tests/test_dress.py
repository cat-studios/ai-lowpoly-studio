"""Part 7, C1: a method video On location gets up to four things its script names, behind her (pipeline/dress.py,
ready_sets.dress). Anything without "dress" directs, resolves and builds exactly as before.
python -m unittest discover tests"""
import copy
import hashlib
import json
import math
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web"), str(ROOT / "tests")]
import autodirect  # noqa: E402
import dress  # noqa: E402
import ready_sets as RS  # noqa: E402
import run_episode  # noqa: E402
import setgen  # noqa: E402
import stock_props as SP  # noqa: E402
import templates  # noqa: E402
import test_method_direct as TM  # noqa: E402

SHOW_SCRIPT = """This toilet has a secret.
[show: toilet] Water sits in the bowl.
[show: toilet flush] Then it all goes down.
My sock pile watched it happen, nya.
Would you have looked?"""
QUIET_SCRIPT = """My day went wrong, nya.
I walked in and nobody was there.
It smelled a bit strange.
Then somebody whispered my name.
Would you have stayed?"""
SOCKS = """I lost my socks again, nya.
A pile of socks just sat there.
Nobody said a word about it.
Then the socks were gone.
Where do they all go?"""


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def old_direct(kind, simple):
    pace = templates.pacing(kind)
    if simple:
        pace.update(simple=True, teaser=False, deadpan=False, move_every=0)
    with mock.patch("llm.chat_json", side_effect=OSError("no AI in tests")):
        return autodirect.direct(SHOW_SCRIPT, "r_bathroom", None, {}, "reuse", title="The toilet's secret", **pace)


def method_direct(staging, script=SOCKS, set_id="r_laundromat", title="Where socks go", **kw):
    n = len(script.splitlines())
    return TM.run(script, staging=staging, set_id=set_id, title=title, ai=TM.fake_ai(jobs=("her",) * n, picks={}), **kw)[0]


def built(ep):
    """The place as Blender gets it, every variant, by both ways (one place; the per-place recipe of the picture key)."""
    out = []
    for n in range(4):
        e = {**copy.deepcopy(ep), "set_variant": n}
        out.append(run_episode.place_recipe(e, e["set"]))
        run_episode.embed_set(e)
        out.append(e["set_recipe"])
    return out


def snapshots():
    out = {}
    for kind in ("mini_story", "deep_theory"):
        for simple in (True, False):
            res = old_direct(kind, simple)
            out[f"{kind} {simple}"] = sha([res, built({"title": "The toilet's secret", "set": "r_bathroom", **res})])
    for st, script in [(s, SOCKS) for s in ("stage", "face_to_face", "together", "desk")] + [("on_location", QUIET_SCRIPT)]:
        res = method_direct(st, script)
        out[f"method {st}"] = sha([res, built({"title": "Where socks go", **res})])
    for sid in ("r_bakery", "r_city_street"):              # a neon night; outdoors
        ep = {"title": "Bread", "set": sid, "shots": [], "neon": {"text": "EATS", "colour": "#ff3fa4", "place": sid,
              "spot": [-2.0, 2.6] if sid == "r_bakery" else [3.0, 2.85, 9.6]}}
        out[f"neon {sid}"] = sha(built(ep))
    return out


class Unchanged(unittest.TestCase):
    # taken before part 7 C1 (0d3b79d)
    SNAPSHOT = {"mini_story True": "4e0eec263ab3e95e", "mini_story False": "2d30a87ecfe6bdde", "deep_theory True": "779c7acde3b208b2",
                "deep_theory False": "847a326e83b7bc1b", "method stage": "93c44b208bd61d95", "method face_to_face": "88b77cd0db60cedf",
                "method together": "d7333c9f92cf2baa", "method desk": "4da40d5931751a5f", "method on_location": "05c5d6b33f5508c9",
                "neon r_bakery": "6f18aad9488a86ff", "neon r_city_street": "bf166a57e333c427"}

    def test_without_dress_byte_for_byte(self):
        self.maxDiff = None
        with TM.moods_as_before():
            self.assertEqual(snapshots(), self.SNAPSHOT)

    def test_only_on_location(self):
        for st in ("stage", "face_to_face", "together", "desk"):
            self.assertNotIn("dress", method_direct(st), st)


ROOMS = [pid for pid, p in RS.PLACES.items() if p["indoor"] and pid != "home"]
SOCK_LINE = "I lost a sock in the laundry basket again, my detergent is gone"
quiet = {"log": lambda *a: None}


def kinds(line, pid="r_laundromat", **k):
    lines = [line] if isinstance(line, str) else line
    return [t["kind"] for t in (dress.plan(lines, pid, **quiet, **k) or {"things": []})["things"]]


class Things(unittest.TestCase):
    def test_the_laundromat(self):
        self.assertEqual(kinds(SOCK_LINE), ["sock_pile"])

    def test_what_does_not_belong(self):
        log = []
        self.assertIsNone(dress.plan(["I left my guitar there."], "r_laundromat", log=log.append))
        self.assertTrue(any("guitar" in m and "belong" in m for m in log), log)
        self.assertEqual(kinds("There is a volcano outside."), [])
        self.assertEqual(kinds("Her hair looks like a pile of socks."), [])
        self.assertEqual([s for s, _ in dress.named(["Her hair looks like a pile of socks."])], [])
        self.assertEqual(kinds("I keep a goldfish and a horse."), [])            # (animals are cast things)

    def test_the_word_must_mean_the_thing(self):
        for line in ("I had to iron my shirts.", "He rocks and she falls.", "No socks anywhere.", "The moon is a globe.",
                     "My heart is broken.", "The key is patience.", "The candle shop is closed.", "It costs 400 dollars.",
                     "You're a teapot.", "It is bigger than a globe and smaller than a guitar.", "I need a globe-shaped hat.", "Phone calls scare me.", "The shop has a menu."):
            self.assertEqual([s for s, _ in dress.named([line]) if s != "hat"], [], line)
        for line, sid in (("There is a globe over there.", "globe"), ("Look at my old golden trophy!", "trophy"),
                          ("Then the candles went out.", "candle"), ("I grabbed a frying pan and ran.", "frying_pan")):
            self.assertEqual([s for s, _ in dress.named([line])], [sid], line)

    def test_other_meanings(self):
        """(review) figures of speech, no such thing there, verbs, names, one word for two things: nothing."""
        for line in ("I don't have a phone.", "Nobody has a towel.", "We slept without a pillow.", "I wish I had a piano.",
                     "He never owned a guitar.", "He used a shoe instead of a hammer.", "No more candles.", "There wasn't a single candle left.",
                     "The dog dies at the end.", "My neighbour drums at midnight.", "My boss phones me at night.", "That bombs every time.",
                     "I hate the Apple logo.", "I watched the Crown all night.", "My chest hurts.", "I got stuck in a jam.",
                     "The tablet still worked.", "My balls itch.", "He showed me his package.", "The last speaker fell asleep.",
                     "The guests took their seats.", "I took a shower.", "We ran to the gate.", "I always get the bad cart.",
                     "The pot smelled illegal.", "Everyone has a skeleton in the closet.", "He kicked the bucket.", "I have a lot on my plate.",
                     "I threw in the towel.", "He threw the book at me.", "Around the clock.", "A smart cookie asked me out.",
                     "She spilled the tea about him.", "He put me on a pedestal.", "In a vacuum nothing falls faster.", "The skull emoji.",
                     "I climbed the corporate ladder."):
            self.assertEqual(dress.named([line]), [], line)
        for line, sid in (("I never washed my pillow.", "pillow"), ("Never leave a candle alone.", "candle"), ("I have no money, but a guitar.", "guitar"),
                          ("My phone died.", "phone"), ("THE GUITAR IS MINE.", "guitar"), ("Guitars lie.", "guitar")):
            self.assertEqual([s for s, _ in dress.named([line])], [sid], line)

    def test_one_prop_a_phrase_and_each_once(self):
        self.assertEqual([s for s, _ in dress.named(["My candle fell on your candle."])], ["candle"])
        self.assertEqual([s for s, _ in dress.named(["A pile of socks.", "The socks are gone."])], ["sock_pile"])

    def test_at_most_four_in_script_order(self):
        rec = RS.recipe("r_attic")
        lines = ["I found a globe.", "Then a trophy, a teddy bear and a crown.", "There was a skull too."]
        self.assertEqual([s for s, _ in dress.named(lines)], ["globe", "trophy", "teddy_bear", "crown", "skull"])
        self.assertEqual([s for s, _ in dress.things(lines, rec, **quiet)], ["globe", "trophy", "teddy_bear", "crown"])

    def test_not_what_the_script_brings_on(self):
        self.assertEqual(kinds(SOCK_LINE, cast={"sock": {"type": "thing"}}), [])

    def test_only_a_ready_room(self):
        for pid in ("r_beach", "r_city_street", "home", "cafe", "park", "new:cellar", "nowhere", None):
            self.assertIsNone(dress.plan([SOCK_LINE, "And a globe."], pid, **quiet), pid)
        with mock.patch("setgen.recipe_path", return_value=ROOT / "sets" / "r_laundromat.json"):       # your edited copy
            self.assertIsNone(dress.plan([SOCK_LINE], "r_laundromat", **quiet))


def to_walk(q, m):
    """How near the point is to the walk from the middle of the room to mark m (sampled)."""
    return min(math.dist(q, (m[0] * k / 200, m[1] * k / 200)) for k in range(201))


class Spots(unittest.TestCase):
    LINES = ["I found a globe and a pile of socks.", "Then a trophy, a teddy bear, a candle and a painting."]

    def check(self, pid, rec, x, y, r):
        self.assertTrue(1.6 <= y <= 3.5, (pid, x, y))
        self.assertLess(abs(x) + r, 0.36 * (y + 4.32), (pid, x, y))
        for name, m in rec["marks"].items():
            self.assertGreaterEqual(to_walk((x, y), m), 0.9 - 1e-6, (pid, name))
        for p in rec["props"]:
            d = rec["custom_props"].get(p["kind"])
            pr = float(d.get("radius") or 0) if d else setgen._radius(p["kind"])
            if pr:
                self.assertGreaterEqual(math.dist((x, y), p["pos"]), pr * p["scale"] + r + 0.25 - 1e-6, (pid, p["kind"]))

    def test_every_room(self):
        dressed = 0
        for pid in ROOMS:
            rec = RS.recipe(pid)
            for r in (0.25, 0.36, 0.5, 0.8):
                for x, y in dress.spots(rec, r):
                    self.check(pid, rec, x, y, r)
            got = dress.plan(self.LINES, pid, **quiet)
            floor = []
            for t in (got or {"things": []})["things"]:
                if SP.STOCK[t["kind"]]["on"] == "wall":
                    continue
                r = dress._half(SP.stock_def("side_table" if t["on_table"] else t["kind"]))
                self.check(pid, rec, *t["pos"], r)
                for x, y, r2 in floor:                                     # never two on one spot
                    self.assertGreater(math.dist(t["pos"], (x, y)), r + r2, pid)
                floor.append((*t["pos"], r))
            dressed += bool(floor)
        self.assertGreater(dressed, 30)

    def test_the_walls_and_the_neon_sign(self):
        hung = 0
        for pid in ROOMS:
            rec = RS.recipe(pid)
            sign = RS.PLACES[pid].get("neon_spot")
            for w, h in ((0.5, 0.6), (1.2, 0.8)):
                for x, z in dress.wall_spots(rec, w, h):
                    hung += 1
                    self.assertGreaterEqual(abs(x) - w / 2, 0.7, pid)       # not behind her head
                    if sign:
                        self.assertFalse(abs(x - sign[0]) < w / 2 + 0.75 and z < sign[1] + 0.275 and z + h > sign[1] - 0.275, pid)
                    for p in rec["props"]:
                        d = rec["custom_props"].get(p["kind"]) or {}
                        if p["pos"][1] > 3.6 and d.get("width") and not d["kind"].startswith("base_"):
                            half = d["width"] * p["scale"] / 2
                            self.assertFalse(abs(x - p["pos"][0]) < w / 2 + half - 0.01 and z < p["z"] + d["height"] * p["scale"]
                                             and z + h > p["z"], (pid, p["kind"]))
            if sign and sign[1] < 2.7:
                self.assertFalse([q for q in dress.spots(rec, 0.3, 2.1) if abs(q[0] - sign[0]) < 1.0], pid)
        self.assertGreater(hung, 50)

    def test_the_museum_keeps_its_lead_view(self):
        """(review) a thing there left the lead camera at the middle no clear angle at all."""
        self.assertFalse([q for q in dress.spots(RS.recipe("r_museum"), 0.3) if q[0] < 0 and q[1] < 2])

    def test_a_small_thing_on_its_own_side_table(self):
        got = dress.plan(["I found a globe."], "r_attic", **quiet)
        self.assertEqual([(t["kind"], t["on_table"]) for t in got["things"]], [("globe", True)])
        rec = RS.dress(RS.recipe("r_attic"), got)
        table, globe = [p for p in rec["props"] if p.get("dressed")]
        self.assertEqual((table["kind"], globe["kind"], table["pos"]), ("st_side_table", "st_globe", globe["pos"]))
        self.assertEqual((table["z"], globe["z"]), (0.0, SP.STOCK["side_table"]["height"]))


class Built(unittest.TestCase):
    def ep(self, pid="r_laundromat", **k):
        return {"title": "Where socks go", "set": pid, "shots": [{"line": "a"}], "dress": dress.plan([SOCK_LINE], pid, **quiet), **k}

    def dressed(self, ep):
        run_episode.embed_set(ep)
        return [p for p in ep["set_recipe"]["props"] if p.get("dressed")]

    def test_in_the_recipe_and_mirrored(self):
        ep = self.ep()
        x, y = ep["dress"]["things"][0]["pos"]
        for n, want in ((0, x), (1, -x), (2, x), (3, -x)):
            self.assertEqual([(p["kind"], p["pos"]) for p in self.dressed({**ep, "set_variant": n})], [("st_sock_pile", [want, y])], n)

    def test_it_stays_what_she_names(self):
        """(review) a mirrored place's next colour made a bowl of salad an empty bowl."""
        ep = self.ep("r_attic", dress={"place": "r_attic", "things": [
            {"kind": "bowl", "v": "salad", "pos": [1.25, 1.6], "rot": 0, "on_table": True}]})
        for n in range(4):
            e = {**ep, "set_variant": n}
            self.assertIn("st_bowl__salad", [p["kind"] for p in self.dressed(e)])
            self.assertEqual(e["set_recipe"]["custom_props"]["st_bowl__salad"]["variant"], "salad", n)

    def test_a_dressed_board_is_no_picture_surface(self):
        import visuals
        rec = RS.recipe("r_attic")
        self.assertIsNone(visuals.surface_of(rec))
        RS.dress(rec, {"things": [{"kind": "whiteboard_stand", "v": None, "pos": [1.5, 2.5], "rot": 0, "on_table": False}]})
        self.assertIsNone(visuals.surface_of(rec))

    def test_marks_and_the_rest_stay(self):
        bare = {**self.ep(), "set_variant": 1}
        bare.pop("dress")
        run_episode.embed_set(bare)
        ep = self.ep(set_variant=1)
        self.dressed(ep)
        self.assertEqual(ep["set_recipe"]["marks"], bare["set_recipe"]["marks"])
        self.assertEqual([p for p in ep["set_recipe"]["props"] if not p.get("dressed")], bare["set_recipe"]["props"])

    def test_a_wall_thing(self):
        rec = RS.dress(RS.recipe("r_attic"), {"things": [{"kind": "wall_clock", "v": None, "pos": [1.5, 2.0], "rot": 0, "on_table": False}]})
        clock = rec["props"][-1]
        self.assertTrue(clock["kind"].startswith("st_wall_clock"))
        self.assertEqual((clock["pos"][0], clock["z"]), (1.5, 2.0))
        self.assertGreater(clock["pos"][1], 3.7)

    def test_only_its_own_place_and_not_your_copy(self):
        ep = self.ep(shots=[{"line": "a"}, {"line": "b", "set": "r_library"}])
        self.assertTrue([p for p in run_episode.place_recipe(ep, "r_laundromat")["props"] if p.get("dressed")])
        self.assertFalse([p for p in run_episode.place_recipe(ep, "r_library")["props"] if p.get("dressed")])
        self.assertFalse(self.dressed(self.ep("r_library", dress=ep["dress"])))

    def test_picture_key(self):
        """A dressed thing makes new frames (one place or two), a caption doesn't."""
        for shots in ([{"line": "a"}], [{"line": "a"}, {"line": "b", "set": "r_library"}]):
            def key(**k):
                ep = self.ep(shots=copy.deepcopy(shots), **k)
                run_episode.embed_set(ep)
                return run_episode.picture_key(ep)
            was = key()
            moved = self.ep()["dress"]
            moved["things"][0]["pos"] = [2.0, 2.1]
            self.assertNotEqual(was, key(dress=moved))
            self.assertNotEqual(was, key(dress=None))
            self.assertEqual(was, key(captions={"style": "build"}))


class Directed(unittest.TestCase):
    def test_on_location(self):
        self.assertEqual([t["kind"] for t in method_direct("on_location")["dress"]["things"]], ["sock_pile"])

    def test_a_mystery_is_never_dressed(self):
        with mock.patch("case_file.kind_of", return_value="mystery"):
            res = method_direct("on_location")
        self.assertEqual(res["case_file"]["kind"], "mystery")
        self.assertNotIn("dress", res)

    def test_what_she_says_elsewhere_stays_out(self):
        res = method_direct("on_location", SOCKS.replace("I lost my socks", "[@ r_library] I lost my socks"))
        self.assertTrue(any(s.get("set") == "r_library" for s in res["shots"]))
        self.assertNotIn("dress", res)

    def test_a_remix_in_another_room_gets_its_own(self):
        """(review) the old room's things stayed in the file and the new room got none."""
        import test_code_check_d as TC
        ep = {**TC.Remix.EP, "script": SOCKS, "title": "Where socks go", "co_stars": [], "brainrot": False, "template": "method", "shape": "story",
              "staging": "on_location", "set": "r_bathroom", "dress": {"place": "r_bathroom", "things": []}}
        remix = TC.Remix()
        with mock.patch.object(remix, "EP", ep), \
                mock.patch.object(remix, "CFG", {**TC.Remix.CFG, "ollama": {"url": "", "model": ""}}), \
                mock.patch("llm.chat_json", side_effect=OSError("no AI in tests")):
            made = {sid: remix.run_route(["remix"], {"episode": "ep1", "variants": [{"set": sid}]}) for sid in ("r_laundromat", "cafe")}
        self.assertEqual((made["r_laundromat"]["dress"]["place"], [t["kind"] for t in made["r_laundromat"]["dress"]["things"]]),
                         ("r_laundromat", ["sock_pile"]))
        self.assertNotIn("dress", made["cafe"])

    def test_the_page_and_auto_make_keep_it(self):
        for f in ("pipeline/batch.py", "web/js/create.js", "web/js/vtimeline.js"):
            src = (ROOT / f).read_text(encoding="utf-8")
            self.assertRegex(src, re.compile(r'"staging", "staging_scores", "drift", "dress", "neon"'), f)


if __name__ == "__main__":
    unittest.main()
