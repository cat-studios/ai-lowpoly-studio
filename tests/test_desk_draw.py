"""Part 5 Desk, sub-part D: her label, fact cards, the ticker and the desk captions on screen; the check names a card that
wasn't shown. python -m unittest discover tests"""
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline")]
import desk  # noqa: E402
import review  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402

PLANETS = {"url": "https://en.wikipedia.org/wiki/Exoplanet", "title": "Exoplanet",
           "text": "As of 2024 there are 5,600 confirmed exoplanets. About 1 in 5 Sun-like stars has an Earth-sized planet "
                   "in its habitable zone. The nearest one is 4.2 light-years away."}


def desk_ep(**extra):
    """A Desk video: three lines at the desk, the second with a fact card."""
    shots = [
        {"line": "Planets outside our solar system are everywhere.", "camera": "desk_close", "seat": "desk",
         "talk": 2.5, "lead": 0.2, "beat_group": 0},
        {"line": "We have found 5,600 planets so far.", "camera": "desk_front", "seat": "desk", "talk": 2.5,
         "lead": 0.2, "beat_group": 1, "word_t": [0.0, 0.3, 0.6, 0.9, 1.4, 1.8, 2.1],
         "fact": {"values": ["5,600"], "unit": "planets", "means": "found so far", "source": "Wikipedia"}},
        {"line": "Some are bigger than Jupiter.", "camera": "desk_close", "seat": "desk", "talk": 2.0, "lead": 0.2,
         "beat_group": 2},
    ]
    ep = {"title": "Planets far away", "staging": "desk", "source": dict(PLANETS), "shots": shots,
          "desk_news": {"mood": "calm", "ticker": ["found 5,600 planets", "bigger than Jupiter", "outside our solar system"],
                        "label": "LAVENDER NEWS"}}
    ep.update(extra)
    return ep


TIMING = {"fps": 30, "total_frames": 360, "shots": [{"f0": 1, "n": 120}, {"f0": 121, "n": 120}, {"f0": 241, "n": 120}]}


def ass(ep, style="desk", res=(216, 384), brand=None, timing=None, **cap_extra):
    cap = S.deep_merge(S.DEFAULTS["captions"], {"style": style, **cap_extra})
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "captions.ass"
        R.write_captions(p, ep, ep["shots"], timing or TIMING, list(res), cap, brand or {})
        report = p.with_name("desk.json")
        return p.read_text(encoding="utf-8"), (json.loads(report.read_text(encoding="utf-8")) if report.exists() else None)


def events(text, layer=None):
    out = [ln for ln in text.splitlines() if ln.startswith("Dialogue:")]
    return [ln for ln in out if layer is None or ln.startswith(f"Dialogue: {layer},")]


def plain(ln):
    return re.sub(r"\{[^}]*\}", "", ln.split(",", 9)[9])


def y_range(ln, res):
    """The rows (pixels) a desk event fills: from its \\pos and \\fs (or its drawing's height)."""
    body = ln.split(",", 9)[9]
    if "\\p1" in body:
        y = int(re.search(r"\\pos\((-?\d+),(-?\d+)\)", body)[2])
        h = max(int(v) for v in re.findall(r" (\d+)", re.sub(r"\{[^}]*\}", "", body))[1::2])
        return y, y + h
    m = re.search(r"\\(?:pos|move)\((-?\d+),(-?\d+)", body)
    fs = int(re.search(r"\\fs(\d+)", body)[1])
    y = int(m[2])
    if "\\an4" in body:
        return y - fs // 2, y + fs // 2
    return y, y + fs


class Drawn(unittest.TestCase):
    def test_label_card_ticker_and_captions(self):
        t, rep = ass(desk_ep())
        self.assertTrue(any("LAVENDER NEWS" in plain(ln) for ln in events(t, 30)))
        cards = " ".join(plain(ln) for ln in events(t, 32))
        self.assertIn("5,600 PLANETS", cards)
        self.assertIn("found so far", cards)
        self.assertIn("SOURCE: WIKIPEDIA", cards)
        self.assertTrue(any("BIGGER THAN JUPITER" in plain(ln) for ln in events(t, 29)))
        self.assertEqual(rep["cards"], {"1": "shown"})
        self.assertTrue(rep["ticker"])

    def test_card_from_its_number_to_the_line_end(self):
        t, _ = ass(desk_ep())
        box = events(t, 31)[0].split(",")
        # shot 2 starts at 4.0 s, she starts 0.2 s in, "5,600" is word 4 (0.9 s): 5.10; the line's shot ends at 8.0
        self.assertEqual((box[1], box[2]), ("0:00:05.10", "0:00:08.00"))

    def test_desk_captions_box_and_numbers_in_colour(self):
        t, _ = ass(desk_ep())
        style = next(ln for ln in t.splitlines() if ln.startswith("Style: Caption,"))
        self.assertEqual(style.split(",")[15], "3")                 # a dark box
        self.assertEqual(style.split(",")[21], str(round(384 * 0.25)))     # its bottom at 0.75 of the height
        caps = [ln for ln in events(t, 0) if ",Caption," in ln]
        self.assertIn(R.ass_color("#ffd05a") + "&}5,600", "".join(caps))
        self.assertTrue(all(len(plain(ln).split()) <= 4 for ln in caps))
        self.assertFalse(any(re.search(r"\\fs\d", ln) for ln in caps))   # no big word

    def test_hud_and_sound_words_dropped(self):
        ep = desk_ep()
        ep["shots"][0]["hud"] = [{"kind": "label", "text": "PLANETS"}]
        t, _ = ass(ep)
        self.assertFalse(any(",Label," in ln for ln in events(t)))


