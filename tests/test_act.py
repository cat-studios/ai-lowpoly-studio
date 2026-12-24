"""Props that act (part 7 of "one method"): the five stock props with named parts (stock_act.py), their moves (act.py) and
when each plays (blender_cast.move_frames)."""
import ast
import math
import random
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import act  # noqa: E402
import run_episode  # noqa: E402
import stock_act as A  # noqa: E402
import stock_props as SP  # noqa: E402

HEIGHTS = {"balance_scale": .95, "needle_gauge": 1.1, "number_row": .45, "thermometer": 1.08, "act_globe": 1.06}
MOVING = {"balance_scale": {"beam"}, "needle_gauge": {"needle"}, "thermometer": {"column"}, "act_globe": {"ball"}}


def each():
    for sid in HEIGHTS:
        for v in SP.STOCK[sid]["variants"] or [None]:
            yield sid, v, SP.stock_def(sid, variant=v)


def group(d, name):
    return [p for p in d["parts"] if p["name"] == name]


class Models(unittest.TestCase):
    def test_in_the_catalogue_at_real_height(self):
        self.assertEqual(set(A.MORE), set(HEIGHTS))
        for sid, v, d in each():
            self.assertEqual(SP.STOCK[sid]["category"], "Science", sid)
            self.assertEqual(d["height"], HEIGHTS[sid], sid)

    def test_stock_def_moves_nothing(self):            # so PIVOTS are plain metres
        for sid, v, d in each():
            for a, b in zip(SP.STOCK[sid]["build"](v), d["parts"], strict=True):
                self.assertEqual(a["name"], b["name"])
                for key in ("pos", "size"):
                    for p, q in zip(a[key], b[key]):
                        self.assertAlmostEqual(p, q, delta=1e-4, msg=f"{sid} {v} {key}")

    def test_no_part_is_paper_thin(self):
        for sid, v, d in each():
            for p in d["parts"]:
                self.assertGreaterEqual(min(p["size"]), .003, sid)      # Blender's floor: 1.5 mm half-size

    def test_the_moving_parts(self):
        for sid, names in MOVING.items():
            self.assertEqual({p["name"] for p in SP.stock_def(sid)["parts"]}, names | {"body"}, sid)
            self.assertEqual(set(A.PIVOTS[sid]), names, sid)

    def test_the_beam_carries_both_pans(self):
        beam = group(SP.stock_def("balance_scale"), "beam")
        self.assertEqual([p["pos"][0] < 0 for p in beam if p["shape"] == "cylinder"], [True, False])

    def test_the_needle_starts_at_nought(self):
        x, y, z = A.PIVOTS["needle_gauge"]["needle"]
        p = group(SP.stock_def("needle_gauge"), "needle")[0]
        self.assertAlmostEqual(math.degrees(math.atan2(p["pos"][0] - x, p["pos"][2] - z)), -80, delta=.1)
        self.assertEqual(p["rot"], [0, -80, 0])

    def test_the_column_stands_on_its_pivot(self):
        p, = group(SP.stock_def("thermometer"), "column")
        self.assertAlmostEqual(p["pos"][2] - p["size"][2] / 2, A.PIVOTS["thermometer"]["column"][2])

    def test_the_row(self):
        for n in "345":
            d = SP.stock_def("number_row", variant=n)
            ks = [str(k + 1) for k in range(int(n))]
            self.assertEqual({p["name"] for p in d["parts"]}, {f"{w}{k}" for w in ("item", "glow") for k in ks})
            self.assertEqual([p["text"] for p in d["parts"] if p.get("text")], ks)
            for k in ks:
                block, face = group(d, f"item{k}")
                lit, = group(d, f"glow{k}")
                front = [p["pos"][1] - p["size"][1] / 2 for p in (block, face, lit)]
                self.assertTrue(lit["glow"])
                self.assertAlmostEqual(front[2] - front[0], .018, delta=.003)       # waits 2 cm inside...
                self.assertLess(front[2] - .03, front[1])                           # ...and slides out past the face
                self.assertLess(face["pos"][1] - face["size"][1] / 2 - .02, front[2] - .03)     # the number stays on top
            at = [group(d, f"item{k}")[0]["pos"] for k in ks]
            for a, b in zip(at, at[1:]):
                self.assertAlmostEqual(b[0] - a[0], .3, delta=1e-3)
                self.assertAlmostEqual(b[1] - a[1], .35, delta=1e-3)


