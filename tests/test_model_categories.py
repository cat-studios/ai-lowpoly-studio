"""Imported models' categories (2026-12-15): one fixed list, sorted by the owner, never guessed. Building parts and
Unknown are never picked for a video or a set by itself.  python -m unittest discover tests"""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import castcards  # noqa: E402
import direct_story  # noqa: E402
import imported as IM  # noqa: E402
import imported_web  # noqa: E402
import propgen  # noqa: E402
import visual_plan  # noqa: E402

NAMES = ["Building parts", "Buildings", "People", "Animals", "Dinosaurs", "Fantasy & creatures", "Vehicles",
         "Street & traffic", "Signage", "Trees", "Nature", "Food", "Utensils", "Containers", "Furniture", "Appliances",
         "Lights", "Household", "Tools", "Weapons", "Machinery", "Graves & spooky", "Shapes", "Unknown"]
# (name, category): None = imported and never sorted
MODELS = [
    ("Fish", "Animals"), ("Fish Fillet", "Food"), ("Plant Pot", "Household"), ("Cooking Pot", "Utensils"),
    ("Floor Lamp", "Lights"), ("Street Lamp", "Street & traffic"), ("Traffic Light", "Street & traffic"),
    ("Sports Car", "Vehicles"), ("Cop", "Vehicles"), ("Bus", "Vehicles"), ("Birch Tree", "Trees"),
    ("Cactus", "Nature"), ("Stop Sign", "Signage"), ("Barrel", "Containers"), ("Treasure Chest", "Containers"),
    ("Sword", "Weapons"), ("Female Standing", "People"), ("Male Standing", "People"), ("Male Walking", "People"),
    ("Bear", "Animals"), ("Teddy Bear", "Household"), ("Wooden Door", "Building parts"), ("Zeppelin", None),
    ("Wizard Standing", None), ("Goose", "Unknown"), ("Old Guess", "Instruments"), ("Toilet", "Household"),
    ("Cow", "Animals"), ("Dungeon Brazier", "Building parts"),
    ("Carrot", "Food"), ("Carrot Avatar", "Fantasy & creatures"), ("Orange", "Food"), ("Warning Orange", "Lights"),
    ("Frog", "Animals"), ("Frog Astronaut", "Fantasy & creatures"), ("Desk", "Furniture"), ("Desk Fan", "Appliances"),
    ("Mug", "Utensils"), ("Office Mug", "Household"), ("Rug", "Furniture"), ("Jar", "Utensils"),
    ("Spaceship", "Vehicles"), ("Rover", "Vehicles"), ("Ferriswheel", "Buildings"),
    ("Firehydrant", "Street & traffic"), ("bookcaseClosedDoors", "Furniture"), ("machine-window", "Machinery"),
    ("knife chef knife", "Utensils"), ("Chef", "Unknown"), ("pots stacked", "Household"),
    ("Rocks", "Nature"), ("Rock 2", "Nature"), ("House Long", "Buildings"), ("House 1", "Buildings"),
    ("Hot-Dog", "Food"), ("Sushi Octopus", "Food"),
]
TAGS = {"Ferriswheel": {"ferri", "wheel"}, "Firehydrant": {"fire", "hydrant"}}      # more words, as in the real list


def mid(name):
    return "p_" + name.lower().replace(" ", "_")


def index():
    models = []
    for name, cat in MODELS:
        m = {"id": mid(name), "name": name, "status": "ok", "tags": sorted(IM.words(name) | TAGS.get(name, set())),
             "height": 1.0, "width": 0.5, "depth": 0.5, "file": f"assets/imported/packs/p/{name}.obj", "format": "obj"}
        models.append(dict(m, category=cat) if cat else m)
    return {"packs": [{"id": "p", "name": "P", "models": models}]}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lib = lib = Path(tmp.name)
        for k, v in (("LIB", lib), ("INDEX", lib / "index.json"), ("BACKUP", lib / "index.backup.json"),
                     ("SNAPS", lib / "index.snapshots"), ("LOCK", lib / "index.lock"), ("PREVIEWS", lib / "previews"),
                     ("PACKS", lib / "packs")):
            p = mock.patch.object(IM, k, v)
            p.start()
            self.addCleanup(p.stop)
        IM.INDEX.write_text(json.dumps(index()), encoding="utf-8")

    def stored(self):
        return {m["id"]: m.get("category") for p in json.loads(IM.INDEX.read_text())["packs"] for m in p["models"]}

    def got(self, kind, setting=""):
        d = IM.match(kind, "", setting)
        return d and d["name"]


