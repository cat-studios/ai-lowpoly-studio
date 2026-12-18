"""Pictures on cue on a place's own board or screen.  python -m unittest discover tests"""
import contextlib
import copy
import io
import json
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import blender_visuals as BV  # noqa: E402
import catalog  # noqa: E402
import review  # noqa: E402
import run_episode as R  # noqa: E402
import set_bases as SB  # noqa: E402
import visuals  # noqa: E402

PLACES = {"r_classroom": "chalk", "r_office": "marker", "r_lab": "marker", "r_cinema": "screen", "r_theatre_stage": "screen"}
END = {"kind": "words", "text": "the end", "word": "end", "where": "auto"}


def place(sid, variant=0):
    ep = {"set": sid, "title": "", "set_variant": variant}
    with contextlib.redirect_stdout(io.StringIO()):
        R.embed_set(ep)
    return ep.get("set_recipe")


def say(*cameras, n=1, visual=None, **more):
    """One sentence in beats, a camera each; the visual sits on the first."""
    out = [{"line": "this is the end" if k == len(cameras) - 1 else "well now", "camera": c, "beat_group": n, "action": "idle",
            "lead": 0.0, "talk": 1.2, "duration": 1.5, **more} for k, c in enumerate(cameras)]
    if visual:
        out[0]["visual"] = dict(visual)
    return out


def made(*shots, **more):
    """The resolved episode after make_visuals."""
    ep = {"title": "", "set": "r_classroom", "set_variant": 0, "start": "center", "shots": copy.deepcopy(sum(shots, [])), **more}
    with contextlib.redirect_stdout(io.StringIO()):
        R.embed_set(ep)
        R.make_visuals(ep, log=lambda m: None)
    return ep


class Surface(unittest.TestCase):
    def test_every_place_and_variant(self):
        for sid, style in PLACES.items():
            for n in range(4):
                with self.subTest(sid, variant=n):
                    rec = place(sid, n)
                    s = visuals.surface_of(rec)
                    kind, parts = s["hide"]
                    pr = next(p for p in rec["props"] if p["kind"] == kind)
                    self.assertEqual((s["style"], s["rot"]), (style, pr["rot"]))
                    self.assertEqual(s["pos"][0], pr["pos"][0])
                    self.assertLess(s["pos"][1], pr["pos"][1])                             # in front of it
                    self.assertEqual(len(parts), {"r_cinema": 0, "r_theatre_stage": 5}.get(sid, 3))
                    size = [round(v, 2) for v in (s["w"], s["h"], s["pos"][2])]
                    self.assertEqual(size, {"r_cinema": [2.6, 3.02, 1.64], "r_theatre_stage": [3.7, 2.4, 3.2]}.get(sid, [2.2, 1.1, 2.9]))
                    json.dumps(s)

    def test_none(self):
        for rec in (None, {}, place("cafe"), place("park"), place("r_bakery"), place("r_living_room")):
            self.assertIsNone(visuals.surface_of(rec))
        rec = place("r_living_room")
        rec["surround"]["props"].append({"kind": "st_whiteboard_stand", "pos": [0, 3], "rot": 0, "z": 0, "scale": 1})
        self.assertIsNone(visuals.surface_of(rec))                                         # never the other walls' things

    def test_a_menu_board_is_no_blackboard(self):
        for base, style in (("shop", None), ("classroom", "chalk")):
            rec = SB.create("", base_id=base, seed=1, log=lambda m: None)
            rec["props"] = [p for p in rec["props"] if not p["kind"].startswith("base_")]
            parts, h = SB.w_board({}, None)
            SB._piece(rec, "base_board_l", parts, (-1.4, 3.94), h)
            self.assertEqual((visuals.surface_of(rec) or {}).get("style"), style)

    def test_a_stand_turned_to_the_wall_isnt_used(self):
        import stock_props as SP
        rec = {"props": [{"kind": "st_whiteboard_stand", "pos": [1, 2], "rot": 0.5, "z": 0, "scale": 2}],
               "custom_props": {"st_whiteboard_stand": SP.stock_def("whiteboard_stand", "whiteboard_stand", "")}}
        s = visuals.surface_of(rec)
        self.assertEqual((s["style"], s["hide"][1], round(s["w"], 2)), ("marker", [2, 3, 4], 3.44))       # (the tray stays)
        rec["props"][0]["rot"] = 1.6
        self.assertIsNone(visuals.surface_of(rec))


