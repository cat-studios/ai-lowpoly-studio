"""The Sound page: its groups, the recordings the user kept, free recordings (Openverse is always faked here), Undo, how many
videos use a sound, and the page itself in Node. python -m unittest discover tests"""
import io
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import wave
from concurrent.futures import ThreadPoolExecutor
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
        for obj, name, val in ((sfx, "CUSTOM", self.root / "custom"), (sfx, "CUSTOM_SLOTS", self.root / "custom_slots.json"), (sfx, "WAVE_DIR", self.root / "waves"),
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


class MadeForPlaces(Folders):
    def setUp(self):
        super().setUp()
        import setgen
        (self.root / "sets").mkdir()
        for name, val in (("SETS_DIR", self.root / "sets"), ("READY_DIR", self.root / "ready"), ("HIDDEN", self.root / "sets" / ".hidden.json")):
            p = mock.patch.object(setgen, name, val)
            p.start()
            self.addCleanup(p.stop)

    def made(self, slot, idea, kept=True, **more):
        """As make_set.make_ambience does it: 40 characters in the label, all of it beside the sound."""
        sfx.add_custom_slot(slot, "Ambience: " + idea[:40], "", "ambience", **more)
        (sfx.CUSTOM / f"{slot}.wav").write_bytes(b"x")
        if kept is not None:
            (sfx.CUSTOM / f"{slot}.json").write_text(json.dumps({"source": "generated", **({"description": idea} if kept else {})}))

    def place(self, sid, **more):
        (self.root / "sets" / f"{sid}.json").write_text(json.dumps({"id": sid, **more}))

    def row(self, slot):
        return next(r for r in self.ask("GET", "sfx") if r["slot"] == slot)

    def test_which_places_and_the_whole_description(self):
        bell = "Distant castle bell tolling at night, with a cold wind"
        self.made("amb_bell", bell)
        self.made("amb_old", bell, kept=False)
        for sid, name in (("a", "Castle yard"), ("b", "Old tower"), ("c", None)):
            self.place(sid, ambience="amb_bell", **({"name": name} if name else {}))
        (self.root / "sets" / ".hidden.json").write_text('["a"]')
        (self.root / "sets" / "broken.json").write_text("{")
        self.place("odd", ambience=["x"])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        r = self.row("amb_bell")
        self.assertEqual((r["text"], r["made_for"], r["label"]), (bell, ["Castle yard", "Old tower", "c"], "Ambience: " + bell[:40]))
        r = self.row("amb_old")                                   # nothing but the cut label, no place left
        self.assertEqual((r["text"], r["made_for"]), ("Distant castle bell tolling at night\u2026", []))
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)       # only looked at

    def test_own_ones_are_not_made_for_a_place(self):
        long = "Busy market with many voices and a far bell, all day long"
        self.made("amb_mine", long, group="places")
        self.made("amb_upload", "Rain", kept=None)
        self.place("a", name="Market", ambience="amb_mine")
        rows = self.ask("GET", "sfx")
        self.assertEqual([r["slot"] for r in rows if r["made_for"] is not None], [])
        self.assertEqual(self.row("amb_mine")["text"], long)
        self.assertEqual((self.row("amb_rain")["text"], self.row("amb_upload")["text"], self.row("boom")["text"]), ("rain", "Rain", "Boom / explosion"))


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


