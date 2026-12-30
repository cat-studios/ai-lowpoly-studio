"""Skits: everyday words find the right model, and what happens to a thing depends on the time alone."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import imported  # noqa: E402
import skit_things as T  # noqa: E402
import stock_props  # noqa: E402

BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")


def model(name, category, **more):
    tags = name.lower().replace("-", " ").split()
    return {"id": name, "name": name, "file": f"x/{name}.obj", "format": "obj", "tags": tags, "status": "ok", "category": category,
            "width": .3, "depth": .3, "height": .3, "real_height": .3, **more}


def packs(*models, pack="mine"):
    return mock.patch.object(imported, "packs", lambda: [{"id": pack, "name": pack, "models": list(models)}])


class Find(unittest.TestCase):
    def test_everyday_words(self):
        """What a skit needs most is there without any imported pack, and is that thing (measured before: none, or a rack of them)."""
        words = """ghost door goose duck cat dog bird fish sandwich sign blanket spoon plant chair snowman sock shoe soup umbrella letter paper
            table bed lamp clock phone tv remote mug cup plate fork knife glass toothbrush sponge box present milk cookie egg moon cloud vacuum
            hole glove snail fern parcel gravestone crown leaf flowers"""
        with packs():
            for word in words.split():
                with self.subTest(word):
                    d = T.find(word)
                    self.assertTrue(d and d["parts"])
                    self.assertEqual(d, json.loads(json.dumps(d)))
            sock, soup, umbrella = (T.find(w) for w in ("sock", "bowl of soup", "umbrella"))
        self.assertEqual([d["by"] for d in (sock, soup, umbrella)], ["made"] * 3)

    def test_every_thing_of_the_stories(self):
        files = [*(ROOT / "tests/data/skits").glob("*.json"), ROOT / "assets/examples/skits.json"]
        things = set()

        def walk(x):
            if isinstance(x, dict) and {"looks", "alive"} <= set(x):
                things.add((x["name"], x["looks"], x["alive"]))
            for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
                walk(y)
        for f in files:
            if f.exists():
                walk(json.loads(f.read_text(encoding="utf-8")))
        with packs():
            for name, looks, alive in things:
                with self.subTest(name):
                    d = T.find(name, looks)
                    self.assertTrue(d and (d["face"] or not alive))

    def test_other_words_of_the_name(self):
        with packs():
            self.assertTrue(T.find("love letter")["panel"])
            self.assertEqual(T.find("stop sign")["by"], "stock")           # not our own empty sign
            self.assertEqual(T.find("glasses")["by"], "stock")             # not two of what you drink from
            self.assertIsNone(T.find("pikachu"))
            self.assertIsNone(T.find(""))
            red, brown = T.find("red sock"), T.find("parcel", "brown, with a red bow")
        self.assertIn(stock_props.COLOUR_WORDS["red"], [p["color"] for p in red["parts"]])
        self.assertEqual(brown["parts"][0]["color"], stock_props.COLOUR_WORDS["brown"])

    def test_an_imported_model_only_when_it_really_is_it(self):
        with packs(model("Lamp", "Lights")):
            self.assertEqual(T.find("lamp")["by"], "imported")
            self.assertEqual(T.find("blue lamp")["by"], "stock")           # nobody can paint the model
        for name, category, word in (("Onion Rings", "Food", "ring"), ("Rubber Duck", "Household", "duck"), ("Books", "Household", "book")):
            with packs(model(name, category)):
                self.assertNotEqual(T.find(word)["by"], "imported", name)
        with packs(model("Sock", "Household"), pack="fbx_format"):          # a pack with the wrong colours
            self.assertEqual(T.find("sock")["by"], "made")
        with packs(model("Fork", "Utensils", height=.02, real_height=.2)):
            fork = T.find("fork")
        self.assertTrue(fork["tip"] and fork["hold"])

    def test_what_can_live_and_be_held(self):
        with packs():
            self.assertTrue(T.find("spoon")["hold"])
            self.assertFalse(T.find("fridge")["hold"])
            self.assertIsNone(T.find("broom")["face"])
            self.assertEqual(T.find("ghost")["face"], {"on": "own"})
            self.assertTrue(T.find("umbrella")["face"])


CHECK = '''
import json, sys
sys.path.insert(0, {pipeline!r})
import imported
imported.packs = lambda: []
import skit_kit as K
import skit_things as T
import bpy
K.setup()
out = {{"sizes": {{}}, "eyes": {{}}, "same": [], "low": {{}}, "copies": []}}

def box(it):
    """Lowest and highest corner of what shows."""
    bpy.context.view_layer.update()
    points = [o.matrix_world @ v.co for o in it.shown if not o.hide_render for v in o.data.vertices]
    return [[f(p[i] for p in points) for i in range(3)] for f in (min, max)]

for name in T.MADE:
    d = T.find(name)
    it = T.Thing(d, .7, alive=True)
    it.place((0, 0, 0), 0)
    out["sizes"][name] = max(it.solid.size) * it.size
    out["eyes"][name] = len(it.eyes) or d["face"] is None or d["face"]["on"] == "own"

thin = {{"face": None}}, {{"face": {{"on": "front", "x": 0, "z": .5, "w": .6}}}}       # no place for eyes; a place where there's nothing
bent = [T._p("box", s * .4, 0, .5, .08, .08, 1, "#f2c94c", (0, s * 12, 0)) for s in (-1, 1)]
for i, more in enumerate(thin):
    for j, parts in enumerate((bent, T.find("broom")["parts"])):
        it = T.Thing({{**T.find("spoon"), "parts": parts, **more}}, .7, alive=True)
        it.place((0, 0, 0), .5)
        whites = [o for eye, *_ in it.eyes for o in eye.children if not o.hide_render]
        near = min((it.solid.tree.find_nearest(eye.location)[3] for eye, *_ in it.eyes), default=9)
        fronts = [(it._front(eye.location.x, eye.location.z), eye.location.y) for eye, *_ in it.eyes]
        out["eyes"][f"thin {{i}} {{j}}"] = len(whites) >= 4 and near < .1 and all(f is None or f > y - .01 for f, y in fronts)

def state(it):
    bpy.context.view_layer.update()
    return [None if o.hide_render else [round(x, 5) for row in o.matrix_world for x in row] for o in it.shown + it.puff]

times = [.3, .55, .8, 1.2, 1.5, 1.7, 2.5]
for name in T.EVENTS:
    it, other = T.Thing(T.find("cat"), .7, True), T.Thing(T.find("cake"), .22)
    def at(t):
        it.place((0, -.3, 0), t); other.place((-.3, -.3, 1), t)
        it.event(name, t, .5, 1.5, other)
        return state(it)
    [at(t) for t in times]                                                # everything it needs is made now
    there = [at(t) for t in times]
    out["same"].append(there == [at(t) for t in times[::-1]][::-1])
    at(1.1)
    if not it.shown[0].hide_render:
        out["low"][name] = box(it)[0][2]

grown = T.Thing(T.find("umbrella"), 1.3)
grown.place((0, -.3, 0), 3); grown.event("grow", 3, .5, 1.5)
out["grown"] = box(grown)
for spot, size in ((0, -.3, 0), .7), ((0, -.42, .78), .35), ((.8, .1, 0), .7), ((-.3, -.3, 1.05), .22):
    it = T.Thing(T.find("sock"), size)
    it.place(spot, 3); it.event("multiply", 3, .5, 1.5)
    out["copies"].append([box(c) for c in it.copies])
text = T.Thing(T.find("sign"), .7, text="NO CATS TODAY")
out["text"] = [text.text, box(SimpleNamespace(shown=text.shown[-1:])) if text.place((0, 0, 0), 0) is None else 0]
print("OUT", json.dumps(out))
'''.replace("import json, sys\n", "import json, sys\nfrom types import SimpleNamespace\n")


@unittest.skipUnless(BLENDER.exists(), "needs Blender")
class InBlender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            script = Path(d) / "check.py"
            script.write_text(CHECK.format(pipeline=str(ROOT / "pipeline")), encoding="utf-8")
            p = subprocess.run([str(BLENDER), "-b", "--factory-startup", "-P", str(script)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300)
        cls.out = next((json.loads(line[4:]) for line in p.stdout.splitlines() if line.startswith("OUT ")), None)
        if not cls.out:
            raise AssertionError((p.stdout + p.stderr)[-3000:])

    def test_size_and_eyes(self):
        for name, size in self.out["sizes"].items():
            self.assertAlmostEqual(size, .7, 3, name)
        self.assertEqual([n for n, eyes in self.out["eyes"].items() if not eyes], [])

    def test_events_have_no_memory(self):
        self.assertEqual(self.out["same"], [True] * len(T.EVENTS))

    def test_nothing_sinks_into_the_floor(self):
        for name, low in self.out["low"].items():
            self.assertGreater(low, -.03, name)

    def test_what_grows_goes_behind_the_people(self):
        low, high = self.out["grown"]
        self.assertGreater(low[1], .15)
        self.assertGreater(high[2] - low[2], 1.8)
        self.assertGreater(low[2], -.03)

    def test_copies_cover_no_face(self):
        for copies in self.out["copies"]:
            self.assertEqual(len(copies), 8)
            for low, high in copies:
                over_a_face = any(low[0] < x + .1 and high[0] > x - .1 for x in (-.3, .3)) and low[1] < 0 and high[2] > 1.25
                self.assertFalse(over_a_face, (low, high))

    def test_text(self):
        text, (low, high) = self.out["text"]
        self.assertEqual(text, "NO CATS TO")
        self.assertGreater(high[0] - low[0], .3)
        self.assertLess(high[0] - low[0], .7)


if __name__ == "__main__":
    unittest.main()
