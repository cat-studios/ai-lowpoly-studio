"""Part 7, E1: the prop that acts and the dressed things in the editor. The page's plain functions (web/js/method.js, run in
Node, skipped without it), what a save takes out (act.mend, dress.mend), and that what was taken off stays off in a remix.
python -m unittest discover tests"""
import copy
import json
import re
import shutil
import subprocess
import unittest
from unittest import mock

import test_act as TA
import test_dress as TD
import test_method_web as TW
from test_visuals_js import JS

import act
import dress
import run_episode

NODE = shutil.which("node")
WHO = "act_balance_scale"
BARS = {"kind": "bars", "word": "more", "relation": "more", "bars": [{"label": "cats", "value": 2}, {"label": "dogs", "value": 1}]}


def video(**more):
    """A Stage video with a scale: on at clip 2, tipped at 2 and 3, gone at 5."""
    lines = ["Settle this with me.", "Cats sleep more than dogs.", "Dogs eat less than cats.", "Someone has to.", "Good night.", "Bye."]
    shots = [{"line": x, "camera": "low"} for x in lines]
    for k, state, word, pic in ((1, "left", "more", BARS), (2, "right", "less", None)):
        shots[k].update(act={"state": state, "word": word, **({"visual": dict(pic)} if pic else {})}, show={"who": WHO})
    shots[1]["events"] = [{"who": WHO, "do": "appear", "to": [1.4, 0.4]}]
    shots[4]["events"] = [{"who": WHO, "do": "vanish"}]
    return {"title": "x", "template": "method", "staging": "stage", "set": "r_theatre_stage", "shots": shots,
            "cast": {WHO: {"type": "thing", "explainer": True, "demo": True, "act": "balance_scale", "names": ["cats", "dogs"]}}, **more}


def row():
    ep = video()
    for s in ep["shots"]:
        for k in ("act", "show", "events"):
            s.pop(k, None)
    for n in (1, 2, 3):
        ep["shots"][n].update(line=f"Number {n}: x.", act={"state": str(n), "word": str(n)}, show={"who": "act_number_row"})
    ep["shots"][1]["events"] = [{"who": "act_number_row", "do": "appear", "to": [1.4, .4]}]
    ep["shots"][5]["events"] = [{"who": "act_number_row", "do": "vanish"}]
    ep["cast"] = {"act_number_row": {"type": "thing", "explainer": True, "demo": True, "act": "number_row", "count": 3}}
    return ep


def js(code, **values):
    files = "\n".join((JS / f).read_text(encoding="utf-8") for f in ("create.js", "visuals.js", "method.js", "vtimeline.js"))
    src = f"{files}\nconst $v = {json.dumps(values)}, ep = $v.ep;\nconsole.log(JSON.stringify((() => {{ {code} }})() ?? null));"
    r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def events(ep):
    return [(k, e["do"]) for k, s in enumerate(ep["shots"]) for e in s.get("events") or [] if e["who"].startswith("act_")]


