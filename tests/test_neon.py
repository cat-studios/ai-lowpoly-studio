"""The method, sub-part C: neon night places. A ready place where a sign belongs can be at night with a glowing sign
of our own words (method.sign_words / neon_for, ready_sets.add_neon, blender_sets.neon_sign).
python -m unittest discover tests"""
import copy
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import ideas  # noqa: E402
import method  # noqa: E402
import ready_sets as RS  # noqa: E402
import run_episode  # noqa: E402
import wall_pictures as WP  # noqa: E402

SPOTTED = [pid for pid, p in RS.PLACES.items() if p.get("neon_spot")]


class Words(unittest.TestCase):
    def test_bakery_words(self):
        w = method.sign_words("Bakery", "Why bread rises")
        self.assertIn(w, method.NEON_SIGNS["bakery"])
        self.assertEqual(w, method.sign_words("Bakery", "Why bread rises"))      # same title, same words

    def test_spooky_and_the_rest(self):
        self.assertEqual(method.sign_words("Bakery", "The haunted oven"), "OPEN LATE")
        self.assertEqual(method.sign_words("Bakery", "A creepy silence at noon"), "OPEN LATE")
        self.assertIn(method.sign_words("Volcano Lair", "Lava facts"), method.NEON_SIGNS["_any"])

    def test_never_the_topic_s_own_words(self):
        for t in [f"Why {w.split()[0].lower()} matters" for w in method.NEON_SIGNS["bakery"]]:
            said = set(re.findall(r"[a-z]+", t))
            self.assertFalse(set(re.findall(r"[a-z]+", method.sign_words("Bakery", t).lower())) & said - {"why"}, t)

    def test_stems_and_small_words(self):
        self.assertNotIn("BUN", method.sign_words("Bakery", "Why one bun is enough"))
        self.assertNotIn("KNEAD", method.sign_words("Bakery", "Kneading dough"))
        bakery = method.NEON_SIGNS["bakery"]
        self.assertEqual(method._overlap("FRY ME A RIVER", "me and a cat"), False)      # small words don't count
        self.assertTrue(method._overlap("PURRFECT BUNS", "the perfect bun"))
        self.assertTrue(method._overlap("CRUMB CORNER", "Crumbs everywhere"))
        self.assertTrue(any(method.sign_words("Bakery", f"Story {k} of me and the oven") == w for w in bakery
                            for k in range(30)))

    def test_no_brand_like_signs(self):
        every = {w for signs in method.NEON_SIGNS.values() for w in signs}
        for w in ("NINE LIVES", "THREADS", "NIGHT OWL", "GOOD BOY GOODS", "ALLEY CATS", "PAWSICLES", "ROLL WITH IT"):
            self.assertNotIn(w, every)

    def test_every_sign_is_ours(self):
        for key, signs in method.NEON_SIGNS.items():
            self.assertTrue(signs, key)
            for s in signs:
                self.assertEqual(s, s.upper(), s)
                self.assertLessEqual(len(s), 16, s)
                self.assertRegex(s, r"^[A-Z' ]+$")             # words only
                self.assertEqual(ideas.name_problem(s), "", s)
        self.assertEqual(len(method.NEON_COLOURS), 5)


