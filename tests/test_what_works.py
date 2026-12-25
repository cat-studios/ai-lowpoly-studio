"""What works (pipeline/learn.py): one fair score a video over every platform - made-up rows, nothing read from disk but
a temp folder.  python -m unittest discover tests"""
import json
import random
import sys
import tempfile
import time
import unittest
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import fbpost  # noqa: E402
import learn  # noqa: E402
import stats  # noqa: E402

CFG = {"on": True, "explore": 0, "min_videos": 6}


def ago(days):
    return datetime.fromtimestamp(time.time() - days * 86400, timezone.utc).isoformat()


def vid(ig=None, yt=None, fb=None, kind="what_if", secs=40, pct=None, days=None, **more):
    """A Stats row; no number = not on that platform."""
    r = {"template": kind, "hook_style": "question", "seconds": secs, "views": ig, "published": days and ago(days), **more}
    for name, views in (("yt", yt), ("fb", fb)):
        if views is not None:
            r[name] = {"views": views, "published": days and ago(days)}
    if pct is not None:
        r["yt"]["avg_view_pct"] = pct
    return r


USUAL = [vid(200 + i, 300 + i, 100 + i) for i in range(-5, 6)]


def score(*rows):
    """The scores of `rows` among eleven usual videos."""
    return [s for _, s in learn.scores(USUAL + list(rows))][len(USUAL):]


class Score(unittest.TestCase):
    def test_strong_on_two_beats_lucky_on_one(self):
        strong, lucky = score(vid(600, 900, 100), vid(1200, 300, 100))
        self.assertGreater(strong, lucky)
        self.assertGreater(lucky, 0)

    def test_every_platform_has_its_own_median(self):
        a, b = score(vid(400, 300, 100), vid(200, 600, 100))         # twice the usual, here or there
        self.assertAlmostEqual(a, b, delta=0.03)

    def test_a_missing_platform_is_neither_good_nor_bad(self):
        usual, on_two, on_one = score(vid(200, 300, 100), vid(None, 300, 100), vid(200))
        self.assertAlmostEqual(usual, on_two, delta=0.01)
        self.assertAlmostEqual(usual, on_one, delta=0.01)
        twice, twice_on_two = score(vid(400, 600, 200), vid(400, 600))
        self.assertAlmostEqual(twice, twice_on_two, delta=0.05)

    def test_a_viral_post_is_damped(self):
        rows = [vid(200, 300, 100, "top_five") for _ in range(4)] + [vid(200, 300, 20000, "top_five")]
        lf, _ = learn.lifts(USUAL + rows)
        self.assertLess(lf["kind"]["top_five"]["lift"], 1.4)          # (its plain average is 14 times the usual)
        self.assertGreater(lf["kind"]["top_five"]["lift"], 1.0)

    def test_engagement_by_its_own_platforms_views(self):
        for r in USUAL:
            r["likes"] = 20
        self.addCleanup(lambda: [r.pop("likes") for r in USUAL])
        liked, plain, viral = score(vid(200, 300, 100, likes=80), vid(200, 300, 100, likes=20),
                                    vid(200, 30000, 100, likes=20))
        self.assertGreater(liked, plain)
        self.assertLess(liked - plain, 0.4)                           # weighs less than views
        self.assertGreater(viral, plain)                              # YouTube's views don't thin out Instagram's likes

    def test_typed_views_alone_are_no_bad_engagement(self):
        liked = [vid(200, likes=40) for _ in range(5)]
        self.assertEqual({s for _, s in learn.scores(liked + [vid(200)])}, {0})

    def test_watched_is_compared_with_videos_of_that_length(self):
        short = [vid(200, 300, secs=20 + i / 10, pct=80, kind="short") for i in range(11)]
        long = [vid(200, 300, secs=60 + i / 10, pct=30, kind="long") for i in range(11)]
        for _, s in learn.scores(short + long):
            self.assertAlmostEqual(s, 0, places=6)
        good = vid(200, 300, secs=60, pct=50)                         # below every short one, far above its own length
        self.assertGreater(learn.scores(short + long + [good])[-1][1], 0.05)

    def test_nothing_much_to_go_on(self):
        self.assertEqual(learn.scores([]), [])
        self.assertEqual(learn.scores([{"template": "x"}, vid(), {"yt": None, "fb": {"likes": 3, "views": None}}]), [])
        self.assertEqual([s for _, s in learn.scores([vid(5)])], [0])
        self.assertEqual([s for _, s in learn.scores([vid(0, 0, 0, pct=0.0), vid(0, 0, 0, pct=None, secs=None)])], [0, 0])
        self.assertEqual(score(vid(None, 300, likes=None, reach=200))[0], score(vid(200, 300))[0])   # reach stands in
        lone = learn.scores([vid(100), vid(100), vid(100, None, 7)])  # Facebook has one video: that's its usual
        self.assertEqual([s for _, s in lone], [0, 0, 0])