class RealWay(unittest.TestCase):
    """Nothing in sfx.py is patched here."""

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")
    def test_the_page_gets_a_wave(self):
        for slot in ("meow", "step_wood", "amb_rain"):
            h = mock.Mock()
            A.handle(h, "GET", ["sfx", slot, "wave"])
            svg = h.send_file.call_args[0][0]
            self.assertEqual((svg.parent, svg.read_text().count("<rect")), (sfx.ROOT / "build" / "waves", 48))

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")
    def test_the_synthesiser_still_knows_its_waveforms(self):
        with tempfile.TemporaryDirectory() as tmp:
            used = sfx.build_sound({"tone": {"wave": "square"}, "duration": 0.1}, Path(tmp) / "a.wav", FFMPEG)
        self.assertEqual(used["tone"]["wave"], "square")

    def test_a_new_kept_sound_is_one_line_and_its_file(self):
        rows = {r["slot"]: r for r in sfx.list_library()}
        with mock.patch.object(sfx, "CUSTOM", Path("nowhere")):
            plays = {p for slot in rows for p in sfx.builtin_takes(slot)}
        self.assertEqual({f for f in sfx.REAL.iterdir() if f.name != "README.md"} - plays, set())     # every file is reachable
        for name, (label, group) in sfx.KEPT.items():
            with self.subTest(name):
                self.assertTrue(label)
                self.assertIn(group, sfx.GROUPS)
                self.assertRegex(name, r"^[a-z0-9_]{2,30}$")
                self.assertEqual({p.parent for p in sfx.builtin_takes(name)}, {sfx.REAL})
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sfx, "REAL", Path(tmp)), mock.patch.dict(sfx.KEPT, door=("Door", "things")):
            for n in (10, 2, 1):
                (Path(tmp) / f"door_{n}.ogg").write_bytes(b"x")
            row = next(r for r in sfx.list_library() if r["slot"] == "door")
            self.assertEqual((row["group"], [t.split("?")[0][-11:] for t in row["takes"]]), ("things", ["/door_1.ogg", "/door_2.ogg", "door_10.ogg"]))


class InUse(Folders):
    def test_a_track_whose_wave_is_being_made(self):
        f = SV.MUSIC / "a.mp3"
        f.write_bytes(b"m")
        held = open(f, "rb")
        threading.Timer(0.3, held.close).start()
        self.assertTrue(self.ask("DELETE", "music/a.mp3")["undo"])                          # let go shortly after
        f.write_bytes(b"m")
        with open(f, "rb"), mock.patch.object(sfx, "PATIENCE", 0.1), self.assertRaises(ValueError) as e:
            self.ask("DELETE", "music/a.mp3")
        self.assertRegex(str(e.exception), "being used right now")
        self.assertNotRegex(str(e.exception), r"WinError|[\\/]")

    def test_a_sound_in_use_keeps_its_record(self):
        for name in ("boom.wav", "boom.json"):
            (sfx.CUSTOM / name).write_bytes(b"{}")
        with open(sfx.CUSTOM / "boom.wav", "rb"), mock.patch.object(sfx, "PATIENCE", 0.1), self.assertRaises(ValueError):
            sfx.to_trash("boom")
        self.assertTrue((sfx.CUSTOM / "boom.json").exists())


class Names(Folders):
    def add(self, label, **more):
        return self.ask("POST", "sfx/slots", {"name": label, "label": label, **more})["slot"]

    def test_any_name_works(self):
        got = []
        for label in ("\u017d\u017e", "\u0161uo", "\u732b", "\u72ac", "7", "A very long name that goes on and on"):
            got.append(self.add(label))
            (sfx.CUSTOM / f"{got[-1]}.wav").write_bytes(b"x")
        self.assertEqual(got, ["zz", "suo", "sound", "sound_2", "sound_7", "a_very_long_name_that"])
        self.assertEqual(sfx.all_slots()["zz"]["label"], "\u017d\u017e")
        self.assertEqual(self.add("\u017d\u017e", group="places"), "amb_zz")
        with self.assertRaisesRegex(ValueError, "name already"):
            self.add("A very long name that goes on and on")

    def test_two_at_once_lose_nothing(self):
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda i: sfx.add_custom_slot(f"s_{i}", "x", ""), range(24)))
        self.assertEqual(len(sfx.custom_slots()), 24)


