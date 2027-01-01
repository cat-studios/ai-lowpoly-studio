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


FEET = [[0, 0.1, 1], [1.15, 0.1, 1], [0, 0.31, 1], [-1.4, 0.1, 0.7], [0.8, 1.3, 0.7]]      # (sits, in the air, put down by hand, lifted by hand)
LENSES = [([0, -1.2, 0.35], [[0, -0.8, 0.5, 0]]), ([0, -4, 0.35], [[0, -2, 0.9, 1.15]]), ([0, -2.5, 0.25], [[0, -1.6, 0.66, 0], [1, 0, 0.7, 0]]),
          ([0, -1.5, 1.2], [[0, -0.5, 1.86, 0]]), ([0, -1, 0.3], [[0, -0.9, 0.66, 1.15]], [0, -3, 1]), ([0, -1, 0.3], [[0, 0, 0.66, -1.58], [0, 0, 0.6, -1.7]], None, [True, False]), ([0, -1, 0.3], [[0, 0, 0.66, 0, [[0, -0.3, 0.66], [0, 0.3, 0.7]], 0.1]])]


HEM = [[[0.3, -0.2, 0.7, 0.3, -0.2, 0.7], [0.5, -0.1, 0.9, 0.5, -0.4, 0.5]], [["legL", "legL", 1.0], ["all", "legR", 0.7]]]


def view(pos, look=(0, 0, 1)):
    return {"pos": list(pos), "look": list(look)}


def skirt(x, y, z, r=0.27, seat=0):
    """Somebody with a sewn skirt: [x, y, hem, the lowest a camera near them may be, the hem's points]."""
    return [x, y, z, seat, [[x + r * math.sin(a / 2), y - r * math.cos(a / 2), z] for a in range(12)], 0.0]


def hopping(k, size=0.7):
    up = 0.25 * max(0, math.sin(k / 3))
    return skirt(0, 0, 0.66 + up, seat=-2.2 * size if up > 0.15 else 0)


ROOM = [[-3.5, -4.5, 0], [3.5, 3, 5]]
BOX = [(-1, 2, 0), (1, 2, 0), (1, 4, 0), (-1, 4, 0), (-1, 2, 3), (1, 2, 3), (1, 4, 3), (-1, 4, 3)]       # a pillar of a game map, its faces outwards
PILLAR = [[float(x) for i in tri for x in BOX[i]] for a, b, c, d in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)) for tri in ((a, b, c), (a, c, d))]
HER, LOW = [0, 0, 0.66, 0], [0, -4, 1.8]
# name -> (the camera, who it follows at every frame, the studio's own camera, everybody at every frame, room, a map's walls)
LENS = {
    "stands still": ({"from": view((0.5, -2.4, 1.3))}, None, LOW, lambda k: [HER], ROOM, []),
    "round her": ({"from": view((0, -2.5, 1.4)), "to": view((2.4, 0.3, 1.8), (0.1, 0, 1.1))}, None, LOW, lambda k: [HER], ROOM, []),
    "past her": ({"from": view((-2, -2, 1.2), (-2, 3, 1)), "to": view((2, -2, 1.2), (2, 3, 1))}, None, LOW, lambda k: [HER], ROOM, []),
    "through her": ({"from": view((0.02, -1.2, 1.2), (0, 2.6, 1)), "to": view((0, 1.4, 1.2), (3, 2.6, 1))}, None, LOW, lambda k: [HER], ROOM, []),
    "low and nearer": ({"from": view((0, -3.4, 0.3)), "to": view((0.3, -0.8, 0.2))}, None, LOW, lambda k: [HER], ROOM, []),
    "she hops": ({"from": view((0, -1.9, 0.5))}, None, LOW, lambda k: [hopping(k)], ROOM, []),
    "she hops, it comes nearer": ({"from": view((0, -3, 0.5)), "to": view((0.4, -1, 0.5)), "part": [0.2, 1]}, None, LOW, lambda k: [hopping(k)], ROOM, []),
    "she sits down": ({"from": view((0, -2.5, 0.8))}, None, LOW, lambda k: [skirt(0, 0, 0.5, seat=1.15 if k > 40 else 0)], ROOM, []),
    "out of the room": ({"from": view((0, -3, 1)), "to": view((6, -9, 7))}, None, LOW, lambda k: [HER], ROOM, []),
    "goes along": ({"from": view((0, -2, 1.2)), "to": view((0.5, -2.5, 1.4)), "follow": "main", "part": [0.25, 0.7]}, lambda k: [k / 30, -0.3, 0], LOW, lambda k: [[k / 30, -0.3, 0.66, 0]], ROOM, []),
    "straight down": ({"from": view((0, 0, 3.2)), "to": view((1, 0, 3.2))}, None, LOW, lambda k: [HER], None, []),
    "along a pillar": ({"from": view((-2.5, 1.8, 1), (-2.5, 9, 1)), "to": view((1.3, 1.8, 1), (1.3, 9, 1))}, None, LOW, lambda k: [HER], None, PILLAR),
    "into a pillar": ({"from": view((0.2, 0.9, 1), (0.2, 3, 1)), "to": view((0.2, 2.6, 1), (0.2, 3, 1))}, None, LOW, lambda k: [], None, PILLAR),
}