class TheList(Base):
    def test_exactly_these(self):
        self.assertEqual(list(IM.CATEGORIES), NAMES)

    def test_every_list_in_the_code_uses_them(self):
        used = set(IM.KIND_WORDS) | IM.OUTDOOR_ONLY | IM.NOT_PICKED | {c for _, cs in IM.SETTING_CATS for c in cs}
        self.assertLessEqual(used, set(NAMES))

    def test_nothing_is_guessed(self):
        cats = IM.category_map()
        for name in ("Zeppelin", "Wizard Standing", "Goose", "Old Guess"):       # an AI-made category isn't on the list
            self.assertEqual(cats[mid(name)], "Unknown", name)
        self.assertEqual(cats[mid("Fish")], "Animals")
        self.assertEqual({m["id"]: m["category"] for m in IM.categorised()}, cats)

    def test_the_ai_sorter_is_gone(self):
        self.assertFalse(hasattr(IM, "ai_categorize") or hasattr(IM, "describe_models"))
        for cmd in ("categorize", "describe"):
            r = subprocess.run([sys.executable, str(ROOT / "pipeline" / "imported.py"), cmd], capture_output=True)
            self.assertEqual(r.returncode, 2, cmd)


class Matching(Base):
    def test_where_it_is_decides(self):
        self.assertEqual(self.got("fish", "a kitchen"), "Fish Fillet")
        self.assertEqual(self.got("fish", "an aquarium"), "Fish")
        self.assertEqual(self.got("fish"), "Fish")

        self.assertEqual(self.got("fish", "city street"), "Fish")

    def test_what_it_is_beats_where_it_is(self):
        for kind, place, name in (("carrot", "dungeon", "Carrot"), ("orange", "bedroom", "Orange"),
                                  ("frog", "dungeon", "Frog"), ("desk", "kitchen", "Desk"), ("mug", "bedroom", "Mug"),
                                  ("rug", "kitchen", "Rug"), ("jar", "bedroom", "Jar")):
            self.assertEqual(self.got(kind, place), name, f"{kind} in {place}")

    def test_a_part_of_another_thing_is_not_it(self):
        for kind in ("door", "window", "chef"):                     # the real ones are Building parts / Unknown
            for place in ("", "living room", "kitchen"):
                self.assertIsNone(self.got(kind, place), f"{kind} in {place}")
        self.assertEqual(self.got("bookcase", "living room"), "bookcaseClosedDoors")
        self.assertEqual(self.got("chef knife", "kitchen"), "knife chef knife")

    def test_an_animal_is_not_its_dish(self):
        for kind, place in (("puppy", "kitchen"), ("octopus", "kitchen"), ("goldfish", "kitchen")):
            self.assertNotIn(self.got(kind, place), ("Hot-Dog", "Sushi Octopus", "Fish Fillet"), kind)
        self.assertEqual(self.got("hot dog", "kitchen"), "Hot-Dog")

    def test_one_plain_thing_first(self):
        self.assertEqual(self.got("rock"), "Rock 2")
        self.assertEqual(self.got("rocks"), "Rocks")
        self.assertEqual(self.got("house"), "House 1")

    def test_a_ferris_wheel_is_no_wheel(self):
        self.assertIsNone(self.got("wheel"))
        self.assertEqual(self.got("hydrant"), "Firehydrant")
        self.assertEqual(self.got("ferriswheel"), "Ferriswheel")

    def test_rooms(self):
        self.assertEqual(self.got("plant pot", "living room"), "Plant Pot")
        self.assertEqual(self.got("pot", "living room"), "Plant Pot")
        self.assertEqual(self.got("pot", "kitchen"), "Cooking Pot")
        self.assertEqual(self.got("lamp", "bedroom"), "Floor Lamp")
        self.assertEqual(self.got("lamp"), "Floor Lamp")
        self.assertIsNone(self.got("light", "cafe"))                      # never the traffic light
        self.assertEqual(self.got("traffic light", "office"), "Traffic Light")     # asked for by name
        self.assertEqual(self.got("street lamp", "street"), "Street Lamp")
        self.assertEqual(self.got("toilet", "house"), "Toilet")
        self.assertEqual(self.got("cactus", "living room"), "Cactus")

    def test_outdoor_things_inside_only_when_asked_for(self):
        self.assertEqual(self.got("car", "shop"), "Sports Car")
        self.assertEqual(self.got("tree", "living room"), "Birch Tree")
        self.assertEqual(self.got("sign", "shop"), "Stop Sign")
        self.assertEqual(self.got("spaceship", "bedroom"), "Spaceship")
        self.assertEqual(self.got("rover", "classroom"), "Rover")

    def test_stand_ins(self):
        self.assertEqual(self.got("van", "street"), "Bus")
        self.assertEqual(self.got("police"), "Cop")
        self.assertEqual(self.got("police car"), "Cop")

    def test_things(self):
        for kind, name in (("barrel", "Barrel"), ("chest", "Treasure Chest"), ("sword", "Sword"),
                           ("tree", "Birch Tree")):
            self.assertEqual(self.got(kind), name)

    def test_the_whole_name_beats_the_category_of_its_last_word(self):
        self.assertEqual(self.got("teddy bear", "zoo"), "Teddy Bear")      # it's in Household; "bear" is an animal

    def test_people(self):
        self.assertEqual(IM.person_def("mom")["name"], "Female Standing")
        crowd = IM.crowd_def("crowd")
        self.assertTrue(crowd["crowd"])
        self.assertNotIn("Wizard Standing", {m["name"] for m in crowd["crowd"]})


