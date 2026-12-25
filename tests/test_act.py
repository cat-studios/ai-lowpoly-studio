"""Props that act (part 7 of "one method"): the five stock props with named parts (stock_act.py), their moves (act.py) and
when each plays (blender_cast.move_frames)."""
import ast
import itertools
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

HEIGHTS = {"balance_scale": .95, "needle_gauge": 1.1, "number_row": .45, "shirt_row": 1.1, "thermometer": 1.08, "act_globe": 1.06}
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

    def test_the_shirts_are_the_same_row(self):           # same names, places and moves as the blocks, on a rail
        for n in "345":
            blocks, shirts = (SP.stock_def(sid, variant=n) for sid in ("number_row", "shirt_row"))
            self.assertEqual({p["name"] for p in shirts["parts"]}, {p["name"] for p in blocks["parts"]} | {"body"})
            plate = lambda d: [p["text"] for p in d["parts"] if p.get("text")]      # noqa: E731
            self.assertEqual(plate(shirts), plate(blocks))
            for k in range(1, int(n) + 1):                 # the light waits inside the shirt and comes out in front of the print
                glow, = group(shirts, f"glow{k}")
                pr = next(p for p in group(shirts, f"item{k}") if p.get("text"))
                front = lambda p: p["pos"][1] - p["size"][1] / 2      # noqa: E731
                self.assertGreater(front(glow), front(pr) + .01)
                self.assertLess(front(glow) - .03, front(pr))
                self.assertGreater(front(glow) - .03, front(pr) - .02)      # (the number is 2 cm out: still readable)

    def test_every_shirt_is_in_the_picture_and_apart(self):       # 3, 4 and 5, on both sides of her, in the row's own wide view
        cams, frame_all, V = views()
        off, _, lens = cams["wide"]
        for n, side in itertools.product("345", (1, -1)):
            d = SP.stock_def("shirt_row", variant=n)
            size, at = act.scale(d), V((side * act.aside("number_row", n, "shirt_row"), act.BESIDE[1], 0))
            mid, o = frame_all(V(x * act.NEAR for x in off), lens, [V(), at])

            def across(x, y):                              # 0 to 1 over a 9:16 picture whose height is 36 mm
                q = V((x, y, 0)) - (mid + o)
                ahead = V((-o.x, -o.y, 0)).normalized()
                return .5 + (q.x * ahead.y - q.y * ahead.x) / q.dot(ahead) * lens / 36 * 16 / 9
            seen = []
            for k in range(1, int(n) + 1):
                xs = [across(at.x + side * size * (p["pos"][0] + e * .06 * (abs(p["rot"][1]) == 35) + e * p["size"][0] / 2 * (p["rot"][1] == 0)), at.y + size * p["pos"][1])
                      for p in group(d, f"item{k}") for e in (-1, 1)]
                seen.append((min(xs), max(xs)))
            seen = seen if side > 0 else [(1 - b, 1 - a) for a, b in seen]
            her = max(across(x, 0) if side > 0 else 1 - across(x, 0) for x in (-.25, .25))
            self.assertGreater(seen[0][0], her + .1, (n, side))
            self.assertLess(seen[-1][1], .95, (n, side))         # (a drift moves it a little)
            for a, b in zip(seen, seen[1:]):
                self.assertLess(a[1] - b[0], .02, (n, side))     # at most a sleeve's tip over the next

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
    ns = {"re": re, "math": math, "B": SimpleNamespace(FPS=24)}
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
        shake, *ms = moves("balance_scale", shot("level", "same"), shot(), shot("left", "more"), shot("right", "less"))
        self.assertEqual((shake["part"], shake["do"], shake["shot"], shake["word"]), ("beam", "shake", 0, "same"))
        self.assertEqual([m["amount"] for m in moves("balance_scale", shot("left", "more"), shot("level", "same"))], [-16, 16])
        self.assertEqual([(m["part"], m["do"], m["axis"], m["amount"], m["shot"], m["word"], m["strict"], m["pivot"])
                          for m in ms], [("beam", "turn", "y", -16, 2, "more", True, [0, 0, .88]),
                                         ("beam", "turn", "y", 32, 3, "less", True, [0, 0, .88])])

    def test_gauge(self):
        m, = moves("needle_gauge", shot("0.8", "80"))
        self.assertEqual((m["part"], m["do"], m["axis"], m["amount"], m["pivot"]), ("needle", "turn", "y", 128, [0, -.075, .74]))
        self.assertEqual([m["amount"] for m in moves("needle_gauge", shot("0.8"), shot("0.1"), shot("7"))], [128, -112, 144])

    def test_a_low_first_share_starts_from_the_middle(self):       # from nought the needle went up on "drops"
        d = act.def_for("needle_gauge", [shot("0.1", "drops"), shot("0.9", "rises")], {})
        self.assertEqual([m["amount"] for m in d["moves"]], [-64, 128])
        hand = next(p for p in group(d, "needle") if p["shape"] == "box")
        self.assertEqual((hand["pos"][0], hand["rot"]), (0, [0, 0, 0]))
        self.assertAlmostEqual(hand["pos"][2], .85, delta=1e-3)

    def test_row(self):
        ms = moves("number_row", shot("2", "two"), shot("2", "two"))
        self.assertEqual([(m["part"], m["do"], m["dir"]) for m in ms],
                         [("item2", "slide", [0, 0, .12]), ("glow2", "slide", [0, -.03, .12])])
        for shots, count, want in (([], 4, "4"), ([shot("5")], None, "5"), ([shot("1")], None, "3")):
            self.assertEqual(act.def_for("number_row", shots, {"count": count})["variant"], want)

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

    def test_the_word_itself_first(self):                   # "thirsty" is close enough to "thirty" for the old explainers
        self.assertEqual(self.at(moves("needle_gauge", shot("0.3", "thirty")), "thirsty thirty percent"), [(11, 48.0)])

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