class Names(unittest.TestCase):
    def test_their_own_names(self):
        for name, sid in (("tipping scale", "balance_scale"), ("needle gauge", "needle_gauge"),
                          ("number row", "number_row"), ("thermometer", "thermometer")):
            self.assertEqual(SP.match(name), sid)

    def test_nothing_taken_from_the_others(self):
        for name, sid in (("balance scale", "scales_of_justice"), ("scale", "bathroom_scale"), ("scales", "scales_of_justice"),
                          ("pressure gauge", "wall_pipes"), ("globe", "globe"), ("spinning globe", "globe"),
                          ("snow globe", "snow_globe"), ("needle", "syringe"), ("row", None), ("number", None)):
            self.assertEqual(SP.match(name), sid, name)

    def test_no_older_name_finds_one(self):
        for sid, e in SP.STOCK.items():
            for ph in e["words"] if sid not in A.MORE else ():
                self.assertNotIn(SP.match(" ".join(ph)), A.MORE, ph)

    def test_their_words_are_no_things_by_themselves(self):     # "row" hid a "Book row" model, "tipping" is a habit
        import imported
        import visual_plan
        self.assertNotIn("row", imported._things())
        self.assertTrue(visual_plan.is_junk("tipping"))


def lifted(*names):
    """These functions of blender_cast (it only imports inside Blender), at 24 frames a second."""
    tree = ast.parse((ROOT / "pipeline" / "blender_cast.py").read_text(encoding="utf-8"))
    ns = {"re": re, "B": SimpleNamespace(FPS=24)}
    exec(compile(ast.Module([n for n in tree.body if getattr(n, "name", "") in names], []), "blender_cast", "exec"), ns)
    return [ns[n] for n in names]


_word_match, _stem, move_frames = lifted("_word_match", "_stem", "move_frames")


def shot(state=None, word="", **kw):
    return dict(kw, **({"act": {"state": state, "word": word}} if state else {}))


def moves(prop, *shots, **info):
    return act.def_for(prop, list(shots), dict(info, act=prop))["moves"]


def said(*lines):
    """[(stem, frame, shot)]: shot k starts at frame 100 k + 1, a word every 10 frames."""
    return [(_stem(w), 100 * k + 1 + 10 * i, k) for k, line in enumerate(lines) for i, w in enumerate(line.split())]


class Moves(unittest.TestCase):
    def test_scale(self):
        ms = moves("balance_scale", shot("level", "same"), shot(), shot("left", "more"), shot("right", "less"))
        self.assertEqual([(m["part"], m["do"], m["axis"], m["amount"], m["shot"], m["word"], m["strict"], m["pivot"])
                          for m in ms], [("beam", "turn", "y", -16, 2, "more", True, [0, 0, .88]),
                                         ("beam", "turn", "y", 32, 3, "less", True, [0, 0, .88])])

    def test_gauge(self):
        m, = moves("needle_gauge", shot("0.8", "80"))
        self.assertEqual((m["part"], m["do"], m["axis"], m["amount"], m["pivot"]), ("needle", "turn", "y", 128, [0, -.075, .74]))
        self.assertEqual([m["amount"] for m in moves("needle_gauge", shot("0.8"), shot("0.1"), shot("7"))], [128, -112, 144])

    def test_row(self):
        ms = moves("number_row", shot("2", "two"), shot("2", "two"))
        self.assertEqual([(m["part"], m["do"], m["dir"]) for m in ms],
                         [("item2", "slide", [0, 0, .12]), ("glow2", "slide", [0, -.03, .12])])
        for shots, count, want in (([], 4, "4"), ([shot("5")], None, "5"), ([shot("1")], None, "3")):
            self.assertEqual(act.def_for("number_row", shots, {"count": count})["variant"], want)

    def test_row_on_her_left(self):
        a, b = (act.def_for("number_row", [], {"count": 4, "left": left})["parts"] for left in (False, True))
        self.assertEqual([[-p["pos"][0], *p["pos"][1:]] for p in a], [p["pos"] for p in b])
        self.assertEqual([p.get("text") for p in a], [p.get("text") for p in b])

    def test_thermometer_and_globe(self):
        hot, cold = moves("thermometer", shot("0.9", "boils"), shot("0.1", "freezes"))
        self.assertEqual((hot["part"], hot["do"], hot["amount"], hot["start"], cold["amount"]), ("column", "fill", .9, .5, .1))
        m, = moves("act_globe", shot("spin", "world"))
        self.assertEqual((m["part"], m["do"], m["axis"], m["amount"] * m["seconds"]), ("ball", "spin", "z", 1.0))

    def test_every_move_has_its_part_and_pivot(self):
        for prop, state in (("balance_scale", "left"), ("needle_gauge", "1"), ("number_row", "3"), ("thermometer", "1"),
                            ("act_globe", "spin")):
            d = act.def_for(prop, [shot(state, "x")], {})
            self.assertTrue(d["explainer"] and d["moves"])
            for m in d["moves"]:
                self.assertIn(m["part"], {p["name"] for p in d["parts"]})
                self.assertEqual(m.get("pivot"), A.PIVOTS.get(prop, {}).get(m["part"]))

    def test_names_on_the_plates(self):
        def text(*names):
            return [p["text"] for p in sorted(act.def_for("balance_scale", [], {"names": names})["parts"],
                                              key=lambda p: p["pos"][0]) if p["name"] == "beam" and p.get("text")]
        self.assertEqual(text("cats", "dogs"), ["CATS", "DOGS"])
        for long in ("elephants", "ice cream", ""):                     # can't be read: no plates at all
            self.assertEqual(text("cats", long), [])
        self.assertEqual(text(), [])


