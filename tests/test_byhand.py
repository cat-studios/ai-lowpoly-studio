"""What is moved by hand in the 3D view (pipeline/byhand.py): the sum, which exists a second time in web/js/byhand.js (both on the stored numbers
of byhand_cases.json; after a wanted change: python tests/test_byhand.py --store), what stays true when the video changes, the picture key."""
import json
import math
import random
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]

import byhand as H  # noqa: E402
import episode_edit  # noqa: E402
import run_episode as R  # noqa: E402

STORE = ROOT / "tests" / "byhand_cases.json"


def someone(n=90, knees=True, seated=False, yaw=0.3, hold=()):
    """Somebody who stands (or sits) and sways a little, as Blender would tell it."""
    root, legs = [], []
    for k in range(n):
        y = yaw + 0.05 * math.sin(k / 9)
        root.append([0.4, -0.2, 0.0, y])
        rows = []
        for x in (0.09, -0.09):
            hip, knee, foot = ([x, -0.02, 0.5], [x, -0.42, 0.48], [x, -0.42, 0.08]) if seated else ([x, 0.01 * math.sin(k / 7), 0.86], [x, -0.012, 0.47], [x, 0.01, 0.08])
            rows += [hip, knee if knees else None, foot]
        rows += [[0.16, 0.0, 1.25], [-0.16, 0.0, 1.25]]
        c, s = math.cos(y), math.sin(y)
        legs.append([p and [0.4 + c * p[0] - s * p[1], -0.2 + s * p[0] + c * p[1], p[2]] for p in rows])
    legs = [[p and [round(x, 5) for x in p] for p in row] for row in legs]
    P = {"n": n, "fps": 30, "root": [[round(x, 5) for x in r] for r in root], "legs": legs, "hold": [k in hold for k in range(n)]}
    return {**P, "leg": H.leg_long(legs[0])}


def move(by, turn=0.0, at=0.0, how="on", **more):
    return {"who": "main", "part": "all", "by": list(by), "turn": turn, "at": at, "how": how, **more}


CASES = {
    "the whole shot": ({}, [move((0.5, -0.3, 0), 0.6)]),
    "a blink": ({}, [move((0.2, 0, 0.1), 0.2, 0.99, "now")]),
    "softly, a little": ({}, [move((0.1, 0.1, 0), -0.4, 0.5, "soft", s=0.6)]),
    "walks there": ({}, [move((0.9, -0.5, 0), 0.5, 0.7)]),
    "walks there and back": ({"n": 150}, [move((-0.4, 0.2, 0), 0, 0.45, "soft")]),
    "walks far, holding something": ({"n": 150, "hold": range(150)}, [move((-1.6, -0.6, 0), 2.8, 0.9)]),
    "no time to walk": ({}, [move((1.5, 0, 0), 0, 0.2)]),
    "sits, so it glides": ({"seated": True}, [move((0.5, 0, 0), 0, 0.6)]),
    "no knees": ({"knees": False}, [move((0.5, 0.5, 0), -1, 0.8)]),
    "several": ({"n": 200}, [move((0.3, 0, 0), 0.2), move((0.5, -0.5, 0), 0.4, 0.5), move((0, 0, 0.2), 0, 0.7, "soft"), move((-0.6, 0, 0), 1, 0.95)]),
    "cut from a longer shot": ({}, [move((0.7, 0.3, 0), 0.3, 1.1, cut=True), move((0.4, 0, 0), 0, -0.1, "soft", cut=True)]),
}


LENSES = [([0, -1.2, 0.35], [[0, 0, 0.5, 0]], [[0, -0.8, 0.5, 0]]), ([0, -4, 0.35], [[0, 0, 0.9, 0]], [[0, -2, 0.9, 1.15]]),
          ([0, -2.5, 0.25], [[0, 0, 0.66, 0], [1, 0, 0.7, 0]], [[0, -1.6, 0.66, 0], [1, 0, 0.7, 0]]), ([0, -1.5, 1.2], [[0, 0, 0.66, 0]], [[0, -0.5, 1.86, 0]]),
          ([0, -1, 0.3], [[0, 0, 0.66, 1.15]], [[0, -0.9, 0.66, 1.15]])]


HEM = [[[0.3, -0.2, 0.7, 0.3, -0.2, 0.7], [0.5, -0.1, 0.9, 0.5, -0.4, 0.5]], [["legL", "legL"], ["all", "legR"]]]


