"""🎵 Songs from Instagram's library on Reels (pipeline/igaudio.py) - nothing is sent anywhere."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import igaudio  # noqa: E402
import igpost  # noqa: E402
import igreply  # noqa: E402

quiet = lambda *_: None  # noqa: E731


class List(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(igaudio, "STORE", Path(d.name) / "songs.json"),
                  mock.patch.object(igreply, "cfg", return_value={"token": "EAAx", "user_id": "9", "music_volume": 20})):
            p.start()
            self.addCleanup(p.stop)

    def test_search_keeps_what_the_page_needs(self):
        ans = {"audio": [{"audio_id": "11", "title": "Song", "display_artist": "Band", "duration_in_ms": 61500}, {"title": "no id"}]}
        with mock.patch.object(igreply, "_call", return_value=ans) as c:
            got = igaudio.search(" cat ")
        self.assertEqual([(s["id"], s["artist"], s["seconds"]) for s in got], [("11", "Band", 62)])
        self.assertEqual(c.call_args.kwargs, {"audio_type": "music", "user_id": "9", "search_query": "cat"})

    def test_instagram_login_tokens_are_told(self):
        with mock.patch.object(igreply, "creds", return_value=("IGx", "9")), self.assertRaises(igreply.IgError):
            igaudio.search("x")

    def test_auto_takes_the_one_used_longest_ago(self):
        self.assertEqual((igaudio.default(), igaudio.choose("auto", {})), ("", None))
        for i in ("1", "2", "3"):
            igaudio.add({"id": i, "title": f"s{i}"})
        igaudio.add({"id": "1", "title": "again"})                    # no doubles
        self.assertEqual(len(igaudio.songs()), 3)
        posts = {"v1": [{"at": 50, "song": {"id": "2"}}], "v2": [{"at": 90, "song": {"id": "3"}}, {"at": 95}], "v3": [{"at": 10, "song": {"id": "1"}}]}
        self.assertEqual(igaudio.choose("auto", posts)["id"], "1")
        self.assertEqual(igaudio.choose("3", posts)["id"], "3")
        self.assertIsNone(igaudio.choose("", posts))
        self.assertEqual(igaudio.default(), "auto")
        with self.assertRaises(ValueError):
            igaudio.add({"id": "../x"})

    def test_container_gets_it_and_a_refused_automatic_one_is_left_out(self):
        song = {"id": "1", "title": "S", "artist": "B"}
        body = igpost.container_body({"song": song}, "https://z/v.mp4")
        self.assertEqual(body["audio_configuration"], {"audio_id": "1", "audio_volume": 20, "video_volume": 100})
        sent = []

        def call(path, token, body):
            sent.append(body)
            if "audio_configuration" in body:
                raise igreply.IgError("no")
            return {"id": "c"}
        with mock.patch.object(igreply, "_json_call", call):
            spec = {"song": dict(song, auto=True)}
            self.assertEqual(igpost.create_container("9", "EAAx", spec, "u", quiet), {"id": "c"})
            self.assertNotIn("song", spec)
            with self.assertRaises(igpost.PostError):                  # picked by hand: you decide
                igpost.create_container("9", "EAAx", {"song": song}, "u", quiet)


if __name__ == "__main__":
    unittest.main()