class Fits(unittest.TestCase):
    def test_bakeries_belong(self):
        for name in ("bakery", "Bakery", "Ice Cream Parlour", "noodle bar", "ramen place", "patisserie", "donut stand"):
            self.assertTrue(WP.neon_fits(name, night=True), name)
        for name in ("library", "school", "museum", "Classroom"):
            self.assertFalse(WP.neon_fits(name, night=True), name)

    def test_spots_only_where_a_sign_belongs(self):
        self.assertGreaterEqual(len(SPOTTED), 8)
        for pid in SPOTTED:
            self.assertTrue(WP.neon_fits(RS.PLACES[pid]["name"], night=True), pid)
        for pid in ("r_library", "r_classroom", "r_museum", "r_bedroom", "r_restaurant_kitchen", "r_suburb_street",
                    "r_ice_cream_parlour", "r_arcade", "r_pub", "r_nightclub", "r_bowling_alley"):    # (their own neon)
            self.assertFalse(RS.PLACES.get(pid, {}).get("neon_spot"), pid)

    def test_the_spot_is_free(self):
        """Not behind her (her marks in the middle of the room), not over anything on or against the back wall."""
        for pid in SPOTTED:
            rec = RS.recipe(pid)
            x, z = RS.PLACES[pid]["neon_spot"][:2]
            for m in ("center", "back", "front"):
                self.assertGreater(abs(x - rec["marks"][m][0]), 1.2, (pid, m))
            if rec["indoor"]:                                  # whole in the wide shot (the bakery's still)
                self.assertLessEqual(abs(x) + RS.NEON_SIZE[0] / 2, 2.8, pid)
            sx, sz = RS.NEON_SIZE[0] / 2, RS.NEON_SIZE[1] / 2
            y = RS.neon_y(rec, RS.PLACES[pid]["neon_spot"])
            for p in rec["props"]:
                d = rec["custom_props"].get(p["kind"]) or {}
                if p["pos"][1] < y - 1.4 or abs(p["pos"][0]) > RS.HW - 0.5 or "height" not in d:
                    continue                                   # (nearer the camera, or on a side wall)
                if d.get("parts"):                             # a wall piece / building: its own boxes
                    xs = [(b["pos"][0] - b["size"][0] / 2, b["pos"][0] + b["size"][0] / 2) for b in d["parts"]]
                    zs = [(b["pos"][2] - b["size"][2] / 2, b["pos"][2] + b["size"][2] / 2) for b in d["parts"]]
                    if p["kind"].startswith("base_building"):  # the sign hangs on its front: inside its width
                        if abs(x - p["pos"][0]) < float(d["radius"]):
                            self.assertLess(x + sx, p["pos"][0] + float(d["radius"]), pid)
                            self.assertGreater(x - sx, p["pos"][0] - float(d["radius"]), pid)
                            self.assertLess(y, p["pos"][1] - 1.2, pid)
                        continue
                    x0, x1 = min(a for a, _ in xs), max(b for _, b in xs)
                    z0, z1 = min(a for a, _ in zs), max(b for _, b in zs)
                else:
                    w = float(d.get("width") or 2 * float(d.get("radius") or 0.3)) * p.get("scale", 1.0)
                    x0, x1 = -w / 2, w / 2
                    z0, z1 = 0.0, float(d["height"]) * p.get("scale", 1.0)
                x0, x1, z0, z1 = x0 + p["pos"][0], x1 + p["pos"][0], z0 + p.get("z", 0.0), z1 + p.get("z", 0.0)
                over = x - sx < x1 and x + sx > x0 and z - sz < z1 and z + sz > z0
                self.assertFalse(over, (pid, p["kind"], (x0, x1, z0, z1)))


class Choice(unittest.TestCase):
    def test_no_sign_where_none_belongs(self):
        for pid in ("r_library", "r_classroom", "home", "cafe", "park", "nowhere"):
            self.assertIsNone(method.neon_for(pid, "A haunted night", "It was night."), pid)

    def test_night_when_the_script_says_so(self):
        n = method.neon_for("r_bakery", "Bread", "[@ bakery] It was late at night.\nThe oven hummed.")
        self.assertEqual(set(n), {"text", "colour", "spot", "place"})
        self.assertEqual(n["place"], "r_bakery")
        self.assertIn(n["text"], method.NEON_SIGNS["bakery"])
        self.assertIn(n["colour"], method.NEON_COLOURS)
        self.assertEqual(n["spot"], list(RS.PLACES["r_bakery"]["neon_spot"]))
        self.assertEqual(method.neon_for("r_bakery", "The haunted oven", "It was cold.")["text"], "OPEN LATE")

    def test_a_day_bracket_keeps_the_day(self):
        title = next(t for t in (f"Bread fact {k}" for k in range(60)) if method.neon_for("r_bakery", t, "x"))
        for light in ("day", "sunset", "dawn"):
            self.assertIsNone(method.neon_for("r_bakery", title, f"[{light}] It was warm."), light)
            self.assertIsNone(method.neon_for("r_bakery", "The haunted oven", f"[wide, {light}] Hi."), light)
        self.assertTrue(method.neon_for("r_bakery", title, "[day] It was warm.\n[night] Then it was night."))

    def test_one_in_three(self):
        titles = [f"Fact number {k} about bread" for k in range(300)]
        n = sum(bool(method.neon_for("r_bakery", t, "It was noon.")) for t in titles)
        self.assertTrue(70 <= n <= 130, n)
        self.assertEqual(method.neon_for("r_bakery", titles[0], "x"), method.neon_for("r_bakery", titles[0], "x"))

    def test_your_edited_copy_gets_none(self):
        with mock.patch("setgen.recipe_path", return_value=ROOT / "sets" / "r_bakery.json"):
            self.assertIsNone(method.neon_for("r_bakery", "x", "At night."))


