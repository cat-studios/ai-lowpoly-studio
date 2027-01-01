"""The Sound page: its groups, the recordings the user kept, free recordings (Openverse is always faked here), Undo, how many
videos use a sound, and the page itself in Node. python -m unittest discover tests"""
import io
import json
import shutil
import sys
import tempfile
import time
import unittest
import urllib.error
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline"), str(ROOT / "tests")]
import assets_web as A  # noqa: E402
import openverse  # noqa: E402
import server as SV  # noqa: E402
import settings as S  # noqa: E402
import sfx  # noqa: E402
from test_pages_js import NODE, js as page  # noqa: E402

FFMPEG = shutil.which("ffmpeg")
RID = "0a1b2c3d-0000-4000-8000-000000000001"


def hit(title="Door creak", rid=RID, **more):
    return {"id": rid, "title": title, "duration": 2700, "license": "cc0", "license_version": "1.0", "url": "https://cdn.example/x.wav",
            "filetype": "wav", "creator": "someone", "provider": "freesound", "foreign_landing_url": "https://example.org/x", **more}


def tone(seconds=1):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"".join(int(9000 * (1 if i // 20 % 2 else -1)).to_bytes(2, "little", signed=True) for i in range(int(8000 * seconds))))
    return out.getvalue()


def too_many(wait=None):
    return urllib.error.HTTPError("x", 429, "Too Many Requests", {"Retry-After": wait} if wait else {}, None)


class Folders(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for obj, name, val in ((sfx, "CUSTOM", self.root / "custom"), (sfx, "CUSTOM_SLOTS", self.root / "custom_slots.json"), (sfx, "WAVES", self.root / "waves"),
                               (openverse, "KEPT", self.root / "openverse"), (S, "SETTINGS_FILE", self.root / "settings.json"), (SV, "MUSIC", self.root / "music"),
                               (SV, "EPISODES", self.root / "episodes"), (SV, "OUTPUT", self.root / "output"), (SV, "logs", mock.Mock())):
            p = mock.patch.object(obj, name, val)
            p.start()
            self.addCleanup(p.stop)
        for d in ("custom", "music", "episodes", "output"):
            (self.root / d).mkdir()
        self.net = mock.patch.object(openverse, "_get", side_effect=AssertionError("a request nobody asked for")).start()
        self.addCleanup(mock.patch.stopall)

    def ask(self, method, path, body=None):
        h = mock.Mock()
        h.body_json.return_value = body or {}
        h.fail.side_effect = lambda msg, status=400: (_ for _ in ()).throw(ValueError(msg))
        A.handle(h, method, path.split("/"))
        return h.send_json.call_args[0][0] if h.send_json.called else h.send_file.call_args[0][0]


class Groups(Folders):
    def test_every_kept_recording_is_on_the_page(self):
        rows = sfx.list_library()
        shown = {t.split("/")[-1].split("?")[0] for r in rows for t in r["takes"]}
        self.assertEqual({f.name for f in sfx.REAL.iterdir() if f.suffix != ".md"} - shown, set())
        wood = [r for r in rows if r["slot"].startswith("step_wood")]
        self.assertEqual([(r["slot"], r["group"], len(r["takes"])) for r in wood], [("step_wood", "people", 4)])
        self.assertEqual(sfx.path_for("step_wood").name, "step_wood_1.wav")                 # [sfx: step wood] plays

    def test_every_sound_has_a_group(self):
        sfx.add_custom_slot("purr", "Purr", "", group="people")
        sfx.add_custom_slot("old_one", "Old", "")                                           # made before there were groups
        sfx.add_custom_slot("amb_hall", "Hall", "", "ambience", "things")
        at = {k: s["group"] for k, s in sfx.all_slots().items()}
        self.assertEqual({at[k] for k in at}, set(sfx.GROUPS))
        self.assertEqual([at[k] for k in ("purr", "old_one", "amb_hall", "amb_rain", "boom", "page_turn")], ["people", "effects", "places", "places", "effects", "things"])
        self.ask("PUT", "sfx/old_one", {"group": "things"})
        self.assertEqual(sfx.all_slots()["old_one"]["group"], "things")
        for slot, group in (("boom", "people"), ("amb_hall", "things"), ("old_one", "music")):
            with self.assertRaises(ValueError):
                self.ask("PUT", f"sfx/{slot}", {"group": group})

    def test_a_kept_recording_is_never_overwritten_or_deleted(self):
        for call in (("DELETE", "sfx/page_turn"), ("POST", "sfx/slots", {"name": "page turn"})):
            with self.assertRaises(ValueError):
                self.ask(*call)


class Undo(Folders):
    def test_replaced_and_back(self):
        (sfx.CUSTOM / "boom.mp3").write_bytes(b"mine")
        (sfx.CUSTOM / "boom.json").write_text('{"description": "old"}')
        new = sfx.CUSTOM / ".boom.new.wav"
        new.write_bytes(b"new")
        was = json.loads(sfx._install("boom", new, {"source": "generated"}).with_suffix(".json").read_text())["was"]
        self.assertEqual(sfx.custom_file("boom").name, "boom.wav")
        self.ask("POST", "sfx/boom/restore", {"at": was})
        self.assertEqual((sfx.custom_file("boom").read_bytes(), sfx.list_library()[0]["description"]), (b"mine", "old"))
        self.assertIn(b"new", [f.read_bytes() for f in (sfx.CUSTOM / ".trash").iterdir()])       # nothing is ever lost
        at = self.ask("DELETE", "sfx/boom/custom")["undo"]
        self.assertIsNone(sfx.custom_file("boom"))
        sfx.put_back("boom", at)
        self.assertEqual(sfx.custom_file("boom").read_bytes(), b"mine")

    def test_deleted_and_back_with_its_words(self):
        sfx.add_custom_slot("purr", "Purr", "purr purring", group="people")
        (sfx.CUSTOM / "purr.ogg").write_bytes(b"p")
        before = sfx.all_slots()["purr"]
        at = self.ask("DELETE", "sfx/purr")["undo"]
        self.assertNotIn("purr", sfx.all_slots())
        self.ask("POST", "sfx/purr/restore", {"at": at})
        self.assertEqual((sfx.all_slots()["purr"], sfx.path_for("purr").read_bytes()), (before, b"p"))
        for slot, when in (("purr", "../x"), ("../purr", at)):
            with self.assertRaises(ValueError):
                sfx.put_back(slot, when)

    def test_music_and_the_default_come_back(self):
        (SV.MUSIC / "a b.mp3").write_bytes(b"m")
        cfg = S.load_settings()
        cfg["audio"]["default_music"], cfg["sfx"]["volume"] = "assets/music/a b.mp3", 0.11
        S.save_settings(cfg)
        undo = self.ask("DELETE", "music/a b.mp3")["undo"]
        self.assertEqual((S.load_settings()["audio"]["default_music"], list(SV.MUSIC.glob("*.mp3"))), ("", []))
        self.ask("POST", "music/restore", undo)
        cfg = S.load_settings()
        self.assertEqual((cfg["audio"]["default_music"], cfg["sfx"]["volume"], (SV.MUSIC / "a b.mp3").read_bytes()), ("assets/music/a b.mp3", 0.11, b"m"))


class Free(Folders):
    def look(self, q="door creak"):
        return self.ask("POST", "sfx/free-recordings", {"q": q})

    def test_one_search_is_asked_once_and_only_cc0_is_shown(self):
        self.net.side_effect = [{"results": [hit("Nothing like it", "0" * 36), hit(), hit("By", "1" * 36, license="by"), hit("Adult", "2" * 36, mature=True)]}]
        first = self.look()
        self.assertEqual([r["title"] for r in first["results"]], ["Door creak", "Nothing like it"])
        self.assertEqual(self.look("the door, creak!"), first)
        self.assertEqual(openverse.find("door creak")["id"], RID)                          # a render asks the same memory
        self.assertEqual(self.net.call_count, 1)
        self.assertIn("q=door+creak&license=cc0", self.net.call_args[0][0])

    def test_closed_means_nobody_asks(self):
        self.net.side_effect = [{"results": [hit()]}, too_many("7200")]
        self.look()
        shut = self.look("rain")
        self.assertEqual(shut["results"], [])
        self.assertAlmostEqual(shut["closed"], time.time() + 7200, delta=60)
        self.assertEqual(self.look("thunder")["closed"], shut["closed"])
        self.assertIsNone(openverse.find("thunder", log=lambda *_: None))
        with mock.patch.object(openverse, "FRESH", -1):                                     # an old answer is better than none
            self.assertEqual(len(self.look()["results"]), 1)
        self.assertEqual(self.net.call_count, 2)

    def test_closed_without_saying_how_long_is_a_day(self):
        self.net.side_effect = too_many()
        self.assertAlmostEqual(self.look()["closed"], time.time() + 86400, delta=60)

    def test_everyday_words_when_it_fails(self):
        self.net.side_effect = OSError("no network")
        with self.assertRaisesRegex(ValueError, "doesn't answer"):
            self.look()
        with self.assertRaisesRegex(ValueError, "English word"):
            self.look("???")

    def test_only_a_recording_that_was_found(self):
        self.net.side_effect = [{"results": [hit(url="http://192.168.0.1/x.wav")]}]
        self.look()
        for rid in (RID, "../../settings", None):                                           # not https; never found
            with self.assertRaises(ValueError):
                self.ask("POST", "sfx/free-recordings/listen", {"q": "door creak", "id": rid})
        self.assertEqual(self.net.call_count, 1)

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")
    def test_listen_then_keep(self):
        self.net.side_effect = [{"results": [hit()]}, tone()]
        self.look()
        url = self.ask("POST", "sfx/free-recordings/listen", {"q": "door creak", "id": RID})["url"]
        self.assertEqual(self.ask("GET", url[5:]), openverse.KEPT / f"{RID}.wav")
        keep = {"q": "door creak", "id": RID, "label": "Old wooden door", "words": "creak", "group": "things"}
        self.assertEqual([self.ask("POST", "sfx/free-recordings/keep", keep)["slot"] for _ in "ab"], ["old_wooden_door", "old_wooden_door_2"])
        self.assertEqual(self.net.call_count, 2)                                            # (downloaded once)
        row = next(r for r in sfx.list_library() if r["slot"] == "old_wooden_door")
        self.assertEqual((row["group"], row["words"], row["credit"]["license"], row["credit"]["page"], row["credit"]["id"]),
                         ("things", "creak", "CC0 1.0", "https://example.org/x", RID))
        self.assertEqual(sfx.trigger("It starts to creak"), "old_wooden_door")
        place = self.ask("POST", "sfx/free-recordings/keep", {**keep, "group": "places"})["slot"]
        self.assertEqual((place, sfx.all_slots()[place]["kind"]), ("amb_old_wooden_door", "ambience"))


class Uses(Folders):
    def ep(self, name, video=True, **more):
        (SV.EPISODES / f"{name}.json").write_text(json.dumps(more), encoding="utf-8")
        if video:
            (SV.OUTPUT / f"{name}.mp4").write_bytes(b"v")

    def test_counted_from_finished_videos(self):
        self.ep("a", set="r_x", music="assets/music/a.mp3", shots=[{"sfx": "boom"}, {"sfx": ["boom", "purr"]}, {"events": [{"who": "x", "do": "fall"}]}, {"sfx": ""}])
        self.ep("b", ambience="amb_rain", music="", shots=[{"sfx": "boom"}])
        self.ep("c", video=False, shots=[{"sfx": "boom"}])
        self.ep("d", set="beach", shots=[{"line": "Hi"}])
        rec = self.root / "r_x.json"
        rec.write_text('{"ambience": "amb_jazz_clink"}')
        with mock.patch("setgen.recipe_path", lambda sid: rec if sid == "r_x" else None):
            self.assertEqual(A.sound_uses(), {"boom": 2, "purr": 1, "stomp": 1, "amb_room": 1, "amb_rain": 1, "amb_waves": 1, "assets/music/a.mp3": 1})


class Wave(Folders):
    @unittest.skipUnless(FFMPEG, "needs ffmpeg")
    def test_made_once_and_again_when_the_file_changed(self):
        f = self.root / "x.wav"
        f.write_bytes(tone())
        one = sfx.wave_svg([f], FFMPEG)
        self.assertEqual(one.read_text().count("<rect"), 48)
        with mock.patch.object(sfx.subprocess, "run", side_effect=AssertionError("made again")):
            self.assertEqual(sfx.wave_svg([f], FFMPEG), one)
        f.write_bytes(tone(0.5))
        self.assertNotEqual(sfx.wave_svg([f], FFMPEG), one)
        f.write_bytes(b"no sound")
        with self.assertRaises(ValueError):                                                 # (the page then shows no wave)
            A.wave(mock.Mock(fail=mock.Mock(side_effect=ValueError)), [f])


@unittest.skipUnless(NODE, "needs Node")
class Page(unittest.TestCase):
    LIB = [{"slot": "boom", "label": "Boom", "kind": "oneshot", "words": "bang", "group": "effects", "takes": ["/sfx/a.wav?v=1"], "has_builtin": True, "builtin": True, "used": 4},
           {"slot": "step_wood", "label": "Steps on wood", "kind": "oneshot", "words": "", "group": "people", "takes": ["/1?v=1", "/2?v=2"], "has_builtin": True, "builtin": True, "used": 0}]

    def js(self, code):
        return page(f"""META = {{ settings: {{}} }}; location.hash = "#sound"; const asked = [], history = {{ replaceState() {{}} }};
          const answers = {{ "GET /api/sfx": {json.dumps(self.LIB)}, "GET /api/music": [{{ name: "a.mp3", path: "m/a.mp3", url: "/music/a.mp3", size: 1, used: 1 }}] }};
          api = async (how, url, body) => {{ asked.push(how + " " + url); const a = answers[how + " " + url]; if (a instanceof Error) throw a; return a; }};
          const list = () => $("#as-list").innerHTML, type = (q) => $("#as-q").oninput({{ target: {{ value: q }} }});
          $("#as-job").replaceWith = () => {{}}; await pageSound("effects"); {code}""", "sets.js", "assets.js", "sound.js")

    def test_rows_and_one_search_over_all(self):
        got = self.js("""const first = list(); type("wood"); const wood = list(); type("a.mp3"); return [first, wood, list(), asked];""")
        self.assertIn("Comes with the studio, used in 4 videos", got[0])
        self.assertNotIn("Steps on wood", got[0])
        self.assertIn("People. Comes with the studio, 2 takes", got[1])
        self.assertIn("used in 1 video<", got[2])
        self.assertEqual(got[3], ["GET /api/sfx", "GET /api/music"])                        # typing asks nobody

    def test_a_tap_looks_and_says_when_it_is_closed(self):
        got = self.js("""const say = () => $("#snd-free").innerHTML; type("door"); const before = say(), at = "POST /api/sfx/free-recordings";
          answers[at] = { closed: 0, results: [{ id: "x", title: "Door <b>", seconds: 2.7 }] }; await lookFree("door"); const found = say();
          answers[at] = { closed: Date.now() / 1000 + 9e6, results: [] }; await lookFree("door"); const closed = say();
          answers[at] = new Error("No answer"); await lookFree("door"); const bad = say(); type("doors"); return [before, found, closed, bad, say()];""")
        self.assertIn("Look for “door”", got[0])
        self.assertIn("Door &lt;b&gt;", got[1])
        self.assertIn("2.7 seconds, free to use", got[1])
        self.assertIn("only answers a few searches a day. You can look again", got[2])
        self.assertIn("No answer", got[3])
        self.assertNotIn("No answer", got[4])

    def test_one_plays_at_a_time_and_takes_follow_each_other(self):
        got = self.js("""const said = []; globalThis.Audio = class { play() { said.push("play " + this.src); return Promise.resolve(); } pause() { said.push("stop " + this.src); } };
          const row = () => Object.assign(el(), { isConnected: true, style: { setProperty() {} } }), a = row(), b = row();
          await sndPlay(a, ["1", "2"]); SND_ON.audio.onended(); await sndPlay(b, ["3"]); await sndPlay(b, ["3"]); return [said, SND_ON];""")
        self.assertEqual(got, [["play 1", "play 2", "stop 2", "play 3", "stop 3"], None])


if __name__ == "__main__":
    unittest.main()