class NeverPicked(Base):
    KINDS = ("door", "zeppelin", "wizard", "goose", "brazier")

    def test_no_path_picks_them(self):
        for kind in self.KINDS:
            self.assertIsNone(self.got(kind), kind)
            self.assertIsNone(propgen.imported_def(kind, log=lambda *a: None), kind)
            card = castcards.card_for(kind, {"type": "thing"})
            self.assertNotEqual(card["source"], "imported", kind)
        self.assertIsNone(IM.crowd_def("flock of goose"))

    def test_not_in_the_words_for_things_you_have(self):
        with mock.patch.object(direct_story, "_IMPORTED_WORDS", None):
            have = direct_story._imported_words()
            self.assertIn("barrel", have)
            self.assertFalse(have & {"zeppelin", "goose", "brazier"})
            self.assertNotIn("zeppelin", visual_plan.vocab())
            # sorted while the studio runs: known at once, no restart
            IM.set_categories([{"id": mid("Zeppelin"), "category": "Vehicles"}])
            self.assertIn("zeppelin", visual_plan.vocab())
            self.assertEqual(self.got("zeppelin"), "Zeppelin")

    def test_by_hand_they_still_work(self):
        self.assertEqual(IM.model_def(mid("Wooden Door"))["name"], "Wooden Door")
        card = castcards.card_for("gate", {"type": "thing", "model_id": mid("Zeppelin")})
        self.assertEqual(card["label"], "Your pick: Zeppelin")

    def test_a_model_the_studio_made_is_used_again_not_made_again(self):
        for old in ({}, {"category": "Wheels"}):                            # "Wheels": the AI's, from before the list
            with self.subTest(old):
                self.made_again(old)

    def made_again(self, old):
        idx = index()
        idx["packs"].append({"id": IM.MADE_PACK, "name": "Made 3D", "models": [
            {"id": "made_3d_moon_boot_1", "name": "moon boot", "status": "ok", "tags": ["moon", "boot"], "height": 1.0,
             "width": 1.0, "depth": 1.0, "real_height": 0.4, "file": "x.glb", "format": "glb", **old}]})
        IM.save_index(idx)
        with mock.patch("settings.load_settings", return_value={"model3d": {"on": True}}), \
                mock.patch("model3d.make", side_effect=AssertionError("made again")), \
                mock.patch.object(propgen, "_preview", return_value=False):
            d = propgen.made_3d("moon_boot", "a tiny boot", {"url": "x"}, log=lambda *a: None)
        self.assertEqual((d["model"]["id"], d["made_3d"], d["height"]), ("made_3d_moon_boot_1", True, 0.1))