class WordRules(unittest.TestCase):
    """Review Focus 3: a move only on its word, in its own shot."""
    def at(self, ms, *lines, t_on=1):
        return [(f, m["amount"]) for f, m in move_frames(ms, said(*lines), t_on, 5)]

    def test_on_its_word_in_its_shot(self):
        ms = moves("balance_scale", shot(), shot("left", "more"), shot("right", "less"))
        self.assertEqual(self.at(ms, "more or less", "cats sleep more", "dogs less more"), [(121, -16), (211, 32)])

    def test_never_said_no_move(self):
        self.assertEqual(self.at(moves("needle_gauge", shot("0.8", "eighty"), shot()), "most people", "eighty percent"), [])

    def test_a_missed_turn_is_made_up_for(self):            # +32 from level would tip it over
        ms = moves("balance_scale", shot("left", "more"), shot("right", "less"))
        self.assertEqual(self.at(ms, "nothing here", "dogs less"), [(111, 16)])

    def test_the_old_ones_play_as_before(self):
        def before(ms, words, t_on, spare):                  # explain_moves until 2026-12-24, word for word
            sched = []
            for mv in ms:
                hit = next((fr for w, fr in words if _word_match(w, _stem(mv.get("word", "")))), None)
                if hit is None:
                    hit = spare
                    spare += round(0.8 * 24)
                sched.append((max(hit, t_on + 1), mv))
            sched.sort(key=lambda x: x[0])
            return sched
        rng, vocab = random.Random(7), "chain lifts flap opens water drains tank fills the a it".split()
        for _ in range(200):
            words = said(*(" ".join(rng.choices(vocab, k=6)) for _ in range(4)))
            ms = [{"part": rng.choice("abc"), "do": rng.choice(["turn", "slide", "fill", "drain", "spin"]), "amount": k,
                   "word": rng.choice(vocab + ["", "rises", "seals"])} for k in range(rng.randint(0, 8))]
            self.assertEqual(move_frames(ms, words, 21, 25), before(ms, [w[:2] for w in words], 21, 25))


class Resolved(unittest.TestCase):
    def cast(self, prop, d=None, **info):
        ep = {"shots": [shot("0.8", "80", line="80 percent", show={"who": "act_x"})], "set": "cafe",
              "cast": {"act_x": {"type": "thing", "explainer": True, "demo": True, "act": prop, **info}}}
        with mock.patch("propgen.show_def", side_effect=AssertionError("asked the AI")), \
                mock.patch.object(act, "def_for", side_effect=(lambda *a: d) if d else act.def_for):
            run_episode.resolve_cast(ep, {"comfy": {"mode": "off"}, "ollama": {}}, log=lambda *_: None)
        return ep["cast"]["act_x"]

    def test_its_def_and_size(self):
        got = self.cast("needle_gauge", **{"def": {"height": 9, "parts": []}})     # an older def is never kept
        self.assertEqual((got["scale"], got["def"]["stock"], got["def"]["explainer"]), (1.0, "needle_gauge", True))
        self.assertEqual(got["def"]["moves"][0]["amount"], 128)
        for sid in HEIGHTS:
            if sid in ("thermometer", "needle_gauge"):
                self.assertEqual(self.cast(sid)["scale"], 1.0)
        self.assertEqual(self.cast("needle_gauge", d={"height": 2.2, "parts": [], "moves": []})["scale"], 0.5)

    def test_place_by_place(self):                           # each pass counts its shots from 0
        shots = [shot("left", "more", set="cafe"), shot(set="park"), shot("right", "less", set="park")]
        cast = {"x": {"act": "balance_scale", "def": act.def_for("balance_scale", shots, {})}, "mom": {"type": "person"}}
        ep = {"set": "cafe", "cast": cast, "shots": shots}
        sub = run_episode.segment_episode(ep, "park", [1, 2], False)
        self.assertEqual([m["shot"] for m in sub["cast"]["x"]["def"]["moves"]], [-1, 1])
        self.assertEqual([m["shot"] for m in cast["x"]["def"]["moves"]], [0, 2])
        self.assertEqual([m["amount"] for _, m in move_frames(sub["cast"]["x"]["def"]["moves"], said("a", "dogs less"), 1, 5)], [16])
        plain = {"mom": {"type": "person"}}
        self.assertIs(run_episode.segment_episode(dict(ep, cast=plain), "park", [1, 2], False)["cast"], plain)

    def test_a_state_is_in_the_picture(self):                # Review Focus 5: new state = new frames, a caption isn't
        ep = {"set": "cafe", "cast": {}, "shots": [shot("0.8", "80", line="x")]}
        key = run_episode.picture_key(ep)
        self.assertNotEqual(key, run_episode.picture_key(dict(ep, shots=[shot("0.7", "80", line="x")])))
        self.assertEqual(key, run_episode.picture_key(dict(ep, captions={"style": "boxed"})))


if __name__ == "__main__":
    unittest.main()