class Where(unittest.TestCase):
    def put(self, sid="r_classroom", where="auto", cameras=("waist",), **more):
        return made(say(*cameras, visual={**END, "where": where}, **more), set=sid)["shots"]

    def test_auto_surface_float(self):
        for sid, where, want in (("r_classroom", "auto", "surface"), ("r_classroom", "surface", "surface"), ("r_classroom", "float", "float"),
                                 ("r_kitchen", "auto", "float"), ("r_kitchen", "surface", "float"), ("park", "surface", "float")):
            with self.subTest(sid=sid, where=where):
                s = self.put(sid, where)[0]
                self.assertEqual(s["visual_on"]["place"], want)
                self.assertEqual("surface" in s["visual_on"], want == "surface")
                self.assertEqual((s["camera"], s["action"]), ("screen", "point") if want == "surface" else ("waist", "idle"))

    def test_nobody_would_see_the_board(self):
        for more in ({"cameras": ("side",)}, {"cameras": ("pov",)}, {"both": True}, {"action": "walk_to", "to": "left"}, {"seat": "chair"},
                     {"stroll": True}, {"action": "trip"}, {"actions": [{"anim": "sit"}]}, {"hug": "Tom"}):
            with self.subTest(more):
                s = self.put(**more)[0]
                self.assertEqual((s["visual_on"]["place"], s["camera"]), ("float", more.get("cameras", ("waist",))[0]))

    def test_cameras_and_pointing(self):
        shots = self.put(cameras=("waist", "low", "closeup", "medium"))                         # (low: before the word)
        self.assertEqual([s["camera"] for s in shots], ["screen", "low", "screen", "screen"])
        self.assertEqual([s["action"] for s in shots], ["idle", "idle", "idle", "point"])       # where the word is
        s = shots[-1]
        self.assertEqual(s["at"], s["visual_on"]["surface"]["pos"])
        self.assertEqual(s["move"], "static")
        self.assertEqual(self.put(action="wave")[0]["action"], "wave")
        self.assertNotIn("screen", catalog.CAMERAS)

    def test_the_board_counts_from_the_word_on(self):
        for cam in ("side", "low", "dramatic"):
            shots = self.put(cameras=("waist", cam))
            self.assertEqual([s["camera"] for s in shots], ["waist", cam])
            self.assertEqual(shots[1]["visual_on"]["place"], "float")
        self.assertEqual([s["camera"] for s in self.put(cameras=("low", "waist"))], ["low", "screen"])

    def test_no_beat_turns_away_from_the_board(self):
        """Once it has come it's seen to the end of the sentence: on the board only when every beat from then on shows that."""
        def where(*cameras, more={}, **last):
            beats = say(*cameras, visual={**END, "word": "now"})
            beats[-1].update(last)
            beats[0].update(more)
            return {s["visual_on"]["place"] for s in made(beats)["shots"] if s.get("visual_on")}
        for cam in ("dramatic", "low", "side"):
            self.assertEqual(where("waist", cam), {"float"}, cam)
            self.assertEqual(where("waist", cam, "waist"), {"float"}, cam)
            self.assertEqual(where("waist", cam, cutaway="a wave"), {"surface"})                 # she isn't in that one at all
            self.assertEqual(where("waist", cam, events=[{"who": "wave", "do": "appear", "cutaway": True}]), {"surface"})
        self.assertEqual(where("waist", "waist", action="sit"), {"float"})
        self.assertEqual(where("waist", "closeup"), {"surface"})

    def test_the_beat_the_picture_is_pulled_back_into(self):
        """The sentence's last word: it comes up to MIN_SHOWN before the end, in the beat before. That one must show the board too."""
        for cam, want in (("low", "float"), ("waist", "surface")):
            beats = say(cam, "waist", visual=END)
            beats[1]["duration"] = 0.8
            shots = made(beats)["shots"]
            self.assertEqual([s["visual_on"]["place"] for s in shots], [want] * 2)

    def test_she_faces_the_viewer(self):
        self.assertNotIn("talk_to", self.put(talk_to="Harry")[0])
        self.assertEqual(self.put("r_kitchen", talk_to="Harry")[0]["talk_to"], "Harry")

    def test_every_second_one_from_the_side(self):
        shots = made(*[say("waist", "waist", n=n, visual=END) for n in range(3)], say("low", n=4), say("waist", n=5, visual=END))["shots"]
        self.assertEqual([bool(s.get("aside")) for s in shots], [False, False, True, True, False, False, False, False])

    def test_a_low_one_is_pointed_at_below(self):
        s = self.put("r_cinema")[0]
        self.assertLess(s["at"][2], 0.13)

    def test_a_guests_line_doesnt_make_her_point(self):
        s = self.put(speaker="Tom")[0]
        self.assertEqual((s["camera"], s["action"]), ("screen", "idle"))

    def test_a_close_up_after_two(self):
        cams = lambda *lines: [s["camera"] for s in made(*lines)["shots"]]                  # noqa: E731
        on, off = lambda n, c="waist": say(c, n=n, visual=END), lambda n, c="medium": say(c, n=n)
        self.assertEqual(cams(on(1), on(2), off(3), off(4)), ["screen", "screen", "closeup", "medium"])
        self.assertEqual(cams(on(1), off(2), on(3), off(4)), ["screen", "medium", "screen", "medium"])
        self.assertEqual(cams(on(1), on(2), on(3), off(4)), ["screen"] * 3 + ["closeup"])
        self.assertEqual(cams(on(1), on(2), off(3, "low")), ["screen", "screen", "low"])
        self.assertEqual(cams(on(1), on(2), say("waist", n=3, action="wave")), ["screen", "screen", "waist"])

    def test_no_close_up_when_there_is_something_to_see(self):
        third = lambda *after, **more: [s["camera"] for s in made(say("waist", n=1, visual=END), say("waist", n=2, visual=END),    # noqa: E731
                                                                  say("medium", "medium", n=3, **more), *after)["shots"]][2:]
        self.assertEqual(third(), ["closeup"] * 2)
        for more in ({"show": {"who": "globe"}}, {"events": [{"who": "globe", "do": "appear"}]}, {"hud": [{"kind": "label", "text": "X"}]},
                     {"touch": "poke"}, {"fire": "window"}, {"big": "quake"}):
            self.assertEqual(third(**more), ["medium"] * 2, more)
        beats = say("medium", "medium", n=3)
        beats[1]["events"] = [{"who": "globe", "do": "appear"}]                              # in one beat: the whole sentence
        held = say("waist", n=1, visual=END)
        held[0]["events"] = [{"who": "mug", "do": "hold"}]
        cams = lambda *lines: [s["camera"] for s in made(*lines)["shots"]]                  # noqa: E731
        on2 = say("waist", n=2, visual=END)
        self.assertEqual(cams(say("waist", n=1, visual=END), on2, beats)[2:], ["medium"] * 2)
        self.assertEqual(cams(held, on2, say("medium", n=3))[2:], ["medium"])               # still in her hand
        on2[0]["events"] = [{"who": "mug", "do": "vanish"}]
        self.assertEqual(cams(held, on2, say("medium", n=3))[2:], ["closeup"])

    def test_drawn_in_the_shape_and_style_of_the_place(self):
        pic = {"kind": "picture", "subject": "an end", "word": "end", "where": "auto"}
        for sid, style in {**PLACES, "r_kitchen": "float"}.items():
            with mock.patch.object(visuals, "draw", return_value="assets/visuals/x.png") as draw:
                on = made(say("waist", visual=pic), set=sid)["shots"][0]["visual_on"]
            shape, got = draw.call_args[0][2:4]
            self.assertEqual(got, style)
            if style != "float":
                self.assertEqual(shape, (on["surface"]["w"], on["surface"]["h"]))

    def test_a_place_that_cant_be_looked_at_floats(self):
        with mock.patch.object(visuals, "surface_of", side_effect=KeyError("props")):
            self.assertEqual(self.put()[0]["visual_on"]["place"], "float")