@unittest.skipUnless(NODE, "needs Node")
class Page(unittest.TestCase):
    def tidy(self, op, ep=None):
        """The video after `op` and the tidying every redraw does; the server takes it."""
        got = js(f"{op}; const said = actTidy(ep); return {{ ep, said }};", ep=ep or video())
        act.check(got["ep"])
        return got["ep"], got["said"]

    def test_a_sound_video_is_left_alone(self):
        for ep in (video(), row(), {**video(), "cast": {}, "shots": [{"line": "Hm."}]}):
            self.assertEqual(js("const was = JSON.stringify(ep); actTidy(ep); return was === JSON.stringify(ep)", ep=ep), True)

    def test_what_the_director_makes_is_left_alone(self):
        for res in (TA.staged(TA.FACTS, "stage", picks=TA.PICKS), TA.staged(TA.TOP5, "on_location", "Top 5 fastest animals", "list"),
                    TA.staged("Hm.\n80% of people snore.\nI know.\nI heard.\nBye now.", "stage")):
            self.assertTrue(any(s.get("act") for s in res["shots"]))
            act.check(res)
            self.assertEqual(js("const was = JSON.stringify(ep); actTidy(ep); return was === JSON.stringify(ep)", ep=res), True)

    def test_remove(self):
        got = js("actRemove(ep); return ep", ep=video())
        self.assertNotIn("cast", got)
        self.assertFalse([k for s in got["shots"] for k in ("act", "show", "events") if k in s])
        self.assertEqual(got["shots"][1]["visual"], BARS)             # its picture is back
        self.assertEqual(got["taken_off"], ["act"])
        ep = video()
        ep["cast"]["mom"] = {"type": "person"}
        ep["shots"][1]["events"].append({"who": "mom", "do": "enter"})
        got = js("actRemove(ep); return ep", ep=ep)
        self.assertEqual((got["cast"], got["shots"][1]["events"]), ({"mom": {"type": "person"}}, [{"who": "mom", "do": "enter"}]))

    def test_a_picture_goes_back_to_its_sentence(self):
        ep = video()
        ep["shots"][1]["beat_group"] = ep["shots"][0]["beat_group"] = 1
        self.assertEqual(js("actRemove(ep); return ep", ep=ep)["shots"][0]["visual"], BARS)

    def test_delete(self):
        ep, _ = self.tidy("ep.shots.splice(1, 1)")                    # the clip it came on in
        self.assertEqual(events(ep), [(1, "appear"), (3, "vanish")])
        self.assertNotIn("to", ep["shots"][1]["events"][0])           # (the render finds its place: act.beside)
        ep, _ = self.tidy("ep.shots.splice(4, 1)")                    # the one it left in: two clips after its last
        self.assertEqual(events(ep), [(1, "appear"), (4, "vanish")])
        ep, said = self.tidy("ep.shots.splice(1, 2)")                 # all it did
        self.assertEqual((events(ep), ep.get("cast"), "taken_off" in ep), ([], None, False))
        self.assertIn("gone", said)

    def test_move(self):
        ep, _ = self.tidy("ep.shots.push(ep.shots.splice(1, 1)[0])")          # to the end: the other one is first now
        self.assertEqual(events(ep), [(1, "appear")])
        ep, _ = self.tidy("ep.shots.unshift(ep.shots.splice(2, 1)[0])")       # to the front
        self.assertEqual(events(ep), [(0, "appear"), (4, "vanish")])
        ep, _ = self.tidy("ep.shots.splice(2, 0, ep.shots.splice(4, 1)[0])")  # its leaving, before its last state
        self.assertEqual(events(ep), [(1, "appear"), (5, "vanish")])

    def test_another_place(self):
        ep, said = self.tidy("ep.shots[2].set = 'r_library'")
        self.assertEqual([k for k, s in enumerate(ep["shots"]) if s.get("act")], [1])
        self.assertIn("another place", said)
        ep, said = self.tidy("ep.shots.forEach((s) => { s.set = 'r_library'; })")     # the whole video moved along
        self.assertEqual(([k for k, s in enumerate(ep["shots"]) if s.get("act")], said), ([1, 2], ""))

    def test_split(self):
        cut = """const s = ep.shots[1], b = JSON.parse(JSON.stringify(s)); for (const k of ["events", "show", "visual"]) delete b[k];
          s.line = $v.a; b.line = $v.b; s.beat_group = b.beat_group = 1; actSplit(s, b); ep.shots.splice(2, 0, b)"""
        for a, b, at in (("Cats sleep", "more than dogs.", 2), ("Cats sleep more", "than dogs.", 1)):
            got = js(f"{cut}; actTidy(ep); return ep", ep=video(), a=a, b=b)
            act.check(got)
            self.assertEqual(([k for k, s in enumerate(got["shots"]) if s.get("act")], got["shots"][at]["show"]), ([at, 3], {"who": WHO}))
        got = js(f"{cut}; actRemove(ep); return ep", ep=video(), a="Cats sleep", b="more than dogs.")
        self.assertEqual([k for k, s in enumerate(got["shots"]) if s.get("visual")], [1])      # the sentence's first beat

    def test_merge(self):
        join = "const [n] = ep.shots.splice($v.i + 1, 1), s = ep.shots[$v.i]; s.line += ' ' + n.line; s.events = (s.events || []).concat(n.events || []); const lost = actMerge(s, n); actTidy(ep); return { ep, lost }"
        got = js(join, ep=video(), i=0)
        act.check(got["ep"])
        self.assertEqual((got["lost"], got["ep"]["shots"][0]["act"]["word"], events(got["ep"])), (False, "more", [(0, "appear"), (3, "vanish")]))
        got = js(join, ep=video(), i=1)
        act.check(got["ep"])
        self.assertEqual((got["lost"], got["ep"]["shots"][1]["act"]["state"]), (True, "left"))

    def test_one_big_thing_a_line(self):
        ep = video()
        ep["shots"][2]["visual"] = {"kind": "words", "word": "less", "text": "LESS"}
        ep, _ = self.tidy("", ep)
        self.assertNotIn("visual", ep["shots"][2])
        self.assertEqual(ep["shots"][2]["act"]["visual"]["text"], "LESS")

    def test_change(self):
        ep, _ = self.tidy("actSet(ep, 1, 'level')")
        self.assertEqual(ep["shots"][1]["act"]["state"], "level")
        ep = video()
        ep["cast"][WHO]["act"] = "needle_gauge"
        for n in (1, 2):
            ep["shots"][n]["act"]["state"] = "0.5"
        for typed, want in (("80", "0.8"), ("0", "0"), ("100", "1"), ("12.5", "0.125")):
            self.assertEqual(js("actSet(ep, 1, $v.x); return ep.shots[1].act.state", ep=ep, x=typed), want)
        for bad in ("120", "-1", "", "half"):
            self.assertTrue(js("try { actSet(ep, 1, $v.x); } catch (e) { return e.message; }", ep=ep, x=bad), bad)
        self.assertTrue(js("try { actSet(ep, 1, 'up'); } catch (e) { return e.message; }", ep=video()))

    def test_a_row_number_is_swapped_never_doubled(self):
        ep, _ = self.tidy("actSet(ep, 1, '3')", row())
        self.assertEqual([s["act"]["state"] for s in ep["shots"][1:4]], ["3", "2", "1"])

    def test_the_words_it_can_wait_for(self):
        self.assertEqual(js("return [actSays({line: 'Cats sleep More, really.'}, 'more'), actSays({line: 'It is 35°C.'}, '35°C'), actSays({line: '-20 outside'}, '20'),"
                            " actSays({line: 'Cats sleep.'}, 'more'), actSays({line: ''}, ''), actSays({line: 'x', line_src: 'more'}, 'more')]"),
                         [True, True, True, False, False, True])

    def test_dressed_things(self):
        ep = {"title": "x", "set": "r_laundromat", "shots": [{"line": "x"}],
              "dress": {"place": "r_laundromat", "things": [{"kind": "sock_pile"}, {"kind": "guitar"}]}}
        got = js("dressOff(ep, 'sock_pile'); return ep", ep=ep)
        self.assertEqual((got["dress"]["things"], got["taken_off"]), ([{"kind": "guitar"}], ["sock_pile"]))
        got = js("dressOff(ep, 'sock_pile'); dressOff(ep, 'guitar'); return ep", ep=ep)
        self.assertEqual(("dress" in got, got["taken_off"]), (False, ["sock_pile", "guitar"]))

    def test_the_cost_label(self):
        """A state, the prop, a thing taken off = a full re-render; what only remembers it isn't, and undone it's quick again."""
        same = "const was = vtPicture(ep); %s; return was === vtPicture(ep)"
        ep = {**video(), "dress": {"place": "r_theatre_stage", "things": [{"kind": "sock_pile"}]}}
        for op, quick in (("actSet(ep, 1, 'level')", False), ("actRemove(ep)", False), ("dressOff(ep, 'sock_pile')", False),
                          ("ep.taken_off = ['act']", True), ("const d = ep.dress; delete ep.dress; ep.dress = d; const c = ep.cast; delete ep.cast; ep.cast = c", True)):
            self.assertEqual(js(same % op, ep=ep), quick, op)
        self.assertIn("taken_off", run_episode.PICTURE_SKIP)


