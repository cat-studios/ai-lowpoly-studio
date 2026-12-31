"""The Characters page and the Closet: their API (web/closet_web.py, web/characters_web.py) over a real local server with a stand-in
`closet` module, no job is started. Mostly: a base model without clothes is never sent. python -m unittest discover tests"""
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline"), str(ROOT / "tests")]
import actors  # noqa: E402
import actors_web  # noqa: E402
import characters_web as C  # noqa: E402
import closet  # noqa: E402
import closet_web as W  # noqa: E402
import new_body  # noqa: E402
import persona  # noqa: E402
import server  # noqa: E402
import test_closet as T  # noqa: E402
import test_pages_js as P  # noqa: E402

S = server.S
PNG = b"\x89PNG the outfit"
OLD = b"\x89PNG an old picture of the base"


class Closet(types.ModuleType):
    """closet.py as agreed; a model whose .blend says BASE has no clothes."""
    def __init__(self, chars):
        super().__init__("closet")
        self.chars, self.ids, self.gone, self.own = chars, ["test_a", "test_b", "test_plain"], [], "test_plain"

    def base_of(self, profile):
        blend = Path(profile["model"])
        base = blend.is_file() and b"BASE" in blend.read_bytes()
        if b"UNCLEAR" in blend.read_bytes():
            base = None
        return base, blend.with_suffix(".vrm") if base or profile.get("clothes") is False else None

    def get(self, oid):
        return next((o for o in self.outfits() if o["id"] == oid), None)

    def fitted(self, vrm, outfit):
        out = vrm.with_name("dressed.blend")
        out.write_bytes(b"clothed")
        return out

    def outfits(self):
        return [{"id": i, "name": i, "group": "women", "words": ["rain"], "tried": []} for i in self.ids]

    def default_for(self, cid):
        mine = S.load_character(cid).get("outfit")
        return mine if mine in self.ids else self.own

    def delete(self, oid):
        if oid == self.own or any(S.load_character(c).get("outfit") == oid for c in S.character_ids()):
            raise ValueError("It is somebody's default.")
        self.ids.remove(oid)
        self.gone.append(oid)

    def trash(self):
        return [{"id": i, "name": i, "group": "women", "when": "today"} for i in self.gone]

    def restore(self, oid):
        self.gone.remove(oid)
        self.ids.append(oid)


