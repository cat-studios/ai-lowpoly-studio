"""📅 The post calendar (pipeline/schedule.py): time slots, adding / moving / cancelling, and the clock's tick."""
import datetime
import sys
import tempfile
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
            schedule.add("v", "tiktok", None, {})
        it = schedule.add("v", "instagram", None, {"caption": "hi", "trial": True})
        self.assertEqual(it["status"], "waiting")
        with self.assertRaises(ValueError):
            schedule.move(it["id"], 1000)                                   # in the past
        schedule.cancel(it["id"])
        self.assertEqual(schedule.items(active_only=True), [])
        schedule.move(it["id"], it["at"] + 3600)                            # a cancelled one comes back
        self.assertEqual(schedule.items(active_only=True)[0]["at"], it["at"] + 3600)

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
        schedule.tick(lambda i: "J", lambda j: None, now=b["at"] + 60)      # both start
        schedule.tick(lambda i: "J", lambda j: "gone", now=b["at"] + 120)   # the studio restarted meanwhile
        self.assertTrue(all(i["status"] == "failed" for i in schedule.items()))
        c = schedule.add("v", "instagram", None, {})
        schedule.tick(lambda i: "J", lambda j: None, now=c["at"] + (schedule.LATE_HOURS + 1) * 3600)
        self.assertEqual(schedule._find(schedule.load(), c["id"])["status"], "missed")
        self.assertNotEqual(a["id"], b["id"])


if __name__ == "__main__":
    unittest.main()
