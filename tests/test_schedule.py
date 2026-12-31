"""📅 The post calendar (pipeline/schedule.py): time slots, adding / moving / cancelling, and the clock's tick."""
import datetime
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import schedule  # noqa: E402


class Calendar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "output").mkdir()
        (root / "output" / "v.mp4").write_bytes(b"x")
        self.p = [mock.patch.object(schedule, "ROOT", root), mock.patch.object(schedule, "STORE", root / "output" / "s.json"),
                  mock.patch.object(schedule, "SPECS", root / "build"),
                  mock.patch.object(schedule.S, "load_settings",
                                    return_value={"schedule": {"times": ["18:00", "12:00", "bad"], "days": ["Mon", "wed"]}})]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def test_cfg_reads_names_and_skips_junk(self):
        self.assertEqual(schedule.cfg(), {"times": [(12, 0), (18, 0)], "days": [0, 2]})

    def test_next_slot_skips_days_and_taken_slots(self):
        mon = datetime.datetime(2026, 12, 7, 11, 0).timestamp()           # a Monday, 11:00
        at = schedule.next_slot(now=mon)
        self.assertEqual(datetime.datetime.fromtimestamp(at), datetime.datetime(2026, 12, 7, 12, 0))
        db = {"items": [{"platform": "instagram", "status": "waiting", "at": at}]}
        self.assertEqual(datetime.datetime.fromtimestamp(schedule.next_slot(now=mon, db=db)),
                         datetime.datetime(2026, 12, 7, 18, 0))
        late = datetime.datetime(2026, 12, 7, 17, 55).timestamp()          # too close: LEAD -> Wednesday noon
        self.assertEqual(datetime.datetime.fromtimestamp(schedule.next_slot(now=late)),
                         datetime.datetime(2026, 12, 9, 12, 0))

    def test_add_move_cancel(self):
        with self.assertRaises(ValueError):
            schedule.add("nope", "instagram", None, {})
        with self.assertRaises(ValueError):
            schedule.add("v", "myspace", None, {})
        it = schedule.add("v", "instagram", None, {"caption": "hi", "trial": True})
        self.assertEqual(it["status"], "waiting")
        with self.assertRaises(ValueError):
            schedule.move(it["id"], 1000)                                   # in the past
        schedule.cancel(it["id"])
        self.assertEqual(schedule.items(active_only=True), [])
        schedule.move(it["id"], it["at"] + 3600)                            # a cancelled one comes back
        self.assertEqual(schedule.items(active_only=True)[0]["at"], it["at"] + 3600)

    def test_a_time_that_is_free_for_several(self):
        at = schedule.next_slot("instagram")
        schedule.save({"items": [{"id": "a", "video": "w", "platform": "facebook", "at": at, "spec": {}, "status": "waiting"}]})
        self.assertEqual(schedule.next_slot("instagram"), at)
        self.assertEqual(schedule.next_slot(["instagram"]), at)
        self.assertGreater(schedule.next_slot(["instagram", "facebook"]), at)

    def test_what_did_not_go_out(self):
        now = time.time()
        item = lambda iid, status, **more: {"id": iid, "video": more.pop("video", iid), "platform": "instagram", "at": now - 1000, "made": now - 2000, "spec": {}, "status": status, **more}      # noqa: E731
        maybe = schedule.maybe("instagram")
        schedule.save({"items": [item("a", "failed", error="the posting job failed"), item("b", "missed"), item("c", "failed", error=maybe), item("d", "waiting"), item("e", "cancelled"),
                                 item("f", "failed"), item("g", "failed"), item("g2", "waiting", video="g"), item("h", "failed", at=now - 40 * 86400),
                                 item("i", "failed", error="the studio restarted while it was posting - check Instagram before posting it again")]})
        records = {"f": [{"at": now - 10}], "a": [{"at": now - 5000}], "k": [{"at": now - 50, "maybe": True}], "c": [{"at": now - 900, "maybe": True}], "l": [{"at": now, "maybe": True}, {"at": now}]}
        with mock.patch.object(schedule, "posted_records", lambda p: records if p == "instagram" else {}):
            got = {i["video"]: i["look"] for i in schedule.wrong()}
        # posted since (f), waiting there again (g), long ago (h): not said; an unclear answer is looked at first
        self.assertEqual(got, {"a": False, "b": False, "c": True, "i": True, "k": True})

    def test_what_counts_as_since_is_your_asking_not_its_time(self):
        """Planned for 18:00, posted by hand at 15:00, then missed: it is there. While a job posts, nothing went wrong yet."""
        now = time.time()
        schedule.save({"items": [{"id": "a", "video": "v", "platform": "instagram", "at": now - 1000, "made": now - 90000, "spec": {}, "status": "missed"}]})
        for recs, busy, want in (([{"at": now - 9000}], (), []), ([{"at": now - 99999}], (), ["v"]), ([{"at": now, "maybe": True}], (), ["v"]), ([{"at": now, "maybe": True}], {("v", "instagram")}, [])):
            with mock.patch.object(schedule, "posted_records", lambda p: {"v": recs} if p == "instagram" else {}):
                self.assertEqual([i["video"] for i in schedule.wrong(busy=busy)], want, recs)
        with mock.patch.object(schedule, "posted_records", lambda p: {"w": [{"at": now, "maybe": True}]} if p == "instagram" else {}):
            day = datetime.datetime.fromtimestamp(now)
            self.assertEqual([[i["video"] for i in schedule.month(day.year, day.month, b) if i["video"] == "w"] for b in ((), {("w", "instagram")})], [["w"], []])

    def test_posted_by_hand_after_it_without_an_answer(self):
        """The post itself failed clearly; a second try from the Videos page may be there: no Try again for either."""
        now = time.time()
        schedule.save({"items": [{"id": "a", "video": "v", "platform": "instagram", "at": now - 1000, "made": now - 2000, "asked": now - 1000, "spec": {},
                                  "status": "failed", "error": "the posting job failed"}]})
        for at, look in ((now - 500, True), (now - 1500, False)):          # (the older one: you asked again after it)
            with mock.patch.object(schedule, "posted_records", lambda p: {"v": [{"at": at, "maybe": True}]} if p == "instagram" else {}):
                day = datetime.datetime.fromtimestamp(now - 1000)
                got = [schedule.wrong(), [i for i in schedule.month(day.year, day.month) if i["id"] == "a"]]
            self.assertEqual([[(i["look"], i["error"].startswith("maybe")) for i in g] for g in got], [[(look, look)]] * 2)

    def test_delete(self):
        a = schedule.add("v", "instagram", None, {"caption": "a"})
        b = schedule.add("v", "instagram", None, {"caption": "b"})
        schedule.delete(a["id"])
        self.assertEqual([i["id"] for i in schedule.items()], [b["id"]])
        self.assertEqual(schedule.load()["deleted"][0]["id"], a["id"])     # kept aside, never lost for good
        with self.assertRaises(ValueError):
            schedule.delete(a["id"])
        db = schedule.load()
        db["items"][0]["status"] = "posting"
        schedule.save(db)
        with self.assertRaises(ValueError):
            schedule.delete(b["id"])                                        # not while it's being posted

    def test_tick_posts_due_ones(self):
        it = schedule.add("v", "instagram", None, {"caption": "hi"})
        started = []
        schedule.tick(lambda i: started.append(i["id"]) or "J1", lambda j: None, now=it["at"] - 5)
        self.assertEqual(started, [])                                       # not yet
        schedule.tick(lambda i: started.append(i["id"]) or "J1", lambda j: None, now=it["at"] + 5)
        self.assertEqual(started, [it["id"]])
        self.assertEqual(schedule.items()[0]["status"], "posting")
        self.assertEqual(schedule.command(schedule.items()[0])[-3], "v")
        schedule.tick(lambda i: "J2", lambda j: "done", now=it["at"] + 60)
        self.assertEqual(schedule.items()[0]["status"], "posted")

    def test_missed_and_lost_jobs(self):
        a = schedule.add("v", "instagram", None, {})
        b = schedule.add("v", "instagram", None, {})
        schedule.tick(lambda i: "J", lambda j: None, now=a["at"] + 60)      # both start (the slots can be
        schedule.tick(lambda i: "J", lambda j: None, now=b["at"] + 60)      # a day apart - more than LATE_HOURS)
        schedule.tick(lambda i: "J", lambda j: "gone", now=b["at"] + 120)   # the studio restarted meanwhile
        self.assertTrue(all(i["status"] == "failed" for i in schedule.items()))
        c = schedule.add("v", "instagram", None, {})
        schedule.tick(lambda i: "J", lambda j: None, now=c["at"] + (schedule.LATE_HOURS + 1) * 3600)
        self.assertEqual(schedule._find(schedule.load(), c["id"])["status"], "missed")
        self.assertNotEqual(a["id"], b["id"])



