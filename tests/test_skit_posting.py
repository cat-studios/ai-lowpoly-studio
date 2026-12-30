"""Skits beside the other videos (posting, Stats, learning, the Videos page): a video with skits/<key>.json and no episode.
Nothing is sent anywhere. python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import igaudio  # noqa: E402
import igpost  # noqa: E402
import igreply  # noqa: E402
import learn  # noqa: E402
import llm  # noqa: E402
import postiz  # noqa: E402
import schedule_web  # noqa: E402
import server as SV  # noqa: E402
import settings as S  # noqa: E402
import stats  # noqa: E402
import storage_web  # noqa: E402
import videos_web as W  # noqa: E402

KEY, GAME = "skit_cake_heist_20261230_120000", "gameplay_x_1"
EP = "skit_about_cats"                     # an ordinary episode whose title starts with "Skit"
SKIT = {"title": "Cake heist", "shape": "cake_heist", "characters": ["a", "b"],
        "shots": [{"line": "Who ate my cake?", "speaker": "a"}, {"line": "Not me.", "speaker": "b"}]}


class Skits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "output"
        for d in ("episodes", "skits", "output", f"build/{KEY}"):
            (self.root / d).mkdir(parents=True)
        S.write_json(self.root / "skits" / f"{KEY}.json", SKIT)
        S.write_json(self.root / "episodes" / f"{EP}.json", {"title": "Mine", "template": "myth", "shots": [{"line": "Hi."}]})
        S.write_json(self.root / "build" / KEY / "timing.json", {"total_frames": 900, "fps": 30})
        S.write_json(self.out / "labels.json", {KEY: "Cake heist", GAME: "A game"})
        S.write_json(self.out / f"{KEY}_check.json", {"issues": [{"level": "warn", "kind": "voice", "what": "x", "shots": []}]})
        for k in (KEY, GAME, EP):
            (self.out / f"{k}.mp4").write_bytes(b"v")
        S.write_json(self.root / "songs.json", [{"id": "7", "title": "S", "artist": "B", "seconds": 60}])
        for obj, name, val in ((SV, "ROOT", self.root), (SV, "EPISODES", self.root / "episodes"), (SV, "OUTPUT", self.out),
                               (W, "LABELS_FILE", self.out / "labels.json"), (stats, "ROOT", self.root),
                               (stats, "STORE", self.root / "stats.json"), (postiz, "ROOT", self.root), (igreply, "ROOT", self.root),
                               (igpost, "ROOT", self.root), (igpost, "OUT", self.out), (igpost, "STORE", self.out / "instagram.json"),
                               (igaudio, "STORE", self.root / "songs.json"), (igreply, "cfg", lambda: {})):
            p = mock.patch.object(obj, name, val)
            p.start()
            self.addCleanup(p.stop)

    def test_the_captions_are_about_its_own_lines(self):
        self.assertEqual(postiz.episode_for(KEY), SKIT)
        self.assertEqual(postiz.episode_for(EP)["title"], "Mine")
        self.assertEqual(postiz.episode_for(GAME), {"title": "A game", "shots": []})
        with mock.patch.object(llm, "social_copy", return_value={}) as ai:
            text = postiz.captions(KEY, [{"id": "ig", "identifier": "instagram"}], log=lambda *_: None)["ig"]
        self.assertEqual(ai.call_args.args[2:], ("Cake heist", ["Who ate my cake?", "Not me."]))
        self.assertIn("Cake heist", text["content"])
        self.assertNotIn("DM you", text["content"])                 # no keyword nobody answers
        self.assertNotIn(KEY, igreply.videos_with_cta())
        self.assertEqual(igreply.file_for(KEY, "youtube", self.out), self.out / f"{KEY}.mp4")

    def test_it_is_posted_without_a_song_unless_one_is_picked(self):
        h = mock.Mock()
        for key, want in ((KEY, ""), (EP, "auto"), (GAME, "auto")):
            with mock.patch.object(igpost, "caption", return_value={"caption": "c", "comment": ""}), \
                    mock.patch.object(igpost, "probe", side_effect=OSError), mock.patch.object(igreply, "creds", return_value=("", "")):
                self.assertEqual(schedule_web.spec_for(key, "instagram")["music"], want)      # calendar, Post everywhere
                h.body_json.return_value = {"video": key}
                W.handle(h, "POST", ["instagram", "prepare"])                             # the Instagram box
            self.assertEqual(h.send_json.call_args.args[0]["defaults"]["music"], want)
        self.assertEqual(igaudio.choose("7", {})["id"], "7")

    def test_stats_know_it_and_learning_leaves_it_out(self):
        f = stats.facts(KEY)
        self.assertEqual((f["template"], f["title"], f["hook"], f["seconds"]), ("skit", "Cake heist", "Who ate my cake?", 30.0))
        self.assertEqual([stats.facts(k)["template"] for k in (EP, GAME, "other")], ["myth", "gameplay", "what_if"])
        rows = [{"key": k, **stats.facts(k), "views": 100, "published": "2026-01-01T00:00:00+0000"} for k in (KEY, EP, GAME)]
        self.assertEqual([r["key"] for r, _ in learn.scores(rows)], [EP])
        for r in rows:
            r["published"] = None                                  # posted, too young to count
        with mock.patch.object(learn, "_posts", return_value={}):
            self.assertEqual(learn.report(rows)["waiting"], 1)
        S.write_json(stats.STORE, {"videos": {k: {"yt": {"views": 5}} for k in (KEY, EP, GAME)}})
        self.assertEqual([(e["value"], e["videos"]) for e in stats.summary()["yt_by_hook"]], [("?", 1)])

    def test_the_videos_page_shows_it_and_delete_moves_its_lines_too(self):
        h = mock.Mock()
        W.handle(h, "GET", ["videos"])
        v = next(v for v in h.send_json.call_args.args[0] if v["key"] == KEY)
        self.assertEqual((v["title"], v["episode"], v["check"][0]["kind"]), ("Cake heist", None, "voice"))
        W.delete_video(GAME)
        W.delete_video(EP)
        self.assertFalse((self.root / "skits" / ".trash").exists())
        self.assertTrue((self.root / "episodes" / f"{EP}.json").exists())
        W.delete_video(KEY)
        self.assertEqual(list((self.root / "skits").glob("*.json")), [])
        kept, = (self.root / "skits" / ".trash").iterdir()
        self.assertTrue(kept.name.startswith(KEY + "-"))
        self.assertEqual(S.read_json(kept, {}), SKIT)
        self.assertEqual(stats.facts(KEY)["template"], "skit")      # its posts still aren't learned from
        self.assertIn("skits/.trash", [p["path"] for p in storage_web.group(self.root, "trash")["parts"]])

    def test_an_earlier_version_goes_without_the_lines(self):
        (self.out / "previous").mkdir()
        (self.out / "previous" / f"{KEY}-20261230-130000.mp4").write_bytes(b"v")
        W.delete_video(f"previous/{KEY}-20261230-130000")
        self.assertTrue((self.root / "skits" / f"{KEY}.json").exists())

    def test_clean_up_keeps_what_a_skit_needs(self):
        (self.root / "build" / KEY / "frames").mkdir()
        (self.root / "build" / KEY / "frames" / "0001.png").write_bytes(b"p")
        (self.root / "build" / "skit_people").mkdir()
        (self.root / "build" / "skit_people" / "a-1-2.blend").write_bytes(b"b")
        storage_web.clean(self.root, "leftover")
        self.assertTrue((self.root / "build" / KEY / "frames" / "0001.png").exists())
        storage_web.clean(self.root, "frames")
        self.assertFalse((self.root / "build" / KEY / "frames").exists())
        self.assertTrue((self.root / "build" / "skit_people" / "a-1-2.blend").exists())
        self.assertTrue((self.root / "build" / KEY / "timing.json").exists())


if __name__ == "__main__":
    unittest.main()
