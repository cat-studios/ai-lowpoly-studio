"""The pigeon and POV test videos (2026-12-16): captions over each other, a bird that flew in from the other side, its
size, pointing over its head.  python -m unittest discover tests"""
import ast
import importlib.util
import math
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import propgen  # noqa: E402
import run_episode as R  # noqa: E402
import sentence_text  # noqa: E402
import settings as S  # noqa: E402


class Vec(list):
    """Just enough of mathutils.Vector."""
    def __init__(self, v=(0.0, 0.0, 0.0)):
        list.__init__(self, v)
    x, y, z = (property(lambda s, i=i: s[i], lambda s, v, i=i: s.__setitem__(i, v)) for i in range(3))
    copy = lambda s: Vec(s)
    lerp = lambda a, b, u: a + (b - a) * u
    length = property(lambda s: math.sqrt(sum(p * p for p in s)))
    length_squared = property(lambda s: sum(p * p for p in s))
    __add__ = lambda a, b: Vec(p + q for p, q in zip(a, b))
    __sub__ = lambda a, b: Vec(p - q for p, q in zip(a, b))
    __mul__ = lambda a, k: Vec(p * k for p in a)
    dot = lambda a, b: sum(p * q for p, q in zip(a, b))


def blender_cast():
    with mock.patch.dict(sys.modules, {"mathutils": NS(Vector=Vec)}):
        spec = importlib.util.spec_from_file_location("blender_cast_test", ROOT / "pipeline" / "blender_cast.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


BC = blender_cast()
PIGEON = {"kind": "pigeon", "name": "pigeon", "by": "ollama", "height": 0.3, "radius": 0.2}


class Captions(unittest.TestCase):
    def times(self, style, word_t):
        shots = [{"line": "See? Already better.", "talk": 1.369, "lead": 0.15, "word_t": word_t}]
        timing = {"fps": 30, "total_frames": 60, "shots": [{"f0": 1, "n": 60}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.ass"
            R.write_captions(p, {"title": ""}, shots, timing, [216, 384],
                             S.deep_merge(S.DEFAULTS["captions"], {"style": style, "hook_pop": False}), {})
            rows = [r.split(",") for r in p.read_text(encoding="utf-8").splitlines() if ",Caption," in r]
        return sorted({tuple(float(x.split(":")[-1]) for x in r[1:3]) for r in rows})

    def test_never_over_each_other(self):
        for style in R.CAPTION_STYLES:
            got = self.times(style, [0.0, 0.0, 0.74])             # Whisper missed "See?"
            if style == "build":
                continue
            self.assertGreaterEqual(got[0][1] - got[0][0], 0.2, style)
            for a, b in zip(got, got[1:]):
                self.assertLessEqual(a[1], b[0], style)

    def test_good_times_stay(self):
        self.assertEqual(sentence_text.chunk_starts([0.0, 0.3, 0.42, 0.9], [5, 5, 5, 5], 1.5), [0.0, 0.3, 0.42, 0.9])
        self.assertEqual(sentence_text.chunk_starts([0.0, 0.08, 0.5], [4, 5, 6], 1.0), [0.0, 0.12, 0.5])      # said fast: hardly moved
        late = sentence_text.chunk_starts([0.0, 0.3, 1.2, 1.9], [4, 5, 6, 3], 1.0)                          # past the shot's end
        self.assertEqual(late[:2], [0.0, 0.3])
        self.assertLessEqual(late[-1], 0.88 + 1e-6)


class TakeOff(unittest.TestCase):
    def test_from_where_it_stands(self):
        ep = {"cast": {}, "shots": [{"events": [{"who": "pigeon", "do": d}]} for d in ("fly_by", "appear", "fly_by")]}
        R.flying_copy(ep, "pigeon", {}, {})
        self.assertEqual([e.get("takes_off") for s in ep["shots"] for e in s["events"] if e["do"] == "fly_by"], [None, "pigeon"])

    def test_up_and_out_on_its_own_side(self):
        BC.B = NS(TOTAL=90, FPS=30, char_loc={f: Vec() for f in range(1, 91)} | {1: NS(copy=lambda: NS(x=0.0, z=0.0))},
                  LENS_LOOK={"side": ((5.0, -1.5), 0.75)}, TRACKS={"her": {"cam_scale": 0.72}}, PRIMARY="her")
        her, friend = Vec(), Vec((3.0, 0.8, 0.0))
        for people in ([her], [her, friend]):
            with mock.patch.object(BC, "her", lambda f: her), mock.patch.object(BC, "_people", lambda a, b: people):
                for x in (1.15, -1.15):
                    at = Vec((x, 0.3, 0.0))
                    for cam in ("wide", "side"):
                        to = BC.take_off(at, 10, 48, 0.2, cam)
                        self.assertGreater(to.x * x, x * x)
                        self.assertGreater(to.z, 2)
                        for p in people + ([Vec((3.6, -1.08, 0.0))] if cam == "side" else []):
                            self.assertGreater(BC._seg_dist(p, at, to), 0.6)


class OnStage(unittest.TestCase):
    """The whole track of a thing, frame by frame, without Blender."""
    AT = [1.15, 0.3]

    def tracks(self, *shots):
        ep = {"cast": {"pigeon": {"type": "thing", "def": dict(PIGEON), "demo": True}}, "shots": [
            {"events": [dict({"who": "pigeon", "do": do}, **({"to": self.AT} if do == "appear" else {})) for do in s]} for s in shots]}
        R.flying_copy(ep, "pigeon", ep["cast"]["pigeon"], dict(PIGEON))
        bc = blender_cast()
        total = 60 * len(shots)
        smooth = lambda u: u * u * (3 - 2 * u)  # noqa: E731
        bc.B = mock.MagicMock(TOTAL=total, FPS=30, SHOTS=ep["shots"], MARKS={}, OBST=[], BOARD=None, TRACKS={}, LENS_LOOK={}, EP=ep,
                              char_loc={f: Vec() for f in range(1, total + 1)}, smooth=smooth, speaker_of=lambda s: None,
                              shot_info=[{"f0": 1 + 60 * k, "n": 60} for k in range(len(shots))])
        bc.AWAY = Vec(bc.AWAY)
        for who, info in ep["cast"].items():
            bc.animate_thing(who, info, 1)
        return bc.STOOD["pigeon"], bc.STOOD["pigeon_flying"]

    def test_it_comes_back_to_its_own_spot(self):
        for copy in (True, False):                              # with a flying model of its own, and without
            with mock.patch.object(R, "flying_copy", R.flying_copy if copy else lambda ep, who, info, fly: ep["cast"].update(
                    pigeon_flying=dict(info))):
                there = self.tracks(["appear"], ["fly_by"], ["appear"])[0][0]
            self.assertEqual((there[50][:2], there[180][:2]), (self.AT, self.AT))

    def test_only_one_bird_at_a_time(self):
        stood, flown = self.tracks(["appear", "fly_by"], [])
        seen = [(stood[2][f] > 1e-3, flown[2][f] > 1e-3) for f in range(1, 121)]
        self.assertNotIn((True, True), seen)
        self.assertNotIn((False, False), seen[1:seen.index((False, True))])              # and no gap between them

    def test_a_grown_one_takes_off_as_big(self):
        stood, flown = self.tracks(["appear"], ["grow"], ["fly_by"])
        f = next(f for f in range(1, 181) if flown[2][f] > 1e-3)
        self.assertAlmostEqual(flown[2][f], 1.1 * 1.8)
        self.assertAlmostEqual(stood[2][f - 1], flown[2][f])


class OneTimeForTwoWords(unittest.TestCase):
    def test_big_sentence_text(self):
        """Whisper heard "Number 2:" as "2.": both words at 0.0, and a block of no length had no words to place."""
        words = [{"raw": w, "text": w, "t": t, "role": "plain"} for w, t in (("Number", 5.0), ("2:", 5.0), ("The", 6.3))]
        out = sentence_text._timed([words[:1], words[1:]], 8.0)
        self.assertEqual(out[0][0]["t"], 5.0)
        self.assertGreaterEqual(out[1][0]["t"], 5.12)
        self.assertEqual(out[1][1]["t"], 6.3)
        good = [words[:2], words[2:]]
        self.assertIs(sentence_text._timed(good, 8.0), good)
        face = [(0.0, 9.0, 0.0, 0.3, 0.35, 1.0, 0.75)]                      # no room for a whole line: word by word
        placed = sentence_text._place([dict(w) for w in words], 8.0, [], face, 216, 384, "Arial")
        self.assertEqual([w["text"] for ws, _ in placed for w in ws], ["Number", "2:", "The"])


class AnimalSize(unittest.TestCase):
    def shown(self, d, **info):
        return round(d["height"] * BC.thing_size(d["kind"], {"def": d, "demo": True, **info}, d["height"], d["radius"], False), 2)

    def test_life_size_animals_only(self):
        self.assertEqual(self.shown(PIGEON), 0.33)
        self.assertEqual(self.shown(dict(PIGEON, kind="bee", name="bee", height=0.05, radius=0.04)), 0.3)
        self.assertEqual(self.shown(dict(PIGEON, kind="horse", name="Horse", height=1.65)), 0.9)
        for kind, name in (("mug", "mug"), ("rubber_duck", "Rubber duck"), ("duck", "Rubber duck"), ("hot_dog", "Hot dog"),
                           ("box_with_cat", "cardboard box"), ("ant", "ant farm")):
            d = dict(PIGEON, kind=kind, name=name)
            self.assertFalse(propgen.real_animal(d), name)
            self.assertEqual(self.shown(d), 0.6, name)            # as before
        for name, want in (("wifi mouse", 0), ("usb mouse", 0), ("optical mouse", 0), ("golden calf", 0), ("crystal swan", 0),
                           ("trojan horse", 0), ("golden retriever", 1), ("golden eagle", 1), ("mouse", 1)):
            self.assertEqual(propgen.real_animal({"kind": name.replace(" ", "_"), "name": name}), bool(want), name)


class PointAtIt(unittest.TestCase):
    AT = [1.15, 0.3]

    def mid(self, d, si=1, **info):
        shots = [{"events": [{"who": "it", "do": "appear", "to": self.AT}]}, {}, {"events": [{"who": "it", "do": "fly_by"}]}, {}]
        return BC.mid_height(shots, {"it": {"type": "thing", "def": d, "demo": True, **info}}, si, self.AT)

    def test_its_middle(self):
        self.assertAlmostEqual(self.mid(PIGEON), 0.165)
        self.assertIsNone(self.mid(PIGEON, si=3))                                             # it flew off
        self.assertIsNone(self.mid(PIGEON, type="person"))
        shots = [{"events": [{"who": "it", "do": "appear", "to": self.AT}]}, {"events": [{"who": "it", "do": "grow", "factor": 6}]}]
        self.assertAlmostEqual(BC.mid_height(shots, {"it": {"def": PIGEON, "demo": True}}, 1, self.AT), 0.99)

    def test_the_arm_goes_down_to_it(self):
        src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        want = {"clamp", "smooth", "lerp", "a_point", "SHOULDER_Z"}
        body = [n for n in ast.parse(src).body if getattr(n, "name", None) in want
                or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in want]
        ns = {"math": math, "Vector": Vec, "env": lambda *a: 1.0}
        exec(compile(ast.Module(body, []), "blender_build", "exec"), ns)

        def arm(z, to=(1.15, -0.3, 0.0)):
            p = dict.fromkeys(("yaw", "turn", "twist", "lean", "shift", "nod"), 0.0) | {"loc": Vec()}
            ns["a_point"](p, 0.0, 2.0, {"_at_xy": Vec(to), "_at_z": z})
            return p
        level, low, tall = arm(None), arm(0.165), arm(2.5)
        self.assertLess(low["raiseL"], level["raiseL"] * 0.65)
        self.assertGreater(low["nod"], 0.1)
        self.assertGreater(tall["raiseL"], level["raiseL"])
        self.assertEqual(level["nod"], 0.0)


if __name__ == "__main__":
    unittest.main()
