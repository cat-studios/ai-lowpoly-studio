"""Reddit as an idea source (2026-12-05): the user's own Redlib (its HTML), Arctic Shift as the backup; NSFW posts
kept. No network here - the Redlib sample below copies the markup of a real Redlib listing page."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import ideas  # noqa: E402
import settings  # noqa: E402

BASE = "https://redlib.example"


def post(pid, title, score, extra_cls="", nsfw=False):
    tag = '<small class="nsfw">NSFW</small>' if nsfw else ""
    return f'''<div class="post{extra_cls}" id="{pid}">
        <p class="post_header"><a class="post_subreddit" href="/r/whatif">r/whatif</a>{tag}
            <span class="created" title="Dec 05 2026, 03:03:16 UTC">7h ago</span></p>
        <h2 class="post_title">
                <a href="/r/whatif/search?q=flair_name%3A%22Science%22&amp;restrict_sr=on" class="post_flair"
                   style="color:black; background:;" dir="ltr"><span>Science</span></a>
            <a href="/r/whatif/comments/{pid}/some_slug/">{title}</a>
        </h2>
        <div class="post_score" title="{score}">
                {score}
            <span class="label"> Upvotes</span></div>
        <div class="post_footer"><a href="/r/whatif/comments/{pid}/some_slug/" class="post_comments"
            title="9 comments">9 comments</a></div>
    </div>'''


PAGE = "<main>" + post("a1", "What if the moon was made of cheese &amp; jam?", 1520) + \
       post("a2", "Welcome to the sub - rules", 10, " stickied") + \
       post("a3", "What if beds were edible", 7, nsfw=True) + "</main>"


class Redlib(unittest.TestCase):
    def test_page_becomes_items(self):
        out = ideas.redlib_items("whatif", PAGE, BASE + "/")
        self.assertEqual([o["text"] for o in out], ["What if the moon was made of cheese & jam?",
                                                    "What if beds were edible"])
        self.assertEqual(out[0]["url"], BASE + "/r/whatif/comments/a1/some_slug/")
        self.assertEqual(out[0]["score"], 1520)
        self.assertEqual(out[0]["where"], "r/whatif")
        self.assertIn("NSFW", out[1]["context"])          # adult posts are kept

    def test_askreddit_keeps_only_hypotheticals(self):
        page = post("b1", "What's your favourite snack?", 9) + post("b2", "What would happen if the sun went out?", 4)
        out = ideas.redlib_items("AskReddit", page, BASE)
        self.assertEqual([o["text"] for o in out], ["What would happen if the sun went out?"])

    def test_til_prefix_stripped(self):
        out = ideas.redlib_items("todayilearned", post("c1", "TIL that octopuses have three hearts", 3), BASE)
        self.assertEqual(out[0]["text"], "octopuses have three hearts")


class ArcticShift(unittest.TestCase):
    def test_sorted_by_score_removed_skipped(self):
        d = {"data": [{"id": "x1", "title": "What if cats ran banks", "score": 3, "over_18": False},
                      {"id": "x2", "title": "What if rain was soup", "score": 900, "over_18": True},
                      {"id": "x3", "title": "gone", "score": 5000, "removed_by_category": "moderator"},
                      {"id": "x4", "title": "pinned", "score": 4000, "stickied": True}]}
        out = ideas.arctic_items("whatif", d)
        self.assertEqual([o["text"] for o in out], ["What if rain was soup", "What if cats ran banks"])
        self.assertEqual(out[0]["url"], "https://www.reddit.com/r/whatif/comments/x2/")


class Fallback(unittest.TestCase):
    def test_redlib_first(self):
        with mock.patch.object(ideas, "redlib_top", return_value=[{"text": "a"}]) as rl, \
                mock.patch.object(ideas, "arctic_top") as ar:
            self.assertEqual(ideas.reddit_sub("whatif", BASE, log=lambda m: 0), [{"text": "a"}])
        rl.assert_called_once()
        ar.assert_not_called()

    def test_arctic_when_redlib_fails_or_is_empty(self):
        logs = []
        for redlib in (mock.Mock(side_effect=OSError("down")), mock.Mock(return_value=[])):
            with mock.patch.object(ideas, "redlib_top", redlib), \
                    mock.patch.object(ideas, "arctic_top", return_value=[{"text": "b"}]):
                self.assertEqual(ideas.reddit_sub("whatif", BASE, log=logs.append), [{"text": "b"}])
        self.assertEqual(len(logs), 2)
        self.assertTrue(all("using Arctic Shift" in m for m in logs))

    def test_no_redlib_set(self):
        with mock.patch.object(ideas, "redlib_top") as rl, mock.patch.object(ideas, "arctic_top", return_value=[]):
            ideas.reddit_sub("whatif", "", log=lambda m: 0)
        rl.assert_not_called()

    def test_gather_asks_every_sub(self):
        cfg = {k: False for k, _ in ideas.SOURCES.values() if k} | {
            "reddit": True, "redlib_url": BASE, "reddit_subs": ["r/whatif", "https://www.reddit.com/r/askscience/"]}
        asked = []
        with mock.patch.object(ideas, "reddit_sub", side_effect=lambda s, b, log: asked.append((s, b)) or []):
            ideas.gather(lambda m: 0, cfg)
        self.assertEqual(asked, [("whatif", BASE), ("askscience", BASE)])


class Subs(unittest.TestCase):
    def test_sub_list(self):
        self.assertEqual(ideas.reddit_subs({}), ideas.REDDIT_SUBS)
        self.assertEqual(ideas.reddit_subs({"reddit_subs": "r/whatif\nhttps://www.reddit.com/r/askscience/\n"
                                                            "WhatIf\nbad name!\n"}), ["whatif", "askscience"])

    def test_settings(self):
        self.assertEqual(ideas.SOURCES["reddit"][0], "reddit")
        self.assertIn("redlib_url", settings.DEFAULTS["ideas"])
        self.assertNotIn("reddit_secret", settings.DEFAULTS["ideas"])
        self.assertFalse(any(k.startswith("reddit_") and k != "reddit_subs" for k in settings.DEFAULTS["ideas"]))


class PullMore(unittest.TestCase):
    """Production 2026-12-05: 24 Reddit posts -> 3 ideas, a full fetch lost 15 to "about the catgirl herself"."""
    def test_catgirl_in_the_angle_is_fine(self):
        self.assertEqual(ideas.name_problem("Europa Clipper's long way out. The catgirl explains the trip.", "",
                                            subject="Europa Clipper's long way out"), "")
        self.assertTrue(ideas.name_problem("Catgirl dating tips. x", "", subject="Catgirl dating tips"))

    def test_adult_words_pass_for_reddit_only(self):
        post = {"text": "My friend wants to sleep over, does he want sex?", "source": "reddit"}
        self.assertIsNone(ideas.blocked(post))
        self.assertEqual(ideas.blocked(post | {"source": "bluesky"}), "sex")
        self.assertEqual(ideas.blocked({"text": "The brutal murder of", "source": "reddit"}), "murder")
        for text in ("Old Town murders (1950)", "The first black mayor of the city", "A geopolitical Wild West"):
            self.assertTrue(ideas.blocked({"text": text, "source": "reddit"}), text)
        self.assertIsNone(ideas.blocked({"text": "Killing time at the airport", "source": "reddit"}))

    def test_week_tops_up_a_quiet_day(self):
        day = [{"text": f"d{i}"} for i in range(3)]
        week = [{"text": "d1"}] + [{"text": f"w{i}"} for i in range(50)]
        with mock.patch.object(ideas, "_redlib_page", side_effect=[day, week]):
            got = ideas.redlib_top("whatif", BASE)
        self.assertEqual(len(got), ideas.REDDIT_MAX_SUB)
        self.assertEqual([g["text"] for g in got[:4]], ["d0", "d1", "d2", "w0"])

    def test_one_source_is_not_capped(self):
        many = [{"text": f"What if {i}", "source": "reddit", "region": "WW"} for i in range(150)]
        cfg = {k: False for k, _ in ideas.SOURCES.values() if k} | {"reddit": True}
        with mock.patch.object(ideas, "reddit_sub", return_value=many):
            self.assertEqual(len(ideas.gather(lambda m: 0, cfg | {"reddit_subs": ["whatif"]}, only="reddit")), 150)
            self.assertEqual(len(ideas.gather(lambda m: 0, cfg | {"reddit_subs": ["whatif"]})), ideas.PER_SOURCE_OF["reddit"])

    def test_bad_batch_asked_again(self):
        good = {"ideas": [{"item": 0, "topic": "Moon cheese", "angle": "The catgirl tastes it", "template": "what_if"}]}
        with mock.patch("llm.chat_json", side_effect=[ValueError("bad json"), good]) as cj:
            out = ideas.pick_ideas([{"text": "What if the moon was cheese", "source": "reddit", "region": "WW"}],
                                   {"url": "", "model": ""}, log=lambda m: 0, generous=True)
        self.assertEqual(cj.call_count, 2)
        self.assertEqual([o["topic"] for o in out], ["Moon cheese"])
        self.assertIn("at least half", cj.call_args[0][3])

    def test_times_and_sentence_starts_are_not_names(self):
        self.assertEqual(ideas.name_problem("3am stress wakeups. Why you wake at 3am", "", subject="3am stress wakeups"), "")
        self.assertEqual(ideas.name_problem("Relationship dynamics. Why couples argue", "Why do couples fight?"), "")
        self.assertTrue(ideas.name_problem("The RTX5090 heat", ""))


if __name__ == "__main__":
    unittest.main()


class PostBody(unittest.TestCase):
    def test_redlib_and_arctic_bodies(self):
        import ideas
        page = ('<div class="post" id="a"><h2 class="post_title"><a href="/r/whatif/comments/x/y/">What if rain was soup?</a>'
                '</h2><div class="post_score" title="12">12</div><div class="post_body post_preview"><div class="md">'
                '<p>Hot &amp; <b>salty</b>, every day.</p></div></div></div>')
        it = ideas.redlib_items("whatif", page, "https://r")[0]
        self.assertEqual(it["body"], "Hot & salty, every day.")
        a = ideas.arctic_items("whatif", {"data": [{"id": "q", "title": "What if cats ran?", "score": 3,
                                                     "selftext": "Like **real** [jobs](https://x.y)"}]})[0]
        self.assertEqual(a["body"], "Like real jobs")

    def test_body_not_blocked(self):
        import ideas
        self.assertIsNone(ideas.blocked({"text": "Immortal man offers you his curse", "source": "reddit",
                                         "body": "he was killed by a gun"}))


class Pictures(unittest.TestCase):
    def test_redlib_picture_and_video_still(self):
        import ideas
        page = ('<div class="post"><h2 class="post_title"><a href="/r/a/comments/1/x/">A cat on a roof</a></h2>'
                '<div class="post_media_content"><a href="/img/p.jpeg"><img src="/img/p.jpeg"/></a></div>'
                '<div class="post_body post_preview"> </div></div>'
                '<div class="post"><h2 class="post_title"><a href="/r/a/comments/2/y/">A dog surfing</a></h2>'
                '<div class="post_media_content"><video src="/v/x.mp4" poster="/preview/s.jpg?a=1&#38;b=2"></video></div></div>')
        a, b = ideas.redlib_items("a", page, "https://r")
        self.assertEqual(a["image"], "https://r/img/p.jpeg")
        self.assertEqual(b["image"], "https://r/preview/s.jpg?a=1&b=2")

    def test_arctic_picture_and_text_wins(self):
        import ideas
        p = {"preview": {"images": [{"source": {"url": "https://i/big.jpg"},
                                     "resolutions": [{"width": 108, "url": "https://i/s.jpg"}, {"width": 640, "url": "https://i/m.jpg?a&amp;b"}]}]}}
        self.assertEqual(ideas.arctic_picture(p), "https://i/m.jpg?a&b")
        self.assertEqual(ideas.arctic_picture({"url": "https://i.redd.it/x.png"}), "https://i.redd.it/x.png")
        it = ideas._reddit_post("a", "T", 1, False, None, "some text", "https://i/m.jpg")
        self.assertNotIn("image", it)                  # text posts aren't described


class ClearAll(unittest.TestCase):
    def test_clear_moves_db_to_trash(self):
        import ideas, tempfile, pathlib
        old = (ideas.DIR, ideas.DB)
        with tempfile.TemporaryDirectory() as d:
            ideas.DIR = pathlib.Path(d); ideas.DB = ideas.DIR / "ideas.json"
            try:
                ideas.save({"fetched": 5, "pulled": {"reddit": 4}, "ideas": [{"id": "a"}, {"id": "b"}]})
                self.assertEqual(ideas.clear()[0], 2)
                db = ideas.load()
                self.assertEqual((db["ideas"], db["fetched"], db["pulled"]), ([], 5, {"reddit": 4}))
                self.assertEqual(len(list((ideas.DIR / ".trash").glob("ideas-*.json"))), 1)
            finally:
                ideas.DIR, ideas.DB = old