class SortingByHand(Base):
    def test_many_at_once(self):
        IM.set_categories([{"id": mid("Zeppelin"), "category": "Vehicles"},
                           {"id": mid("Goose"), "category": "Animals"}])
        self.assertEqual(self.stored()[mid("Zeppelin")], "Vehicles")
        self.assertEqual(self.stored()[mid("Goose")], "Animals")

    def test_anything_wrong_saves_nothing(self):
        before = IM.INDEX.read_text()
        ok = {"id": mid("Goose"), "category": "Animals"}
        for bad in ([ok, {"id": "nope", "category": "Animals"}], [ok, {"id": mid("Fish"), "category": "Pets"}],
                    [ok, {"id": mid("Goose"), "category": "Food"}], [ok, "x"],
                    [ok, {"id": ["x"], "category": {}}], [], {}):
            with self.assertRaises(ValueError, msg=str(bad)):
                IM.set_categories(bad)
        with self.assertRaises(ValueError):
            IM.edit_model(mid("Fish"), name="Cod", category="Pets")
        self.assertEqual(IM.INDEX.read_text(), before)

    def test_edit_one(self):
        self.assertEqual(IM.edit_model(mid("Goose"), "Grey Goose", "", "Animals")["category"], "Animals")
        IM.edit_model(mid("Fish"), "Cod")                                   # no category sent = kept
        self.assertEqual(self.stored()[mid("Fish")], "Animals")

    def test_api(self):
        class H:
            def __init__(self, body): self.body, self.sent = body, None
            def body_json(self): return self.body
            def send_json(self, d): self.sent = d
            def fail(self, msg, code=400): self.sent = (code, msg)
        ask = lambda h, *parts, method="POST": imported_web.handle(h, method, list(parts), submit=None,  # noqa: E731
                                                                   Job=None, root=ROOT)
        h = H({"ids": [mid("Goose"), mid("Zeppelin")], "category": "Shapes"})
        ask(h, "category")
        self.assertEqual(h.sent, {"ok": True, "moved": 2})
        for body in ({"ids": ["nope"], "category": "Food"}, {"ids": [mid("Fish")], "category": "Pets"}, {"ids": []},
                     {"ids": "p_fish", "category": "Food"}, []):
            with self.assertRaises(ValueError, msg=str(body)):              # the server answers 400
                ask(H(body), "category")
        self.assertEqual(self.stored()[mid("Fish")], "Animals")
        for gone in ("categorize", "describe"):
            h = H({})
            ask(h, gone)
            self.assertEqual(h.sent[0], 404)
        h = H({})
        ask(h, "all", method="GET")
        self.assertEqual(list(h.sent["categories"]), NAMES)

    def test_a_job_saving_the_same_model_keeps_your_category(self):
        job = IM.load_index()                                              # a job draws pictures for minutes ...
        IM.set_categories([{"id": mid("Goose"), "category": "Animals"}])    # ... while you sort
        goose = next(m for m in job["packs"][0]["models"] if m["id"] == mid("Goose"))
        goose["preview"] = "/impimg/goose.png"
        IM.save_index(job)
        goose = next(m for m in IM.packs()[0]["models"] if m["id"] == mid("Goose"))
        self.assertEqual((goose["category"], goose["preview"]), ("Animals", "/impimg/goose.png"))


    def test_sorting_while_the_list_is_rebuilt_is_kept(self):
        for name in ("Goose", "Bat", "Owl"):
            f = IM.PACKS / "p" / f"{name}.obj"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(name)
        probes = []

        def probe(files, log=None):
            probes.append(len(files))
            if len(probes) == 2:                                            # while the second rebuild measures
                IM.set_categories([{"id": ids["Goose"], "category": "Animals"}])
                idx = IM.load_index()
                idx["packs"][0]["models"] = [m for m in idx["packs"][0]["models"] if m["id"] != ids["Bat"]]
                idx["packs"].append({"id": "q", "name": "Q", "models": []})
                IM.save_index(idx)
            return {str(f): {"ok": True, "height": 1, "width": 1, "depth": 1} for f, _ in files}

        with mock.patch.object(IM, "ROOT", self.lib), mock.patch.object(IM, "_probe", probe), \
                mock.patch.object(IM, "make_previews"):
            IM.rebuild_index(log=lambda *a: None)
            ids = {m["name"]: m["id"] for m in IM.packs()[0]["models"]}
            (IM.PACKS / "p" / "Duck.obj").write_text("Duck")                # something new to measure
            IM.rebuild_index(log=lambda *a: None)
        self.assertEqual(len(probes), 2)
        packs = {p["id"]: {m["name"]: m.get("category") for m in p["models"]} for p in IM.packs()}
        self.assertEqual(packs, {"p": {"Goose": "Animals", "Owl": None, "Duck": None}, "q": {}})


class TheCommand(Base):
    def run_cmd(self, data, dry=False):
        f = self.lib / "cats.json"
        f.write_text(json.dumps(data), encoding="utf-8-sig")                # PowerShell adds a BOM
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            IM.main(["set-categories", str(f)] + (["--dry"] if dry else []))
        return out.getvalue()

    def test_saves_and_counts(self):
        data = [{"id": mid("Goose"), "category": "Animals"}, {"id": mid("Zeppelin"), "category": "Vehicles"}]
        before = IM.INDEX.read_text()
        out = self.run_cmd(data, dry=True)
        self.assertEqual(IM.INDEX.read_text(), before)
        self.assertIn("nothing saved", out)
        out = self.run_cmd(data)
        self.assertRegex(out, r"1\s+Animals")
        self.assertIn(f"{len(MODELS) - 2} model(s) in the list aren't in the file", out)
        self.assertEqual(self.stored()[mid("Goose")], "Animals")
        self.assertTrue(IM.BACKUP.exists())

    def test_a_wrong_file_changes_nothing(self):
        before = IM.INDEX.read_text()
        with self.assertRaises(SystemExit) as e:
            self.run_cmd([{"id": mid("Goose"), "category": "Animals"}, {"id": "nope", "category": "Birds"}])
        self.assertIn("nope", str(e.exception))
        self.assertEqual(IM.INDEX.read_text(), before)


if __name__ == "__main__":
    unittest.main()