class Redirects(unittest.TestCase):
    """openverse._get over made-up sockets: {host: (who answers, the answer)}."""

    def get(self, url, net):
        self.sent = []

        class Sock:
            def __init__(self, host):
                self.host, (self.peer, self.answer) = host, net[host]

            def getpeername(self):
                return (self.peer, 80)

            def sendall(self, data):
                test.sent.append(self.host)

            def makefile(self, *a, **k):
                return io.BytesIO(self.answer)

            def setsockopt(self, *a):
                pass

            def close(self):
                pass
        test = self
        with mock.patch("socket.create_connection", lambda at, *a, **k: Sock(at[0])):
            return openverse._get(url, raw=True)

    def test_never_to_a_private_address(self):
        to = lambda where: ("93.184.216.34", f"HTTP/1.1 302 Found\r\nLocation: {where}\r\nContent-Length: 0\r\n\r\n".encode())     # noqa: E731
        ok = ("93.184.216.34", b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nsound")
        home = lambda ip: (ip, b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\nsecret")                                             # noqa: E731
        self.assertEqual(self.get("http://a.example/x", {"a.example": to("http://b.example/y"), "b.example": ok}), b"sound")
        for net in ({"a.example": to("http://127.0.0.1/x"), "127.0.0.1": home("127.0.0.1")},
                    {"a.example": to("http://b.example/"), "b.example": to("http://home.example/"), "home.example": home("192.168.0.1")},
                    {"a.example": to("http://b.example:8765/"), "b.example": ok}, {"a.example": to("ftp://b.example/x"), "b.example": ok},
                    {"a.example": home("10.0.0.1")}):
            with self.subTest(net):
                with self.assertRaises(ValueError):
                    self.get("http://a.example/x", net)
                self.assertFalse({"127.0.0.1", "home.example"} & set(self.sent))


@unittest.skipUnless(NODE, "needs Node")
class Page(unittest.TestCase):
    LIB = [{"slot": "boom", "label": "Boom", "kind": "oneshot", "words": "bang", "group": "effects", "text": "Boom", "made_for": None, "takes": ["/sfx/a.wav?v=1"], "has_builtin": True, "builtin": True, "used": 4},
           {"slot": "step_wood", "label": "Steps on wood", "kind": "oneshot", "words": "", "group": "people", "text": "Steps on wood", "made_for": None, "takes": ["/1?v=1", "/2?v=2"], "has_builtin": True, "builtin": True, "used": 0}]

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

    def test_made_for_a_place_stand_under_their_own_heading(self):
        base = {"kind": "ambience", "words": "", "group": "places", "builtin": False, "custom": "x.wav", "generated": True, "used": 0}
        lib = [{**base, "slot": "amb_bell", "label": "Ambience: Distant castle bell tol", "text": "Distant castle bell tolling", "made_for": ["Yard", "Tower", "Hall"], "takes": ["/1?v=1"], "used": 2},
               {**base, "slot": "amb_gone", "label": "Ambience: Apples", "text": "Apples falling", "made_for": [], "takes": ["/2?v=1"]},
               {**base, "slot": "amb_birds", "label": "Ambience: birds", "text": "birds", "made_for": None, "builtin": True, "has_builtin": True, "generated": False, "custom": None, "takes": ["/3?v=1"]}]
        with mock.patch.object(Page, "LIB", lib):
            got = self.js("""SND_GROUP = "places"; drawSounds(); const all = list(), find = (q) => { type(q); return [...list().matchAll(/data-name="([^"]*)"/g)].map((m) => m[1]); };
              const found = ["castle", "tower", "amb bell", "apples"].map(find); let menu; globalThis.openModal = async (o) => { menu = o.title; }; await SND_LIST.find((s) => s.id === "s:amb_bell").more();
              META = { sfx: Object.fromEntries(answers["GET /api/sfx"].map((s) => [s.slot, s])), settings: { sfx: { ambience: "auto" } } }; let pick; globalThis.openModal = async (o) => { pick = o.body; }; await pickAmbience();
              return [all, found, list(), menu, pick];""")
        page_ = got[0]
        at = [page_.index(x) for x in (">Birds<", "Made for your places", ">Yard and 2 more<", "Distant castle bell tolling", ">Apples falling<", "No place uses it any more")]
        self.assertEqual(at, sorted(at))
        self.assertEqual(page_.count("Made for your places"), 1)
        self.assertIn("used in 2 videos", page_)
        self.assertEqual(got[1], [["Yard and 2 more"], ["Yard and 2 more"], ["Yard and 2 more"], ["Apples falling"]])
        self.assertNotIn("Made for your places", got[2])
        self.assertEqual(got[3], "The sound of Yard and 2 more")                             # deleting it is not deleting the place
        self.assertIn("Always: Yard and 2 more", got[4])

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