class Api(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.chars = self.root / "assets" / "characters"
        self.chars.mkdir(parents=True)
        (self.root / "episodes").mkdir()
        self.closet = Closet(self.chars)
        self.jobs = []
        for target, name, value in ((server, "ROOT", self.root), (server, "EPISODES", self.root / "episodes"), (server, "JOBS", {}), (server, "JOB_ORDER", []),
                                    (server, "submit", self.submit), (server, "current_pin", lambda: ""), (server.logs, "request", lambda *a: None),
                                    (server.logs, "event", lambda *a: None), (server.logs, "error", lambda *a: None), (S, "CHAR_DIR", self.chars), (persona, "FILE", self.root / "config" / "relationships.json"),
                                    (S, "load_settings", lambda: {"active_character": "one"})):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.there = mock.patch.dict(sys.modules, {"closet": self.closet})
        self.there.start()
        self.addCleanup(self.there.stop)
        self.model("one", b"BASE")
        self.model("two", b"clothed")
        self.dress("test_a", "one")
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def submit(self, job):
        self.jobs.append(job)
        return server.JOBS.setdefault(job.id, job)                    # (its workers would start it)

    def model(self, cid, vrm):
        S.save_character(cid, {"name": cid.title(), "model": f"assets/characters/{cid}.blend"})
        (self.chars / f"{cid}.vrm").write_bytes(vrm)
        (self.chars / f"{cid}.blend").write_bytes(b"blend of " + vrm)
        (self.chars / f"{cid}.preview.png").write_bytes(OLD)

    def dress(self, outfit, cid):
        d = self.root / "assets" / "closet" / outfit / cid
        d.mkdir(parents=True)
        for v in W.VIEWS:
            (d / f"{v}.png").write_bytes(PNG)

    def ask(self, method, path, body=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        self.addCleanup(c.close)
        c.request(method, path, raw if raw is not None else None if body is None else json.dumps(body), {"Content-Type": "application/json" if raw is None else "application/octet-stream", "X-Filename": "new.vrm"})
        r = c.getresponse()
        got = r.read()
        return r.status, json.loads(got) if "json" in (r.getheader("Content-Type") or "") else got

    def wears(self, cid):
        return S.load_character(cid).get("outfit")

    # ---- never without clothes
    def test_an_old_picture_of_a_base_is_never_sent(self):
        self.assertEqual(self.ask("GET", "/charimg/one.preview.png")[0], 404)              # wears the plain one: no picture of that yet
        self.assertEqual(self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})[0], 200)
        self.assertEqual(self.ask("GET", "/charimg/one.preview.png"), (200, PNG))
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png"), (200, OLD))          # their clothes are in the model

    def test_what_the_pages_are_told(self):
        got = {c["profile"]["id"]: c for c in self.ask("GET", "/api/characters")[1]}
        self.assertEqual((got["one"]["base"], got["one"]["picture"], got["one"]["face"]), (True, None, None))
        self.assertEqual((got["two"]["base"], got["two"]["picture"][:25]), (False, "/charimg/two.preview.png?"))

    def nothing_of(self, cid):
        self.assertEqual(self.ask("GET", f"/charimg/{cid}.preview.png")[0], 404)
        self.assertEqual((W.look(cid)["base"], W.look(cid)["picture"], W.look(cid)["face"]), (None, None, None))

    def test_what_cant_be_told_is_not_shown(self):
        with mock.patch.object(self.closet, "base_of", side_effect=OSError("broken")):
            self.nothing_of("two")
        (self.chars / "two.blend").unlink()                          # a base whose .blend is gone says "no base" in closet.py
        self.nothing_of("two")

    def test_a_picture_older_than_the_model_is_of_another_body(self):
        os.utime(self.chars / "two.preview.png", (5, 5))
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png")[0], 404)
        self.assertEqual(len(W.pictures("test_a", "one")), 3)
        for f in (self.root / "assets" / "closet" / "test_a" / "one").iterdir():
            os.utime(f, (5, 5))
        self.assertEqual(W.pictures("test_a", "one"), {})
        self.assertEqual(self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})[0], 400)

    def test_an_uploaded_actor_is_checked_too(self):
        rigs = self.root / "assets" / "actors" / "rigs"
        rigs.mkdir(parents=True)
        actor = {"kind": "rigged", "model": "assets/actors/rigs/guest.blend", "name": "Guest"}
        for body, sent in ((b"clothed", 200), (b"BASE", 404)):
            (rigs / "guest.blend").write_bytes(body)
            (rigs / "guest.preview.png").write_bytes(OLD)
            self.assertEqual(self.ask("GET", "/actorimg/guest.preview.png")[0], sent, body)
            self.assertEqual(bool(actors_web._picture(actor, self.root)), sent == 200)
        with mock.patch.object(actors, "DIR", self.root / "assets" / "actors"), mock.patch.object(actors, "ROOT", self.root), mock.patch.object(actors.IMP, "packs", list):
            self.assertEqual([r["preview"] for r in actors.model_choices()["rigs"] if r["name"] == "guest"], [None])
        (rigs / "guest.blend").write_bytes(b"clothed")               # a new model: the picture is of the one before
        os.utime(rigs / "guest.preview.png", (5, 5))
        self.assertEqual(self.ask("GET", "/actorimg/guest.preview.png")[0], 404)

    def test_an_actor_nobody_can_tell_about_is_asked_once(self):
        at = self.root / "assets" / "actors"
        (at / "rigs").mkdir(parents=True)
        blend = at / "rigs" / "guest.blend"
        ask = lambda *a: self.ask(*a)[1]                             # noqa: E731
        guest = lambda: next(a for a in ask("GET", "/api/actors")["actors"] if a["id"] == "guest")      # noqa: E731
        with mock.patch.object(actors, "DIR", at), mock.patch.object(actors, "ROOT", self.root), mock.patch.object(actors.IMP, "packs", list):
            for clothes, pictures in ((True, 1), (False, 0)):
                self.jobs.clear()
                blend.write_bytes(b"UNCLEAR %d" % pictures)
                os.utime(blend, (1000 + pictures, 1000 + pictures))
                actors.save({"name": "Guest", "kind": "rigged", "model": "assets/actors/rigs/guest.blend", "clothes": None}, aid="guest")
                (at / "rigs" / "guest.preview.png").write_bytes(OLD)
                self.assertEqual((guest()["ask"], guest()["picture"], self.ask("GET", "/actorimg/guest.preview.png")[0]), (True, None, 404))
                self.assertEqual(self.ask("POST", "/api/actors/guest/clothes", {"clothes": "yes"})[0], 400)
                self.assertEqual(self.ask("POST", "/api/actors/guest/clothes", {"clothes": clothes})[0], 200)
                self.assertEqual((guest()["ask"], guest()["clothes"], len(self.jobs)), (False, clothes, pictures))
                self.assertEqual((bool(guest()["picture"]), self.ask("GET", "/actorimg/guest.preview.png")[0]), (clothes, 200 if clothes else 404))
                self.assertEqual(self.ask("POST", "/api/actors/guest/clothes", {"clothes": True})[0], 400)       # once
                self.ask("PUT", "/api/actors/guest", {"name": "Guest", "kind": "rigged", "model": "assets/actors/rigs/guest.blend", "role": "clerk"})
                self.assertEqual((guest()["role"], guest()["clothes"]), ("clerk", clothes))                      # the form doesn't send it: it stays
            blend.write_bytes(b"UNCLEAR, another one")
            self.assertEqual((guest()["ask"], "clothes" in guest()), (True, False))

    def test_an_actor_made_from_a_base_gets_no_picture(self):
        rigs = self.root / "assets" / "actors" / "rigs"
        rigs.mkdir(parents=True)
        for body, jobs in ((b"BASE", 0), (b"clothed", 1)):
            made = []
            with mock.patch.object(actors, "get", lambda a: None), mock.patch.object(actors, "save", lambda *a, **k: None):
                job = actors_web._import_vrm_job("guest", rigs / "guest.vrm", self.root, made.append, server.Job)
                (rigs / "guest.blend").write_bytes(body)
                job.on_done(job)
            self.assertEqual(len(made), jobs, body)
            self.assertIn("--python-exit-code", job.cmd)

    def test_the_fitted_models_are_never_sent(self):
        d = self.root / "assets" / "closet" / "fitted" / "one"
        d.mkdir(parents=True)
        (d / "front.png").write_bytes(OLD)
        for path in ("fitted/one/front.png", "test_a/one/other.png", "../characters/one/front.png"):
            self.assertEqual(self.ask("GET", "/closetimg/" + path)[0], 404, path)
        self.assertEqual(self.ask("GET", "/closetimg/test_a/one/close.png"), (200, PNG))

    # ---- without closet.py
    def test_without_the_closet_all_else_works(self):
        with mock.patch.dict(sys.modules, {"closet": None}):          # (= an import of it fails)
            code, got = self.ask("GET", "/api/closet")
            self.assertEqual((code, got["ok"], got["outfits"]), (200, False, []))
            self.assertEqual(self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})[0], 404)
            self.nothing_of("one")
            self.nothing_of("two")
            for path in ("/api/characters/two/model", "/api/actors/guest/model"):
                with mock.patch.object(actors, "get", lambda a: {"id": a}):
                    code, got = self.ask("POST", path, raw=b"x")
                self.assertEqual((code, "closet isn't there yet" in got["error"]), (400, True), path)
            self.assertEqual(self.ask("POST", "/api/characters/two/preview")[0], 400)
            self.assertEqual(self.jobs, [])
            self.assertEqual(self.ask("PUT", "/api/characters/two", {"name": "Still works"})[0], 200)

    def test_a_closet_that_doesnt_load_is_none(self):
        real = __import__

        def broken(name, *a, **k):
            if name == "closet":
                raise SyntaxError("half an update")
            return real(name, *a, **k)
        with mock.patch("builtins.__import__", broken):
            self.assertIsNone(W.module())
            self.assertIsNone(W.look("two")["picture"])

    # ---- clothes
    def test_only_what_was_tried_on_a_base_can_be_worn(self):
        for cid, outfit, why in (("one", "test_b", "tried on One"), ("two", "test_a", "part of their model"), ("one", "gone", "isn't in the closet"), ("three", "test_a", "no such character")):
            code, got = self.ask("POST", "/api/closet/wear", {"character": cid, "outfit": outfit})
            self.assertEqual(code, 400, outfit)
            self.assertIn(why, got["error"])

    def test_saving_the_profile_keeps_the_outfit_chosen_meanwhile(self):
        self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})
        self.ask("PUT", "/api/characters/one", {"name": "New name", "outfit": "test_b"})
        self.assertEqual((S.load_character("one")["name"], self.wears("one")), ("New name", "test_a"))

    def test_fit_it_is_one_job_in_the_render_lane(self):
        first = self.ask("POST", "/api/closet/fit", {"character": "one", "outfit": "test_b"})[1]
        again = self.ask("POST", "/api/closet/fit", {"character": "one", "outfit": "test_b"})[1]
        self.assertEqual((first["id"], len(self.jobs), first["lane"]), (again["id"], 1, "render"))
        self.assertEqual(self.jobs[0].cmd[-3:], ["fit", "test_b", "one"])
        self.assertEqual([(f["outfit"], f["character"]) for f in self.ask("GET", "/api/closet")[1]["fitting"]], [("test_b", "one")])
        self.assertEqual(self.ask("POST", "/api/closet/fit", {"character": "two", "outfit": "test_b"})[0], 400)

    def test_edit_keeps_what_isnt_the_pages(self):
        f = self.root / "assets" / "closet" / "test_a" / "outfit.json"
        f.write_text(json.dumps({"id": "test_a", "pattern": "x"}), encoding="utf-8")
        self.assertEqual(self.ask("PUT", "/api/closet/test_a", {"name": " A ", "group": "men", "words": [" Rain", "rain", "", "cosy  day"]})[0], 200)
        self.assertEqual(json.loads(f.read_text(encoding="utf-8")), {"id": "test_a", "pattern": "x", "name": "A", "group": "men", "words": ["rain", "cosy day"]})
        for bad in ({"name": "", "group": "men"}, {"name": "A", "group": "x"}):
            self.assertEqual(self.ask("PUT", "/api/closet/test_a", bad)[0], 400)
        self.assertEqual(self.ask("PUT", "/api/closet/..", {"name": "A", "group": "men"})[0], 400)

    def test_delete_undresses_first_and_says_what_stays(self):
        self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})
        code, got = self.ask("POST", "/api/closet/delete", {"ids": ["test_a", "test_plain"]})
        self.assertEqual((code, got["deleted"], [k["id"] for k in got["kept"]]), (200, ["test_a"], ["test_plain"]))
        self.assertFalse(self.wears("one"))
        self.assertEqual([o["id"] for o in self.ask("GET", "/api/closet/trash")[1]], ["test_a"])
        self.ask("POST", "/api/closet/restore", {"outfit": "test_a"})
        self.assertIn("test_a", [o["id"] for o in self.ask("GET", "/api/closet")[1]["outfits"]])

    def test_a_refused_delete_leaves_them_dressed(self):
        self.closet.own = "test_a"
        self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})
        self.ask("POST", "/api/closet/delete", {"ids": ["test_a"]})
        self.assertEqual(self.wears("one"), "test_a")

    def test_who_uses_it(self):
        (self.root / "episodes" / "e.json").write_text(json.dumps({"title": "A test video", "outfits": {"one": "test_a"}}), encoding="utf-8")
        self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})
        got = {o["id"]: o for o in self.ask("GET", "/api/closet")[1]["outfits"]}
        self.assertEqual((got["test_a"]["worn_by"], got["test_a"]["videos"], list(got["test_a"]["tried"])), (["one"], ["A test video"], ["one"]))
        self.assertEqual((got["test_b"]["worn_by"], got["test_b"]["videos"], got["test_b"]["tried"]), ([], [], {}))

    def test_what_fits_a_video(self):
        rainy = {"set": "park", "shots": [{"line": "Oh no.", "particles": "rain"}]}
        ask = lambda cid, ep: self.ask("POST", "/api/closet/propose", {"character": cid, "episode": ep})      # noqa: E731
        self.assertEqual(ask("one", rainy), (200, {"outfit": "test_a", "name": "test_a", "why": "It rains in this story"}))       # test_b fits too, but wasn't tried on
        self.assertEqual(ask("one", {"shots": [{"line": "Hello."}]})[1]["outfit"], None)
        self.assertEqual((ask("two", rainy)[0], ask("one", None)[0]), (400, 400))
        self.assertFalse(self.wears("one"))                           # it only says what fits

    # ---- models
    def upload(self, cid, vrm):
        self.assertEqual(self.ask("POST", f"/api/characters/{cid}/model", raw=vrm)[0], 200)
        return self.jobs[-1]

    def finish(self, job, vrm):
        out = Path(job.cmd[-1])
        out.write_bytes(b"blend of " + vrm)
        out.with_suffix(".report.json").write_text("{}", encoding="utf-8")
        job.on_done(job)

    def drawn(self, cid, outfit="test_a"):
        """What pipeline/new_body.py leaves."""
        job = self.jobs[-1]
        self.assertEqual((job.cmd[-2].endswith("new_body.py"), job.cmd[-1]), (True, cid))
        (self.chars / ".new" / f"{cid}.picture.png").write_bytes(PNG)
        (self.chars / ".new" / f"{cid}.outfit").write_text(outfit)
        job.status = "done"

    def new(self, cid, do):
        return self.ask("POST", f"/api/characters/{cid}/new", {"do": do})

    def test_a_new_model_is_seen_first_and_then_used(self):
        job = self.upload("one", b"BASE 2")
        self.assertEqual(self.ask("POST", "/api/characters/one/model", raw=b"x")[0], 400)          # one at a time
        self.finish(job, b"BASE 2")
        job.status = "done"
        got = self.ask("GET", "/api/characters/one")[1]
        self.assertEqual((got["new"]["state"], got["new"]["base"], got["new"]["picture"]), ("drawing", True, None))
        self.assertEqual((self.new("one", "use")[0], self.new("one", "keep")[0], (self.chars / "one.vrm").read_bytes()), (400, 400, b"BASE"))
        self.drawn("one")
        got = self.ask("GET", "/api/characters/one")[1]["new"]
        self.assertEqual((got["state"], self.ask("GET", got["picture"])), ("ready", (200, PNG)))
        self.closet.own = "test_a"
        code, got = self.new("one", "use")
        self.assertEqual((code, got["new"], (self.chars / "one.vrm").read_bytes(), (self.chars / "one.blend").read_bytes()), (200, None, b"BASE 2", b"blend of BASE 2"))
        self.assertEqual(list(W.pictures("test_a", "one")), ["front"])                              # the one just seen; the others are of the old body
        self.assertEqual(self.jobs[-1].cmd[-3:], ["fit", "test_a", "one"])
        self.assertEqual(got["fitting"]["id"], self.jobs[-1].id)

    def test_a_new_model_with_clothes_brings_its_picture(self):
        self.finish(self.upload("two", b"clothed 2"), b"clothed 2")
        self.jobs[0].status = "done"
        self.drawn("two")
        self.assertEqual(self.new("two", "use")[0], 200)
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png"), (200, PNG))
        self.assertEqual(len(self.jobs), 2)

    def test_the_picture_is_filed_under_the_outfit_that_was_drawn(self):
        self.finish(self.upload("one", b"BASE 2"), b"BASE 2")
        self.jobs[0].status = "done"
        self.drawn("one", outfit="test_b")
        self.closet.own = "test_a"                                   # they changed clothes since
        self.assertEqual(self.new("one", "use")[0], 200)
        self.assertEqual((list(W.pictures("test_b", "one")), W.pictures("test_a", "one")), (["front"], {}))

    def test_the_model_never_changes_while_clothes_are_fitted(self):
        self.finish(self.upload("one", b"BASE 2"), b"BASE 2")
        self.jobs[0].status = "done"
        self.drawn("one")
        (self.chars / "one-20260101-120000.vrm").write_bytes(b"x")
        (self.chars / "one-20260101-120000.blend").write_bytes(b"x")
        self.ask("POST", "/api/closet/fit", {"character": "one", "outfit": "test_a"})
        for got in (self.new("one", "use"), self.ask("POST", "/api/characters/one/earlier", {"stamp": "20260101-120000"})):
            self.assertEqual((got[0], "being fitted" in got[1]["error"]), (400, True))
        self.assertEqual((self.chars / "one.vrm").read_bytes(), b"BASE")
        self.jobs[-1].status = "done"
        self.assertEqual(self.new("one", "use")[0], 200)
        self.assertEqual(self.jobs[-1].cmd[-1], "one")

    def test_two_uploads_never_mix_and_nobody_is_deleted_meanwhile(self):
        started, go, real, got = threading.Event(), threading.Event(), server.Handler.body_to_file, []

        def slow(h, dest):
            started.set()
            go.wait(20)
            return real(h, dest)
        with mock.patch.object(server.Handler, "body_to_file", slow):
            first = threading.Thread(target=lambda: got.append(self.ask("POST", "/api/characters/two/model", raw=b"BASE 2")[0]))
            first.start()
            self.assertTrue(started.wait(20))
            self.assertEqual(self.ask("DELETE", "/api/characters/two")[0], 400)
            self.assertEqual(self.ask("POST", "/api/characters/two/new", {"do": "keep"})[0], 400)
            with mock.patch.object(server.Handler, "body_to_file", real):
                self.assertEqual(self.ask("POST", "/api/characters/two/model", raw=b"other")[0], 400)
            go.set()
            first.join(20)
        self.assertEqual((got, len(self.jobs), (self.chars / ".new" / "two.vrm").read_bytes()), ([200], 1, b"BASE 2"))

    def test_deleted_by_hand_during_the_upload_stays_deleted(self):
        real = server.Handler.body_to_file

        def gone(h, dest):
            (self.chars / "two.json").unlink()
            return real(h, dest)
        with mock.patch.object(server.Handler, "body_to_file", gone):
            self.assertEqual(self.ask("POST", "/api/characters/two/model", raw=b"BASE 2")[0], 400)
        self.assertEqual((self.jobs, (self.chars / "two.json").exists()), ([], False))
        self.assertEqual(self.ask("POST", "/api/characters/one/model", raw=b"BASE 2")[0], 200)     # (nothing stays held)

    def say(self, cid, clothes):
        return self.ask("POST", f"/api/characters/{cid}/clothes", {"clothes": clothes})

    def test_a_new_model_nobody_can_tell_is_asked_about_once(self):
        for clothes, base in ((False, True), (True, False)):
            self.jobs.clear()
            self.finish(self.upload("two", b"UNCLEAR"), b"UNCLEAR")
            self.jobs[0].status = "done"
            self.assertEqual((C.waiting("two")["state"], len(self.jobs), self.new("two", "use")[0]), ("ask", 1, 400))
            self.assertEqual(self.say("two", clothes)[1]["new"]["state"], "drawing")
            self.drawn("two")
            self.assertEqual(C.waiting("two")["base"], base)
            code, got = self.new("two", "use")
            self.assertEqual((code, got["base"], got["ask"], S.load_character("two")["clothes"]), (200, base, False, clothes))
            for j in self.jobs:
                j.status = "done"
        self.ask("PUT", "/api/characters/two", {"name": "Two", "clothes": False})                  # an older page doesn't change the answer
        self.assertIs(S.load_character("two")["clothes"], True)
        self.finish(self.upload("two", b"clothed"), b"clothed")
        for j in self.jobs:
            j.status = "done"
        self.drawn("two")
        self.new("two", "use")
        self.assertNotIn("clothes", S.load_character("two"))                                       # another model, another answer

    def test_the_model_in_use_is_asked_about_too(self):
        (self.chars / "two.blend").write_bytes(b"UNCLEAR")
        (self.chars / "two.preview.png").write_bytes(OLD)
        self.nothing_of("two")
        self.assertTrue(C.character_info("two")["ask"])
        self.assertEqual(self.say("two", "yes")[0], 400)
        self.assertEqual(self.say("two", True)[1]["base"], False)
        self.assertEqual((self.ask("GET", "/charimg/two.preview.png"), self.say("two", False)[0]), ((200, OLD), 400))

    def test_the_answer_only_counts_when_the_closet_looked(self):
        S.save_character("one", {**S.load_character("one"), "clothes": True})
        self.assertTrue(W.is_base("one"))                            # it can tell: a base stays a base
        with mock.patch.dict(sys.modules, {"closet": None}):
            self.assertIsNone(W.is_base("one"))
        with mock.patch.object(self.closet, "base_of", side_effect=OSError("broken")):
            self.assertIsNone(W.is_base("one"))

    def test_keep_the_old_one(self):
        self.finish(self.upload("two", b"BASE 2"), b"BASE 2")
        self.jobs[0].status = self.jobs[1].status = "failed"
        self.jobs[1].log = ["There is no outfit for this model yet."]
        got = self.ask("GET", "/api/characters/two")[1]["new"]
        self.assertEqual((got["state"], got["why"], self.new("two", "use")[0]), ("failed", "There is no outfit for this model yet.", 400))
        self.assertEqual(self.new("two", "again")[1]["new"]["state"], "drawing")
        self.jobs[-1].status = "failed"
        code, got = self.new("two", "keep")
        self.assertEqual((code, got["new"], (self.chars / "two.vrm").read_bytes(), list((self.chars / ".new").iterdir())), (200, None, b"clothed", []))
        self.assertEqual({f.name for f in (self.chars / ".trash").rglob("*.vrm")}, {"two.vrm"})     # not gone
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png"), (200, OLD))

    def test_a_first_model_is_used_at_once(self):
        S.save_character("three", {"name": "Three"})
        self.finish(self.upload("three", b"clothed"), b"clothed")
        self.assertEqual(((self.chars / "three.blend").read_bytes(), self.jobs[-1].cmd[-1], "character_preview.py" in self.jobs[-1].cmd[-2]), (b"blend of clothed", "three", True))
        S.save_character("four", {"name": "Four"})
        self.finish(self.upload("four", b"BASE"), b"BASE")
        self.assertEqual(self.jobs[-1].cmd[-3:], ["fit", "test_plain", "four"])                     # a base: only ever dressed

    def test_half_an_import_changes_nothing(self):
        before = {p.name: p.read_bytes() for p in self.chars.iterdir() if p.is_file()}
        for cid in ("two", "three"):
            if cid == "three":
                S.save_character("three", {"name": "Three"})
            job = self.upload(cid, b"x")
            self.assertEqual(job.cmd[3:5], ["--python-exit-code", "1"])                             # a crash in the script isn't "done"
            with self.assertRaisesRegex(ValueError, "Nothing changed"):
                job.on_done(job)                                                                    # no .blend came out
            job.status = "failed"
        after = {p.name: p.read_bytes() for p in self.chars.iterdir() if p.is_file() and not p.name.startswith("three")}
        self.assertEqual(after, before)
        self.assertIsNone(C.waiting("two"))

    def test_no_delete_while_a_model_is_added(self):
        job = self.upload("two", b"BASE 2")
        self.assertEqual(self.ask("DELETE", "/api/characters/two")[0], 400)
        self.finish(job, b"BASE 2")
        job.status = "done"
        self.assertEqual(self.ask("DELETE", "/api/characters/two")[0], 400)                         # its picture is being made
        self.jobs[-1].status = "failed"
        self.assertEqual(self.ask("DELETE", "/api/characters/two")[0], 200)
        self.assertEqual((list((self.chars / ".new").iterdir()), "two" in S.character_ids()), ([], False))

    def test_a_new_character_with_an_old_id_wears_nothing_of_it(self):
        self.dress("test_b", "two")
        for f in self.chars.glob("two*"):
            f.unlink()
        os.utime(self.root / "assets" / "closet" / "test_b" / "two" / "front.png", (5, 5))
        S.save_character("two", {"name": "New two"})
        self.finish(self.upload("two", b"BASE"), b"BASE")
        self.assertEqual(W.pictures("test_b", "two"), {})

    def test_an_earlier_model_comes_back_and_the_other_is_kept(self):
        with mock.patch.object(server, "stamp", lambda: "20260101-120000"):
            C.swap_model("two", self.files("two", b"BASE 2"))
        self.assertEqual(C.character_info("two")["earlier"], ["20260101-120000"])
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png")[0], 404)                       # not the picture of the model before
        with mock.patch.object(server, "stamp", lambda: "20260102-120000"):
            code, got = self.ask("POST", "/api/characters/two/earlier", {"stamp": "20260101-120000"})
        self.assertEqual((code, got["base"], got["earlier"]), (200, False, ["20260102-120000"]))
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png"), (200, OLD))                   # their own picture came back with them
        self.assertEqual(self.ask("POST", "/api/characters/two/earlier", {"stamp": "20260101-120000"})[0], 400)

    def test_an_earlier_model_never_brings_a_picture_of_another_body(self):
        os.utime(self.chars / "two.preview.png", (5, 5))             # older than the model: maybe of a base
        with mock.patch.object(server, "stamp", lambda: "20260101-120000"):
            C.swap_model("two", self.files("two", b"BASE 2"))
        self.ask("POST", "/api/characters/two/earlier", {"stamp": "20260101-120000"})
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png")[0], 404)

    def files(self, cid, vrm):
        at = self.root / "made"
        at.mkdir(exist_ok=True)
        (at / f"{cid}.vrm").write_bytes(vrm)
        (at / f"{cid}.blend").write_bytes(b"blend of " + vrm)
        return {end: at / f"{cid}{end}" for end in (".vrm", ".blend")}

    def test_only_whole_earlier_models_are_offered(self):
        for name in ("two-20260101-120000.blend", "two-20260201-120000.vrm", "two-20260201-120001.blend", "two-20260301-120000.vrm"):
            (self.chars / name).write_bytes(b"x")
        self.assertEqual(C.character_info("two")["earlier"], ["20260201-120001"])

    def test_a_file_in_use_changes_nothing(self):
        (self.chars / "two-20260201-120000.vrm").write_bytes(b"x")
        (self.chars / "two-20260201-120000.blend").write_bytes(b"x")
        before = {p.name: p.read_bytes() for p in self.chars.iterdir()}
        real = Path.replace

        def busy(a, b):
            if a.name == "two-20260201-120000.blend":
                raise PermissionError("in use")
            return real(a, b)
        with mock.patch.object(Path, "replace", busy):
            self.assertEqual(self.ask("POST", "/api/characters/two/earlier", {"stamp": "20260201-120000"})[0], 400)
        self.assertEqual({p.name: p.read_bytes() for p in self.chars.iterdir()}, before)

    def test_the_picture_button_never_draws_a_base(self):
        self.ask("POST", "/api/characters/one/preview")
        self.assertEqual(self.jobs[-1].cmd[-3:], ["fit", "test_plain", "one"])
        self.closet.own = None
        code, got = self.ask("POST", "/api/characters/one/preview")
        self.assertEqual((code, got["error"], len(self.jobs)), (400, "Base model, needs an outfit", 1))
        self.ask("POST", "/api/characters/two/preview")
        self.assertIn("character_preview.py", self.jobs[-1].cmd[-2])

    def test_an_import_stopped_by_a_restart_still_waits_for_a_yes(self):
        job = self.upload("two", b"BASE 2")
        job.status = "failed"
        again = server.revive({"kind": "import", "cmd": job.cmd, "result": {"imports": "two"}})
        self.finish(again, b"BASE 2")
        self.assertEqual((C.waiting("two")["state"], (self.chars / "two.vrm").read_bytes()), ("drawing", b"clothed"))


