"""Saving in the studio never throws away what was changed somewhere else: a video (web/episode_edit.py), the settings
(settings.patch_settings / reset_settings). python -m unittest discover tests"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]

import catalog  # noqa: E402
import episode_edit  # noqa: E402
import settings as S  # noqa: E402

SETS = {"bakery": {"marks": {"oven": (0, 1), "door": (2, 0)}}, "moon": {"marks": {"crater": (0, 0)}}, "bare": {"marks": {}}}


class Video(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.path = self.dir / "v.json"
        for p in (mock.patch.object(catalog, "all_sets", lambda: SETS), mock.patch.object(S, "SETTINGS_FILE", self.dir / "s.json")):
            p.start()
            self.addCleanup(p.stop)

    def page(self, ep):
        """A video as a page opens it: (its own copy to change, what it knows of the file)."""
        self.path.write_text(json.dumps(ep), encoding="utf-8")
        return copy.deepcopy(ep), copy.deepcopy(ep)

    def save(self, ep, base, **more):
        return episode_edit.apply(self.path, copy.deepcopy({"episode": ep, "base": base, **more}))

    def disk(self, **change):
        ep = json.loads(self.path.read_text(encoding="utf-8"))
        if change:
            ep.update(change)
            self.path.write_text(json.dumps(ep), encoding="utf-8")
        return ep

    def test_a_walk_to_a_place_the_new_set_does_not_have(self):
        ep = {"set": "bakery", "shots": [{"to": "door"}, {"set": "moon", "to": "door"}, {"set": "moon", "to": [1, 2]}, {"set": "bare", "to": "x"},
                                         {"set": "moon", "actions": [{"to": "crater"}, {"to": "oven"}]}, {"set": "new:a pier", "to": "x"}]}
        r = episode_edit.apply(self.path, {"episode": ep})
        got = self.disk()["shots"]
        self.assertEqual([s.get("to") for s in got], ["door", "crater", [1, 2], "x", None, "x"])
        self.assertEqual([a["to"] for a in got[4]["actions"]], ["crater", "crater"])
        self.assertEqual(r["moved_marks"], [2, 5])

    def test_the_second_device_is_asked(self):
        phone, base = self.page({"title": "A", "set": "moon", "shots": [{"line": "Hi"}]})
        pc = copy.deepcopy(phone)
        phone["title"] = "From the phone"
        base2 = self.save(phone, base)["base"]
        pc["shots"][0]["line"] = "From the PC"
        with self.assertRaises(episode_edit.Changed):
            self.save(pc, base)
        self.assertEqual(self.disk()["title"], "From the phone")
        phone["title"] = "Again"                                     # the one that saved knows its own version
        self.save(phone, base2)
        r = self.save(pc, base, force=True)
        self.assertEqual(self.disk()["shots"][0]["line"], "From the PC")
        self.assertEqual(json.loads(next((self.dir / ".trash").glob("v-*.json")).read_text(encoding="utf-8"))["title"], "Again")
        self.save(pc, r["base"])                                     # asked once

    def test_what_the_first_render_wrote_stays_and_reaches_the_page(self):
        full = {k: copy.deepcopy(S.DEFAULTS[k]) for k in ("look", "captions", "branding")}
        full["look"]["grain"] = 11
        for mine in ({}, {"captions": {"size": 0.09}, "look": {"blur": 3}}, {"outfits": {"a": "mine"}}):
            with self.subTest(mine):
                ep, base = self.page({"title": "A", "set": "moon", "shots": [{"line": "Hi"}]})
                self.disk(**full, outfits={"a": "t1", "b": "t2"})                # the render
                ep.update(copy.deepcopy(mine))
                r = self.save(ep, base)
                want = {**full, "look": {**full["look"], **mine.get("look", {})}, "captions": {**full["captions"], **mine.get("captions", {})},
                        "outfits": {"a": mine.get("outfits", {}).get("a", "t1"), "b": "t2"}}
                got = self.disk()
                for k in want:
                    self.assertEqual(got[k], want[k])
                    self.assertEqual(r["base"][k], want[k])
                page = {**ep, **{k: r["base"][k] for k in want}, "title": "B"}         # (videos.js keepCopies)
                page["outfits"] = {"b": "t2"}                                          # as usual, by hand
                self.save(page, r["base"])
                self.assertEqual(self.disk()["outfits"], {"b": "t2"})
                self.assertEqual(self.disk()["look"], want["look"])

    def test_a_look_by_chance_gives_way_to_the_usual_one(self):
        name = next(iter(S.LOOK_PRESETS))
        for mine, kept in (({}, name), ({"look_usual": True}, None), ({"look": {"grain": 1}}, name)):
            ep, base = self.page({"title": "A", "set": "moon", "shots": [{"line": "Hi"}]})
            self.disk(look_preset=name)
            r = self.save({**ep, **mine}, base)
            self.assertEqual((self.disk().get("look_preset"), r["base"].get("look_preset"), self.disk().get("look")), (kept, kept, mine.get("look")))

    def test_every_other_change_counts(self):
        for change in ({"title": "B"}, {"look": {"blur": 1}}, {"look_preset": "Made up"}, {"captions": {"size": 0.05}}, {"set": "bakery"},
                       {"shots": []}, {"shots": [{"line": "Hi", "set": "moon"}]}, {"shots": [{"line": "Hi", "visual": {"kind": "words", "text": "x"}}]}):
            ep, base = self.page({"title": "A", "set": "moon", "shots": [{"line": "Hi"}]})
            self.disk(**change)
            with self.assertRaises(episode_edit.Changed, msg=change):
                self.save(ep, base)

    def test_a_render_writing_into_the_file_is_no_change(self):
        pic = {"kind": "icon", "subject": "a pill", "word": "pill"}
        ep, base = self.page({"title": "A", "set": "auto", "shots": [{"line": "Hi", "set": "new:a pier"}, {"line": "A pill", "visual": pic}]})
        cfg = S.load_settings()
        self.disk(set="moon", look=cfg["look"], captions=cfg["captions"], branding=cfg["branding"], remix={"group": "g"},
                  shots=[{"line": "Hi", "set": "bakery"}, {"line": "A pill", "visual": {**pic, "file": "p.png"}}])
        ep["shots"].reverse()                                        # the page went on editing
        ep["title"] = "B"
        for _ in range(2):                                           # also the next save, the page still shows the old values
            base = self.save(ep, base)["base"]
            got = self.disk()
            self.assertEqual((got["title"], got["set"], got["look"], got["remix"]), ("B", "moon", cfg["look"], {"group": "g"}))
            self.assertEqual([got["shots"][1]["set"], got["shots"][0]["visual"]["file"]], ["bakery", "p.png"])
            ep.update({k: base[k] for k in ("look", "captions", "branding")})      # the page takes these over (videos.js keepCopies)
        ep["look_preset"] = "VHS Tape"                               # its own choice wins, a look would hide it
        del ep["look"]
        ep["captions"] = {"style": "build"}
        self.save(ep, base)
        got = self.disk()
        self.assertEqual((got["look_preset"], got.get("look"), got["captions"]), ("VHS Tape", None, {"style": "build"}))

    def test_keep_mine_keeps_what_the_render_wrote(self):
        pic = {"kind": "icon", "subject": "a pill", "word": "pill"}
        ep, base = self.page({"title": "A", "set": "new:a bakery", "shots": [{"line": "A pill", "visual": pic}]})
        self.disk(title="From the phone", set="bakery", look_preset="Toy Box", shots=[{"line": "A pill", "visual": {**pic, "file": "p.png"}}])
        with self.assertRaises(episode_edit.Changed):
            self.save(ep, base)
        self.save(ep, base, force=True)
        got = self.disk()
        self.assertEqual((got["title"], got["set"], got["look_preset"], got["shots"][0]["visual"].get("file")), ("A", "bakery", "Toy Box", "p.png"))

    def test_any_preset_is_a_first_render(self):
        S.write_json(S.SETTINGS_FILE, {"looks_random": []})          # (it was unticked under 🎲 since)
        ep, base = self.page({"title": "A", "shots": []})
        self.disk(look_preset="Toy Box")
        self.save(ep, base)
        self.assertEqual(self.disk()["look_preset"], "Toy Box")

    def test_a_broken_file_and_an_old_page(self):
        ep, base = self.page({"title": "A", "shots": []})
        self.path.write_text("{", encoding="utf-8")
        with self.assertRaises(episode_edit.Changed):
            self.save(ep, base)
        self.save(ep, base, force=True)
        self.disk(title="B")
        episode_edit.apply(self.path, {"episode": ep})               # no base: as before
        self.assertEqual(self.disk()["title"], "A")

    def test_the_route_answers_409(self):
        import videos_web
        ep, base = self.page({"title": "A", "shots": []})
        self.disk(title="B")
        h, sv = mock.Mock(), mock.Mock()
        h.body_json.return_value, sv.episode_path.return_value = {"episode": ep, "base": base}, self.path
        with mock.patch.object(videos_web, "SV", sv):
            videos_web.handle(h, "POST", ["episodes", "v", "apply"])
        self.assertEqual(h.fail.call_args[0][1], 409)


class Settings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "config"
        p = mock.patch.object(S, "SETTINGS_FILE", self.dir / "settings.json")
        p.start()
        self.addCleanup(p.stop)
        S.write_json(S.SETTINGS_FILE, {"audio": {"music_volume": 0.33}, "idle": {"on": True}, "active_character": "fox", "looks_random": ["VHS Tape", "Toy Box"],
                         "instagram": {"token": "IGT", "app_secret": "IGS", "user_id": "7", "cta_chance": 90}, "openrouter": {"key": "ORK", "model": "m"},
                         "youtube": {"client_secret": "YTS", "refresh_token": "YTR", "connected_as": "me", "privacy": "private"},
                         "tiktok": {"client_key": "ck", "client_secret": "TTS", "refresh_token": "TTR"}, "ideas": {"youtube_key": "YK", "nasa_key": "NK", "nasa": False},
                         "postiz": {"url": "u", "api_key": "PK", "channels": {"c1": {"enabled": True}}}, "zipline": {"url": "z", "token": "ZT"},
                         "server": {"pin": "1234"}, "ollama": {"url": "http://pc:1", "design_url": "http://big:2", "model": "m"}, "voice": {"engine": "elevenlabs", "voice_id": "v1"}})

    def test_only_what_was_changed(self):
        S.patch_settings({"look": {"blur": 0.5}, "looks_random": ["Toy Box"], "postiz": {"channels": {"c2": {"enabled": True}}}, "idle": {"on": False, "count": 2}})
        s = S.load_settings()
        self.assertEqual((s["audio"]["music_volume"], s["look"]["blur"], s["looks_random"]), (0.33, 0.5, ["Toy Box"]))
        self.assertEqual(set(s["postiz"]["channels"]), {"c1", "c2"})
        self.assertEqual((s["idle"]["on"], s["idle"]["count"]), (True, 2))       # on / off has its own switch

    def test_secrets_stay_unless_cleared(self):
        S.patch_settings({"instagram": {"token": S.MASK, "app_secret": ""}, "youtube": {"refresh_token": "", "client_secret": S.MASK}})
        s = S.load_settings()
        self.assertEqual((s["instagram"]["token"], s["instagram"]["app_secret"]), ("IGT", ""))
        self.assertEqual((s["youtube"]["refresh_token"], s["youtube"]["client_secret"]), ("YTR", "YTS"))

    def test_a_key_that_went_and_wrong_shapes(self):
        S.patch_settings({"voice": {"engine": "local", "voice_id": None}})
        self.assertNotIn("voice_id", S.load_settings()["voice"])
        for bad in ([], "x", {"look": 5}, {"postiz": {"channels": []}}):
            with self.assertRaises(ValueError):
                S.patch_settings(bad)
        self.assertEqual(S.load_settings()["audio"]["music_volume"], 0.33)

    def test_a_whole_page_still_saves(self):
        page = S.public_settings()
        page["audio"]["music_volume"] = 0.1
        before = S.load_settings()
        S.patch_settings(page)
        before["audio"]["music_volume"] = 0.1
        self.assertEqual(S.load_settings(), before)

    def test_reset_keeps_every_login(self):
        old = self.dir.joinpath("settings.json").read_bytes()
        was = S.load_settings()
        backup = S.reset_settings()
        self.assertEqual((self.dir.parent / backup).read_bytes(), old)
        s, d = S.load_settings(), S.DEFAULTS
        for group, key in S.SECRETS + S.SERVER_OWNED + [("server", "pin"), ("instagram", "user_id"), ("postiz", "channels"), ("tiktok", "client_key")]:
            self.assertEqual(s[group][key], was[group][key], (group, key))
        self.assertEqual(s["active_character"], "fox")
        self.assertEqual((s["ollama"]["url"], s["ollama"]["design_url"], s["ollama"]["model"]), ("http://pc:1", "http://big:2", d["ollama"]["model"]))
        self.assertEqual((s["audio"], s["idle"], s["voice"], s["looks_random"]), (d["audio"], d["idle"], d["voice"], []))
        self.assertEqual((s["instagram"]["cta_chance"], s["youtube"]["privacy"], s["openrouter"]["model"], s["ideas"]["nasa"]), (30, "public", "", True))


if __name__ == "__main__":
    unittest.main()
