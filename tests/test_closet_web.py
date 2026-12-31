"""The Characters page and the Closet: their API (web/closet_web.py, web/characters_web.py) over a real local server with a stand-in
`closet` module, no job is started. Mostly: a base model without clothes is never sent. python -m unittest discover tests"""
import http.client
import json
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import characters_web as C  # noqa: E402
import closet_web as W  # noqa: E402
import server  # noqa: E402

S = server.S
PNG = b"\x89PNG the outfit"
OLD = b"\x89PNG an old picture of the base"


class Closet(types.ModuleType):
    """closet.py as agreed; a model whose .vrm says BASE has no clothes."""
    def __init__(self, chars):
        super().__init__("closet")
        self.chars, self.ids, self.gone, self.own = chars, ["test_a", "test_b", "test_plain"], [], "test_plain"

    def is_base(self, cid):
        return b"BASE" in (self.chars / f"{cid}.vrm").read_bytes()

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
                                    (server.logs, "event", lambda *a: None), (server.logs, "error", lambda *a: None), (S, "CHAR_DIR", self.chars),
                                    (S, "load_settings", lambda: {"active_character": "one"}), (W, "module", lambda: self.closet)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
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

    def test_not_sure_counts_as_a_base(self):
        with mock.patch.object(self.closet, "is_base", side_effect=OSError("broken")), mock.patch.object(self.closet, "default_for", side_effect=OSError("broken")):
            self.assertEqual(self.ask("GET", "/charimg/two.preview.png")[0], 404)
            self.assertIsNone(W.look("two")["picture"])

    def test_the_fitted_models_are_never_sent(self):
        d = self.root / "assets" / "closet" / "fitted" / "one"
        d.mkdir(parents=True)
        (d / "front.png").write_bytes(OLD)
        for path in ("fitted/one/front.png", "test_a/one/other.png", "../characters/one/front.png"):
            self.assertEqual(self.ask("GET", "/closetimg/" + path)[0], 404, path)
        self.assertEqual(self.ask("GET", "/closetimg/test_a/one/close.png"), (200, PNG))

    # ---- without closet.py
    def test_without_the_closet_all_else_works(self):
        with mock.patch.object(W, "module", lambda: None):
            code, got = self.ask("GET", "/api/closet")
            self.assertEqual((code, got["ok"], got["outfits"]), (200, False, []))
            self.assertEqual(self.ask("POST", "/api/closet/wear", {"character": "one", "outfit": "test_a"})[0], 404)
            self.assertEqual(self.ask("GET", "/charimg/one.preview.png"), (200, OLD))
            self.assertFalse(self.ask("GET", "/api/characters")[1][0]["base"])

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

    def test_a_new_model_takes_over_only_when_it_is_ready(self):
        job = self.upload("two", b"BASE 2")
        self.assertEqual(self.ask("POST", "/api/characters/two/model", raw=b"x")[0], 400)          # one at a time
        self.assertEqual((self.chars / "two.vrm").read_bytes(), b"clothed")
        self.finish(job, b"BASE 2")
        self.assertEqual(((self.chars / "two.vrm").read_bytes(), (self.chars / "two.blend").read_bytes()), (b"BASE 2", b"blend of BASE 2"))
        self.assertEqual(len(self.jobs), 1)                                                         # a base: no picture by itself
        self.assertTrue(job.result["base"])
        job.status = "done"
        self.finish(self.upload("two", b"clothed 2"), b"clothed 2")
        self.assertEqual([j.kind for j in self.jobs], ["import", "import", "preview"])
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png")[0], 404)                       # not the picture of the model before

    def test_an_earlier_model_comes_back_and_the_other_is_kept(self):
        with mock.patch.object(server, "stamp", lambda: "20260101-120000"):
            self.finish(self.upload("two", b"BASE 2"), b"BASE 2")
        self.assertEqual(C.character_info("two")["earlier"], ["20260101-120000"])
        with mock.patch.object(server, "stamp", lambda: "20260102-120000"):
            code, got = self.ask("POST", "/api/characters/two/earlier", {"stamp": "20260101-120000"})
        self.assertEqual((code, got["base"], got["earlier"]), (200, False, ["20260102-120000"]))
        self.assertEqual(self.ask("GET", "/charimg/two.preview.png"), (200, OLD))                   # their own picture came back with them
        self.assertEqual(self.ask("POST", "/api/characters/two/earlier", {"stamp": "20260101-120000"})[0], 400)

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

    def test_an_import_stopped_by_a_restart_still_takes_over(self):
        job = self.upload("two", b"BASE 2")
        again = server.revive({"kind": "import", "cmd": job.cmd, "result": job.result})
        self.finish(again, b"BASE 2")
        self.assertEqual((self.chars / "two.vrm").read_bytes(), b"BASE 2")


if __name__ == "__main__":
    unittest.main()