class Built(unittest.TestCase):
    NEON = {"text": "PURRFECT BUNS", "colour": "#ff3fa4", "spot": [-2.7, 2.6], "place": "r_bakery"}

    def test_add_neon(self):
        rec = RS.recipe("r_bakery")
        day = json.dumps(rec, sort_keys=True)
        RS.add_neon(rec, dict(self.NEON))
        self.assertEqual((rec["light"], rec["night"]), ("night", True))
        self.assertEqual(rec["neon_sign"]["text"], "PURRFECT BUNS")
        self.assertEqual(rec["neon_sign"]["spot"][::2], [-2.7, 2.6])
        glass = [b["color"] for k, d in rec["custom_props"].items() if k.startswith("base_window") for b in d["parts"]]
        self.assertIn("#1b2550", glass)                       # the window is night outside too
        self.assertNotIn("#8fd18a", glass)                    # (no sunny hill)
        self.assertNotEqual(day, json.dumps(rec, sort_keys=True))

    def test_mirrored_variant_mirrors_the_spot(self):
        for n, x in ((1, 2.7), (2, -2.7), (3, 2.7)):
            rec = RS.add_neon(RS.recipe("r_bakery"), dict(self.NEON))
            RS.vary(rec, n)
            self.assertEqual(rec["neon_sign"]["spot"][0], x, n)

    def test_no_neon_byte_for_byte(self):
        for pid in ("r_bakery", "r_city_street", "r_library"):
            for n in range(RS.VARIANTS):
                a, b = RS.vary(RS.recipe(pid), n), RS.vary(RS.recipe(pid), n)
                self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
                self.assertNotIn("neon_sign", a)

    def test_embed_set(self):
        ep = {"set": "r_bakery", "title": "Bread", "neon": dict(self.NEON)}
        run_episode.embed_set(ep)
        self.assertEqual(ep["set_recipe"]["neon_sign"]["text"], "PURRFECT BUNS")
        self.assertTrue(ep["set_recipe"]["night"])
        old = {"set": "r_bakery", "title": "Bread"}
        run_episode.embed_set(old)
        self.assertNotIn("neon_sign", old["set_recipe"])
        self.assertFalse(old["set_recipe"]["night"])

    def test_only_its_own_place(self):
        """A two-place video: the night and the sign stay in the place they were made for."""
        ep = {"set": "r_bakery", "title": "Bread", "neon": dict(self.NEON), "shots": [{"line": "a"}, {"line": "b", "set": "r_library"}]}
        run_episode.embed_set(ep)
        self.assertIn("neon_sign", ep["set_recipe"])
        segs = run_episode.segments(ep)
        self.assertEqual([sid for sid, _ in segs], ["r_bakery", "r_library"])
        subs = [run_episode.segment_episode(ep, sid, idxs, k == 0) for k, (sid, idxs) in enumerate(segs)]
        self.assertEqual(subs[0]["set_recipe"]["neon_sign"]["text"], "PURRFECT BUNS")
        self.assertNotIn("neon_sign", subs[1]["set_recipe"])
        self.assertFalse(subs[1]["set_recipe"]["night"])
        self.assertIn("neon_sign", run_episode.place_recipe(ep, "r_bakery"))
        self.assertNotIn("neon_sign", run_episode.place_recipe(ep, "r_library"))

    def test_outdoors(self):
        rec = RS.add_neon(RS.recipe("r_city_street"), method.neon_for("r_city_street", "x", "At night."))
        self.assertEqual(rec["light"], "night")
        self.assertGreater(rec["neon_sign"]["spot"][1], 8.0)          # on a shop front across the street
        self.assertEqual(rec["palette"]["fog"], RS.NIGHT_FOG)
        self.assertNotEqual(RS.add_neon(RS.recipe("r_bakery"), Built.NEON)["palette"].get("fog"), RS.NIGHT_FOG)

    def test_blender_reads_it(self):
        src = (ROOT / "pipeline" / "blender_sets.py").read_text(encoding="utf-8")
        self.assertIn('recipe.get("neon_sign")', src)
        self.assertIn("def neon_sign(", src)


class Directed(unittest.TestCase):
    def run_method(self, staging, set_id, title, script="[@ bakery] It was night at the bakery.\nThe bread was warm."):
        sys.path.insert(0, str(ROOT / "tests"))
        import test_method_direct as T
        return T.run(script, staging=staging, set_id=set_id, title=title, ai=T.fake_ai(jobs=("her", "her")))[0]

    def test_on_location_and_together_get_it(self):
        res = self.run_method("on_location", "r_bakery", "Bread")
        self.assertEqual(res["neon"], method.neon_for("r_bakery", "Bread", "It was night at the bakery.\nThe bread was warm."))
        self.assertIn(self.run_method("together", "r_bakery", "Bread").get("neon", {}).get("text"), method.NEON_SIGNS["bakery"])

    def test_others_dont(self):
        self.assertNotIn("neon", self.run_method("stage", "r_bakery", "Bread"))
        self.assertNotIn("neon", self.run_method("on_location", "r_library", "Books"))

    def test_old_kinds_dont(self):
        import make_web
        with mock.patch("llm.chat_json", side_effect=OSError("no AI")), \
                mock.patch.object(make_web.S, "load_character", return_value={}):
            res = make_web.direct_script({"script": "It was night.", "set": "r_bakery", "title": "x",
                                          "template": "mini_story", "cast": {}}, "reuse", True)[0]
        self.assertNotIn("neon", res)

    def test_the_page_and_batch_keep_it(self):
        self.assertIn('"neon"', (ROOT / "web" / "js" / "create.js").read_text(encoding="utf-8"))
        self.assertIn('"neon"', (ROOT / "pipeline" / "batch.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