class Stand(unittest.TestCase):
    def test_one_place(self):
        for sid, style in PLACES.items():
            for n in range(4):
                with self.subTest(sid, variant=n):
                    ep = made(say("waist", visual=END), set=sid, set_variant=n)
                    self.assertEqual(ep["start"], "visual")
                    s = ep["shots"][0]["visual_on"]["surface"]
                    x, y = ep["set_recipe"]["marks"]["visual"]
                    side = abs(x - s["pos"][0])
                    if sid == "r_cinema":                                                    # beside a low one, seen from the camera
                        u, d = x - s["pos"][0], s["pos"][1] - y
                        v = BV.view(s["w"], s["pos"][2] - s["h"] / 2, s["pos"][2] + s["h"] / 2, (u, d, 1.9, 0.85),
                                    blocks=BV.things(ep["set_recipe"], s))
                        self.assertGreater(abs(v["u"] + (u - v["u"]) * v["n"] / (v["n"] - d)), s["w"] / 2)
                    else:
                        self.assertTrue(0.1 < side <= s["w"] / 2, side)                      # under a high one, beside its middle
                    for u0, u1, n0, n1, z0, z1 in BV.things(ep["set_recipe"], s):
                        if z0 < 1.5 and z1 > 0.08:
                            u, d = x - s["pos"][0], s["pos"][1] - y                          # (all four hang straight)
                            self.assertGreater(math.hypot(max(u0 - u, u - u1, 0), max(n0 - d, d - n1, 0)), 0.25)
                    kind, drawn = s["hide"]
                    self.assertEqual(len(ep["set_recipe"]["custom_props"][kind]["parts"]), 2 if drawn else 3)     # wiped

    def test_the_theatre_has_room(self):
        for n in range(4):
            r = place("r_theatre_stage", n)
            s = visuals.surface_of(r)
            her = BV.stand(r, s)
            v = BV.view(s["w"], 2.0, 4.4, (*BV.local(s, *her), 1.9, 0.85), blocks=BV.things(r, s))
            self.assertGreater(s["w"] * v["lens"] / (v["n"] * 36 * BV.FRAME), 0.8)          # the screen fills the picture's width
            blocks = [b for b in BV.things(r, s) if b[4] < 1.5 and b[5] > 0.08]
            for off in (-1.2, 0, 1.2):                                                       # two guests beside her
                u, d = BV.local(s, her[0] + off, her[1])
                for a, b, near, far, _, _ in blocks:
                    self.assertGreater(math.hypot(max(a - u, u - b, 0), max(near - d, d - far, 0)), 0.5, (n, off))
            lens = v["n"]
            self.assertFalse([b for b in blocks if b[2] < lens + 1 and b[0] < 0.6 and b[1] > -0.6])        # a free aisle

    def test_a_directed_video_starts_there_too(self):
        self.assertEqual(made(say("waist", visual=END), start="front")["start"], "visual")
        ep = made(say("waist", n=1, visual=END), say("waist", n=2, set="r_office", visual=END), start="front")
        self.assertEqual([x["start"] for x in self.subs(ep)], ["visual", "visual"])

    def test_several_places_survive_an_odd_one(self):
        ep = made(say("waist", n=1), say("waist", n=2, set="r_office", visual=END))
        with mock.patch.object(BV, "stand", side_effect=KeyError("x")):
            self.assertEqual([x["start"] for x in self.subs(ep)], ["center", "center"])

    def test_built_in_furniture_is_high(self):
        rec = place("r_office")
        rec["props"].append({"kind": "plant", "pos": [0, 0], "rot": 0})
        self.assertEqual(BV.things(rec, visuals.surface_of(rec))[-1][5], 2.0)

    def test_guests_stay_out_of_a_low_screen(self):
        low, high = (visuals.surface_of(place(sid)) for sid in ("r_cinema", "r_classroom"))
        for x, y, want in ((0, 1, True), (1.5, 2, True), (1.8, 2.4, False), (0, 4.5, False)):
            self.assertEqual(BV.in_front(low, x, y, 0.3, (-0.55, 0.8)), want, (x, y))
        self.assertFalse(BV.in_front(None, 0, 1, 0.3, (0.7, 1.4)))
        for side in (1, -1):                                          # under a board: not behind her arm, nor behind her
            her = (0.4 + 0.3 * side, 1.4)
            for off, y, want in ((-0.9, 1.6, True), (0.1, 2.6, True), (-1.5, 1.6, False), (1.1, 1.6, False), (-2.6, 2.4, False)):
                self.assertEqual(BV.in_front(high, her[0] + off * side, y, 0.3, her), want, (side, off, y))

    def test_keeps_her_start(self):
        for more, line in (({"start": "left"}, {}), ({}, {"action": "walk_to", "to": "left"}), ({}, {"actions": [{"anim": "run_to", "to": "left"}]}),
                           ({}, {"stroll": True})):
            ep = made(say("waist", visual=END), say("waist", n=2, **line), **more)
            self.assertEqual((ep["start"], "visual" in ep["set_recipe"]["marks"]), (more.get("start", "center"), False))
        with mock.patch.object(BV, "things", return_value=[(-9, 9, 0, 9, 0, 1)]):            # furniture everywhere
            self.assertEqual(made(say("waist", visual=END))["start"], "center")

    def test_without_a_visual_nothing_changes(self):
        for visual in (None, {**END, "where": "float"}):
            ep = made(say("waist", visual=visual))
            self.assertEqual((ep["start"], ep["set_recipe"]), ("center", place("r_classroom")))

    def subs(self, ep):
        segs = R.segments(ep)
        with contextlib.redirect_stdout(io.StringIO()):
            return [R.segment_episode(ep, sid, idxs, n == 0) for n, (sid, idxs) in enumerate(segs)]

    def test_several_places(self):
        lines = [say("waist", n=1), say("waist", n=2, visual=END, set="r_classroom"), say("waist", n=3, set="r_office", visual=END),
                 say("waist", n=4, set="r_classroom"), say("waist", n=5, set="r_lab", start="left", visual=END)]
        ep = made(*lines, set="park")
        park, room, office, again, lab = self.subs(ep)
        self.assertEqual([x["start"] for x in (park, room, office, again, lab)], ["center", "visual", "visual", "center", "left"])
        self.assertIn("visual", office["set_recipe"]["marks"])
        for x in (room, again):                                       # wiped in every scene of that place
            self.assertEqual(len(x["set_recipe"]["custom_props"]["base_board_r4"]["parts"]), 2)
        for x in (room, office, lab):
            s = next(sh["visual_on"]["surface"] for sh in x["shots"] if sh.get("visual_on"))
            self.assertEqual(s["pos"][0], visuals.surface_of(x["set_recipe"])["pos"][0])

    def test_the_first_place_with_a_bookend(self):
        ep = made([{"line": "", "set": "home", "bookend": True, "start": "center", "camera": "wide", "duration": 1.3}],
                  say("waist", visual=END, set="r_classroom", start=None))
        home, room = self.subs(ep)
        self.assertEqual((home["start"], room["start"]), ("center", "visual"))

    def test_the_place_is_the_renders_own(self):
        """A translated title picks another variant - for several scenes, not for the one set that's embedded already."""
        for shots, multi in ((say("waist", visual=END), False), (say("waist", n=1, set="park") + say("waist", n=2, visual=END), True)):
            title = next(t for t in "abcdefgh" if R.slug(t) and __import__("ready_sets").variant_of(t, "r_classroom") in (1, 3))
            other = next(t for t in "abcdefgh" if __import__("ready_sets").variant_of(t, "r_classroom") in (0, 2))
            ep = {"title": title, "set": "r_classroom", "start": "center", "shots": copy.deepcopy(shots)}
            with contextlib.redirect_stdout(io.StringIO()):
                R.embed_set(ep)
                ep["title"] = other
                R.make_visuals(ep, log=lambda m: None)
            x = ep["shots"][-1]["visual_on"]["surface"]["pos"][0]
            self.assertEqual(x, 0.4 if multi else -0.4)