def short(x):
    return {k: short(v) for k, v in x.items()} if isinstance(x, dict) else [short(v) for v in x] if isinstance(x, (list, tuple)) else round(x, 7) if isinstance(x, float) else x


def worked_out():
    """Everything the sum says, as plain numbers, for a few frames of every case."""
    out = {}
    for name, (who, moves) in CASES.items():
        P = someone(**who)
        planned = H.plan(P, moves)
        out[name] = {"P": P, "moves": moves, "spans": [s for _, s in planned],
                     "person": {str(k): H.person(P, planned, k) for k in range(0, P["n"], 11)},
                     "hem": {str(k): H.hem_now(H.person(P, planned, k), *HEM) for k in range(0, P["n"], 11)},
                     "thing": {str(k): list(H.thing(moves, k, P["n"], 30)) for k in range(0, P["n"], 11)}}
    return {"cases": short(out), "shadow": [H.shadow(0.1, 0.5), H.shadow(0, -0.2)],
            "raised": [H.raised(*x) for x in LENSES]}


NODE = """
const fs = require("fs"), vm = require("vm");
vm.runInThisContext(fs.readFileSync(process.argv[1], "utf8") + ";globalThis.byhand = byhand");
const S = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), out = { cases: {} };
for (const [name, c] of Object.entries(S.cases)) {
  const planned = byhand.plan(c.P, c.moves), at = (f) => Object.fromEntries(Object.keys(c.person).map((k) => [k, f(+k)]));
  out.cases[name] = { P: c.P, moves: c.moves, spans: planned.map(([, s]) => s), person: at((k) => byhand.person(c.P, planned, k)),
    hem: at((k) => byhand.hemNow(byhand.person(c.P, planned, k), ...JSON.parse(process.argv[4]))),
    thing: at((k) => { const t = byhand.thing(c.moves, k, c.P.n, 30); return [t.by, t.turn]; }) };
}
out.shadow = [byhand.shadow(0.1, 0.5), byhand.shadow(0, -0.2)];
out.raised = JSON.parse(process.argv[3]).map((x) => byhand.raised(...x));
console.log(JSON.stringify(out));
"""


