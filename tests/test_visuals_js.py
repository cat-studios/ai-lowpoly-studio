"""Pictures on cue in the editor: the plain functions of web/js/visuals.js, run in Node (skipped without it).
python -m unittest discover tests"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "web" / "js"
NODE = shutil.which("node")
V = {"kind": "icon", "subject": "a white pill", "word": "pill", "where": "auto"}


def js(code, **values):
    """The value of a JS expression, the page's scripts and `values` in scope."""
    files = "\n".join((JS / f).read_text(encoding="utf-8") for f in ("create.js", "visuals.js", "vtimeline.js"))
    src = f"{files}\nconst $v = {json.dumps(values)};\nconsole.log(JSON.stringify((() => {{ {code} }})() ?? null));"
    r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def shots(*beats):
    """("text", group, has the picture?)"""
    return [{"line": t, **({"beat_group": g} if g else {}), **({"visual": dict(V)} if pic else {})} for t, g, pic in beats]


def where(got):
    return [s["line"] for s in got if "visual" in s]


@unittest.skipUnless(NODE, "needs Node")
class Sentences(unittest.TestCase):
    def keep(self, op, *beats):
        return js(f"const s = $v.s; vzKeep(s, () => {{ {op} }}); return s;", s=shots(*beats))

    def test_words(self):
        self.assertEqual(js("return vzWords($v.t)", t="The “pill”, the 46% of men - isn't it?"), ["The", "pill", "46", "of", "men", "isn't", "it"])
        self.assertEqual(js("return [vzWord('And this is the volcano.'), vzWord('It is.'), vzWord('')]"), ["volcano", "It", ""])
        self.assertEqual(js("return [vzSays('Two pills.', 'pill'), vzSays('A heart-shaped box', 'Heart'), vzSays('This is it', 'I'), vzSays('x', '')]"),
                         [True, True, False, False])

    def test_the_first_beat_moves_away_or_is_deleted(self):
        line = ("You take", 1, True), ("a pill", 1, False), ("at night", 1, False)
        self.assertEqual(where(self.keep("s.shift()", *line)), ["a pill"])
        self.assertEqual(where(self.keep("const [a] = s.splice(0, 1); delete a.beat_group; s.push(a)", *line)), ["a pill"])    # with its word
        self.assertEqual(where(self.keep("s.reverse()", *line)), ["at night"])                                # still one sentence
        self.assertEqual(where(self.keep("s.splice(1, 0, {line: 'So.'})", *line)), ["a pill"])                # cut in two by a new shot
        self.assertEqual(where(self.keep("s.splice(2, 0, {line: 'So.'})", *line)), ["You take"])
        self.assertEqual(where(self.keep("s.shift()", ("A pill", 1, True), ("at night", 1, False))), ["at night"])
        self.assertEqual(where(self.keep("s.shift()", ("A pill", None, True), ("at night", None, False))), [])          # all of it is gone

    def test_merge(self):
        join = "const [n] = s.splice(1, 1); s[0].line += ' ' + n.line; return [n, s[0]];"
        self.assertEqual(where(self.keep(join, ("So.", None, False), ("A pill", None, True))), ["So. A pill"])
        got = js(f"const s = $v.s; s[0].visual.subject = 'first'; vzKeep(s, () => {{ {join} }}); return s;",
                 s=shots(("One pill", None, True), ("Two pills", None, True)))
        self.assertEqual([s["visual"]["subject"] for s in got], ["first"])
        self.assertEqual(where(self.keep(join, ("So.", None, False), ("You take", 1, True), ("a pill", 1, False))), ["a pill"])

    def test_a_number_that_counts_along_stays_so(self):
        old = {"kind": "number", "word": "one", "where": "auto", "value": 3, "aloud": True}
        keep, other, up = js("""const b = (f) => vzBuild($v.old, "number", f, "One, two, three!"); return [b({ value: "3", cross: true }), b({ value: "5" }), b({ value: "3", count: true })];""", old=old)
        self.assertEqual((keep.get("aloud"), keep.get("cross")), (True, True))
        self.assertIs(other["aloud"], False)
        self.assertEqual((up["aloud"], up.get("count")), (False, True))

    def test_her_count_stays_on_any_job_after_directing(self):
        rule = next(x for x in (JS / "create.js").read_text(encoding="utf-8").splitlines() if "delete s.visual" in x and "s.job" in x)
        left = js(f"for (const s of $v.s) {{ {rule} }} return $v.s.map((s) => !!s.visual);",
                  s=[{"job": job, "visual": {"kind": "number", "aloud": aloud}} for job, aloud in (("twist", True), ("twist", False), ("number", False))])
        self.assertEqual(left, [True, False, True])

    def test_a_second_picture_in_one_sentence_is_counted(self):
        join = "const [n] = s.splice(1, 1); s[0].line += ' ' + n.line; return [n, s[0]];"
        lost = lambda op, *b: js(f"const s = $v.s; return vzKeep(s, () => {{ {op} }})", s=shots(*b))        # noqa: E731
        self.assertEqual(lost(join, ("One pill", None, True), ("Two pills", None, True)), 1)
        self.assertEqual(lost(join, ("One pill", None, True), ("Two", None, False)), 0)
        self.assertEqual(lost("s.shift()", ("One pill", None, True), ("Two", None, False)), 0)            # deleted, not crowded out

    def test_saved_while_it_is_drawn(self):
        saved = lambda v: js("return vzSaved($v.v)", v=v)                             # noqa: E731
        old = {**V, "subject": "old", "word": "take", "side": "left", "file": "assets/visuals/o.png"}
        new = {**V, "subject": "new", "word": "pill", "where": "surface"}
        self.assertEqual(saved({**new, "_job": "j", "_prev": old}), {**V, "subject": "old", "where": "surface", "file": "assets/visuals/o.png"})
        self.assertEqual(saved({**new, "_job": "j"}), new)
        self.assertEqual(saved({**new, "_fail": "x"}), new)
        done = js("vzSettle($v.s, $v.d); return $v.s[0].visual", s=[{"visual": {**new, "_job": "j", "_prev": old}}],
                  d={"j": {"visual": {**new, "file": "assets/visuals/n.png"}}})
        self.assertEqual(done, {**new, "file": "assets/visuals/n.png"})
        moved = js("vzSettle($v.s, $v.d); return vzSaved($v.s[0].visual)", s=[{"visual": {**new, "_job": "j", "_prev": old}}], d={"j": {"job": "k"}})
        self.assertEqual(moved["file"], "assets/visuals/o.png")                        # a restart in between

    def test_nothing_is_added_without_a_picture(self):
        plain = shots(("One", 1, False), ("two", 1, False))
        self.assertEqual(js("const s = $v.s; vzKeep(s, () => {}); vzCarry(s, s); vzSettle(s, {}); return s;", s=plain), plain)

    def test_direct_again(self):
        old = shots(("No.", None, False), ("You take", 1, False), ("a pill!", 1, False), ("No.", None, True), ("Gone pill", None, True))
        old[1]["visual"] = V
        new = shots(("No.", None, False), ("You take a", 7, False), ("pill", 7, False), ("No.", None, False), ("Gone pills now", None, False))
        n, got = js("const n = vzCarry($v.a, $v.b); return [n, $v.b];", a=old, b=new)
        self.assertEqual((n, [i for i, s in enumerate(got) if "visual" in s]), (2, [1, 3]))
        mine = shots(("A pill", None, True))
        self.assertEqual(js("return vzCarry($v.a, $v.b)", a=mine, b=mine), 0)             # never over one that's there

    def test_a_drawing_comes_back(self):
        wait = {**V, "_job": "j", "word": "take", "where": "float", "side": "left"}
        done = {"visual": {**V, "kind": "picture", "file": "assets/visuals/a.png"}}
        settle = lambda v, d: js("vzSettle($v.s, $v.d); return $v.s[0].visual", s=[{"visual": v}], d=d)     # noqa: E731
        self.assertEqual(settle(wait, {"j": done}), {**V, "word": "take", "where": "float", "side": "left", "kind": "picture",
                                                     "file": "assets/visuals/a.png"})
        self.assertEqual(settle({**V, "_job": "k"}, {"j": done}), {**V, "_job": "k"})                       # a newer one is drawn
        old = {**V, "subject": "old", "side": "right", "file": "assets/visuals/o.png"}
        got = settle(wait, {"j": {"why": "ComfyUI is off", "prev": old}})
        self.assertEqual((got["subject"], got["file"], got["word"], got["side"], got["_fail"]),
                         ("old", "assets/visuals/o.png", "take", "left", "ComfyUI is off"))
        chain = {"k": {"why": "x", "prev": {**V, "_job": "j"}}, "j": done}
        self.assertEqual(settle({**V, "_job": "k"}, chain)["file"], "assets/visuals/a.png")
        self.assertEqual(js("return vzBare($v.v)", v={**V, "_job": "j", "_fail": "x"}), V)

    def test_change(self):
        build = lambda old, kind, **f: js("try { return vzBuild($v.o, $v.k, $v.f, 'men') } catch (e) { return e.message }", o=old, k=kind, f=f)      # noqa: E731
        pic = {**V, "side": "left", "file": "assets/visuals/a.png"}
        self.assertEqual(build(pic, "icon", subject=" a  white pill", cross=True), {**pic, "cross": True})
        self.assertEqual(build(pic, "icon", subject="a red pill")["file"], pic["file"])            # an upload is never lost by Save
        self.assertEqual(build(pic, "picture", subject="a red pill"), {**pic, "kind": "picture", "subject": "a red pill"})
        self.assertNotIn("file", build(pic, "words", text="men"))
        self.assertEqual(build({}, "number", value="1,200", unit="$"), {"kind": "number", "word": "men", "where": "auto", "value": 1200, "unit": "$", "aloud": False})
        for typed, value in (("3,5", 3.5), ("1,234,567", 1234567), ("1,234.5", 1234.5), ("46,25%", 46.25), ("0,375", .375), ("-2,5", -2.5),
                             ("12,34,567", None), ("1.234,5", None), ("1234,567", 1234.567), ("7", 7)):
            got = build({}, "number", value=typed)
            self.assertEqual(None if isinstance(got, str) else got["value"], value, typed)
        self.assertEqual(build({}, "bars", label0="men", value0="46%", label1="women", value1="44")["bars"],
                         [{"label": "men", "value": 46}, {"label": "women", "value": 44}])
        more = {"kind": "bars", "word": "men", "where": "auto", "relation": "more", "bars": [{"label": "men", "value": 1}, {"label": "women", "value": .6}]}
        self.assertEqual(build(more, "bars", label0="boys", value0="", label1="women", value1="")["relation"], "more")
        for kind, f in (("icon", {}), ("words", {"text": "one two three four"}), ("number", {"value": "many"}), ("number", {}),
                        ("bars", {"label0": "men", "value0": "1"}), ("bars", {"label0": "a", "label1": "b"}),
                        ("bars", {"label0": "a", "value0": "0", "label1": "b", "value1": "0"})):
            self.assertIsInstance(build({}, kind, **f), str, (kind, f))

    def test_the_word_it_starts_on(self):
        word = lambda line, kind, old={}, **f: js("return vzBuild($v.o, $v.k, $v.f, $v.t).word", o=old, k=kind, f=f, t=line)      # noqa: E731
        line = "Unfortunately 1,200 men had a heart attack, about 46% of three."
        self.assertEqual(word(line, "words", text="Heart attack"), "attack")
        self.assertEqual(word(line, "words", text="so sad"), "Unfortunately")
        self.assertEqual(word(line, "number", value="1200"), "1,200")
        self.assertEqual(word(line, "number", value="46", unit="%"), "46")
        self.assertEqual(word(line, "number", value="3"), "three")
        self.assertEqual(word("Maybe twenty-five people.", "number", value="25"), "twenty-five")
        self.assertEqual(word(line, "number", value="9"), "Unfortunately")
        self.assertEqual(word(line, "number", old={**V, "word": "men"}, value="46"), "46")                 # a new number
        self.assertEqual(word(line, "number", old={"kind": "number", "word": "men"}, value="46"), "men")   # the word she picked stays
        self.assertEqual(word(line, "picture", old={**V, "word": "men"}, subject="x"), "men")

    def test_a_restart_gives_the_drawing_a_new_job(self):
        got = js("vzSettle($v.s, $v.d); return $v.s[0].visual", s=[{"visual": {**V, "_job": "old"}}], d={"old": {"job": "new"}})
        self.assertEqual(got, {**V, "_job": "new"})
        done = {"old": {"job": "new"}, "new": {"visual": {**V, "file": "assets/visuals/a.png"}}}             # and an undo after it
        self.assertEqual(js("vzSettle($v.s, $v.d); return $v.s[0].visual", s=[{"visual": {**V, "_job": "old"}}], d=done)["file"],
                         "assets/visuals/a.png")

    def test_why_it_failed(self):
        why = lambda *log, **j: js("return vzWhy($v.j)", j={"log": log, **j})         # noqa: E731
        self.assertEqual(why("[pictures] 'a pill' try 1: the picture model sees a gem - not used, it shows something else", "No picture: see the lines above."),
                         "it shows something else")
        self.assertEqual(why("[pictures] no picture of 'a pill': ComfyUI is switched off"), "ComfyUI is switched off")
        self.assertEqual(why("[pictures] no picture of 'a pill': no picture model answers, so nobody could check it (URLError)"),
                         "no picture model answers, so nobody could check it")
        self.assertEqual(why("[pictures] no picture of 'a pill': ComfyUI: <urlopen error [WinError 10061]>"), "ComfyUI didn't answer. Try again")
        self.assertIn("stopped", why(stopped=True))
        self.assertEqual(why("Traceback"), "something went wrong. Try again")
        self.assertEqual(why("[pictures] 'a pill' try 2: the picture model sees a dot - not used, it can't be read small"),
                         "it was too hard to recognise at that size. Try something simpler")
        self.assertEqual(why("[pictures] 'a pill' try 2: the picture model sees a dog - not used, it doesn't suit the sentence"),
                         "it didn't match what she says")

    def test_the_cost_hint_sees_a_changed_picture(self):
        same = "const a = vtPicture({shots: $v.a}), b = vtPicture({shots: $v.b}); return a === b"
        self.assertFalse(js(same, a=[{"visual": V}], b=[{"visual": {**V, "file": "x"}}]))
        self.assertFalse(js(same, a=[{}], b=[{"visual": V}]))
        self.assertTrue(js(same, a=[{"visual": V}], b=[{"visual": {**V, "_fail": "x", "_prev": V}}]))


if __name__ == "__main__":
    unittest.main()