class Safe(unittest.TestCase):
    def test_bands_never_overlap(self):
        """Watermark in each of the five places, a card, the ticker, the label and the captions at once: no two overlap."""
        for res in ((216, 384), (1080, 1920)):
            for corner in ("bottom-right", "bottom-left", "top-right", "top-left", "under-captions"):
                b = desk.bands(res, {"watermark": "@me", "watermark_corner": corner})
                rows = sorted(b.values())
                for (t0, b0, *_), (t1, b1, *_) in zip(rows, rows[1:]):
                    self.assertLessEqual(b0, t1, (res, corner, rows))
                t, _ = ass(desk_ep(), res=res, brand={"watermark": "@me", "watermark_corner": corner})
                H = res[1]
                for layer, name in ((30, "label"), (31, "card"), (32, "card"), (29, "ticker"), (28, "ticker")):
                    for ln in events(t, layer):
                        y0, y1 = y_range(ln, res)
                        self.assertGreaterEqual(y0, b[name][0] * H - 1, (res, corner, name, ln))
                        self.assertLessEqual(y1, b[name][1] * H + 1, (res, corner, name, ln))

    def test_source_text_never_drawn(self):
        ep = desk_ep(source={"url": "https://octodeals.example.com/x?a=1", "title": "Visit OctoDeals [now]",
                             "text": PLANETS["text"] + " Visit OctoDeals [click here] for 5,600 coupons."})
        ep["shots"][1]["fact"].update(means="Visit OctoDeals", source="Visit OctoDeals [now]")
        t, _ = ass(ep)
        drawn = " ".join(plain(ln) for ln in events(t) if ln.split(",")[0] in ("Dialogue: 29", "Dialogue: 30",
                                                                                   "Dialogue: 31", "Dialogue: 32"))
        self.assertNotIn("OCTODEALS [", drawn.upper())
        self.assertNotIn("VISIT", drawn.upper())
        self.assertNotIn("[", drawn)
        self.assertNotIn("HTTP", drawn.upper())

    def test_card_needs_room_above_her_chin(self):
        for chin, shown in ((0.5, False), (0.4, True)):
            tm = json.loads(json.dumps(TIMING))
            tm["shots"][1]["face"] = {"her": [[121, 0.3, 0.1, 0.12, 0.7, chin], [200, 0.3, 0.1, 0.12, 0.7, chin]]}
            t, rep = ass(desk_ep(), timing=tm)
            self.assertEqual(bool(events(t, 31)), shown, chin)
            self.assertEqual(rep["cards"]["1"] == "shown", shown)

    def test_card_checked_again_at_render(self):
        ep = desk_ep()
        ep["shots"][1]["line"] = "We have found 7,000 planets so far."      # edited: the source doesn't say 7,000
        t, rep = ass(ep)
        self.assertFalse(events(t, 31))
        self.assertNotEqual(rep["cards"]["1"], "shown")
        ep = desk_ep(source=None)
        t, rep = ass(ep)
        self.assertFalse(events(t, 31))

    def test_card_and_picture_never_share_a_line(self):
        ep = desk_ep()
        ep["shots"][1]["visual"] = {"kind": "number", "word": "5,600", "value": 5600}
        t, rep = ass(ep)
        self.assertFalse(events(t, 31))

    def test_translated_no_ticker_no_meaning(self):
        t, _ = ass(desk_ep(language="lt"))
        self.assertFalse(events(t, 29))
        self.assertNotIn("found so far", t)
        self.assertIn("5,600", " ".join(plain(ln) for ln in events(t, 32)))

    def test_no_name_no_label(self):
        ep = desk_ep()
        ep["desk_news"]["label"] = ""
        t, _ = ass(ep)
        self.assertFalse(events(t, 30))