class RealCloset(Api):
    """The same page over pipeline/closet.py itself, with made-up outfits: right after an update nothing has been fitted."""
    def setUp(self):
        super().setUp()
        self.there.stop()
        for target, name, value in ((closet, "CLOSET", self.root / "assets" / "closet"), (closet, "_seen", {})):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        S.write_json(closet.CLOSET / "patterns" / "catalogue.json", {i: {"name": i.title(), "group": "women", "words": ["rain"], **({"default_for": "one"} if i == "test_a" else {})}
                                                                    for i in ("test_a", "test_b", closet.PLAIN)})
        for cid, materials in (("one", T.BASE), ("two", T.CLOTHED)):
            T.vrm(self.chars / f"{cid}.vrm", materials)
            T.blend(self.chars / f"{cid}.blend", materials)
            (self.chars / f"{cid}.preview.png").write_bytes(OLD)
        for f in (closet.CLOSET / "test_a" / "one").iterdir():      # (of the body before)
            os.utime(f, (5, 5))

    def test_right_after_the_update(self):
        got = self.ask("GET", "/api/closet")[1]
        who = {c["id"]: c for c in got["characters"]}
        self.assertEqual((who["one"]["base"], who["one"]["outfit"], who["one"]["picture"]), (True, "test_a", None))      # the page offers "Dress them"
        self.assertEqual((who["two"]["base"], who["two"]["picture"][:8]), (False, "/charimg"))
        self.assertEqual((len(got["outfits"]), self.ask("GET", "/charimg/one.preview.png")[0]), (3, 404))
        self.ask("POST", "/api/characters/one/preview")
        self.assertEqual(self.jobs[-1].cmd[-3:], ["fit", "test_a", "one"])

    def test_dressed_worn_deleted_and_back(self):
        self.dress("test_b", "one")
        self.assertEqual(self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_b"})[0], 200)
        self.assertEqual(self.ask("GET", "/charimg/one.preview.png"), (200, PNG))
        got = self.ask("POST", "/api/closet/delete", {"ids": ["test_b", "test_a"]})[1]
        self.assertEqual((got["deleted"], [k["id"] for k in got["kept"]], self.wears("one")), (["test_b"], ["test_a"], None))
        self.assertRegex(self.ask("GET", "/api/closet/trash")[1][0]["when"], r"^\d{8}-\d{6}$")
        self.assertEqual(self.ask("POST", "/api/closet/restore", {"outfit": "test_b"})[0], 200)
        self.assertEqual(sorted(W.pictures("test_b", "one")), ["back", "close", "front"])


# only its own two tests: the others above are written for the stand-in
for _name in [n for n in dir(Api) if n.startswith("test_")]:
    setattr(RealCloset, _name, None)


class NewBody(unittest.TestCase):
    """pipeline/new_body.py: a base is only ever drawn in clothes."""
    def draw(self, body, dressed=b"clothed", said=None):
        with tempfile.TemporaryDirectory() as tmp:
            chars = Path(tmp)
            new = chars / ".new"
            new.mkdir()
            (new / "one.vrm").write_bytes(body)
            (new / "one.blend").write_bytes(body)
            if said:
                (new / "one.clothes").write_text(said)
            closet, drawn = Closet(chars), []
            closet.fitted = lambda vrm, outfit: vrm.with_name("dressed.blend") if vrm.with_name("dressed.blend").write_bytes(dressed) else None

            def preview(cid, blender, model=None, out=None, clothes=None):
                self.assertIs(clothes, True)                         # (else the closet puts a stand-in there)
                drawn.append(Path(model).read_bytes())
                Path(out).write_bytes(PNG)
                return True
            fake = types.ModuleType("character_preview")
            fake.preview = preview
            run = types.ModuleType("run_episode")
            run.BLENDER_DEFAULT, run.tool = "", lambda *a: "blender"
            with mock.patch.object(S, "CHAR_DIR", chars), mock.patch.object(new_body, "report", lambda *a: None), \
                    mock.patch.dict(sys.modules, {"closet": closet, "character_preview": fake, "run_episode": run}):
                try:
                    new_body.draw("one")
                except RuntimeError as exc:
                    return str(exc), drawn, (new / "one.picture.png").exists()
                if b"BASE" in body or said == "false":
                    self.assertEqual((new / "one.outfit").read_text(), "test_plain")
                return "", drawn, (new / "one.picture.png").exists()

    def test_drawn_in_clothes_or_not_at_all(self):
        self.assertEqual(self.draw(b"BASE"), ("", [b"clothed"], True))
        self.assertEqual(self.draw(b"clothed 2"), ("", [b"clothed 2"], True))
        why, drawn, there = self.draw(b"BASE", dressed=b"still BASE")
        self.assertEqual((bool(why), drawn, there), (True, [], False))
        why, drawn, there = self.draw(b"UNCLEAR")
        self.assertEqual((bool(why), drawn, there), (True, [], False))
        self.assertEqual(self.draw(b"UNCLEAR", said="false"), ("", [b"clothed"], True))
        self.assertEqual(self.draw(b"UNCLEAR", said="true"), ("", [b"UNCLEAR"], True))


@unittest.skipUnless(P.NODE, "needs Node")
class News(unittest.TestCase):
    def test_news_behind_unsaved_changes_is_said(self):
        got = P.js("""location.hash = "#characters"; const drawn = [], asked = []; globalThis.pageCharacters = () => drawn.push(1);
          UNSAVED = () => asked.push(CHAR_NEWS); redrawCharsCalmly(); const first = [CHAR_NEWS, asked.at(-1), drawn.length];
          return first;""", "closet.js", "characters.js")
        self.assertEqual(got, [True, True, 0])                       # nothing typed is lost, and the bar is written again with the news


@unittest.skipUnless(P.NODE, "needs Node")
class Voice(unittest.TestCase):
    def test_fine_tuning_is_folded_until_something_in_it_was_changed(self):
        for voice, opened in (({"engine": "edge", "name": "x"}, False), ({"engine": "edge", "rate": "+8%"}, True), ({"engine": "local", "shift": 1}, False),
                              ({"engine": "local", "shift": 1.2}, True), ({"engine": "kokoro", "speed": 0.9}, True)):
            got = P.js(f"""globalThis.fetch = async () => ({{ ok: true, json: async () => [] }}); const box = el(); box.querySelector = () => null;
              voiceEditor(box, {json.dumps(voice)}, () => {{}}); return box.innerHTML;""")
            tag = re.search(r'<details class="fine-tune" (\w*)>', got)
            self.assertEqual(tag[1] == "open", opened, voice)
            self.assertLess(got.index("Kind of voice"), tag.start())
            self.assertGreater(got.index('data-k="shift"'), tag.start())

    def box(self, voice, settings, opts="{}"):
        return P.js(f"""globalThis.fetch = async () => ({{ ok: true, json: async () => [] }}); META = {{ settings: {{ voice: {json.dumps(settings)} }} }}; const box = el(); box.querySelector = () => null;
          const v = {json.dumps(voice)}; voiceEditor(box, v, () => {{}}, {opts}); return [box.innerHTML, v];""")

    def test_an_empty_field_shows_what_is_used(self):
        """As S.layered_voice does it: Settings' value while it's the same kind of voice. It stays empty in the file."""
        shown = lambda html: dict(re.findall(r'data-k="(\w+)"[^>]* placeholder="([^"]*)"', html))  # noqa: E731
        got, v = self.box({"engine": "local", "ref": "a.wav"}, {"engine": "local", "shift": 1.2, "exaggeration": 0.7, "rate": "+8%"})
        self.assertEqual(shown(got), {"exaggeration": "0.7 (from Settings)", "shift": "1.2 (from Settings)"})
        self.assertIn("emotion 0.7, pitch shift 1.2 from Settings", got)               # said while it's folded, too
        self.assertEqual(v, {"engine": "local", "ref": "a.wav"})
        got, _ = self.box({"engine": "edge", "name": "x"}, {"engine": "local", "shift": 1.2})
        self.assertEqual(shown(got), {"rate": "+0%", "pitch": "+0Hz", "shift": "1"})       # another kind: nothing of it is used
        self.assertNotIn("from Settings", got)
        got, _ = self.box({"engine": "local", "shift": 1.1}, {"engine": "local", "shift": 1.2})
        self.assertIn('value="1.1"', got)
        self.assertNotIn("pitch shift 1.2 from", got)
        _, v = self.box({}, {"engine": "kokoro", "name": "bf_emma"})                       # none of their own: the one in Settings
        self.assertEqual(v, {"engine": "kokoro", "name": "bf_emma"})
        got, _ = self.box({"engine": "edge", "name": "x"}, {"engine": "edge", "rate": "+30%"}, '{ usual: { engine: "edge", rate: "+8%" } }')
        self.assertEqual(shown(got)["rate"], "+8%")                                        # Settings' own box: what the studio comes with


if __name__ == "__main__":
    unittest.main()
