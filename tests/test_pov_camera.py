"""POV videos: where the camera really is, built in Blender - in front of her, whoever speaks, whatever she does."""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import animlib  # noqa: E402
import autodirect as AD  # noqa: E402
import run_episode as R  # noqa: E402
import templates as T  # noqa: E402

BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
SCRIPT = """[sad] You look so drained.
Twin: You had a long day.
Come here, let us help you.
Twin: We made you a pile of plushies!
[pat] There there, rest now.
An earthquake shakes the whole house!
[float_up] I am so happy I could fly away!
[celebrate] Yay, we did it!"""
# runs after blender_build in the same Blender: every frame's camera, and where each one's head is in it
PROBE = """
import bpy, json, sys
from bpy_extras.object_utils import world_to_camera_view

sc, out = bpy.context.scene, []
G = {g}
for si, (cam, f0, f1) in enumerate(G["SHOT_CAMS"]):
    for fr in range(f0, f1 + 1):
        sc.frame_set(fr)
        at = {{w: world_to_camera_view(sc, cam, t["rig"].aim_head.matrix_world.translation) for w, t in G["TRACKS"].items()}}
        her = G["TRACKS"]["main"]["loc"][fr]
        out.append(dict(si=si, off=list(cam.matrix_world.translation - her), at={{w: list(v) for w, v in at.items()}}))
json.dump(out, open({out!r}, "w"))
"""


def directed():
    return AD.direct(SCRIPT, "home", title="POV: long day", simple=True, speakers={"twin": "twin"}, **T.pacing("pov"))


class Pov(unittest.TestCase):
    def test_nothing_frames_it_as_a_two_shot(self):
        for s in directed()["shots"]:
            self.assertEqual(s["camera"], "pov")
            self.assertFalse({"both", "pair", "stroll", "talk_to"} & set(s))

    def test_no_dark_flash(self):
        shots = [{"beat_group": k, "camera": "pov"} for k in range(3)]
        times = [{"f0": 1}, {"f0": 11}, {"f0": 21}]
        self.assertEqual(len(R.flash_times(shots, times, 10, "mini_story")), 2)
        self.assertEqual(R.flash_times(shots, times, 10, "pov"), [])

    def test_the_pat_over_the_lens_is_only_for_pov(self):
        pat = animlib.validate(animlib.POV_PAT, "pat")
        self.assertEqual({k["R"] for k in pat["keys"]}, {"pov_pat_up", "pov_pat_down"})
        self.assertEqual({k["R"] for k in animlib.library()["pat"]["keys"]}, {"pat_up", "pat_down"})

    @unittest.skipUnless(BLENDER.exists(), "needs Blender")
    def test_the_camera_stays_your_eyes(self):
        r = directed()
        for s in r["shots"]:
            s.update(duration=1.0, talk=0.8, lead=0.0)
        ep = {"title": "", "template": "pov", "set": "home", "start": r["start"], "cast": r["cast"], "shots": r["shots"],
              "character": {"id": "main", "name": "A", "model": "placeholder"},
              "co_stars": [{"id": "twin", "name": "Twin", "model": "placeholder", "start": None}],
              "_language": "en", "audio_lead": 0.0, "fps": 12, "render_res": [216, 384], "_no_render": True, "glide": True}
        R.embed_set(ep)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "ep.json").write_text(json.dumps(ep, default=str), encoding="utf-8")
            # (the build's own names are gone once its script ends: the probe is run at its end)
            build = (ROOT / "pipeline" / "blender_build.py").as_posix()
            probe = PROBE.format(g="globals()", out=str(d / "out.json"))
            (d / "go.py").write_text(f"import sys\nsys.path.insert(0, {str(ROOT / 'pipeline')!r})\n__file__ = {build!r}\n"
                                     f"exec(compile(open({build!r}, encoding='utf-8').read(), {build!r}, 'exec'))\n{probe}",
                                     encoding="utf-8")
            p = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python", str(d / "go.py"), "--",
                                str(d / "ep.json"), str(d / "frames"), ""],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            self.assertTrue((d / "out.json").exists(), (p.stdout + p.stderr)[-3000:])
            frames = json.loads((d / "out.json").read_text())
        last = None
        for k, f in enumerate(frames):
            shot, (x, y, z) = ep["shots"][f["si"]], f["off"]
            where = (k, shot["line"], f)
            self.assertLess(math.hypot(x, y), 1.7, where)        # never the two-shot's 4 m, nor in front of the guest
            self.assertLess(y, -0.4, where)
            self.assertGreater(z, 0.9, where)                    # above her skirt, also while she hops and floats
            self.assertLess(z, 2.2, where)
            if shot.get("speaker"):
                u, v, depth = f["at"]["twin"]                    # your eyes turn to whoever speaks
                self.assertTrue(0.2 < u < 0.8 and 0.2 < v < 0.95 and depth > 0, where)
            if last is not None:                                 # no jump, not even at a cut (a quake shakes 6 cm)
                self.assertLess(math.dist(last, f["off"]), 0.45, where)
            last = f["off"]


if __name__ == "__main__":
    unittest.main()