def bars(a, b, relation=None, values=(None, None)):
    return {"kind": "bars", "word": "x", **({"relation": relation} if relation else {}),
            "bars": [{"label": a, "value": values[0]}, {"label": b, "value": values[1]}]}


def told(*lines, title="My cat", shape="explainer", staging="stage", **kw):
    """act.plan on these lines after an opening one: (prop, [(line, state, word)]) or None. A line may be a shot."""
    shots = [s if isinstance(s, dict) else {"line": s} for s in ("Listen to me.", *lines)]
    got = act.plan(shots, shape, staging, title, "r_theatre_stage", **kw)
    return got and (got["prop"], got["states"])


class Chosen(unittest.TestCase):
    def test_a_row(self):
        five = [f"Number {n}: a fast one." for n in (5, 4, 3, 2, 1)]
        self.assertEqual(told(*five, shape="list"), ("number_row", [(6 - n, str(n), str(n)) for n in (5, 4, 3, 2, 1)]))
        words = ("First, you scroll.", "It's bad.", "Second, you eat.", "Finally, you cry.")
        self.assertEqual(told(*words, shape="list", title="3 habits that ruin you"),
                         ("number_row", [(1, "1", "First"), (3, "2", "Second"), (4, "3", "Finally")]))
        for title in ("4 habits that ruin you", "My habits"):
            self.assertIsNone(told(*words, shape="list", title=title))
        for ns in ((7, 6, 5, 4, 3, 2, 1), (2, 1), (3, 1, 2), (4, 3, 2), (1, 2, 2)):
            self.assertIsNone(told(*(f"Number {n}: x." for n in ns), shape="list"), ns)
        self.assertIsNone(told(*five))                                  # (only in a list)
        self.assertIsNone(told("Number 3: x.", {"line": "Number 2: x.", "cutaway": "cat"}, "Number 1: x.", shape="list"))
        self.assertIsNone(told("Number 3: x.", {"line": "Number 2: x.", "set": "park"}, {"line": "Number 1: x.", "set": "park"}, shape="list"))
        self.assertIsNone(told("Number 3: x.", {"line": "Come.", "action": "walk_to"}, "Number 2: x.", "Number 1: x.", shape="list"))

    def test_a_scale(self):
        def one(line, *b):
            got = told({"line": line, "visual": bars(*b)})
            return got and got[1][0][1:]
        for line, b, want in (
                ("Cats sleep more than dogs.", ("cats", "dogs", "more"), ("left", "more")),
                ("Cats sleep more than dogs.", ("dogs", "cats", "more"), ("left", "more")),       # (the AI had them turned round)
                ("Tap water is cheaper than soda.", ("water", "soda", "less"), ("right", "cheaper")),
                ("Cats sleep twice as much as people.", ("cats", "people", "more"), ("left", "twice")),
                ("A mouse sleeps half as long as a bat.", ("mouse", "bat", "less"), ("right", "half")),
                ("My cat is as lazy as my boss.", ("cat", "boss", "equal"), ("level", "lazy")),
                ("A kilo of feathers weighs the same as bricks.", ("feathers", "bricks", "equal"), ("level", "same")),
                ("Lions sleep 20 hours, giraffes 2.", ("lions", "giraffes", None, (20, 2)), ("left", "2")),
                ("Coffee is $3 and tea is $5.", ("coffee", "tea", None, (3, 5)), ("right", "5")),
                ("A lion is not twice as big as a tiger.", ("lion", "tiger", "more"), None),
                ("Dogs don't sleep more than cats.", ("dogs", "cats", "more"), None),
                ("Cats are no bigger than dogs.", ("cats", "dogs", "equal"), None),
                ("If dogs were bigger than horses.", ("dogs", "horses", "more"), None),
                ("I thought ducks were smarter than crows.", ("ducks", "crows", "more"), None),
                ("Are cats bigger than dogs?", ("cats", "dogs", "more"), None),
                ("Coffee costs more than ever, tea too.", ("coffee", "tea", "more"), None),
                ("Kids eat less than cats think.", ("kids", "cats", "less"), None),
                ("Unlike dogs, cats sleep all day.", ("dogs", "cats", "less"), None),
                ("Cats weigh 5 kilos, 3 more than rats.", ("cats", "rats", None, (5, 3)), None),
                ("Cats like dogs more than people.", ("cats", "people", "more"), None),            # (it is dogs against people)
                ("My cat likes boxes more than toys.", ("boxes", "toys", "more"), ("left", "more")),
                ("My cat likes boxes more than toys.", ("cat", "toys", "more"), None),
                ("Sharks are 50 million years older than trees.", ("sharks", "trees", "more"), ("left", "older")),
                ("A gold brick is twice as heavy as a lead brick.", ("gold", "lead", "more"), ("left", "twice")),
                ("Cats have more bones than humans have brain cells.", ("cats", "humans", "more"), None),
                ("Cats have twice as few bones as dogs.", ("cats", "dogs", "less"), None),
                ("A mouse is a tenth as heavy as a rat.", ("mouse", "rat", "less"), ("right", "tenth")),
                ("Better late than pregnant.", ("late", "pregnant", "more"), None),
                ("Yeah right, men are smarter than ferns.", ("men", "ferns", "more"), None),
                ("He said cars are better than birthdays.", ("cars", "birthdays", "more"), None),
                ("A cat has 30 teeth and 9 lives.", ("teeth", "lives", None, (30, 9)), None),       # (no two amounts of one thing)
                ("In 1990 a burger cost 2 dollars.", ("1990", "burger", None, (1990, 2)), None)):
            self.assertEqual(one(line, *b), want, line)
        self.assertIsNone(told("Cats sleep more than dogs."))           # no bars, no scale
        got = act.plan([{"line": "Hm."}, {"line": "Cats sleep more than dogs.", "visual": bars("cats", "dogs", "more")},
                        {"line": "Dogs run more than cats.", "visual": bars("dogs", "cats", "more")},
                        {"line": "Tea is older than soda.", "visual": bars("tea", "soda", "more")}], "story", "stage", "x", "cafe")
        self.assertEqual((got["names"], [s[:2] for s in got["states"]]), (["cats", "dogs"], [(1, "left"), (2, "right")]))

    def test_a_gauge(self):
        for line, want in (("80 % of people snore.", ("0.8", "80")), ("About 3 in 10 cats bite.", ("0.3", "3")),
                           ("Twenty-five percent of cars are red.", ("0.25", "Twenty-five")), ("Nine out of ten cats agree.", ("0.9", "Nine")),
                           ("Sales fell to 20 percent.", ("0.2", "20")), ("Prices drop at night.", ("0.1", "drop")),
                           ("Your heart rate spikes.", ("0.9", "spikes")), ("My energy goes up.", ("0.9", "goes")),
                           *((no, None) for no in (
                               "It's about 4,000 years old.", "It costs $5.", "It's not 80 % of people.", "I give 110 percent.", "It is 70% off.",
                               "Sales fell by 20 percent.", "Power is up 15 percent.", "20 percent more cheese.", "I'm 90% sure.",
                               "Rent went from 20% to 60%.", "2 in 1 shampoo.", "3 in 10 minutes.", "You are one in a million.",
                               "Version 2 out of 5 crashed.", "On day 3 out of 30 I quit.", "A drop of 20 percent.", "A 20 percent pay rise.",
                               "It is 80 percent stronger.", "You could save 30 percent.", "Trust falls are how HR flirts.",
                               "People say you use 10% of your brain.", "80% of us eat spiders. That's fake.", "Prices never drop.", "If demand rises, we run.", "Do prices drop?",
                               "Rent doubled in 10 years.", "He dropped the ball.", "My jaw dropped.", "Then she falls asleep.",
                               "My phone drops on the floor.", "The battery fell behind the sofa.", "On a scale from 1 to 10, a soup."))):
            got = told(line)
            self.assertEqual(got and (got[0], got[1][0][1:]), want and ("needle_gauge", want), line)
        self.assertEqual(told("The price is fine.", "Then it drops."), ("needle_gauge", [(2, "0.1", "drops")]))
        self.assertIsNone(told("I held the vase.", "Then it drops."))   # (it: nothing that has a level)
        for before, after in (("Hm.", "Nope. All of it."), ("Hm.", "That's a myth."), ("Here's a myth.", "Hm.")):       # taken back
            self.assertIsNone(told(before, "You use 10% of your brain.", after))
        self.assertIsNone(told("You use 10% of your brain.", title="Brain myths"))
        self.assertEqual(told("80% of people cheat.", "The rest lie about it."), ("needle_gauge", [(1, "0.8", "80")]))
        self.assertEqual(told("One night one in ten cats bites."), ("needle_gauge", [(1, "0.1", "in")]))        # (its first "one" is too early)
        self.assertEqual(told("5% of cats swim.", "Interest drops."), ("needle_gauge", [(1, "0.05", "5")]))     # (it can't go lower)

    def test_a_thermometer(self):
        for line, want in (("It was 38 °C in my kitchen.", ("0.83", "38")), ("Water freezes at 32 degrees Fahrenheit.", ("0.29", "32")),
                           ("It was minus 15 degrees outside.", ("0.1", "15")), ("It hit 100 degrees outside.", ("0.9", "100")),
                           ("The water in the pipe freezes.", ("0.1", "freezes")), ("The room heats up.", ("0.9", "heats")),
                           ("The sand gets boiling hot.", ("0.9", "boiling")), ("At night the temperature drops.", ("0.1", "drops")),
                           *((no, None) for no in (
                               "This is a hot topic.", "I turned it 180 degrees.", "A 90 degree angle.", "Three degrees of separation.",
                               "Two degrees warmer and the ice is gone.", "It was 72 degrees outside.", "He has two degrees from college.",
                               "My computer froze.", "The argument heats up.", "My blood boils.", "It's never 40 degrees Celsius here.",
                               "From 5 to 35 degrees Celsius.", "It is 18 degrees Celsius."))):
            got = told(line)
            self.assertEqual(got and (got[0], got[1][0][1:]), want and ("thermometer", want), line)

    def test_a_globe(self):
        for line, word in (("The Earth spins once a day.", "spins"), ("Bananas travel around the world.", "world"),
                           ("The Earth is spinning.", "spinning"), ("Every country in the world has one.", "world"),
                           *((no, None) for no in ("You mean the world to me.", "Best cat in the world.", "I felt on top of the world.",
                                                   "My whole world stopped.", "The world turns against me.", "What on Earth is that?",
                                                   "I didn't travel around the world.", "It is sent around the world cup.",
                                                   "Some say the Earth spins on a turtle.", "The Earth is a magnet."))):
            got = told(line)
            self.assertEqual(got, word and ("act_globe", [(1, "spin", word)]), line)

    def test_where_there_is_none(self):
        line = "80 % of people snore."
        for staging in ("desk", "face_to_face", "together", None):
            self.assertIsNone(told(line, staging=staging))
        self.assertIsNone(told(line, shape="fakeout"))
        for busy in ({"cutaway": "bed"}, {"texts": ["a", "b"]}, {"hud": [{"kind": "status"}]}, {"show": {"who": "bed"}}, {"speaker": "mom"},
                     {"events": [{"who": "cup", "do": "hold"}]}, {"events": [{"who": "mom", "do": "enter"}]}, {"action": "walk_to"},
                     {"action": "sit"}, {"seat": "sofa"}, {"job": "feeling"}, {"job_mine": True}):
            self.assertIsNone(told({"line": line, **busy}), busy)
        self.assertIsNone(told({"line": "Look.", "events": [{"who": "cup", "do": "hold"}]}, line))      # (still in her hand)
        self.assertIsNone(told({"line": line, "camera": "closeup"}, asked={1}))
        self.assertIsNotNone(told({"line": line, "camera": "wide"}, asked={1}))
        self.assertIsNone(act.plan([{"line": line}], "story", "stage", "x", "cafe"))      # the first line is her face

    def test_every_state_is_one_the_prop_has(self):
        known = {"number_row": {*"12345"}, "balance_scale": set(act.TILT), "act_globe": {"spin"}}
        for prop, states in filter(None, (told(x) for x in ("1 in 100 cats.", "100% of cats.", "Space is minus 270 degrees Celsius.",
                                                             "Lava is 1,100 degrees Celsius.", "The Earth spins."))):
            for _, state, word in states:
                self.assertTrue(state in known.get(prop, ()) or 0 <= float(state) <= 1, state)
                self.assertEqual(len(word.split()), 1)