def filmed(name, n=80):
    """What way() is asked and what it says."""
    C, spot, own, people, room, tris = LENS[name]
    told = [C, n, [spot(k) if spot else None for k in range(n)], [own] * n, [people(k) for k in range(n)], room]
    return told, H.way(*told, near=(lambda p: H.nearest(p, tris)) if tris else None)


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
                     "rim": {str(k): H.rim_now(H.person(P, planned, k), *HEM) for k in range(0, P["n"], 11)},
                     "thing": {str(k): list(H.thing(moves, k, P["n"], 30)) for k in range(0, P["n"], 11)}}
    return {"cases": short(out), "shadow": [H.shadow(0.1, 0.5), H.shadow(0, -0.2)],
            "raised": [H.raised(*x) for x in LENSES], "least": [H.least(*x) for x in FEET],
            "way": short({name: {"way": filmed(name)[1][::9], "turn": [H.facing(x["pos"], x["look"]) for x in filmed(name)[1][::26]], "lamps": H.lamps_seen(filmed(name)[1])} for name in LENS})}


NODE = """
const fs = require("fs"), vm = require("vm");
vm.runInThisContext(fs.readFileSync(process.argv[1], "utf8") + ";globalThis.byhand = byhand");
Object.assign(byhand.hem, JSON.parse(process.argv[5]));
const S = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), out = { cases: {} };
for (const [name, c] of Object.entries(S.cases)) {
  const planned = byhand.plan(c.P, c.moves), at = (f) => Object.fromEntries(Object.keys(c.person).map((k) => [k, f(+k)]));
  out.cases[name] = { P: c.P, moves: c.moves, spans: planned.map(([, s]) => s), person: at((k) => byhand.person(c.P, planned, k)),
    rim: at((k) => byhand.rimNow(byhand.person(c.P, planned, k), ...JSON.parse(process.argv[4]))),
    thing: at((k) => { const t = byhand.thing(c.moves, k, c.P.n, 30); return [t.by, t.turn]; }) };
}
out.shadow = [byhand.shadow(0.1, 0.5), byhand.shadow(0, -0.2)];
out.least = JSON.parse(process.argv[6]).map((x) => byhand.least(...x));
out.raised = JSON.parse(process.argv[3]).map((x) => byhand.raised(...x));
const lens = JSON.parse(fs.readFileSync(0, "utf8")), some = (w, n) => w.filter((_, k) => k % n === 0);
out.way = Object.fromEntries(Object.entries(lens).map(([name, [told, tris]]) => {
  const w = byhand.way(...told, tris.length ? byhand.nearIn(Float64Array.from(tris.flat())) : null);
  return [name, { way: some(w, 9), turn: some(w, 26).map((x) => byhand.facing(x.pos, x.look)), lamps: byhand.lampsSeen(w) }];
}));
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
        got = subprocess.run(["node", "-e", NODE, str(ROOT / "web/js/byhand.js"), str(STORE), json.dumps(LENSES), json.dumps(HEM),
                              json.dumps({"tilt": H.HEM_TILT, "near": H.HEM_NEAR, "air": H.AIR_LOW}), json.dumps(FEET)],
                             input=json.dumps({name: [filmed(name)[0], LENS[name][5]] for name in LENS}), capture_output=True, text=True, encoding="utf-8", check=True).stdout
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

    def test_never_steeper_than_8_degrees(self):
        r = random.Random(3)
        for _ in range(4000):
            at = [r.uniform(-1, 1), r.uniform(-5, -0.6), r.uniform(0.1, 2)]
            now = [skirt(r.uniform(-1, 1), r.uniform(-4, 2), r.uniform(0.3, 2), r.uniform(0.15, 0.4), r.choice((0, 0, 1.15))) for _ in range(2)]
            up = H.raised(at, now)
            self.assertLessEqual(max(H.steep([at[0], at[1], at[2] + up], p) for p in now), math.tan(math.radians(8)) + 1e-4)
            if up:                                                                  # (and no higher than that)
                self.assertGreater(max(H.steep([at[0], at[1], at[2] + up - 0.01], p) for p in now), math.tan(math.radians(8)) - 1e-4)


class Camera(unittest.TestCase):
    """The camera by hand (byhand.way): what holds at every frame, not only where it was put."""

    def test_the_limits_hold_at_every_frame(self):
        r, most = random.Random(5), math.tan(math.radians(8))
        for no in range(250):
            spot = lambda: view([r.uniform(-5, 5), r.uniform(-6, 5), r.uniform(0.05, 6)], [r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0.3, 1.8)])       # noqa: E731
            C = {"from": spot(), "to": spot(), **({"follow": "main"} if no % 3 == 0 else {})}
            own, n, d = [r.uniform(-2, 2), r.uniform(-5, -1), r.uniform(0.3, 2)], 70, [r.uniform(-0.02, 0.02) for _ in range(2)]
            people = [[skirt(d[0] * k, d[1] * k, 0.66 + (0.4 if 20 < k < 35 else 0)), [1.2, 0.4, 0.5, 1.15]] for k in range(n)]
            path = H.way(C, n, [p[0] for p in people], [own] * n, people, ROOM)
            for k, x in enumerate(path):
                p = x["pos"]
                self.assertTrue(all(ROOM[0][i] + 0.35 - 1e-9 <= p[i] <= ROOM[1][i] - 0.35 + 1e-9 for i in (0, 1)), (no, k, p))
                self.assertTrue(0.1 - 1e-9 <= p[2] <= 4.65 + 1e-9, (no, k, p))
                for who in people[k]:
                    self.assertLessEqual(H.steep(p, who), most + 1e-4)
                    if math.hypot(p[0] - who[0], p[1] - who[1]) < 3.6:
                        self.assertGreaterEqual(p[2], min(who[3], own[2]) - 1e-4)

    def test_it_starts_and_ends_where_it_was_put_and_never_jumps(self):
        for name in LENS:
            (C, n, *_), path = filmed(name)
            if name in ("stands still", "round her", "past her"):
                for x, want in ((path[0], C["from"]), (path[-1], C.get("to") or C["from"])):
                    self.assertLess(math.dist(x["pos"], want["pos"]) + math.dist(x["look"], want["look"]), 1e-9, name)
            most = 1 if name in ("into a pillar", "through her") else 0.2
            self.assertLess(max(math.dist(a["pos"], b["pos"]) for a, b in zip(path, path[1:])), most, name)

    def test_round_what_it_looks_at(self):
        path = filmed("round her")[1]
        self.assertTrue(all(2.3 < math.dist(x["pos"][:2], x["look"][:2]) < 2.51 for x in path))       # (straight on it would pass her at 1.7 m)

    def test_it_says_what_held_it(self):
        why = lambda name: {x["why"] for x in filmed(name)[1]}        # noqa: E731
        self.assertEqual(why("round her"), {""})
        self.assertEqual((why("low and nearer"), why("she hops"), why("out of the room"), why("through her")), ({"", "skirt"}, {"skirt"}, {"", "wall"}, {"", 0}))

    def test_it_never_pumps(self):
        """Somebody hops or sits down: one height, or a slow way along with its own. (It went up and down with every hop: Tofu, 2027-01-01.)"""
        for name in ("she hops", "she sits down"):
            self.assertEqual(len({round(x["pos"][2], 9) for x in filmed(name)[1]}), 1, name)
        near = filmed("she hops, it comes nearer")[1]
        z = [x["pos"][2] for x in near]
        self.assertEqual(z, sorted(z))
        self.assertLess(max(abs(a - 2 * b + c) for a, b, c in zip(z, z[1:], z[2:])), 0.002)
        self.assertAlmostEqual(filmed("she hops")[1][0]["pos"][2], 2.2 * 0.7)                 # (her jump height, from the first picture on)
        for name in ("she hops", "she hops, it comes nearer"):
            for k, x in enumerate(filmed(name)[1]):
                self.assertGreaterEqual(x["pos"][2], -hopping(k)[3] - 1e-9)
                self.assertLessEqual(H.steep(x["pos"], hopping(k)), math.tan(math.radians(8)) + 1e-9)

    def test_as_high_as_it_has_to_be(self):
        self.assertEqual(H.lifts([0, 0.2, 0.1]), [0.2] * 3)
        self.assertEqual(H.lifts([0, 0, 0], [0, 0.5, 1]), [0, 0, 0])
        r = random.Random(2)
        for _ in range(300):
            along = [H.smooth(k / 29) for k in range(30)]
            need = [max(0, r.uniform(-1, 1)) for _ in range(30)]
            up = H.lifts(need, along)
            self.assertTrue(all(u >= x - 1e-9 for u, x in zip(up, need)))
            self.assertLessEqual(max(up), 2.5 * max(need) + 1e-9)

    def test_the_edge_itself_counts(self):
        """A wide skirt comes 0.35 m towards the lens: 0.2 m was too little (up to 10.7 degrees: Tofu)."""
        wide = [skirt(0, 0, 0.8, 0.35)]
        at = [0, -1, 0.5]
        at[2] += H.raised(at, wide, [0, -4, 1.8])
        self.assertAlmostEqual(math.degrees(math.atan((0.8 - at[2]) / 0.65)), 8, 6)

    def test_a_game_map_s_wall(self):
        for name in ("along a pillar", "into a pillar"):
            for x in filmed(name)[1]:
                x_, y, _ = x["pos"]
                self.assertGreaterEqual(math.hypot(max(0, abs(x_) - 1), max(0, 2 - y, y - 4)), 0.35 - 1e-6, (name, x["pos"]))

    def test_the_ceiling_lamps(self):
        far = lambda pos: H.lamps_seen([{"pos": pos, "look": [0, 0, 1]}] * 5)        # noqa: E731
        self.assertEqual([far(p) for p in ([0, -6, 2.3], [0, -2.3, 4.3], [0, -4, 1.8], [0, -2, 1.5])], [True, True, False, False])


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

    def test_both_halves_stand_as_high_as_the_whole_shot(self):
        """She hops in the first half only: the second knows nothing of it, and the camera fell by 0.49 m at the cut (Tofu, 2027-01-01)."""
        for more in ({}, {"to": view((0.5, -1.5, 0.6))}):
            cam = {"from": view((0, -1.9, 0.5)), **more}
            people = [[hopping(k) if k < 30 else skirt(0, 0, 0.66)] for k in range(101)]
            told = []
            path = lambda C, a, b: H.way(H.sound_camera(C), b - a, [None] * (b - a), [LOW] * (b - a), people[a:b], told=told)        # noqa: E731
            whole = path(cam, 0, 101)
            self.assertEqual(len({round(x["pos"][2], 9) for x in whole}), 1)                  # (one height, also on a way)
            cam["up"] = [round(x, 4) for x in told]
            s, b = self.run_js(f"const s = {{hand: {{v: 1, camera: {json.dumps(cam)}}}}}, b = {{}}; byhand.split(s, b, 0.4, 3); console.log(JSON.stringify([s.hand.camera, b.hand.camera]))")
            left, right = path(s, 0, 41), path(b, 40, 101)
            for k, x in enumerate(whole):
                for y in ([left[k]] if k <= 40 else []) + ([right[k - 40]] if k >= 40 else []):
                    self.assertLess(math.dist(x["pos"], y["pos"]), 2e-3, (k, more))
            joined = self.run_js(f"const h = (c) => ({{hand: {{v: 1, camera: c}}}}), s = h({json.dumps(s)}); byhand.merge(s, h({json.dumps(b)}), 1.2, 1.8); console.log(JSON.stringify(s.hand.camera))")
            self.assertEqual(joined, cam)

    def test_in_the_air_only_who_was_moved_lifts_the_studio_s_own_camera(self):
        up = [skirt(0, 0, 0.9, seat=-1.58), skirt(1, 0, 0.9, seat=-1.58)]
        self.assertEqual(H.raised([0, -2, 1.2], up, None, [False, False]), 0)
        self.assertAlmostEqual(H.raised([0, -2, 1.2], up, None, [False, True]), 0.38)
        self.assertEqual(H.raised([0, -5, 1.2], up, None, [True, True]), 0)                  # (too far away to see it)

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

    def test_split_cuts_the_way_of_the_camera_at_the_same_point(self):
        cam = {"from": view((0, -2.5, 1.4)), "to": view((2.4, 0.3, 1.8)), "place": "den"}
        s, b = self.run_js(f"const s = {{hand: {{v: 1, camera: {json.dumps(cam)}}}}}, b = {{}}; byhand.split(s, b, 0.4, 3); console.log(JSON.stringify([s, b]))")
        path = lambda C, n: H.way(H.sound_camera(C), n, [None] * n, [LOW] * n, [[]] * n)        # noqa: E731
        whole, left, right = path(cam, 101), path(s["hand"]["camera"], 41), path(b["hand"]["camera"], 61)
        for k, x in enumerate(whole):
            for y in ([left[k]] if k <= 40 else []) + ([right[k - 40]] if k >= 40 else []):
                self.assertLess(math.dist(x["pos"], y["pos"]) + math.dist(x["look"], y["look"]), 1e-3, k)
        self.assertEqual(list(s["hand"]), ["v", "camera"])
        two = f"const s = {json.dumps(s)}, b = {json.dumps(b)}; "
        self.assertEqual(self.run_js(two + "const lost = byhand.merge(s, b, 1.2, 1.8); console.log(JSON.stringify([lost, s.hand.camera]))"), [False, cam])      # (joined again: as it was)
        still = {"from": cam["from"]}
        self.assertEqual(self.run_js(f"const s = {{hand: {{v: 1, camera: {json.dumps(still)}}}}}, b = {{}}; byhand.split(s, b, 0.4, 3); const x = [s.hand.camera, b.hand.camera]; x.push(byhand.merge(s, b, 1, 1), s.hand.camera); console.log(JSON.stringify(x))"),
                         [still, still, False, still])

    def test_merge_keeps_the_first_camera_and_says_so(self):
        a, b = {"from": view((0, -2.5, 1.4))}, {"from": view((1, -2.5, 1.4))}
        join = lambda x, y: self.run_js(f"const h = (c) => (c ? {{hand: {{v: 1, camera: c}}}} : {{}}), s = h({json.dumps(x)}), n = h({json.dumps(y)}); console.log(JSON.stringify([byhand.merge(s, n, 1, 1), s.hand?.camera || null]))")        # noqa: E731
        self.assertEqual([join(a, b), join(a, None), join(None, b)], [[True, a], [False, a], [True, None]])

    def test_a_save_that_took_the_camera_out(self):
        got = self.run_js("""const c = (x) => ({v: 1, camera: {from: x}}), mv = [{who: "main"}], ep = {shots: [{hand: c(1)}, {hand: {...c(2), moves: mv}}, {hand: c(4)}]};
          byhand.takeOut(ep, {shots: [{hand: c(1)}, {hand: {...c(2), moves: mv}}, {hand: c(3)}]}, {shots: [{}, {hand: {v: 1, moves: mv}}, {}]}, [0, 1, 2], (k) => ep.shots[k]); console.log(JSON.stringify(ep.shots));""")
        self.assertEqual(got, [{}, {"hand": {"v": 1, "moves": [{"who": "main"}]}}, {"hand": {"v": 1, "camera": {"from": 4}}}])       # (placed anew meanwhile: that stays)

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

    def test_the_camera_by_hand(self):
        cam = {"from": view((0, -2.5, 1.4)), "follow": "Tom", "place": "den"}
        ep = video({"hand": {"v": 1, "camera": cam}}, {"set": "moon", "hand": {"v": 1, "moves": [move((1, 0, 0))], "camera": {**cam, "follow": "main"}}}, cast={"Tom": {"type": "person"}}, set_variants={"den": 1})
        self.assertTrue(H.moves_of(video({"hand": {"camera": cam}})))
        said = self.mend(ep)
        self.assertEqual(ep["shots"][0]["hand"], {"v": 1, "camera": cam})
        self.assertEqual(ep["set_variants"], {"den": 1})                                # (a mirrored place would turn the camera's spot round too)
        self.assertEqual(list(ep["shots"][1]["hand"]), ["v", "moves"])
        self.assertIn("another place", said)
        del ep["cast"]
        self.assertIn("Tom isn't in this video", self.mend(ep))
        self.assertNotIn("hand", ep["shots"][0])
        self.assertIn("couldn't be read", self.mend(video({"hand": {"v": 1, "camera": {"from": 1}}})))
        for bad in ({}, {"from": 1}, {"from": {"pos": [1, 2, 3]}}, {"from": view((1, 2, float("nan")))}, {"from": view((0, 0, 1))}, {"from": view((1, 2, 3)), "to": "x"}, {"from": view((1, 2, 3)), "part": [0.6, 0.2]}, [], "x"):
            self.assertIsNone(H.sound_camera(bad), bad)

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
        self.assertEqual(code.count(b"# >>> byhand"), 3)
        self.assertEqual(code.count(b"# <<< byhand"), 3)
        self.assertNotIn(b"byhand", R.without_byhand(code))

    def test_only_a_video_changed_by_hand_gets_another_one(self):
        key = R.picture_key(self.EP)
        hand = {**self.EP, "shots": [{**self.EP["shots"][0], "hand": {"v": 1, "moves": [move((1, 0, 0))]}}]}
        self.assertNotEqual(R.picture_key(hand), key)
        filmed_ = {**self.EP, "shots": [{**self.EP["shots"][0], "hand": {"v": 1, "camera": {"from": view((0, -2, 1))}}}]}
        self.assertNotEqual(R.picture_key(filmed_), key)
        self.assertEqual(R.picture_key(H.without(filmed_)), key)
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
