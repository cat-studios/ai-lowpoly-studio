"""The closet: a base model is never drawn without clothes, clothed models are left alone, videos keep what they wore."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import closet as C  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402

SKIN = {"N00_000_00_Body_00_SKIN (Instance)": 6946, "N00_000_00_Face_00_SKIN (Instance)": 3660}
BASE = {**SKIN, "N00_010_01_Onepiece_00_CLOTH (Instance)": 2, "Accessory_CatEar_01_CLOTH (Instance)": 640}
CLOTHED = {**BASE, "N00_004_01_Tops_01_CLOTH (Instance)": 674}


def vrm(path, materials):
    g = {"materials": [{"name": n} for n in materials], "accessors": [{"count": 3 * t} for t in materials.values()],
         "meshes": [{"primitives": [{"material": i, "indices": i, "attributes": {}} for i in range(len(materials))]}]}
    raw = json.dumps(g).encode()
    path.write_bytes(b"glTF" + struct.pack("<II", 2, 20 + len(raw)) + struct.pack("<II", len(raw), 0x4E4F534A) + raw)
    return path


def blend(path, materials):
    """What closet looks for in a .blend: the names of its materials."""
    path.write_bytes(b"BLENDER" + b"".join(b"MA" + n.split(" (")[0].encode() + b"\0" for n in materials))
    return path


class Closet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.chars = self.dir / "characters"
        self.chars.mkdir()
        self.sewn, self.fail = [], set()
        for target, name, value in ((C, "sew", True), (C, "_failed", {}), (C, "CLOSET", self.dir / "closet"), (S, "CHAR_DIR", self.chars), (C, "_run", self.run_)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        S.write_json(C.CLOSET / "patterns" / "catalogue.json", {
            oid: {"name": oid.title(), "group": "women", "words": ["sea"], **({"default_for": "star"} if oid == "own" else {})}
            for oid in ("own", "one", "two", "three", C.PLAIN)})
        self.character("kit", BASE)
        self.log = []

    def character(self, cid, materials, **more):
        vrm(self.chars / f"{cid}.vrm", materials)
        blend(self.chars / f"{cid}.blend", materials)
        S.write_json(self.chars / f"{cid}.json", {"name": cid.title(), "model": str(self.chars / f"{cid}.blend"), **more})

    def run_(self, what, *args):
        """Blender's part: writes what each step would."""
        if what == "Sewing":
            pattern, out = args[-2:]
            self.sewn.append(pattern)
            if pattern in self.fail:
                raise RuntimeError("Sewing failed: a seam broke")
            vrm(Path(out), CLOTHED)
            return "SEWN"
        blend(Path(args[-1]), CLOTHED)
        return ""

    def dress(self, cid="kit", **ep):
        return C.dress({**S.load_character(cid)}, ep, log=self.log.append)

    def test_a_base_is_told_from_a_clothed_model(self):
        for materials, bare in ((BASE, True), (CLOTHED, False), ({"N00_000_00_Body_00_SKIN": 34582}, False),
                                ({**SKIN, "N00_010_01_Onepiece_00_CLOTH": 900}, False)):
            with self.subTest(materials):
                self.assertEqual(C.bare(vrm(self.dir / f"{len(materials)}{sum(materials.values())}.vrm", materials)), bare)

    def test_a_base_never_keeps_its_own_model(self):
        p = self.dress()
        self.assertEqual(p["outfit"], C.PLAIN)
        self.assertFalse(C._drawn_bare(p["model"]))
        self.assertFalse(C.bare(Path(p["model"]).with_suffix(".vrm")))         # the skits read the .vrm beside it

    def test_when_nothing_can_be_sewn_the_placeholder_plays(self):
        self.fail = {"one", C.PLAIN}
        self.assertEqual(self.dress(outfits={"kit": "one"})["model"], "placeholder")
        self.assertIn("never shown", self.log[-1])

    def test_an_outfit_that_came_out_empty_is_not_used(self):
        with mock.patch.object(C, "_run", lambda what, *a: vrm(Path(a[-1]), BASE) and "SEWN"):
            self.assertEqual(self.dress()["model"], "placeholder")

    def test_a_clothed_model_is_left_alone(self):
        self.character("old", CLOTHED)
        before = S.load_character("old")
        self.assertEqual(self.dress("old", outfits={"old": "one"}), before)
        self.assertEqual(self.sewn, [])

    def test_episode_then_profile_then_own_default_then_plain(self):
        self.character("star", BASE)
        self.assertEqual(self.dress("star")["outfit"], "own")
        self.character("star", BASE, outfit="one")
        self.assertEqual(self.dress("star")["outfit"], "one")
        self.assertEqual(self.dress("star", outfits={"star": "two"})["outfit"], "two")
        self.fail = {"three"}
        self.assertEqual(self.dress("star", outfits={"star": "three"})["outfit"], "one")
        self.assertIn("a seam broke", " ".join(self.log))

    def test_when_the_videos_outfit_fails_the_chosen_default_is_next(self):
        """The page shows this order too: episode, profile, own default, plain."""
        self.character("star", BASE, outfit="one")
        self.fail = {"three"}
        for asked in ("three", "deleted"):
            self.assertEqual(self.dress("star", outfits={"star": asked})["outfit"], "one")
        self.fail = {"three", "one"}
        self.character("star", {**BASE, "N00_000_Hair_00_HAIR": 9}, outfit="one")       # (another body: nothing sewn for it yet)
        self.assertEqual(self.dress("star", outfits={"star": "three"})["outfit"], "own")

    def test_sewn_once_and_again_for_another_body(self):
        first = self.dress()["model"]
        self.assertEqual(self.dress()["model"], first)
        self.assertEqual(self.sewn, [C.PLAIN])
        self.character("kit", {**BASE, "N00_000_Hair_00_HAIR": 9})
        self.assertNotEqual(self.dress()["model"], first)

    def test_nothing_half_made_stays(self):
        self.fail = {C.PLAIN}
        self.dress()
        self.assertEqual([f.name for f in (self.dir / "closet").rglob("*") if ".part" in f.name or f.suffix == ".lock"], [])

    def test_the_first_render_writes_down_what_was_worn(self):
        path = self.dir / "ep.json"
        S.write_json(path, {"title": "t", "outfits": {"b": "two"}})
        ep = {"character": {"id": "a", "outfit": "one", "dressed": True}, "co_stars": [{"id": "b", "outfit": "two", "dressed": True},
                                                                                        {"id": "c", "outfit": "three"}]}
        R.keep_outfits(ep, path)
        self.assertEqual(ep["outfits"], {"a": "one", "b": "two"})
        self.assertEqual(S.read_json(path, {})["outfits"], {"a": "one", "b": "two"})
        clothed = {"character": {"id": "a"}, "co_stars": []}                  # no base in it: nothing changes, no new frames
        R.keep_outfits(clothed, path)
        self.assertNotIn("outfits", clothed)

    def test_the_blend_that_is_filmed_decides_not_the_vrm_beside_it(self):
        (self.chars / "kit.vrm").unlink()                                       # an upload moves it away first
        self.assertEqual(self.dress()["model"], "placeholder")
        vrm(self.chars / "kit.vrm", CLOTHED)                                    # the new one is there, the import still runs
        self.assertEqual(self.dress()["model"], "placeholder")
        self.assertEqual(self.sewn, [])

    def test_shoes_alone_are_no_clothes(self):
        self.character("kit", {**BASE, "N00_006_01_Shoes_01_CLOTH": 398})
        self.assertEqual(self.dress()["outfit"], C.PLAIN)

    def test_a_dress_is_told_from_the_empty_leftover_of_a_base(self):
        self.character("kit", {**BASE, "N00_010_01_Onepiece_00_CLOTH (Instance)": 900})
        self.assertFalse(C.is_base("kit"))

    def test_when_nobody_can_tell_the_user_decides_and_until_then_a_stand_in_plays(self):
        for materials in ({"N00_000_00_Body_00_SKIN": 34582}, {"Somebody_elses_body": 9000}):
            with self.subTest(materials):
                self.character("kit", materials)
                self.assertIsNone(C.is_base("kit"))
                self.assertEqual(self.dress()["model"], "placeholder")
                self.assertIn("nobody can tell", self.log[-1])
                self.character("kit", materials, clothes=True)
                self.assertIs(C.is_base("kit"), False)
                self.assertEqual(self.dress(), S.load_character("kit"))
                self.character("kit", materials, clothes=False)
                self.assertIs(C.is_base("kit"), True)
                self.assertNotEqual(self.dress()["model"], S.load_character("kit")["model"])

    def test_the_users_answer_counts_only_when_nobody_can_tell(self):
        self.character("kit", BASE, clothes=True)
        self.assertIs(C.is_base("kit"), True)
        self.character("kit", CLOTHED, clothes=False)
        self.assertIs(C.is_base("kit"), False)

    def test_clothes_are_seen_even_without_a_face_skin(self):
        self.character("kit", {"N00_004_01_Tops_01_CLOTH": 674})
        self.assertIs(C.is_base("kit"), False)

    def test_a_failure_today_isnt_written_into_the_video(self):
        self.fail = {"one"}
        p = self.dress(outfits={"kit": "one"})
        self.assertEqual((p["outfit"], p.get("dressed")), (C.PLAIN, None))
        self.dress(outfits={"kit": "one"})
        self.assertEqual(self.sewn.count("one"), 1)                             # and not tried again and again
        self.assertTrue(self.dress(outfits={"kit": "two"})["dressed"])

    def test_the_web_server_never_sews(self):
        with mock.patch.object(C, "sew", False):
            self.assertEqual(self.dress()["outfit"], C.PLAIN)
        self.assertEqual(self.sewn, [])
        self.assertIn("closet.sew = False", (ROOT / "web" / "server.py").read_text(encoding="utf-8"))

    def test_a_stopped_jobs_lock_is_taken_over_a_running_ones_not(self):
        lock = C.CLOSET / "fitted" / ".x.lock"
        lock.parent.mkdir(parents=True)
        lock.write_text("999999", encoding="ascii")
        with mock.patch.object(C, "_running", lambda pid: False), C._alone("x"):
            self.assertTrue(lock.exists())
        self.assertFalse(lock.exists())
        lock.write_text("999999", encoding="ascii")
        waits = mock.Mock(side_effect=InterruptedError)
        with mock.patch.object(C, "_running", lambda pid: True), mock.patch.object(C.time, "sleep", waits):
            with self.assertRaises(InterruptedError), C._alone("x"):
                pass
        self.assertEqual(lock.read_text(encoding="ascii"), "999999")

    def test_a_lock_that_is_being_read_is_still_released(self):
        lock, tries, unlink = C.CLOSET / "fitted" / ".x.lock", [], Path.unlink

        def busy(path, *a, **k):
            tries.append(path)
            if len(tries) < 3:
                raise PermissionError(32, "used by another process")
            return unlink(path, *a, **k)
        with mock.patch.object(Path, "unlink", busy), C._alone("x"):
            pass
        self.assertFalse(lock.exists())
        self.assertEqual(len(tries), 3)

    def test_another_jobs_lock_stays(self):
        lock = C.CLOSET / "fitted" / ".x.lock"
        with C._alone("x"):
            lock.write_text("1", encoding="ascii")
        self.assertEqual(lock.read_text(encoding="ascii"), "1")

    def test_an_actors_base_model_is_dressed_too(self):
        src = (ROOT / "pipeline" / "run_episode.py").read_text(encoding="utf-8")
        i = src.index('if act["kind"] == "rigged":')
        self.assertLess(src.index("closet.dress(", i), src.index('info["actor_model"] =', i))

    def test_imported_people_have_the_arm_and_knee_room_too(self):
        """ModelRig doesn't run VRoidRig.__init__, but writes its poses with VRoidRig.write."""
        src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        body = src[src.index("class VRoidRig:"):]
        self.assertIn("arm_out, knees_meet = 0.0, math.inf", body[:body.index("def __init__")])

    def test_an_open_editor_isnt_in_the_way_of_what_they_wore(self):
        sys.path.insert(0, str(ROOT / "web"))
        import episode_edit
        base = {"set": "park", "shots": []}
        disk, ep = {**base, "outfits": {"kit": "one", "b": "two"}}, {**base, "shots": [], "outfits": {"kit": "three"}}
        self.assertTrue(episode_edit.catch_up(base, disk, ep, set()))
        self.assertEqual(ep["outfits"], {"kit": "three", "b": "two"})

    def test_deleting(self):
        (C.CLOSET / "one" / "kit").mkdir(parents=True)
        (C.CLOSET / "one" / "kit" / "front.png").write_bytes(b"x")
        self.assertEqual(C.get("one")["tried"], ["kit"])
        C.delete("one")
        self.assertIsNone(C.get("one"))
        self.assertTrue(list((C.CLOSET / ".trash").glob("one-*/kit/front.png")))
        self.character("kit", BASE, outfit="two")
        for oid in ("two", C.PLAIN, "nothing"):
            with self.assertRaises(ValueError):
                C.delete(oid)
        self.assertEqual(self.dress(outfits={"kit": "one"})["outfit"], "two")
        self.assertEqual([(o["id"], o["name"]) for o in C.trash()], [("one", "One")])
        C.restore("one")
        self.assertEqual((C.get("one")["tried"], C.trash()), (["kit"], []))
        for oid in ("one", "../characters"):
            with self.assertRaises(ValueError):
                C.restore(oid)

    def test_without_the_private_patterns_nobody_is_shown_bare(self):
        (C.CLOSET / "patterns" / "catalogue.json").unlink()
        self.assertEqual(self.dress()["model"], "placeholder")

    def test_no_clothes_in_the_public_repo(self):
        """The user: the clothing stays private. Everything under assets/closet is ignored by git."""
        self.assertIn("assets/closet/*", (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())
        self.assertFalse((ROOT / "pipeline" / "closet_patterns").exists())


if __name__ == "__main__":
    unittest.main()