class View(unittest.TestCase):
    def check(self, w, low, high, her, heads=(), blocks=()):
        v = BV.view(w, low, high, her, heads, blocks)
        at = lambda u, n, z: (0.5 + v["side"] + (u - v["u"]) / ((v["n"] - n) * 36 / v["lens"] * 9 / 16),                # noqa: E731
                              0.5 + v["shift"] - (z - v["z"]) / ((v["n"] - n) * 36 / v["lens"]))
        u, n, top, hip = her
        for p in (at(-w / 2, 0, high), at(w / 2, 0, low), at(u, n, top), at(u, n, hip)):
            self.assertTrue(0.02 <= p[0] <= 0.98 and 0.03 <= p[1] <= 0.97, p)
        return v, at

    def test_all_of_it_and_her(self):
        for w, low, high, u, n in ((2.2, 2.35, 3.45, 0.4, 2.0), (2.2, 2.35, 3.45, -0.4, 4.0), (2.2, 2.35, 3.45, 2.6, 4.4),
                                   (2.6, 0.97, 3.18, -1.6, 1.5), (2.6, 0.97, 3.18, 0.0, 3.7), (3.7, 1.5, 4.0, 0.6, 1.5)):
            with self.subTest(w=w, u=u, n=n):
                v, at = self.check(w, low, high, (u, n, 1.9, 0.85))
                self.assertGreater(v["n"], n + 1)
                if not (low < 1 and u == 0):                                                 # her head off the picture
                    (hx, top), right = at(u, n, 1.9), at(w / 2, 0, low)
                    self.assertTrue(top > right[1] - 0.01 or abs(u) > w / 2, (top, right))

    def test_no_empty_floor(self):
        v, at = self.check(2.6, 0.13, 3.15, (-0.55, 2.9, 1.9, 0.85))
        self.assertGreater(max(at(-0.55, 2.9, 0.47)[1] - 0.9, at(0, 0, 0.13)[1] - 0.58), 0)           # (the captions stay under it)
        self.assertLess(at(0, 0, 0.13)[1], 0.65)

    def test_another_framing(self):
        for w, low, high, u, n in ((2.2, 2.35, 3.45, 0.3, 2.5), (2.6, 0.13, 3.15, -0.55, 2.9)):
            her = (u, n, 1.9, 0.85)
            a = BV.view(w, low, high, her)
            b = BV.view(w, low, high, her, other=a["u"])
            self.assertGreaterEqual(abs(a["u"] - b["u"]), 0.5)
            self.assertGreater(b["score"], a["score"] - 0.6)

    def test_nobody_cut_off_at_the_edge(self):
        r = place("r_cinema")                                  # guests speak in front of the screen, she stands nearer the lens
        s = visuals.surface_of(r)
        low, (u, n) = s["pos"][2] - s["h"] / 2, BV.local(s, -0.55, 0.782)
        for y, tall in ((1.5, 1.9), (2.0, 1.7)):
            v = BV.view(s["w"], low, low + s["h"], (*BV.local(s, -1, y), tall, 0.45 * tall),
                        [(u, n, 1.9), (*BV.local(s, 1, 3), tall)], BV.things(r, s))
            k = (v["n"] - n) * 36 / v["lens"]
            chest, top = (0.5 + v["shift"] - (z - v["z"]) / k for z in (1.15, 1.9))
            x = 0.5 + v["side"] + (u - v["u"]) / (k * 9 / 16)
            self.assertTrue(chest < 1 or top > 0.98 or not -0.1 < x < 1.1, (chest, top, x))

    def test_chins_over_the_captions(self):
        for sid, spots in (("r_classroom", ((-1, 1.2), (-1, 2), (1.6, 2.8))), ("r_office", ((-1, 2), (0.5, 1.2))), ("r_lab", ((-1, 1.2), (1.6, 2))),
                           ("r_cinema", ((1.6, 2.8), (1.6, 3.6)))):
            r = place(sid)
            s = visuals.surface_of(r)
            low = s["pos"][2] - s["h"] / 2
            for at in spots:                                                                   # a guest speaks, she listens
                she, guest = (*BV.local(s, *BV.stand(r, s)), 1.9), (*at, 1.9)
                v = BV.view(s["w"], low, low + s["h"], (*guest, 0.85), [she], BV.things(r, s))
                y = lambda n, z: 0.5 + v["shift"] - (z - v["z"]) / ((v["n"] - n) * 36 / v["lens"])                # noqa: E731
                x = lambda u, n: 0.5 + v["side"] + (u - v["u"]) / ((v["n"] - n) * 36 / v["lens"] * 9 / 16)          # noqa: E731
                with self.subTest(sid=sid, at=at):
                    self.assertLessEqual(max(y(n, 1.4) for u, n, _ in (she, guest) if n < v["n"] - 0.3 and -0.1 < x(u, n) < 1.1), 0.65)
                    self.assertLessEqual(y(0, low), 0.65)

    def test_nobody_in_front_of_who_speaks(self):
        u, n = 0.3, 1.0
        v, at = self.check(2.2, 2.35, 3.45, (u, n, 1.9, 0.85))
        o = (v["u"] + (u - v["u"]) * 0.55, n + (v["n"] - n) * 0.45, 1.9)                     # right in that camera's way
        w = BV.view(2.2, 2.35, 3.45, (u, n, 1.9, 0.85), [o])
        x = lambda q, m: (q - w["u"]) / (w["n"] - m)                                         # noqa: E731
        y = lambda h, m: (w["z"] - h) / (w["n"] - m)                                         # noqa: E731
        self.assertTrue(abs(x(u, n) - x(o[0], o[1])) > 0.2 / (w["n"] - n) or y(o[2], o[1]) > y(1.4, n), w)     # past or over them

    def test_furniture_in_between(self):
        free = self.check(2.2, 2.35, 3.45, (0.4, 2.0, 1.9, 0.85))[0]
        box = (free["u"] - 0.3, free["u"] + 0.3, free["n"] - 0.8, free["n"] - 0.5, 0, 2.5)
        v = self.check(2.2, 2.35, 3.45, (0.4, 2.0, 1.9, 0.85), blocks=[box])[0]
        self.assertNotEqual(v, free)

    def test_walls_only_shorten_it(self):
        far = BV.view(2.2, 2.35, 3.45, (0.4, 2.0, 1.9, 0.85))
        self.assertLessEqual(BV.view(2.2, 2.35, 3.45, (0.4, 2.0, 1.9, 0.85), far=far["n"] - 0.5)["n"], far["n"] - 0.5)