class Young(unittest.TestCase):
    def test_young_posts_wait(self):
        rows = USUAL + [vid(5, 5, 5, days=1), vid(200, 300, 100, days=4)]
        self.assertEqual(len(learn.scores(rows)), len(USUAL) + 1)
        self.assertEqual(learn.report(rows)["waiting"], 1)
        self.assertEqual(learn.report(rows)["videos"], len(USUAL) + 1)

    def test_per_platform(self):
        r = vid(200, 300, 2, days=9)
        r["fb"]["published"] = ago(1)
        self.assertEqual(set(learn._posts(r)), {"ig", "yt"})
        self.assertAlmostEqual(*score(r, vid(200, 300)))
        self.assertEqual(learn.report([r])["waiting"], 0)

    def test_a_post_without_a_date_takes_the_videos(self):
        for days, counts in ((1, set()), (9, {"ig", "yt", "fb"})):
            r = vid(200, 0, 2)
            r["published"] = ago(days)
            self.assertEqual(set(learn._posts(r)), counts)
        r = vid(200, 0, 2)                                            # Instagram's isn't known: YouTube's
        r["yt"]["published"] = ago(1)
        self.assertEqual(learn._posts(r), {})

    def test_the_age_is_the_one_its_numbers_were_read_at(self):
        r = vid(200, days=10, updated=time.time() - 9 * 86400)
        self.assertEqual(learn._posts(r), {})

    def test_odd_dates_count(self):
        for d in (None, "", "soon", 5):
            self.assertIn("ig", learn._posts({"views": 5, "published": d}))
        for d in ("2026-12-01T10:00:00+0000", "2026-12-01T10:00:00Z"):         # Meta's and YouTube's spelling
            self.assertTrue(learn._young({"published": d, "updated": datetime(2026, 12, 2, tzinfo=timezone.utc).timestamp()}))


class Report(unittest.TestCase):
    def test_shape(self):
        rows = USUAL + [vid(900, 900, 900, "top_five", set="park", posted_cover="b") for _ in range(4)]
        with mock.patch.object(learn, "cfg", return_value=CFG):
            r = learn.report(rows)
        self.assertEqual(set(r), {"on", "active", "videos", "explore", "min_videos", "waiting", "dims"})
        dims = {d["dim"]: d["values"] for d in r["dims"]}
        for d in r["dims"]:
            self.assertEqual(set(d), {"dim", "label", "values"})
            for e in d["values"]:
                self.assertEqual(set(e), {"value", "lift", "videos", "avg", "sure"})
            self.assertEqual([e["lift"] for e in d["values"]], sorted((e["lift"] for e in d["values"]), reverse=True))
        self.assertEqual([(e["value"], e["videos"], e["avg"]) for e in dims["kind"]], [("top_five", 4, 900), ("what_if", 11, 200)])
        self.assertEqual([e["value"] for e in dims["set"] + dims["cover"]], ["park", "B"])     # unknown ones left out

    def test_only_what_is_sure_leans(self):
        for n, leans in ((7, False), (8, True)):
            rows = USUAL + [vid(900, 900, 900, "top_five") for _ in range(n)]
            with mock.patch.object(learn, "cfg", return_value=CFG):
                m = learn.model(rows)
                e = m[0]["kind"]["top_five"]
                self.assertIs(e["sure"], leans)
                self.assertGreater(e["lift"], 1.2)                             # the page shows it either way
                rng = random.Random(1)
                got = Counter(learn.choose("kind", ["top_five", "never_made"], rng=rng, m=m) for _ in range(1000))
                self.assertEqual(got["top_five"] > 600, leans)
                self.assertEqual(learn.rank("kind", ["never_made", "top_five"], m=m)[0], "top_five" if leans else "never_made")

    def test_many_videos_that_differ_by_luck_are_not_sure(self):
        def odd(kind, highs):
            return [vid(v, v, v, kind) for v in [900] * highs + [100] * (10 - highs)]
        self.assertFalse(learn.lifts(odd("a", 6) + odd("b", 4))[0]["kind"]["a"]["sure"])
        self.assertTrue(learn.lifts(odd("a", 10) + odd("b", 1))[0]["kind"]["a"]["sure"])
        for rows in ([vid(200)], [vid(200) for _ in range(9)]):                # one row / no difference at all
            self.assertIs(learn.lifts(rows)[0]["kind"]["what_if"]["sure"], False)

    def test_the_unproven_keep_the_plain_picks_variety(self):
        lf = {"kind": {"weak": {"lift": 0.5, "sure": True}, "new": {"lift": 2.0, "sure": False}}}
        asked = []
        with mock.patch.object(learn, "cfg", return_value=CFG):
            got = Counter(learn.choose("kind", ["weak", "new", "other"], rng=random.Random(i), m=(lf, 40, True),
                                       fallback=lambda o: asked.append(o) or "other") for i in range(900))
        self.assertEqual(set(got), {"weak", "other"})                          # among the unproven only the fallback says which
        self.assertEqual({tuple(o) for o in asked}, {("new", "other")})
        self.assertTrue(60 < got["weak"] < 140)                                # 0.25 of 2.25, not a third

    def test_avg_is_the_median_post(self):
        rows = [vid(200, 300, 100), vid(200, 300, 5154)]
        self.assertEqual(learn.lifts(rows)[0]["kind"]["what_if"]["avg"], 250)

    def test_choose_unchanged_when_off(self):
        rows = USUAL + [vid(900, 900, 900, "top_five") for _ in range(4)]
        with mock.patch.object(learn, "cfg", return_value=dict(CFG, on=False)):
            m = learn.model(rows)
            self.assertEqual(learn.choose("kind", ["what_if", "top_five"], fallback=lambda o: o[0], m=m), "what_if")
            self.assertEqual(learn.rank("kind", ["what_if", "top_five"], m=m), ["what_if", "top_five"])


