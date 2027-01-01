"""Real recorded sounds from Openverse (openverse.py, sfx.fetch_real, run_episode.real_sounds) - no network."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import openverse  # noqa: E402
import run_episode  # noqa: E402
import sfx  # noqa: E402


def setUpModule():
    tmp = tempfile.TemporaryDirectory()                  # the kept answers: never this PC's own
    unittest.addModuleCleanup(tmp.cleanup)
    kept = mock.patch.object(openverse, "KEPT", Path(tmp.name))
    kept.start()
    unittest.addModuleCleanup(kept.stop)


def hit(title, secs, lic="cc0"):
    return {"title": title, "duration": secs * 1000, "license": lic, "license_version": "1.0",
            "url": "https://cdn.example/x.mp3", "creator": "someone", "provider": "freesound",
            "foreign_landing_url": "https://freesound.org/x"}


class Find(unittest.TestCase):
    def test_best_match_cc0_only(self):
        res = [hit("Dog bark", 2), hit("Cat purring loud", 400), hit("Cat purr", 3, "by"), hit("Cat purring", 4)]
        with mock.patch.object(openverse, "_get", return_value={"results": res}) as g:
            r = openverse.find("a cat purring")
        self.assertEqual(r["title"], "Cat purring")              # the CC-BY one is never taken, the long one loses
        self.assertIn("license=cc0", g.call_args[0][0])

    def test_nothing_about_it(self):
        with mock.patch.object(openverse, "_get", return_value={"results": [hit("Dog bark", 2)]}):
            self.assertIsNone(openverse.find("cat purr"))

    def test_offline(self):
        with mock.patch.object(openverse, "_get", side_effect=OSError("no network")):
            self.assertIsNone(openverse.find("cat purr", log=lambda *_: None))


class RenderFetch(unittest.TestCase):
    def test_unknown_sound_becomes_a_slot_only_when_found(self):
        ep = {"shots": [{"sfx": " zz test purr"}, {"sfx": ["boom", "zzunknown"]}, {"line": "x"}]}
        got = []

        def fake_fetch(slot, desc, amb, ff, log):
            return Path("x.wav") if slot == "zz_test_purr" else None
        slots = dict(sfx.all_slots())
        with mock.patch.object(sfx, "fetch_real", side_effect=fake_fetch), \
                mock.patch.object(sfx, "path_for", return_value=None), \
                mock.patch.object(sfx, "add_custom_slot", side_effect=lambda n, *a: (got.append(n),
                                  slots.__setitem__(n, {"kind": "oneshot"}))), \
                mock.patch.object(sfx, "all_slots", side_effect=lambda: dict(slots)):
            run_episode.real_sounds(ep, "ffmpeg", log=lambda *_: None)
        self.assertEqual(got, ["zz_test_purr"])
        self.assertEqual(ep["shots"][0]["sfx"], "zz_test_purr")
        self.assertEqual(ep["shots"][1]["sfx"], ["boom", "zzunknown"])     # not found: left as it was
        self.assertNotIn("sfx", ep["shots"][2])

    def test_switch_off_and_previews(self):
        with mock.patch.object(sfx, "openverse_on", return_value=False):
            self.assertIsNone(sfx.fetch_real("x", "cat purr"))
        with mock.patch.object(sfx, "openverse_on", return_value=True), \
                mock.patch.dict("os.environ", {"STUDIO_PREVIEW": "1"}):
            self.assertIsNone(sfx.fetch_real("x", "cat purr"))


class ScriptSoundNames(unittest.TestCase):
    """[sfx: cat purr] was split on spaces: an empty sound and stray words (production test 2026-12-15)."""
    def test_director_keeps_the_whole_name(self):
        from direct_lines import parse_directions
        self.assertEqual(parse_directions("[happy, sfx: cat purr] Listen.", {})[0],
                         {"sfx": "cat_purr", "expression": "happy"})
        self.assertEqual(parse_directions("[sfx: boom, wide] x", {})[0], {"sfx": "boom", "camera": "wide"})
        self.assertEqual(parse_directions("[sfx:] x", {})[0], {"sfx": ""})         # none, as before

    def test_writer_cleanup_keeps_it(self):
        import llm
        out = llm.tidy_writer_lines(["[happy, sfx: cat purr] Listen to that."], {"name": "Lavender"})[0]
        self.assertEqual(out, ["[happy, sfx: cat purr] Listen to that."])


if __name__ == "__main__":
    unittest.main()
