"""Postiz drafts: at most 5 hashtags, a first comment where the platform has comments, the cover as the thumbnail.
Nothing is sent: the Postiz calls are mocked. python -m unittest discover tests"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import postiz as P  # noqa: E402

CHANS = [{"id": "ig", "name": "IG", "identifier": "instagram-standalone"},
         {"id": "tt", "name": "TT", "identifier": "tiktok"},
         {"id": "yt", "name": "YT", "identifier": "youtube"}]
AI = {"caption": "Clouds weigh tons!", "hashtags": [f"#tag{i}" for i in range(10)], "youtube_title": "How heavy?",
      "comment": "Would you hug a cloud?"}


def cfg(**kw):
    c = {"url": "http://x", "api_key": "k", "extra_hashtags": "#catgirl",
         "channels": {ch["id"]: {"enabled": True} for ch in CHANS}}
    c.update(kw)
    return c


class Captions(unittest.TestCase):
    def caps(self, **kw):
        import llm
        with mock.patch.object(P, "cfg", return_value=cfg(**kw)), \
                mock.patch.object(llm, "social_copy", return_value=AI), \
                mock.patch.object(P, "episode_for", return_value={"title": "How heavy is a cloud?", "shots": []}):
            return P.captions("v", CHANS, log=lambda *a: None)

    def test_five_hashtags_and_comment(self):
        out = self.caps()
        for cid in ("ig", "tt", "yt"):
            self.assertEqual(out[cid]["content"].count("#"), 5, out[cid]["content"])
        self.assertIn("#catgirl", out["ig"]["content"])        # your own tags are never crowded out
        self.assertTrue(out["yt"]["content"].endswith("#shorts #catgirl #tag0 #tag1 #tag2"))
        self.assertEqual(out["ig"]["comment"], "Would you hug a cloud?")
        self.assertNotIn("comment", out["tt"])                 # TikTok / YouTube have no comment part
        self.assertNotIn("comment", out["yt"])

    def test_no_stars_round_a_stressed_word(self):
        """"What's *your* biggest..." went out with its stars (2027-01-02); only Discord makes them bold."""
        with mock.patch.dict(AI, caption="What's *your* biggest **secret wish**?", comment="*Be honest!*", discord="**New:** *wow*"):
            out = self.caps()
        self.assertTrue(out["ig"]["content"].startswith("What's your biggest secret wish?"), out["ig"]["content"])
        self.assertEqual(out["ig"]["comment"], "Be honest!")
        self.assertEqual(P.plain("**A really *big* deal**"), "A really big deal")
        for same in ("M*A*S*H", "2 * 3 * 4", "a 5* hotel", "***", "one * alone"):
            self.assertEqual(P.plain(same), same)

    def test_own_comment_and_off(self):
        self.assertEqual(self.caps(first_comment="More: {title}")["ig"]["comment"], "More: How heavy is a cloud?")
        self.assertNotIn("comment", self.caps(first_comment_on=False)["ig"])
        self.assertNotIn("#", self.caps(max_hashtags=0)["ig"]["content"])


class Gameplay(unittest.TestCase):
    """A video cut from a recording has no episode: its name is in output/labels.json, and nobody knows what is in it."""
    KEY = "gameplay_x_261226_120000"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = mock.patch.object(P, "ROOT", Path(tmp.name))
        root.start()
        self.addCleanup(root.stop)
        P.S.write_json(P.ROOT / "output" / "labels.json", {self.KEY: "X®: best moments", "old_one": "My name"})

    def test_the_name_is_the_label(self):
        self.assertEqual(P.episode_for(self.KEY), {"title": "X®: best moments", "shots": []})
        self.assertEqual(P.episode_for("gameplay_y_1"), {"title": "gameplay y 1", "shots": []})
        P.S.write_json(P.ROOT / "episodes" / "old_one.json", {"title": "Its script", "shots": []})
        self.assertEqual(P.episode_for("old_one")["title"], "Its script")

    def test_the_ai_makes_nothing_up(self):
        import llm
        with mock.patch.object(P, "cfg", return_value=cfg()), mock.patch.object(llm, "social_copy", return_value=AI) as ai:
            out = P.captions(self.KEY, CHANS, log=lambda *a: None)
            ai.assert_not_called()
            P.captions("old_one", CHANS, log=lambda *a: None)
            ai.assert_called_once()
        self.assertTrue(out["ig"]["content"].startswith("X®: best moments"))
        self.assertIn("#gaming", out["ig"]["content"])
        self.assertNotIn("#catgirl", out["ig"]["content"])       # she isn't in it
        with mock.patch.object(P, "cfg", return_value=cfg(extra_hashtags="#catgirl #mychannel")):
            self.assertIn("#mychannel", P.captions(self.KEY, CHANS, log=lambda *a: None)["ig"]["content"])
        self.assertEqual(out["yt"]["title"], "X®: best moments")
        self.assertTrue(out["ig"]["comment"])


class Draft(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "output").mkdir()
        (self.tmp / "build" / "v").mkdir(parents=True)
        (self.tmp / "output" / "v.mp4").write_bytes(b"x")
        (self.tmp / "output" / "v_cover.jpg").write_bytes(b"x")
        (self.tmp / "build" / "v" / "cover.json").write_text(json.dumps({"shot": 1}))
        (self.tmp / "build" / "v" / "timing.json").write_text(json.dumps(
            {"fps": 24, "shots": [{"f0": 0, "n": 48}, {"f0": 48, "n": 48}]}))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_draft(self, **kw):
        sent = []

        def req(method, path, body=None, **k):
            if path == "/integrations":
                return CHANS
            if path == "/posts":
                sent.append(body)
            return {"ok": 1}
        ups = iter([{"id": "vid", "path": "https://p/v.mp4"}, {"id": "pic", "path": "https://p/c.jpg"}])
        texts = {"ig": {"content": "hi", "comment": "Which one?"}, "tt": {"content": "hi", "title": "t"},
                 "yt": {"content": "hi", "title": "tt", "tags": []}}
        with mock.patch.object(P, "ROOT", self.tmp), mock.patch.object(P, "cfg", return_value=cfg(**kw)), \
                mock.patch.object(P, "USED_SLOTS", self.tmp / "slots.json"), \
                mock.patch.object(P, "_req", side_effect=req), \
                mock.patch.object(P, "upload", side_effect=lambda *a, **k: next(ups)), \
                mock.patch("progress.report"), mock.patch.dict(sys.modules, {"stats": mock.Mock()}):
            P.draft("v", texts, log=lambda *a: None)
        return {p["integration"]["id"]: p for p in sent[0]["posts"]}

    def test_cover_and_comment(self):
        posts = self.run_draft()
        media = posts["ig"]["value"][0]["image"][0]
        self.assertEqual(media["thumbnail"], "https://p/c.jpg")
        self.assertEqual(media["thumbnailTimestamp"], 3000)    # shot 1's middle: frame 72 at 24 fps
        self.assertEqual(posts["ig"]["value"][1], {"content": "Which one?", "image": []})
        self.assertEqual(len(posts["tt"]["value"]), 1)
        self.assertEqual(posts["yt"]["settings"]["thumbnail"], {"id": "pic", "path": "https://p/c.jpg"})

    def test_frame_only(self):
        posts = self.run_draft(cover="frame")
        media = posts["ig"]["value"][0]["image"][0]
        self.assertNotIn("thumbnail", media)
        self.assertEqual(media["thumbnailTimestamp"], 3000)
        self.assertNotIn("thumbnail", posts["yt"]["settings"])


class When(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def slot(self, answers):
        def req(method, path, *a, **k):
            return {"date": answers[path.rsplit("/", 1)[1]]}
        with mock.patch.object(P, "_req", side_effect=req), mock.patch.object(P, "USED_SLOTS", self.tmp / "s.json"):
            return P.next_slot(cfg(), list(answers), log=lambda *a: None)

    def test_latest_of_the_channels_and_not_twice(self):
        when, how = self.slot({"ig": "2030-01-05T10:00:00.000Z", "yt": "2030-01-05T18:00:00.000Z"})
        self.assertEqual((P.iso(when), how), ("2030-01-05T18:00:00.000Z", "slot"))
        with mock.patch.object(P, "USED_SLOTS", self.tmp / "s.json"):
            P._remember(when)                                  # this studio's own draft has it now
        when, _ = self.slot({"ig": "2030-01-05T18:00:00.000Z"})
        self.assertEqual(P.iso(when), "2030-01-06T18:00:00.000Z")

    def test_no_slots_and_dates(self):
        with mock.patch.object(P, "_req", side_effect=P.PostizError("404")):
            _, how = P.next_slot(cfg(), ["ig"], log=lambda *a: None)
        self.assertEqual(how, "default")
        self.assertEqual(P.iso(P.parse_date("2030-01-05T19:30:00+02:00")), "2030-01-05T17:30:00.000Z")
        self.assertIsNone(P.parse_date("soon"))

    def test_facebook(self):
        s = P.settings_for("facebook", "facebook", {"title": "How heavy?"}, {})
        self.assertEqual(s, {"__type": "facebook", "post_type": "post", "title": "How heavy?"})


if __name__ == "__main__":
    unittest.main()