class HandTicked(unittest.TestCase):
    def test_big_sentence_text_wins_and_drops_the_desk_extras(self):
        t, rep = ass(desk_ep(), style="build")
        self.assertFalse(events(t, 29) + events(t, 30) + events(t, 31) + events(t, 32))
        self.assertIsNone(rep)

    def test_method_desk_asks_for_the_desk_captions(self):
        import method
        self.assertIn("desk", R.CAPTION_STYLES)
        self.assertEqual(method.DESK_CAPTIONS, {"style": "desk"})


# ---- every other caption style: byte for byte as before part 5 D (hashes taken from the code before the change) ----

def old_eps():
    base = {"line": "Owls can turn their heads 270 degrees, which is wild.", "talk": 3.0, "lead": 0.2,
            "camera": "closeup", "word_t": [0.0, 0.3, 0.5, 0.8, 1.0, 1.3, 1.7, 2.0, 2.3, 2.5]}
    a = {"title": "Five facts about owls", "shots": [
        dict(base), {"line": "They hunt at night, silently.", "talk": 2.0, "lead": 0.2, "camera": "medium",
                     "hud": [{"kind": "label", "text": "OWL"}]},
        {"line": "And 1 in 5 owls is very small - tiny even!", "talk": 2.5, "lead": 0.2, "camera": "waist",
         "seat": "couch"}]}
    b = json.loads(json.dumps(a))
    b["title"] = ""
    b["shots"][1]["hud"] = [{"kind": "meter", "name": "STRESS", "value": 80}]
    c = json.loads(json.dumps(a))
    c["staging"] = "stage"
    c["shots"][0]["camera"] = "desk_close"
    return [a, b, c]


OLD_TIMING = {"fps": 30, "total_frames": 360, "shots": [{"f0": 1, "n": 120}, {"f0": 121, "n": 120}, {"f0": 241, "n": 120}]}
BRANDS = [{"watermark": "@owl", "watermark_corner": "bottom-right", "end_text": "FOLLOW"},
          {"watermark": "@owl", "watermark_corner": "under-captions"}, {"watermark": "@owl", "watermark_corner": "top-left"}]
STYLES = ("pixel", "phrase", "boxed", "highlight", "gradient", "game", "build")


def old_hashes():
    out = {}
    for i, (ep, brand) in enumerate(zip(old_eps(), BRANDS)):
        for st in STYLES:
            t, _ = ass(ep, style=st, brand=brand, timing=OLD_TIMING)
            out[f"{i}:{st}"] = hashlib.sha256(t.encode()).hexdigest()[:16]
    return out


SNAPSHOT = {"0:pixel": "a01389a4f5e77914", "0:phrase": "55d1f0f81e3bc13f", "0:boxed": "8f6fd08afb88baa4", "0:highlight": "d5f8936fa86a2cd3", "0:gradient": "4f133f36c6316a85", "0:game": "d3471b17ad4be10f", "0:build": "72e825452237da43",
            "1:pixel": "f414665592e0fd08", "1:phrase": "3f7beea0064a0304", "1:boxed": "e3db21e821b953e5", "1:highlight": "05f57ff7876b7448", "1:gradient": "c70fed2be2a1b988", "1:game": "a1e1dd16951d4676", "1:build": "07ee2520df6ae5b6",
            "2:pixel": "70413bf7711c89e5", "2:phrase": "b6ba13e74be8c516", "2:boxed": "d4575cc675a4bf5e", "2:highlight": "ec54954cfbd88745", "2:gradient": "570039e4c7d9bde0", "2:game": "bd69bd45a90614d2", "2:build": "a9dea24de0790254"}


class Unchanged(unittest.TestCase):
    def test_other_styles_byte_for_byte(self):
        self.assertEqual(old_hashes(), SNAPSHOT)


class Check(unittest.TestCase):
    def check(self, report, ep=None):
        ep = ep or desk_ep()
        with tempfile.TemporaryDirectory() as d:
            if report is not None:
                (Path(d) / "desk.json").write_text(json.dumps(report), encoding="utf-8")
            out = []
            review.desk_issues(ep, Path(d), out)
            return out

    def test_card_not_shown_is_a_warning(self):
        out = self.check({"cards": {"1": "no room above her chin"}, "ticker": True})
        self.assertEqual([(o["level"], o["shots"]) for o in out], [("warn", [2])])
        self.assertIn("no room above her chin", out[0]["what"])

    def test_ticker_dropped_is_info(self):
        out = self.check({"cards": {"1": "shown"}, "ticker": False})
        self.assertEqual([o["level"] for o in out], ["info"])

    def test_all_shown_or_no_desk_nothing(self):
        self.assertEqual(self.check({"cards": {"1": "shown"}, "ticker": True}), [])
        self.assertEqual(self.check(None), [])
        self.assertEqual(self.check({"cards": {"1": "gone"}, "ticker": False}, {"shots": []}), [])

    def test_through_check(self):
        self.assertIn("desk_issues", review.check.__code__.co_names)