class Save(unittest.TestCase):
    def bad(self, change, ep=None):
        ep = copy.deepcopy(ep or video())
        change(ep)
        with self.assertRaises(ValueError) as e:
            act.check(ep)
        return str(e.exception)

    def test_sound_ones_pass(self):
        for ep in (video(), row(), {"shots": [{"line": "x"}]}, {"shots": [], "cast": None}):
            act.check(ep)

    def test_refused_in_plain_words(self):
        def put(k, **more):
            return lambda ep: ep["shots"][k]["act"].update(more)
        self.assertIn("clip 2", self.bad(put(1, state="up")))
        for change in (put(1, state=None), put(1, word=5), lambda ep: ep["shots"][1].update(act="left"),
                       lambda ep: ep["cast"][WHO].update(act="ballot_box"), lambda ep: ep["cast"][WHO].update(act=["x"]),
                       lambda ep: ep.pop("cast"), lambda ep: ep["cast"].update(act_globe={"act": "act_globe"}),
                       lambda ep: ep["shots"][1].pop("events"), lambda ep: ep["shots"][4].update(events=ep["shots"][1]["events"]),
                       lambda ep: ep["shots"][1]["events"].append({"who": WHO, "do": "vanish"}),
                       lambda ep: [s.pop("act", None) for s in ep["shots"]], lambda ep: ep["cast"][WHO].update(names="cats"),
                       lambda ep: ep["shots"][2].update(set="r_library"), lambda ep: ep["shots"][1].pop("show")):
            self.bad(change)
        for prop, states in (("needle_gauge", ("1.2", "nan", "-1", "left", "")), ("thermometer", ("120",)), ("act_globe", ("0.5",))):
            for st in states:
                ep = video()
                ep["cast"][WHO]["act"] = prop
                ep["shots"][2].pop("act")
                self.bad(put(1, state=st), ep)
        for st in ("0", "4", "x"):
            self.bad(put(1, state=st), row())
        self.bad(lambda ep: ep["cast"]["act_number_row"].update(count="many"), row())
        self.bad(lambda ep: ep["cast"]["act_number_row"].update(row="sofa"), row())

    def test_a_word_she_no_longer_says_never_stops_a_save(self):
        """A line edited while the prop waits for its old word: your words are saved, the prop stands still."""
        for word, line in (("more", "Cats nap a lot."), ("more", ""), ("", "Cats nap.")):
            ep = video()
            ep["shots"][1]["act"]["word"], ep["shots"][1]["line"] = word, line
            was = copy.deepcopy(ep)
            self.assertEqual((act.mend(ep), ep), ("", was))
        if NODE:
            ep["shots"][2]["line"] = "Dogs don't."
            self.assertEqual(js("return [actStill(ep), actStill($v.good)]", ep=ep, good=video()), [[2, 3], []])

    @unittest.skipUnless(NODE, "needs Node")
    def test_the_page_hears_what_the_render_hears(self):
        import types
        with mock.patch.dict("sys.modules", {m: mock.MagicMock() for m in ("bpy", "mathutils", "bpy_extras", "bpy_extras.object_utils")}):
            src = (JS.parent.parent / "pipeline" / "blender_cast.py").read_text(encoding="utf-8")
            B = types.SimpleNamespace(FPS=30)
            code = {"re": re, "B": B}
            exec(src[src.index("def _stem("):src.index("def word_frames(")] + src[src.index("def move_frames("):src.index("def explain_moves(")], code)
        for word, line in (("drops", "Then it dropped fast."), ("thirty", "The thirsty eat thirty."), ("more", "Cats sleep more, more, MORE."), ("dont", "I don't."),
                           ("35°C", "It is 35°C."), ("3", "Number 3: 30 cats."), ("less", "A lesson."), ("a", "An apple."), ("", "Hm."), ("four", "Fourteen fours.")):
            said = [(code["_stem"](w), i, 0) for i, w in enumerate(line.split())]
            got = code["move_frames"]([{"word": word, "shot": 0, "part": "x", "do": "slide", "strict": True}], said, -1, 0)
            cue = js("return actCue({ line: $v.line, act: { word: $v.word } })", ep=None, line=line, word=word)
            self.assertEqual(code["_stem"](cue) if cue else None, said[got[0][0]][0] if got else None, (word, line))

    def test_a_broken_one_is_taken_out(self):
        ep = video()
        ep["cast"]["mom"] = {"type": "person"}
        ep["shots"][1]["events"].append({"who": "mom", "do": "enter"})
        for s in ep["shots"][:2]:
            s["beat_group"] = 1
        ep["shots"][1]["act"]["state"] = "up"
        self.assertIn("clip 2", act.mend(ep))
        self.assertEqual((ep["cast"], ep["shots"][1]["events"]), ({"mom": {"type": "person"}}, [{"who": "mom", "do": "enter"}]))
        self.assertFalse([k for s in ep["shots"] for k in ("act", "show") if k in s])
        self.assertEqual((ep["shots"][0]["visual"], "events" in ep["shots"][4]), (BARS, False))
        self.assertEqual(act.mend(ep), "")
        for change in (lambda ep: ep["shots"][1].update(act="left"), lambda ep: ep["shots"][1].update(show="x"), lambda ep: ep["shots"][3].update(events=5),
                       lambda ep: ep.pop("cast"), lambda ep: ep.update(cast=["x"]), lambda ep: ep["cast"].update(act_globe={"act": "act_globe"})):
            ep = video()
            change(ep)
            self.assertTrue(act.mend(ep))
            self.assertEqual(act.mend(ep), "")
            self.assertEqual([s["line"] for s in ep["shots"]], [s["line"] for s in video()["shots"]])

    @unittest.skipUnless(NODE, "needs Node")
    def test_the_page_takes_out_the_same(self):
        for change in (lambda ep: ep["shots"][1]["act"].update(state="up"), lambda ep: ep["cast"].update(act_globe={"act": "act_globe"}), lambda ep: ep.pop("cast")):
            ep = video()
            change(ep)
            page = js("actOut(ep); return ep", ep=ep)
            act.mend(ep)
            self.assertEqual(page, ep)

    def test_the_room(self):
        ok = {"place": "r_laundromat", "things": [{"kind": "sock_pile", "v": None, "pos": [1.5, 2], "rot": 15, "on_table": False}]}
        for d in (None, ok, {**ok, "things": []}):
            dress.check({"dress": d})
        dress.check({})
        for d in ([], "x", {**ok, "place": 5}, {**ok, "things": None}, {**ok, "things": ["sock_pile"]},
                  *({**ok, "things": [{**ok["things"][0], **m}]} for m in ({"kind": "nope"}, {"kind": ["x"]}, {"pos": [1]}, {"pos": ["a", 1]},
                                                                             {"pos": [float("nan"), 1]}, {"rot": "x"}, {"pos": None}, {"pos": [1e9, 1]}, {"v": ["x"]})),
                  {**ok, "things": ok["things"] * 5}):
            with self.assertRaises(ValueError, msg=str(d)):
                dress.check({"dress": d})
            ep = {"title": "x", "dress": d}
            self.assertTrue(dress.mend(ep))
            self.assertEqual(ep, {"title": "x"})

    def test_the_row_takes_the_look_of_the_place_it_is_in_now(self):
        for ep_set, shot_set, look in (("r_laundromat", None, "shirt_row"), ("r_library", None, None), ("r_library", "r_laundromat", "shirt_row"), ("r_laundromat", "r_library", None)):
            ep = {**row(), "set": ep_set}
            ep["cast"]["act_number_row"]["row"] = "shirt_row"            # (chosen when it was in the Laundromat)
            for s in ep["shots"]:
                s.update({"set": shot_set} if shot_set else {})
            got = run_episode.resolve_cast(ep, {"comfy": {"mode": "off"}}, log=lambda *a: None) or ep["cast"]
            info = ep["cast"]["act_number_row"]
            self.assertEqual((info.get("row"), info["def"]["stock"]), (look, look or "number_row"), (ep_set, shot_set, got))

    def test_shirts_go_with_their_last_line(self):                  # (the page sets its going two clips later; a split line is one line)
        for set_id, split, want in (("r_laundromat", False, [(2, .01)]), ("r_laundromat", True, [(3, .01)]), ("r_library", False, [(3, None)])):
            ep = {"set": set_id, "shots": [{"line": x} for x in ("Hm.", "Number 1: Socks.", "I know.", "Bye.")], "cast": {"act_number_row": {"type": "thing", "act": "number_row"}}}
            ep["shots"][1].update(act={"state": "1", "word": "1"}, events=[{"who": "act_number_row", "do": "appear", "to": [1.5, .4]}])
            ep["shots"][3]["events"] = [{"who": "act_number_row", "do": "vanish"}]
            for s in ep["shots"][1:3] if split else ():
                s["beat_group"] = 1
            act.stand(ep, "act_number_row")
            self.assertEqual([(k, e.get("duration")) for k, s in enumerate(ep["shots"]) for e in s.get("events") or [] if e["do"] == "vanish"], want, set_id)

    def test_without_a_place_it_stands_beside_her(self):
        ep = video(start="center")
        want = ep["shots"][1]["events"][0].pop("to")
        self.assertEqual(want, [1.4, 0.4])
        shown = act.beside(ep["shots"], 1, ep["set"], "center", "balance_scale")
        act.stand(ep, WHO)
        self.assertEqual(ep["shots"][1]["events"][0]["to"], shown)
        ep["shots"][1]["events"][0]["to"] = [9, 9]                   # one it has stays
        act.stand(ep, WHO)
        self.assertEqual(ep["shots"][1]["events"][0]["to"], [9, 9])

    def test_it_never_stands_through_another_amount(self):         # the page sets its going two clips after its last, whatever they say
        lines = ["Hm.", "80% of cats snore.", "Only 20% of dogs do.", "I know.", "Bye."]
        for gone, line, want in ((3, lines[2], [(2, .01)]), (None, lines[2], [(2, .01)]), (2, lines[2], [(2, .01)]), (3, "I heard.", [(3, None)]), (None, "I heard.", [])):
            ep = {"set": "r_theatre_stage", "shots": [{"line": x} for x in lines], "cast": {WHO: {"type": "thing", "act": "needle_gauge"}}}
            ep["shots"][1].update(act={"state": "0.8", "word": "80"}, show={"who": WHO}, events=[{"who": WHO, "do": "appear", "to": [1.4, .4]}])
            ep["shots"][2]["line"] = line
            if gone:
                ep["shots"][gone]["events"] = [{"who": WHO, "do": "vanish"}]
            act.stand(ep, WHO)
            self.assertEqual([(k, e.get("duration")) for k, s in enumerate(ep["shots"]) for e in s.get("events") or [] if e["do"] == "vanish"], want, (gone, line))