class AutoMadeToCalendar(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
        import server  # noqa: F401
        import schedule_web
        self.W = schedule_web
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_it(self, ep, check=None, items=()):
        f = self.out / "ep.json"
        f.write_text(__import__("json").dumps(ep), encoding="utf-8")
        if check is not None:
            (self.out / "v_check.json").write_text(__import__("json").dumps({"issues": check}), encoding="utf-8")
        added = []
        with mock.patch.object(self.W.SV, "OUTPUT", self.out),                 mock.patch.object(schedule, "items", return_value=list(items)),                 mock.patch.object(schedule, "add", side_effect=lambda v, p, at, spec: added.append((v, p, spec)) or {"at": 0}),                 mock.patch.object(self.W, "_posted", return_value=None),                 mock.patch.object(self.W, "spec_for", return_value={"caption": "c", "auto": True}):
            self.W._after_render(f, "v")
        return added

    def test_marked_episode_goes_on_the_calendar(self):
        self.assertEqual(self.run_it({"to_calendar": "instagram"}, check=[{"level": "info"}]),
                         [("v", "instagram", {"caption": "c", "auto": True})])

    def test_what_you_took_off_stays_off(self):
        with mock.patch.object(schedule, "load", return_value={"items": [], "deleted": [{"video": "v", "platform": "instagram"}, {"video": "w", "platform": "facebook"}]}):
            self.assertEqual([p for _, p, _ in self.run_it({"to_calendar": "instagram,facebook"})], ["facebook"])

    def test_not_marked_warned_or_already_there(self):
        self.assertEqual(self.run_it({}), [])
        self.assertEqual(self.run_it({"to_calendar": "instagram"}, check=[{"level": "warn", "what": "x"}]), [])
        self.assertEqual(len(self.run_it({"to_calendar": "instagram", "calendar_skip_warn": False},
                                         check=[{"level": "warn", "what": "x"}])), 1)
        self.assertEqual(self.run_it({"to_calendar": "instagram"}, items=[{"id": "a"}]), [])

    def test_weekly_spec_carries_the_platform(self):
        import weekly
        self.assertEqual(weekly.calendar_for({"calendar": "instagram"}), "instagram")
        self.assertIsNone(weekly.calendar_for({"calendar": "myspace"}))
        self.assertIsNone(weekly.calendar_for({}))


if __name__ == "__main__":
    unittest.main()