def staged(script, staging, title="My cat", shape="explainer", picks=None, again=None):
    """Directed as /api/autodirect does; the AI says "comparison" for a "than", else "her". again: what a second time sends."""
    import make_web
    import method
    import visuals

    def ai(url, model, system, user, *a, **k):
        if system == method.JOBS_ASK:
            return {"jobs": ["comparison" if " than " in x else "her" for x in user.splitlines()]}
        if system == visuals.SYSTEM:
            return picks or {}
        raise OSError("no AI in tests")
    b = {"script": script, "set": "auto", "title": title, "template": "method", "shape": shape, "cast": {}, **(again or {})}
    with mock.patch("llm.chat_json", ai), mock.patch.object(method, "last_staging", return_value=""), \
            mock.patch.object(make_web.S, "load_character", return_value={}), mock.patch.object(method, "pick_staging", return_value=staging):
        return make_web.direct_script(b, "reuse", True)[0]


FACTS = "Settle this with me.\nCats sleep more than dogs.\nA cat naps 16 hours a day.\nSomeone has to.\nGood night."
PICKS = {"2": {"kind": "bars", "word": "more", "relation": "more", "bars": [{"label": "cats"}, {"label": "dogs"}]},
         "3": {"kind": "number", "word": "16", "value": 16, "unit": "hours"}}