class OverTheWeb(TW.Web):
    """Saving in the editor, both ways it does."""
    def test_a_bad_one_goes_and_the_rest_is_saved(self):
        good, bad = video(), video()
        bad["shots"][1]["act"]["state"] = "up"
        room = {**video(), "dress": {"place": "x", "things": [{"kind": "nope", "pos": [0, 0]}]}}
        path = self.root / "episodes" / "e1.json"
        for ep in (bad, room):
            what = "act" if ep is bad else "dress"
            status, got = self.ask("/api/episodes/e1", ep, "PUT")
            disk = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual((status, list(got["mended"]), got["base"]), (200, [what], disk))
            self.assertEqual(("cast" in disk, "dress" in disk, disk["shots"][3]["line"]), (ep is room, False, "Someone has to."))
            path.unlink()
        self.assertEqual(self.ask("/api/episodes/e1", good, "PUT"), (200, {"ok": True, "id": "e1", "mended": {}}))
        status, got = self.ask("/api/episodes/e1/apply", {"episode": bad, "base": good})
        disk = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((status, list(got["mended"]), got["base"]), (200, ["act"], disk))
        self.assertNotIn("cast", disk)
        self.assertEqual(self.ask("/api/episodes/e1/apply", {"episode": good, "base": disk})[1]["mended"], {})
        good["shots"][1]["line"] = "Cats nap a lot."                  # (its word is gone: saved all the same)
        self.assertEqual(self.ask("/api/episodes/e1/apply", {"episode": good, "base": video()})[1]["mended"], {})
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), good)