class Sum(unittest.TestCase):
    def same(self, a, b, where=""):
        if isinstance(a, dict):
            self.assertEqual(set(a), set(b), where)
            for k in a:
                self.same(a[k], b[k], f"{where} / {k}")
        elif isinstance(a, (list, tuple)):
            self.assertEqual(len(a), len(b), where)
            for i, (x, y) in enumerate(zip(a, b)):
                self.same(x, y, f"{where} {i}")
        elif isinstance(a, float) or isinstance(b, float):
            self.assertLess(abs(a - b), 2e-7, where)
        else:
            self.assertEqual(a, b, where)

    def test_python_says_what_is_stored(self):
        self.same(json.loads(STORE.read_text(encoding="utf-8")), worked_out())

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_the_browser_says_the_same(self):
        got = subprocess.run(["node", "-e", NODE, str(ROOT / "web/js/byhand.js"), str(STORE), json.dumps(LENSES), json.dumps(HEM)], capture_output=True, text=True, encoding="utf-8", check=True).stdout
        self.same(json.loads(STORE.read_text(encoding="utf-8")), json.loads(got))

    def walk(self, name):
        P, moves = someone(**CASES[name][0]), CASES[name][1]
        planned = H.plan(P, moves)
        return P, planned, [H.person(P, planned, k) for k in range(P["n"])]

    def test_who_walks(self):
        for name, steps in (("walks there", 3), ("walks there and back", 1), ("no knees", 2)):
            self.assertEqual(self.walk(name)[1][0][1][0][3], steps, name)
        self.assertEqual(self.walk("no time to walk")[1][0][1][0][3], 0)
        self.assertEqual(self.walk("no time to walk")[2][0]["by"], [1.5, 0, 0])       # (there from the start: nobody races)
        for name in ("the whole shot", "a blink", "softly, a little", "sits, so it glides"):
            self.assertIsNone(self.walk(name)[1][0][1], name)

    def test_feet_stay_put_and_nobody_jumps(self):
        for name in ("walks there", "walks there and back", "walks far, holding something", "no knees"):
            P, _, S = self.walk(name)
            at = [[H.at_point(s.get(j + side, s["all"]), P["legs"][k][i + 2]) for side, i, j in (("L", 0, "foot" if P["legs"][k][1] else "leg"), ("R", 3, "foot" if P["legs"][k][1] else "leg"))]
                  for k, s in enumerate(S)]
            busy = [k for k, s in enumerate(S) if "legL" in s]
            hips = [H.at_point(s["all"], P["legs"][k][0]) for k, s in enumerate(S)]
            for k in range(1, P["n"]):
                self.assertLess(max(math.dist(at[k][f], at[k - 1][f]) for f in (0, 1)), 0.16, (name, k))
                self.assertLess(math.dist(hips[k], hips[k - 1]), 0.07, (name, k))
            for k in busy:
                self.assertGreater(min(p[2] for p in at[k]), 0.05, (name, k))           # never in the floor
                self.assertLess(min(p[2] for p in at[k]), 0.1, (name, k))               # one always on it
            mid = [k for k in busy if 12 < k - busy[0] and k < busy[-1] - 12] if "back" not in name else []       # (not while they turn)
            slid = max((min(math.dist(at[k][f], at[k - 1][f]) for f in (0, 1)) for k in mid), default=0)
            self.assertLess(slid, 0.01, name)                                           # the one they stand on doesn't slide (they sway a little)

    def test_it_ends_where_it_was_put(self):
        _, _, S = self.walk("walks there")
        self.assertEqual((S[-1]["by"], S[-1]["turn"], S[0]["by"], S[0]["turn"]), ([0.9, -0.5, 0], 0.5, [0, 0, 0], 0))
        self.assertEqual(self.walk("walks there and back")[2][-1]["by"], [0, 0, 0])

    def test_this_moment_is_a_blink(self):
        m = move((1, 0, 0), at=0.5, how="now")
        self.assertEqual(sum(H.weight(m, k, 90, 30) for k in range(90)), 6)
        self.assertEqual(sum(H.weight({**m, "at": 1}, k, 90, 30) for k in range(90)), 6)      # (also at the very end)

    def test_the_camera_goes_up_only_for_who_was_moved(self):
        low = [0, -1.2, 0.35]
        self.assertEqual(H.raised(low, [[0, 0, 0.9, 0]], [[0, 0, 0.9, 0]]), 0)          # the studio's own low camera stays as it is
        self.assertGreater(H.raised(low, [[0, 0, 0.45, 0]], [[0, -0.9, 0.45, 0]]), 0)

    def test_never_steeper_than_8_degrees_or_the_studio_s_own(self):
        r, most = random.Random(3), math.tan(math.radians(8))
        for _ in range(4000):
            at = [r.uniform(-1, 1), r.uniform(-5, -0.6), r.uniform(0.1, 2)]
            was = [[r.uniform(-1, 1), r.uniform(-0.5, 2), r.uniform(0.3, 1), r.choice((0, 0, 1.15))] for _ in range(2)]
            now = [[p[0] + r.uniform(-1, 1), p[1] + r.uniform(-4, 1), p[2] + r.uniform(0, 1.2), p[3]] for p in was]
            up = [at[0], at[1], at[2] + H.raised(at, was, now)]
            for a, b in zip(was, now):
                self.assertLessEqual(H.steep(up, b), max(most, H.steep(at, a)) + 1e-4)
            self.assertEqual(H.raised(at, was, was), 0)


def video(*shots, **more):
    return {"title": "T", "set": "den", "shots": [{"line": "Hi", **s} for s in shots], **more}