TOP5 = "Five fast animals.\n" + "\n".join(f"Number {n}: a fast one." for n in (5, 4, 3, 2, 1)) + "\nWho wins?"


def views():
    """blender_build's cameras and frame_all (it only imports inside Blender), with a small stand-in for its Vector."""
    class V(tuple):
        def __new__(cls, v=(0, 0, 0)):
            return super().__new__(cls, v)
        x, y, z = (property(lambda s, k=k: s[k]) for k in range(3))
        length = property(lambda s: math.hypot(*s))
        __add__ = lambda s, o: V(a + b for a, b in zip(s, o))
        __sub__ = lambda s, o: V(a - b for a, b in zip(s, o))
        __neg__ = lambda s: V(-a for a in s)
        dot = lambda s, o: sum(a * b for a, b in zip(s, o))
        lerp = lambda s, o, u: V(a + (b - a) * u for a, b in zip(s, o))
        normalized = lambda s: V(a / s.length for a in s)
    tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
    ns = {"math": math, "Vector": V}
    for n in tree.body:
        if getattr(n, "name", "") == "frame_all" or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CAMS":
            exec(compile(ast.Module([n], []), "blender_build", "exec"), ns)
    return ns["CAMS"], ns["frame_all"], V


class Staged(unittest.TestCase):
    def test_on_stage(self):
        res = staged(FACTS, "stage", picks=PICKS)
        s = res["shots"]
        self.assertEqual(res["cast"]["act_balance_scale"],
                         {"type": "thing", "explainer": True, "demo": True, "act": "balance_scale", "names": ["cats", "dogs"]})
        self.assertEqual((s[1]["act"]["state"], s[1]["act"]["word"], s[1]["show"]), ("left", "more", {"who": "act_balance_scale"}))
        self.assertNotIn("visual", s[1])                      # one big thing a line; its picture waits for the editor's Remove
        self.assertEqual((s[1]["act"]["visual"]["kind"], s[2]["visual"]["kind"]), ("bars", "number"))
        self.assertEqual([k for k, x in enumerate(s) if x.get("act")], [1])
        self.assertEqual([(k, e["do"]) for k, x in enumerate(s) for e in x.get("events") or []], [(1, "appear"), (2, "vanish")])

    def test_directed_again(self):
        first = staged(FACTS, "stage", picks=PICKS)
        acts = [s.get("act") for s in first["shots"]]
        same = {"staging": "stage", "set": first["set"]}
        for sent in ({"act_pics": {FACTS.split("\n")[1]: acts[1]["visual"]}}, {"shots": first["shots"]}):     # the page, a remix
            got = staged(FACTS, "", again={**same, **sent})
            self.assertEqual([s.get("act") for s in got["shots"]], acts)
        self.assertFalse(any(s.get("act") for s in staged(FACTS, "", again=same)["shots"]))

    def test_a_list_on_location(self):
        res = staged(TOP5, "on_location", "Top 5 fastest animals", "list")
        s = res["shots"]
        self.assertEqual(res["cast"]["act_number_row"]["count"], 5)
        self.assertEqual([x["act"]["state"] for x in s if x.get("act")], [*"54321"])
        self.assertTrue(all(x["camera"] in act.CAMS["on_location"] and x["move"] != "follow" for x in s if x.get("act")))
        # calm: one wide view, never from the floor, no orbit (it slid the blocks over each other)
        self.assertEqual({(x["camera"], x["zoom"], x["move"]) for x in s[1:6]}, {("wide", act.NEAR, "glide")})
        self.assertFalse(any(e["do"] == "vanish" for x in s for e in x.get("events") or []))       # (nothing left to say after it)

    def test_the_laundromat_hangs_shirts(self):
        for set_id, look, stock in (("r_laundromat", {"row": "shirt_row"}, "shirt_row"), ("r_kitchen", {}, "number_row")):
            res = staged(TOP5, "on_location", "Top 5 fastest animals", "list", again={"set": set_id})
            info = res["cast"]["act_number_row"]
            self.assertEqual({k: v for k, v in info.items() if k == "row"}, look)
            d = act.def_for("number_row", res["shots"], info)
            self.assertEqual((d["stock"], d["variant"]), (stock, "5"))
            self.assertEqual([m["part"] for m in d["moves"]], [f"{w}{n}" for n in "54321" for w in ("item", "glow")])

    def test_the_shirts_are_always_filmed_wide(self):     # (from low down the last sleeve is cut off)
        s = staged(TOP5, "stage", "Top 5 fastest animals", "list", again={"set": "r_laundromat"})["shots"]
        self.assertEqual({x["camera"] for x in s if x.get("act")}, {"wide"})

    def test_the_shirts_go_with_their_last_line(self):    # (a view of her alone cut the third one off)
        for set_id, want in (("r_laundromat", (1, 0.01)), ("r_kitchen", (2, None))):
            s = staged(TOP5 + "\nI know.\nI heard.\nBye now.", "on_location", "Top 5 fastest animals", "list", again={"set": set_id})["shots"]
            last = max(k for k, x in enumerate(s) if x.get("act"))
            self.assertEqual([(k - last, e.get("duration")) for k, x in enumerate(s) for e in x.get("events") or [] if e["do"] == "vanish"], [want], set_id)

    def test_it_goes_two_lines_later(self):
        res = staged("Hm.\n80% of people snore.\nI know.\nI heard.\nBye now.", "stage")
        self.assertEqual([(k, e["do"]) for k, x in enumerate(res["shots"]) for e in x.get("events") or []], [(1, "appear"), (3, "vanish")])

    def test_it_goes_before_another_amount(self):         # the needle stood on 71 while she said 3
        for line, gone in (("[medium] Only about 3 percent is fresh.", 2), ("[medium] Did half of them know?", 2), ("[medium] Yes, 71 percent.", 3),
                           ("[medium] That is a lot.", 3)):
            s = staged(f"Hm.\n71 percent of Earth is water.\n{line}\nI know.\nBye now.", "stage")["shots"]
            self.assertEqual([(k, e.get("duration")) for k, x in enumerate(s) for e in x.get("events") or [] if e["do"] == "vanish"],
                             [(gone, 0.01 if gone == 2 else None)], line)
        # between two states too: the second one doesn't bring it through the line in the middle
        self.assertEqual(told("80% of cats snore.", {"line": "Only 20% of dogs?"}, "30% of birds sing."), ("needle_gauge", [(1, "0.8", "80")]))
        self.assertEqual(told("85% of cats snore.", "100% of dogs do."), ("needle_gauge", [(1, "0.85", "85"), (2, "1.0", "100")]))
        self.assertEqual(told("3% of cats snore.", "14% of dogs do."), ("needle_gauge", [(1, "0.03", "3"), (2, "0.14", "14")]))
        for prop, state, line, other in (
                ("thermometer", "0.9", "It is 5 degrees Celsius outside.", True), ("thermometer", "0.9", "Is it 72 degrees outside?", True),
                ("thermometer", "0.9", "The lake freezes.", True), ("thermometer", "0.9", "The oven heats up.", False), ("thermometer", "0.9", "I sweat.", False),
                ("balance_scale", "left", "It is even heavier than me.", True), ("balance_scale", "left", "They weigh the same.", True),
                ("balance_scale", "level", "They weigh the same.", False), ("balance_scale", "left", "I need a bigger cat.", False),
                ("needle_gauge", "0.8", "Then prices drop.", True), ("needle_gauge", "0.8", "8 out of 10, really.", False), ("needle_gauge", "0.8", "3 in 10 don't.", True),
                ("needle_gauge", "0.33", "A third of them.", False), ("needle_gauge", "0.71", "Only a quarter of it is clean.", True),
                ("needle_gauge", "0.8", "One fifth of us do.", True), ("needle_gauge", "0.67", "Two thirds of them.", False), ("needle_gauge", "0.71", "Half my street, then.", True), ("needle_gauge", "0.71", "Only a quarter is clean.", True),
                ("needle_gauge", "0.8", "Third, the cat.", False),
                ("number_row", "3", "Only 2 of them matter.", False), ("act_globe", "spin", "80% of it is water.", False)):
            self.assertEqual(act.says_other(prop, state, line), other, (prop, line))

    def test_nowhere_else(self):
        for staging, shape, again in (("desk", "explainer", {}), ("face_to_face", "story", {}), ("stage", "fakeout", {}),
                                      ("on_location", "story", {"case_file": {"kind": "mystery"}})):
            res = staged("Hm.\n80% of people hear it.\nThey say it knocks.\nThen it was quiet...", staging, "The knock", shape, again=again)
            self.assertFalse(any(s.get("act") for s in res["shots"]) or "act_needle_gauge" in res["cast"], (staging, shape))
        self.assertEqual(res["case_file"]["kind"], "mystery")

    def test_your_own_camera(self):
        res = staged("Hm.\n[closeup] 80% of people snore.\nI know.", "stage")
        self.assertEqual((res["shots"][1]["camera"], res["shots"][1].get("act")), ("closeup", None))

    def test_the_things_limit_keeps_it(self):
        import direct_story
        res = staged(FACTS, "stage", picks=PICKS)
        direct_story.limit_things(res["shots"], res["cast"], "My cat", cap=0)
        self.assertIn("act_balance_scale", res["cast"])

    def test_beside_her_towards_the_middle(self):
        import catalog
        import method
        sets = dict.fromkeys("xy", {"marks": {"center": [0, 0], "right": [3, -0.5]}})
        for shots, start, want in (([{}, {}], "center", [1.4, .4]), ([{}, {}], "right", [1.6, -.1]),
                                   ([{"action": "walk_to", "to": "right"}, {}], "center", [1.6, -.1]),
                                   ([{}, {"set": "y", "start": "right"}], "center", [1.6, -.1])):
            shots, cast = [dict(s, line="a", camera="side") for s in shots], {}
            with mock.patch.object(catalog, "all_sets", return_value=sets):
                act.put_on(shots, cast, {"prop": "needle_gauge", "states": [(1, "0.8", "a")]}, "stage", "x", start)
            self.assertEqual(shots[1]["events"], [{"who": "act_needle_gauge", "do": "appear", "to": want}])
        self.assertLessEqual({c for v in act.CAMS.values() for c in v}, set(catalog.CAMERAS))
        self.assertFalse({c for v in act.CAMS.values() for c in v} & {*method.CLOSE_CAMS, *act.SIDEWAYS})

    def test_never_between_the_lens_and_her(self):       # Review Focus 2: every part, both sides of her, a drift or an orbit
        cams, frame_all, V = views()
        for name in {c for v in act.CAMS.values() for c in v}:
            for side in (1, -1):
                for (sid, v, d), turn in itertools.product(each(), (-.3, 0, .3)):
                        shirts = sid == "shirt_row"
                        at, size = V((side * act.aside("number_row" if shirts else sid, v, shirts), act.BESIDE[1], 0)), act.scale(d)
                        off, _, lens = cams[name]
                        mid, o = frame_all(V(x * (act.NEAR if name == "wide" else 1) for x in (side * off[0], *off[1:])), lens, [V(), at])
                        c, s = math.cos(turn), math.sin(turn)
                        lens_at = mid + V((o.x * c - o.y * s, o.x * s + o.y * c, 0))
                        for p in d["parts"]:
                            if sid == "shirt_row" and p["rot"][1] == 90:
                                continue                      # (the rail lies slantwise: its posts are the ends of it)
                            q = at + V((size * (side * p["pos"][0] if sid in ("number_row", "shirt_row") else p["pos"][0]), size * p["pos"][1], 0))
                            u = max(0, min(1, (q - lens_at).dot(V() - lens_at) / lens_at.length ** 2))
                            away = (lens_at + V(-x * u for x in lens_at) - q).length - size * max(p["size"][0], p["size"][1]) / 2
                            self.assertGreater(away, .3, (name, side, turn, sid, v, p["shape"], p["pos"], p["size"]))