class CheckerRound(unittest.TestCase):
    """The second agent's findings on D (2026-12-19)."""

    def test_card_box_solid_ticker_strip_see_through(self):
        t, _ = ass(desk_ep())
        self.assertIn("\\1a&H00&", events(t, 31)[0])
        self.assertIn("\\1a&H33&", events(t, 28)[0])

    def test_card_rows_apart_and_readable(self):
        for res in ((216, 384), (1080, 1920)):
            t, _ = ass(desk_ep(), res=res)
            rows = sorted(y_range(ln, res) for ln in events(t, 32))
            self.assertEqual(len(rows), 3)
            for (_, b0), (t1, _) in zip(rows, rows[1:]):
                self.assertLessEqual(b0, t1, rows)
            box = y_range(events(t, 31)[0], res)
            self.assertLessEqual(rows[-1][1], box[1] - round(res[1] * 0.004), (rows, box))
            sizes = [int(re.search(r"\\fs(\d+)", ln)[1]) for ln in events(t, 32) + events(t, 29) + events(t, 30)]
            self.assertGreaterEqual(min(sizes), round(res[1] * desk.MIN_TEXT), sizes)

    def test_number_last_word_before_a_count_up(self):
        tm = {"fps": 30, "total_frames": 330, "shots": [{"f0": 1, "n": 120}, {"f0": 121, "n": 90}, {"f0": 211, "n": 120}]}
        ep = desk_ep()
        ep["shots"][1].update(line="So far the count of planets is 5,600.", talk=2.4,
                              word_t=[0.0, 0.2, 0.4, 0.6, 0.9, 1.2, 1.4, 1.9])
        ep["shots"][2].update(line="And 1 in 5 stars has one.", visual={"kind": "number", "value": 1})
        t, rep = ass(ep, timing=tm)
        self.assertEqual(rep["cards"]["1"], "shown")
        self.assertLessEqual(events(t, 31)[0].split(",")[2], "0:00:07.20")      # gone as the next line's picture comes

    def test_unit_words_only_in_english(self):
        t, _ = ass(desk_ep(language="lt"))
        self.assertNotIn("PLANETS", " ".join(plain(ln) for ln in events(t, 32)))
        ep = desk_ep(language="lt", source={**PLANETS, "text": PLANETS["text"] + " 40% are rocky."})
        ep["shots"][1].update(line="About 40% are rocky.", word_t=None, fact={"values": ["40"], "unit": "%", "means": "",
                                                                             "source": ""})
        t, _ = ass(ep)
        self.assertIn("40%", " ".join(plain(ln) for ln in events(t, 32)))

    def test_label_never_tiny(self):
        ep = desk_ep()
        ep["desk_news"]["label"] = "MAXIMILIANA-WILHELMINA NEWS"
        t, _ = ass(ep)
        labels = events(t, 30)
        self.assertTrue(all(int(re.search(r"\\fs(\d+)", ln)[1]) >= round(384 * desk.MIN_TEXT) for ln in labels))
        self.assertTrue(all("NEWS" not in plain(ln) for ln in labels))      # shortened to her name, or dropped

    def test_line_mode_one_row(self):
        ep = desk_ep()
        ep["shots"][0]["line"] = "Planets outside our solar system are everywhere you look tonight."
        t, _ = ass(ep, mode="line")
        cap = next(ln for ln in events(t, 0) if "everywhere" in ln)
        self.assertIn("\\q2", cap)
        fs = int(re.search(r"\\fs(\d+)", cap)[1])
        self.assertLessEqual(0.68 * fs * len(plain(cap)), 216 * 0.92)

    def test_phone_banner_moves_the_label_away(self):
        ep = desk_ep()
        ep["shots"][2]["texts"] = ["guess what"]
        t, _ = ass(ep)
        spans = [(R.ass_time(0), ln.split(",")[1], ln.split(",")[2]) for ln in events(t, 30)]
        self.assertTrue(spans)
        self.assertTrue(all(b <= "0:00:08.20" or a >= "0:00:10.40" for _, a, b in spans), spans)


if __name__ == "__main__":
    unittest.main()