@unittest.skipUnless(shutil.which("node"), "needs Node")
class Cut(unittest.TestCase):
    """Shots cut in two and joined (byhand.js split / merge): nobody jumps at the cut."""

    def run_js(self, code):
        got = subprocess.run(["node", "-e", f"const vm = require('vm'), fs = require('fs'); vm.runInThisContext(fs.readFileSync(process.argv[1], 'utf8') + ';globalThis.byhand = byhand'); {code}",
                              str(ROOT / "web/js/byhand.js")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(got.stderr, "")
        return json.loads(got.stdout)

    def test_split(self):
        moves = [move((0.5, 0, 0)), move((0.1, 0, 0), at=0.5), move((1.2, 0, 0), at=0.72), move((0.2, 0, 0), at=0.9, how="now"), move((0.1, 0.1, 0), at=0.6, how="soft", s=0.6)]
        s, b = self.run_js(f"const s = {{hand: {{v: 1, moves: {json.dumps(moves)}}}}}, b = {{hand: s.hand}}; byhand.split(s, b, 2/3, 6); console.log(JSON.stringify([s, b]))")
        P, n = someone(181), 181
        L, Z = someone(121), someone(60)
        for who in (P, L, Z):                       # (the same still stand in all three)
            who["root"], who["legs"] = [P["root"][0]] * who["n"], [P["legs"][0]] * who["n"]
        one, left, right = H.plan(P, moves), H.plan(L, s["hand"]["moves"]), H.plan(Z, b["hand"]["moves"])
        for k in [*range(155), *range(172, n)]:                  # (the blink between may be a picture off)
            want = H.person(P, one, k)["by"]
            got = H.person(L, left, k)["by"] if k < 120 else H.person(Z, right, min(59, k - 120))["by"]
            self.assertLess(math.dist(want, got), 0.06, k)
        self.assertEqual(self.run_js("const s = {}, b = {}; byhand.split(s, b, .5, 3); console.log(JSON.stringify([s, b]))"), [{}, {}])

    def test_the_way_a_place_stands_is_kept_while_something_is_moved(self):
        got = self.run_js("""const m = [{who: "main"}], ep = {set: "den", shots: [{hand: {moves: m}}, {set: "moon"}]}, out = [];
          byhand.pin(ep, "den", 3); out.push(ep.set_variants); byhand.pin(ep, "den", 1); out.push(ep.set_variants); byhand.pin(ep, "moon", 2); out.push(ep.set_variants);
          ep.shots.shift(); byhand.unpin(ep); out.push("set_variants" in ep); console.log(JSON.stringify(out));""")
        self.assertEqual(got, [{"den": 3}, {"den": 3}, {"den": 3}, False])

    def test_a_save_takes_out_only_what_it_took_out(self):
        """Moved on while the save ran: that stays."""
        got = self.run_js("""const mv = (who, x) => ({who, by: [x, 0, 0]}), sent = {shots: [{hand: {moves: [mv("Tom", 1), mv("main", 1)]}}, {}], hand: {places: {den: [mv("set:a:1", 1), mv("set:b:2", 1)]}}};
          const kept = {shots: [{hand: {moves: [mv("main", 1)]}}, {}], hand: {places: {den: [mv("set:b:2", 1)]}}};
          const ep = {shots: [{k: 2, hand: {moves: [mv("main", 9)]}}, {k: 1, hand: {moves: [mv("Tom", 1), mv("main", 1), mv("main", 5)]}}], hand: {places: {den: [mv("set:a:1", 1), mv("set:b:2", 7)]}}};
          byhand.takeOut(ep, sent, kept, [1, 2], (k) => ep.shots.find((s) => s.k === k)); console.log(JSON.stringify(ep));""")
        self.assertEqual([[(m["who"], m["by"][0]) for m in s["hand"]["moves"]] for s in got["shots"]], [[("main", 9)], [("main", 1), ("main", 5)]])
        self.assertEqual([(m["who"], m["by"][0]) for m in got["hand"]["places"]["den"]], [("set:b:2", 7)])
        got = self.run_js("""const m = (n) => ({hand: {moves: Array.from({length: n}, () => ({who: "main"}))}}), ep = {shots: [m(5)]};
          byhand.takeOut(ep, {shots: [m(5)]}, {shots: [m(3)]}, [1], () => ep.shots[0]); console.log(JSON.stringify(ep.shots[0].hand.moves.length));""")
        self.assertEqual(got, 3)

    def test_the_next_shot_gets_only_this_shot_s_change(self):
        got = self.run_js("""console.log(JSON.stringify([byhand.shotOnly({by: [0.8, 0, 0], turn: 0.5}, {by: [0.5, 0, 0], turn: 0.1}), byhand.shotOnly({by: [0.3, 0, 0], turn: 0}), byhand.shotOnly(null, {})]))""")
        self.assertAlmostEqual(got[0]["by"][0], 0.3)
        self.assertAlmostEqual(got[0]["turn"], 0.4)
        self.assertEqual(got[1:], [{"by": [0.3, 0, 0], "turn": 0}, None])

    def test_merge(self):
        a, n = {"hand": {"v": 1, "moves": [move((0.5, 0, 0)), move((0.1, 0, 0), at=0.5)]}}, {"hand": {"v": 1, "moves": [move((0.9, 0, 0)), move((0, 0.2, 0), at=0.5, how="soft")]}}
        s = self.run_js(f"const s = {json.dumps(a)}, n = {json.dumps(n)}; byhand.merge(s, n, 2, 2); console.log(JSON.stringify(s))")["hand"]["moves"]
        self.assertEqual([(m["at"], m["how"]) for m in s], [(0, "on"), (0.25, "on"), (0.5, "on"), (0.75, "soft")])
        self.assertAlmostEqual(sum(m["by"][0] for m in s), 0.9)                 # ends where the second shot had her
        s = self.run_js(f"const s = {{}}, n = {json.dumps(a)}; byhand.merge(s, n, 1, 3); console.log(JSON.stringify(s))")["hand"]["moves"]
        self.assertEqual([m["at"] for m in s], [0.25, 0.625])


RECIPE = {"props": [{"kind": "st_rug"}, {"kind": "st_pouf__red"}]}
POUF = {"who": "set:st_pouf:1", "by": [1, 0, 0], "turn": 0}


class Video(unittest.TestCase):
    def mend(self, ep):
        return H.mend(ep, lambda sid: RECIPE if sid == "den" else None)

    def test_what_isn_t_there_any_more_goes(self):
        ep = video({"hand": {"v": 1, "moves": [move((1, 0, 0)), {**move((1, 0, 0)), "who": "Tom"}, {**move((1, 0, 0)), "who": "set:st_pouf:1"}]}},
                   {"set": "moon", "hand": {"v": 1, "moves": [{**move((1, 0, 0)), "who": "set:st_pouf:1"}]}},
                   hand={"v": 1, "places": {"den": [POUF, {**POUF, "who": "set:st_lamp:1"}], "old": [POUF]}})
        said = self.mend(ep)
        self.assertEqual([m["who"] for m in ep["shots"][0]["hand"]["moves"]], ["main", "set:st_pouf:1"])
        self.assertNotIn("hand", ep["shots"][1])
        self.assertEqual(ep["hand"]["places"], {"den": [POUF], "old": [POUF]})            # (a place the video left keeps its furniture)
        self.assertIn("Tom isn't in this video", said)
        self.assertIn("The pouf isn't in this place", said)
        self.assertEqual(self.mend(ep), "")
        self.assertEqual(self.mend(video({}, cast={})), "")

    def test_what_only_a_render_brings_on_stays(self):
        import settings
        cat = {"who": "pet_mochi", "set": "home"}
        ep = {"set": "home", "cast": {"pigeon": {"type": "thing"}}, "shots": [{"hand": {"v": 1, "moves": [{**move((1, 0, 0)), "who": w} for w in (cat["who"], "pigeon_flying", "dragon_flying", "car")]}}]}
        with mock.patch.object(settings, "load_settings", lambda: {"pet": {"name": "Mochi"}}):
            self.mend(ep)
            self.assertEqual([m["who"] for m in ep["shots"][0]["hand"]["moves"]], ["pet_mochi", "pigeon_flying"])
            self.assertFalse(H.known({**ep, "pet": False}, "pet_mochi"))
            self.assertFalse(H.known({**ep, "set": "den"}, "pet_mochi"))

    def test_a_number_nobody_can_read(self):
        for bad in ({**move((1, 0, 0)), "turn": 10 ** 400}, {**move((1, 0, 0)), "at": 10 ** 400}, {**move((1, 0, 0)), "who": "set:st_pouf:\u00b2"}, {**move((1, 0, 0)), "who": "set:st_pouf:" + "1" * 5000}):
            ep = video({"hand": {"v": 1, "moves": [bad]}}, hand={"v": 1, "places": {"den": [bad]}})
            self.mend(ep)
            self.assertNotIn("hand", ep["shots"][0])
            self.assertEqual("hand" in ep, bad["at"] > 1)                            # (furniture in the whole video has no moment)
        ep = video({"hand": {"v": 1, "moves": [move((1, 0, 0))] * 5000}})
        self.mend(ep)
        self.assertEqual(len(ep["shots"][0]["hand"]["moves"]), H.MOST)
        ep["shots"][0]["hand"]["moves"] += [move((1, 0, 0))]
        self.assertIn("Only the first 300 changes", self.mend(ep))
        self.assertEqual(self.mend(ep), "")
        for odd in ("x", [1], {"moves": {}}, {"moves": "x"}, {"places": []}):
            self.assertFalse(H.moves_of(video({"hand": odd}, hand=odd)))

    def test_a_new_title_mirrors_nothing_that_was_moved(self):
        import ready_sets
        a, b = "Why do cats love boxes?", "Why cats love boxes"
        sid = "r_living_room"
        pouf = lambda ep: next(p["pos"][0] for p in R.place_recipe(ep, sid)["props"] if p["kind"].startswith("st_pouf"))        # noqa: E731
        n = ready_sets.variant_of(a, sid)
        self.assertNotEqual(pouf({"title": a}), pouf({"title": b}))                   # (the two titles of the finding)
        self.assertEqual(pouf({"title": a}), pouf({"title": b, "set_variants": {sid: n}}))
        for odd in ({sid: "x"}, {sid: True}, [], {"other": 1}):
            self.assertEqual(pouf({"title": b, "set_variants": odd}), pouf({"title": b}))
        ep = video({"hand": {"v": 1, "moves": [move((1, 0, 0))]}}, set_variants={"den": 1, "moon": 2})
        self.mend(ep)
        self.assertEqual(ep["set_variants"], {"den": 1})
        ep = video({}, set_variants={"den": 1})
        self.mend(ep)
        self.assertNotIn("set_variants", ep)                                        # (nothing by hand any more: as if nothing had been)

    def test_nonsense_never_reaches_a_render(self):
        for bad in ({"moves": "x"}, {"moves": [1, {}, {"who": "main", "by": [1, 2], "how": "on"}, {**move((1, 0, 0)), "how": "fast"}, {**move((1, 0, 0)), "turn": float("nan")},
                                               {**move((0, 0, 0))}]}, [], None):
            ep = video({"hand": bad})
            self.assertEqual(self.mend(ep), "", bad)
            self.assertNotIn("hand", ep["shots"][0])
        self.assertEqual(H.sound(move((1e9, 0, 0)))["by"][0], 30)

    def test_a_save_mends(self):
        ep = video({"hand": {"v": 1, "moves": [{**move((1, 0, 0)), "who": "Tom"}]}})
        with mock.patch.object(R, "place_recipe", lambda ep, sid: RECIPE):
            self.assertIn("Tom", episode_edit.mend(ep)["hand"])

    def test_names(self):
        self.assertEqual([H.name_of(k) for k in ("st_coffee_table__wood", "imp_old_chair_2", "Tom")], ["Coffee table", "Old chair", "Tom"])


class Key(unittest.TestCase):
    EP = {"title": "T", "set": "cafe", "fps": 24, "shots": [{"line": "Hello", "camera": "medium", "duration": 2.0}]}

    def test_the_marked_lines_are_in_no_key(self):
        was = b"a = 1\r\n\r\n# next\r\n"
        now = b"a = 1\r\n\r\n# >>> byhand: why\r\nimport byhand\r\n# <<< byhand\r\n# next\r\n"
        self.assertEqual(R.without_byhand(now), was)
        code = (ROOT / "pipeline/blender_build.py").read_bytes()
        self.assertEqual(code.count(b"# >>> byhand"), 2)
        self.assertEqual(code.count(b"# <<< byhand"), 2)
        self.assertNotIn(b"byhand", R.without_byhand(code))

    def test_only_a_video_changed_by_hand_gets_another_one(self):
        key = R.picture_key(self.EP)
        hand = {**self.EP, "shots": [{**self.EP["shots"][0], "hand": {"v": 1, "moves": [move((1, 0, 0))]}}]}
        self.assertNotEqual(R.picture_key(hand), key)
        self.assertNotEqual(R.picture_key({**self.EP, "hand": {"v": 1, "places": {"cafe": [POUF]}}}), key)
        self.assertEqual(R.picture_key(H.without(hand)), key)
        was, real = R.picture_key(hand), Path.read_bytes
        with mock.patch.object(Path, "read_bytes", lambda p: real(p) + (b"#" if p.name == "byhand.py" else b"")):
            self.assertEqual(R.picture_key(self.EP), key)                     # the sum changed: only its videos are drawn again
            self.assertNotEqual(R.picture_key(hand), was)


if __name__ == "__main__":
    if "--store" in sys.argv:
        STORE.write_text(json.dumps(worked_out()), encoding="utf-8")
    else:
        unittest.main()