class Sad(unittest.TestCase):
    def test_bows_less_close_by(self):
        import ast
        tree = ast.parse((Path(BV.__file__).parent / "blender_build.py").read_text(encoding="utf-8"))
        code = ast.Module([f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "a_sad"], [])
        g = {"env": lambda *a: 1.0, "lerp": lambda a, b, t: b, "wob": lambda *a: 0.0,
             "SHOTS": [{"camera": c} for c in ("closeup", "waist", "wide", "medium")]}
        exec(compile(code, "a_sad", "exec"), g)
        for seg, nod in (({"shot": 0}, 0.05), ({"shot": 1}, 0.05), ({"shot": 2}, 0.38), ({"shot": 3}, 0.38), ({}, 0.38)):
            p = dict.fromkeys(("nod", "lean", "bob", "sway"), 0.0)
            g["a_sad"](p, 1.0, 2.0, seg)
            self.assertEqual(p["nod"], nod, seg)


class After(unittest.TestCase):
    def test_never_redone_with_another_camera(self):
        ep = {"shots": [{"camera": "screen"}, {"camera": "waist"}]}
        for kind in ("hidden", "empty"):
            self.assertEqual(list(review.fix_plan(ep, [{"kind": kind, "shots": [1, 2]}])), [1])


class Monitor(unittest.TestCase):
    """Part 5: in the Desk Corner the monitor at her side is the screen; everywhere else monitors stay what they were."""
    def test_desk_corner(self):
        for n in range(4):
            with self.subTest(variant=n):
                s = visuals.surface_of(place("r_desk_corner", n))
                self.assertEqual((s["style"], s["hide"][0]), ("screen", "st_monitor__off"))           # the dark one
                self.assertAlmostEqual(s["w"], 0.9, delta=0.05)                # the 0.55 x 0.31 m screen at scale 1.6
                self.assertAlmostEqual(s["h"], 0.5, delta=0.05)

    def test_nowhere_else(self):
        import ready_sets as RS
        plain = {k: v for k, v in visuals.SURFACES.items() if k != "st_monitor"}
        for pid in RS.PLACES:
            if pid == "r_desk_corner":
                continue
            rec = RS.recipe(pid)
            with mock.patch.object(visuals, "SURFACES", plain):
                before = visuals.surface_of(copy.deepcopy(rec))
            self.assertEqual(visuals.surface_of(rec), before, pid)
        self.assertTrue(any(p["kind"].startswith("st_monitor") for p in RS.recipe("r_office")["props"]))
        self.assertIsNone(visuals.surface_of(dict(RS.recipe("r_desk_corner"), theme="ready:r_office")))


if __name__ == "__main__":
    unittest.main()
