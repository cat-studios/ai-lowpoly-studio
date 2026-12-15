"""Asked for a toaster, the studio picked a toaster OVEN whose glass was a window full of speckles (2026-12-15)."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import imported as I  # noqa: E402


def pick(kind, *names, cats=None, setting=""):
    """The name match() picks for `kind` out of these models ("folder/name" = a folder too)."""
    models = []
    for n in names:
        folder, _, name = n.rpartition("/")
        models.append({"id": name, "name": name, "folder": folder, "status": "ok", "format": "obj",
                       "file": f"x/{name}.obj", "tags": sorted(I.words(name) | I.words(folder)),
                       "height": 1.0, "width": 1.0})
    with mock.patch.object(I, "packs", return_value=[{"id": "p", "name": "p", "models": models}]), \
            mock.patch.object(I, "category_map", return_value=cats or {}):
        return (I.match(kind, "", setting) or {}).get("name")


class MainNoun(unittest.TestCase):
    def test_toaster(self):
        oven = {"appliance toaster oven": "Furniture", "toaster": "Appliances"}
        self.assertEqual(pick("toaster", "appliance toaster oven", "toaster", cats=oven,
                              setting="home kitchen"), "toaster")
        self.assertEqual(pick("toaster", "appliance toaster"), "appliance toaster")
        self.assertIsNone(pick("toaster", "appliance toaster oven"))         # the stock toaster is better
        self.assertEqual(pick("toaster oven", "appliance toaster oven"), "appliance toaster oven")

    def test_only_part_of_another_thing(self):
        for kind, name in [("door", "bookcaseClosedDoors"), ("red door", "bookcaseClosedDoors"),
                           ("window", "machine-window"),
                           ("wall", "lampWall"), ("floor", "lampRoundFloor"), ("pipe", "Pipe Wrench"),
                           ("rail", "towelrail"),
                           ("column", "cross-column"), ("bat", "baseballBat"), ("desk", "Desk Fan"),
                           ("saw", "Sawmill saw"),
                           ("bullet", "appliance blender bullet"), ("ramp", "rocks-ramp"),
                           ("hat", "snowman-hat"), ("nail", "BaseballBat.nails"), ("ball", "rice-ball"), ("car", "Police car"),
                           ("bank", "piggy bank"), ("shield", "banner shield red"),
                           ("box", "Tissue Box"),
                           ("grave", "graves/pumpkin"), ("milk", "Milk Character/NJ2S2VvM7W"),
                           ("factory", "factory/oopi")]:
            self.assertIsNone(pick(kind, name), f"{kind} -> {name}")
        self.assertIsNone(pick("gate", "gate simple", cats={"gate simple": "Machinery"}))     # a ring portal

    def test_still_the_thing(self):
        for kind, name in [("coin", "Gold Coin Stack"), ("lamp", "lampRoundFloor"), ("box", "box B"),
                           ("tree", "BirchTree 1"),
                           ("spoon", "cutensils big spoon"), ("fridge", "kitchenFridgeSmall"),
                           ("sink", "Bathroom Sink"),
                           ("bookcase", "bookcaseClosedWide"), ("kitchen table", "Kitchen Table/kitchentable A"),
                           ("cabin", "Cabin shed"),
                           ("wizard", "Wizard Gnome/Ks5XPumVji"), ("candy", "candy-bar"), ("gate", "fence gate"),
                           ("baseball bat", "baseballBat"), ("tissue box", "Tissue Box"), ("van", "Ambulance")]:
            self.assertEqual(pick(kind, name), name.split("/")[-1], f"{kind} -> {name}")

    def test_plurals(self):
        for many, one in [("boxes", "box"), ("knives", "knife"), ("wolves", "wolf"), ("bookshelves", "bookshelf"),
                          ("leaves", "leaf"), ("loaves", "loaf"), ("scarves", "scarf"), ("dishes", "dish"),
                          ("torches", "torch"), ("axes", "axe"), ("stoves", "stove"), ("shoes", "shoe"),
                          ("sleeves", "sleeve"), ("houses", "house")]:
            self.assertEqual(I.words(many), {one})
        for w in ("glass", "dress", "cactus", "bus", "lens", "chess", "cloche", "axe"):
            self.assertEqual(I.words(w), {w[:-1]} if w in ("cactus", "lens") else {w})       # (as stored in the tags)
        self.assertEqual(pick("wine glasses", "wine glass"), "wine glass")
        self.assertEqual(pick("glasses", "glass", setting="a restaurant"), "glass")
        self.assertIsNone(pick("glasses", "glass"))                           # the stock eyeglasses
        self.assertIsNone(pick("dishes", "satelliteDish"))
        self.assertEqual(pick("bush", "Bushes", "Green Bush"), "Green Bush")
        self.assertEqual(pick("bushes", "Bushes", "Green Bush"), "Bushes")

    def test_tags_stored_before(self):
        box = {"id": "b", "name": "Old Boxes", "status": "ok", "format": "obj", "file": "x/b.obj", "tags": ["boxe", "old"],
               "height": 1.0, "width": 1.0}
        with mock.patch.object(I, "packs", return_value=[{"id": "p", "name": "p", "models": [box]}]), \
                mock.patch.object(I, "category_map", return_value={}):
            self.assertEqual(I.match("box")["name"], "Old Boxes")

    def test_a_flower_pot_is_not_for_cooking(self):
        cats = {"pot A": "Utensils", "pot B small": "Household"}
        self.assertEqual(pick("flower pot", *cats, cats=cats, setting="kitchen"), "pot B small")
        self.assertEqual(pick("pot", *cats, cats=cats, setting="kitchen"), "pot A")

    def test_the_plain_one_first(self):
        home = {"Mug with office tools": "Furniture"}                        # its category fits a bedroom better
        self.assertEqual(pick("mug", "Mug with office tools", "mug", cats=home, setting="bedroom"), "mug")
        self.assertEqual(pick("mug", "Mug with office tools"), "Mug with office tools")


class Glass(unittest.TestCase):
    def test_see_through_materials_are_blended(self):
        for name in ("bpy", "mathutils"):
            if name not in sys.modules:
                stub = type(sys)(name)
                stub.Vector = tuple
                self.enterContext(mock.patch.dict(sys.modules, {name: stub}))
        import blender_models as BM

        def mat(alpha, linked=False):
            node = NS(type="BSDF_PRINCIPLED", inputs={"Alpha": NS(is_linked=linked, default_value=alpha)})
            return NS(node_tree=NS(nodes=[node]), surface_render_method="DITHERED", use_transparency_overlap=True)
        mats = [mat(0.25), mat(1.0), mat(0.5, linked=True), None]
        BM.smooth_glass([NS(type="MESH", data=NS(materials=mats)), NS(type="EMPTY")])
        self.assertEqual([m.surface_render_method for m in mats[:3]], ["BLENDED", "DITHERED", "DITHERED"])


if __name__ == "__main__":
    unittest.main()