class Switch(unittest.TestCase):
    def test_off_works_at_once_and_reads_nothing(self):
        rows = USUAL + [vid(900, 900, 900, "top_five") for _ in range(8)]
        now = dict(CFG)
        with mock.patch.dict(learn._CACHE, clear=True), mock.patch.object(learn.S, "load_settings", lambda: {"learn": now}), \
                mock.patch.object(stats, "summary", return_value={"rows": rows}) as read:
            now["on"] = False
            self.assertEqual(learn.model(), ({}, 0, False))
            read.assert_not_called()
            now["on"] = True
            self.assertTrue(learn.model()[2])
            self.assertTrue(learn.model()[2])
            read.assert_called_once()                                 # the numbers are kept
            now["min_videos"] = 30
            self.assertFalse(learn.model()[2])
            now.update(on=False, min_videos=6)
            self.assertFalse(learn.model()[2])
            self.assertEqual(learn.choose("kind", ["what_if", "top_five"], fallback=lambda o: "plain"), "plain")
            now["on"] = True
            self.assertTrue(learn.model()[2])
            read.assert_called_once()


class FromStats(unittest.TestCase):
    def test_dates_reach_the_rows_and_the_order_is_all_views(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "stats.json"
            store.write_text(json.dumps({"fetched": 1000, "posts": [{"id": "1", "timestamp": "2026-12-01T10:00:00+0000"}],
                                         "videos": {"a": {"ig_id": "1", "views": 500, "updated": 2000},
                                                    "b": {"views": 10, "yt": {"views": 400}, "fb": {"views": 300}}}}))
            with mock.patch.object(stats, "STORE", store), mock.patch.object(stats, "ROOT", Path(tmp)), \
                    mock.patch.object(stats, "keyword_counts", return_value={}):
                rows = stats.summary()["rows"]
        self.assertEqual([r["key"] for r in rows], ["b", "a"])
        self.assertEqual((rows[1]["published"], rows[1]["updated"]), ("2026-12-01T10:00:00+0000", 1000))
        self.assertNotIn("published", rows[0])

    def test_linking_another_post(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stats, "STORE", Path(tmp) / "stats.json"):
            stats.save({"videos": {"a": {"ig_id": "1", "views": 100, "comments": 9, "permalink": "p1"}, "b": {}},
                        "posts": [{"id": "2", "likes": 3, "permalink": "p2"}]})
            v = stats.update("a", {"ig_id": "2"})                     # Instagram gave no views for it: not the old post's
            self.assertEqual((v.get("views"), v.get("comments"), v["likes"], v["permalink"]), (None, None, 3, "p2"))
            stats.update("b", {"views": 500})
            v = stats.update("b", {"ig_id": "2"})
            self.assertEqual((v["views"], v.get("manual"), v["likes"]), (500, True, 3))      # typed ones stay, with their day

    def test_typed_views_count_from_the_day_they_were_typed(self):
        now = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "stats.json"
            store.write_text(json.dumps({"fetched": now - 8 * 86400, "videos": {"a": {"ig_id": "1", "views": 5}},
                                         "posts": [{"id": "1", "timestamp": ago(9), "views": 5}]}))
            with mock.patch.object(stats, "STORE", store), mock.patch.object(stats, "ROOT", Path(tmp)), \
                    mock.patch.object(stats, "keyword_counts", return_value={}):
                counted = lambda: set(learn._posts(stats.summary()["rows"][0]))   # noqa: E731
                stats.update("a", {"posted_cover": "b"})              # the numbers are still those of its first day
                self.assertEqual(counted(), set())
                stats.update("a", {"views": 300})
                self.assertEqual(counted(), {"ig"})
                stats.update("a", {"ig_id": "1"})                     # linked again: the fetched numbers are back
                self.assertEqual(counted(), set())

    def test_facebook_keeps_the_date(self):
        asked = []

        def call(method, path, token, **p):
            asked.append(path)
            return {"data": []} if path.endswith("insights") else {"created_time": "2026-12-01T10:00:00+0000"}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(stats, "STORE", Path(tmp) / "stats.json"), \
                mock.patch.object(fbpost, "load", return_value={"a": [{"video_id": "7"}]}), \
                mock.patch.object(fbpost, "page_token", return_value=("1", "Page", "t")), mock.patch.object(fbpost, "call", call):
            stats.fetch_facebook(log=lambda *a: None)
            self.assertEqual(stats.load()["videos"]["a"]["fb"]["published"], "2026-12-01T10:00:00+0000")
        self.assertEqual(len(asked), 2)                               # no call more than before


if __name__ == "__main__":
    unittest.main()