for _name in [n for n in dir(TW.Web) if n.startswith("test_")]:       # (they ran in test_method_web)
    setattr(OverTheWeb, _name, None)


class StaysOff(unittest.TestCase):
    def test_the_prop(self):
        again = {"staging": "stage", "shots": [{"line": TA.FACTS.split("\n")[1], "visual": TA.PICKS["2"]}]}
        first = TA.staged(TA.FACTS, "stage", picks=TA.PICKS)
        pics = {"act_pics": {TA.FACTS.split("\n")[1]: first["shots"][1]["act"]["visual"]}, "staging": "stage", "set": first["set"]}
        self.assertTrue(TA.staged(TA.FACTS, "", again=pics)["shots"][1].get("act"), again)
        res = TA.staged(TA.FACTS, "", again={**pics, "taken_off": ["act"]})
        self.assertFalse(any(s.get("act") for s in res["shots"]))
        self.assertTrue(res["shots"][1]["visual"])

    def test_a_thing(self):
        for off, want in (((), True), (["sock_pile"], False), ("junk", True)):
            res = TA.staged(TD.SOCKS, "on_location", "Where socks go", "story", again={"set": "r_laundromat", "taken_off": off})
            self.assertEqual("dress" in res, want, off)

    def test_a_remix_forgets_the_old_prop(self):
        """The old cast is kept in a remix, but a prop without a line of its own would stop its save."""
        import test_code_check_d as TC
        ep = {**TC.Remix.EP, "script": "Hello.\nIt was quiet.\nBye.", "title": "Quiet", "co_stars": [], "brainrot": False, "template": "method",
              "shape": "story", "staging": "on_location", "set": "r_bathroom", "cast": {**video()["cast"], "mom": {"type": "person"}}}
        remix = TC.Remix()
        with mock.patch.object(remix, "EP", ep), mock.patch.object(remix, "CFG", {**TC.Remix.CFG, "ollama": {"url": "", "model": ""}}), \
                mock.patch("llm.chat_json", side_effect=OSError("no AI in tests")):
            made = remix.run_route(["remix"], {"episode": "ep1", "variants": [{"set": "r_laundromat"}]})
        self.assertNotIn(WHO, made["cast"])
        self.assertIn("mom", made["cast"])
        act.check(made)

    def test_directing_again_chooses_anew(self):
        page = (JS / "create.js").read_text(encoding="utf-8")
        self.assertIn("delete ep.taken_off", page)
        self.assertIn('"taken_off"', (JS / "vtimeline.js").read_text(encoding="utf-8").split("VT_DIRECTED = ")[1].split("]")[0])


if __name__ == "__main__":
    unittest.main()