class Pointed(unittest.TestCase):
    """She turns and points to the prop on its lines (the first real videos: her arm went the other way)."""
    def test_her_arm_and_body_go_to_it(self):
        from test_pigeon_1216 import Vec, blender_cast
        cast = blender_cast()
        want = {"clamp", "smooth", "lerp", "lerp_angle", "a_point", "SHOULDER_Z", "build_track", "fix_faces", "line_hands", "point_target", "resolve_pos",
                "yaw_for", "_pieces", "PROP_TURN", "TALK_TURN", "speaker_of", "PRIMARY"}
        tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
        body = [n for n in tree.body if getattr(n, "name", None) in want
                or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in want]
        still = lambda *a: None      # noqa: E731
        # (9: a mirrored place turned her mark round; 0: a counter stands where it was asked, so it goes to her other side)
        for spot, x, anim in itertools.product((1.4, -1.4, 9, 0), (0.0, 5.0), ("point", "shrug")):
            start, side = Vec((x, 0, 0)), (-1 if x > .3 else 1) if spot == 9 else 1 if spot > 0 else -1
            obst, spot = [(x + 1.6, 0.6, 1.0)] if spot == 0 else [], spot or 1.4
            on = shot("0.7", "70", action=anim, duration=1, show={"who": "act_x"},
                      events=[{"who": "act_x", "do": "appear", "to": [x + spot, 0.4]}])
            ns = {"math": math, "Vector": Vec, "env": lambda *a: 1.0, "vary": lambda s: (.2 if side > 0 else .8,) * 5, "SHOTS": [on, shot(duration=1)], "BOARD": None,
                  "EP": {"set": "x", "cast": {"act_x": {"def": {"height": 1.1}, "demo": True}}}, "FPS": 24, "MOVE_ANIMS": set(), "OBST": obst, "MARKS": {},
                  "ANIMS": {"point": 0, "shrug": 0, "idle": 0}, "ANIM_EXPR": {}, "SEATS": {}, "SPEAKER_POS": {}, "WALK_OFF": {}, "BUILTIN_THINGS": {},
                  "shot_info": [], "entrance": still, "carry_on": still}
            exec(compile(ast.Module(body, []), "blender_build", "exec"), ns)
            with mock.patch.dict(sys.modules, {"blender_cast": cast}):
                segs = ns["build_track"]("main", start)
            ns["fix_faces"](segs)
            got, after = segs
            if anim == "point":
                p = dict.fromkeys(("yaw", "turn", "twist", "lean", "shift", "nod", "tilt", "sway"), 0.0) | {"loc": start}
                ns["a_point"](p, 0.0, 2.0, got)
                yaw, near, far = p["yaw"], *(("raiseL", "raiseR") if side > 0 else ("raiseR", "raiseL"))
                self.assertGreater(p[near], p[far] + .3, (spot, x))
            else:
                yaw, p = got["y1"], {}
                ns["line_hands"](p, got)
                self.assertEqual(p["gesture_side"], "L" if side > 0 else "R", (spot, x))
            self.assertTrue(.3 < yaw * side < 1, (spot, x, anim, yaw))       # towards it (> 0 = her left), still open to the camera
            self.assertAlmostEqual(after["y1"], 0)                           # and back on the next line

    def test_a_co_star_in_its_way(self):                 # it goes to her other side, and she points there, not at the co-star
        from test_pigeon_1216 import Vec, blender_cast
        cast = blender_cast()
        tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
        node = next(n for n in tree.body if isinstance(n, ast.If) and "mates" in ast.unparse(n))
        her, asked = Vec((0, 0, 0)), Vec((1.4, .4, 0))
        on = shot("0.7", "70", show={"who": "act_x"}, events=[{"who": "act_x", "do": "appear", "to": [1.4, .4]}])
        seg = {"shot": 0, "p0": her, "p1": her, "_prop": asked, "_at_xy": asked}
        mate = {"shot": 0, "p0": Vec((1.3, .4, 0)), "p1": Vec((1.3, .4, 0))}
        ns = {"TRACKS": {"main": {"segs": [seg]}, "pip": {"segs": [mate, {**mate, "_away": True, "p0": Vec((0, -300, -60))}]}}, "PRIMARY": "main",
              "SHOTS": [on], "OBST": [], "BOARD": None, "EP": {"cast": {"act_x": {}}}}
        with mock.patch.dict(sys.modules, {"blender_cast": cast}):
            exec(compile(ast.Module([node], []), "blender_build", "exec"), ns)
        self.assertLess(seg["_prop"].x, -1)
        self.assertIs(seg["_at_xy"], seg["_prop"])
        cast.B = SimpleNamespace(TOTAL=48, FPS=24, char_loc=[her] * 49, OBST=[], BOARD=None, TRACKS=ns["TRACKS"], PRIMARY="main")
        with mock.patch.object(cast, "_people", lambda *a: [her, mate["p0"]]):
            self.assertEqual(cast.demo_spot("act_x", on["events"][0], 1, 48, cast.ACT_R, True), seg["_prop"])


class Checked(unittest.TestCase):
    def test_the_big_words_keep_off_it(self):
        import run_episode
        import sentence_text
        shot = {"line": "Cats sleep more than dogs.", "talk": 2, "lead": 0, "camera": "wide"}
        tm = {"fps": 30, "total_frames": 90, "shots": [{"f0": 1, "n": 90, "face": {}, "act_box": [.5, .4, .9, .7]}]}
        self.assertEqual(run_episode.text_boxes({}, [shot], tm), [(0, 3, .5, .4, .4, .9, .7)])
        self.assertIn("act_box", run_episode.measured(tm["shots"][0]))
        big = lambda s: any(w["role"] in ("big", "stamp") for w in sentence_text.plan([s], tm, (216, 384), "Arial Black", set(), 0))   # noqa: E731
        self.assertEqual((big(shot), big({**shot, "act": {}})), (True, True))      # (an empty act is none)
        self.assertFalse(big({**shot, "act": {"state": "left", "word": "more"}}))

    def test_a_word_that_never_came(self):
        import review
        for fired, n in (([None, {"act": True}, {}], 0), ([{"act": True}, {"act": False}], 1)):
            out = []
            review.act_issues({"shots": fired}, out)
            self.assertEqual([(i["level"], i["shots"]) for i in out], [("info", [2])] * n)


if __name__ == "__main__":
    unittest.main()
