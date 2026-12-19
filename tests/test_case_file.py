"""Part 6 Case File, sub-part A: the band at the top (name, case, chapter, counter, progress line) and the case number.
python -m unittest discover tests"""
import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web"), str(ROOT / "tests")]
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
from test_desk_draw import OLD_TIMING, TIMING, ass, desk_ep, events, old_eps, plain  # noqa: E402

STYLES = ("pixel", "phrase", "boxed", "highlight", "gradient", "game", "build")


def busy_ep():
    """Everything that sits at the top at once: a status tag, a phone banner (her texts), a title."""
    ep = old_eps()[0]
    ep["shots"][1]["hud"] = [{"kind": "status", "parts": ["NIGHT 1 OK", "NIGHT 2"]}]
    ep["shots"][2]["texts"] = ["you up?"]
    return ep


BRANDS = [{"watermark": "@owl", "watermark_corner": "bottom-right", "end_text": "FOLLOW"},
          {"watermark": "@owl", "watermark_corner": "under-captions"}, {"watermark": "@owl", "watermark_corner": "top-left"},
          {"watermark": "@owl", "watermark_corner": "top-right"}]


def all_hashes():
    out = {}
    for i, (ep, brand) in enumerate(zip([*old_eps(), busy_ep()], BRANDS)):
        for st in STYLES:
            t, _ = ass(ep, style=st, brand=brand, timing=OLD_TIMING)
            out[f"{i}:{st}"] = hashlib.sha256(t.encode()).hexdigest()[:16]
    for i, brand in enumerate(BRANDS):
        t, _ = ass(desk_ep(), brand=brand)
        out[f"desk:{i}"] = hashlib.sha256(t.encode()).hexdigest()[:16]
    return out


# taken from the code before part 6 A (2026-12-19)
SNAPSHOT = {"0:pixel": "a01389a4f5e77914", "0:phrase": "55d1f0f81e3bc13f", "0:boxed": "8f6fd08afb88baa4", "0:highlight": "d5f8936fa86a2cd3", "0:gradient": "4f133f36c6316a85", "0:game": "d3471b17ad4be10f", "0:build": "72e825452237da43",
            "1:pixel": "f414665592e0fd08", "1:phrase": "3f7beea0064a0304", "1:boxed": "e3db21e821b953e5", "1:highlight": "05f57ff7876b7448", "1:gradient": "c70fed2be2a1b988", "1:game": "a1e1dd16951d4676", "1:build": "07ee2520df6ae5b6",
            "2:pixel": "70413bf7711c89e5", "2:phrase": "b6ba13e74be8c516", "2:boxed": "d4575cc675a4bf5e", "2:highlight": "ec54954cfbd88745", "2:gradient": "570039e4c7d9bde0", "2:game": "bd69bd45a90614d2", "2:build": "a9dea24de0790254",
            "3:pixel": "72d33a51d66a7b54", "3:phrase": "dafb1aea7729f6b0", "3:boxed": "58ab5d899ba8586d", "3:highlight": "093e00b8beadb5e8", "3:gradient": "2e02c7ac7f85c26c", "3:game": "dc04a5e38a34357c", "3:build": "101c12a701869cae",
            "desk:0": "1ef19a9c0af1b401", "desk:1": "e934bd636442fe14", "desk:2": "deca48f7ec4cefcc", "desk:3": "0bc6f39c3fc7b321"}


class Unchanged(unittest.TestCase):
    def test_every_style_and_the_desk_byte_for_byte(self):
        self.assertEqual(all_hashes(), SNAPSHOT)


# ---- A1: the band ----

import case_file  # noqa: E402

CASE = {"kind": "claim", "no": 11, "chapters": ["THE CLAIM", "WHAT WE KNOW", "THE CATCH"], "ending": "signs",
        "signs": ["YES", "NO"]}


def case_ep(name="Lavender", **cf):
    ep = busy_ep()
    ep["character"] = {"name": name}
    ep["case_file"] = {**json.loads(json.dumps(CASE)), **cf}
    return ep


def band_lines(t):
    return events(t, 33) + events(t, 34)


def pos_y(ln):
    return int(re.search(r"\\pos\((-?\d+),(-?\d+)\)", ln)[2])


def font_size(ln):
    return int(re.search(r"\\fs(\d+)", ln)[1])


class Band(unittest.TestCase):
    def test_four_texts_and_the_line_inside_the_band(self):
        for res in ((216, 384), (1080, 1920)):
            t, _ = ass(case_ep(), style="phrase", res=res, timing=OLD_TIMING)
            W, H = res
            texts = [plain(ln) for ln in events(t, 33) if "\\p1" not in ln]
            for want in ("LAVENDER'S CASE FILE", "CASE 11", "THE CLAIM", "WHAT WE KNOW", "THE CATCH", "01 / 03", "03 / 03"):
                self.assertIn(want, texts, res)
            for ln in events(t, 33):
                y = pos_y(ln)
                if "\\p1" in ln:
                    self.assertEqual(y, round(H * case_file.BAND["line"][0]))
                    continue
                row = "row1" if y < H * case_file.BAND["row2"][0] else "row2"
                self.assertGreaterEqual(y, H * case_file.BAND[row][0] - 1)
                self.assertLessEqual(y + font_size(ln), H * case_file.BAND[row][1] + 1, ln)
                self.assertGreaterEqual(font_size(ln), round(H * 0.032))
            fill = events(t, 34)                     # (in two: her text drops in on shot 3)
            self.assertEqual(len(fill), 2)
            self.assertIn("\\fscx0.0\\t(", fill[0])
            self.assertTrue(fill[1].split(",")[2] == "0:00:12.00" and "\\fscx100.0)" in fill[1], fill)
            f0 = float(re.search(r"\\fscx([\d.]+)\\t", fill[1])[1])
            start = float(fill[1].split(",")[1].split(":")[2])
            self.assertAlmostEqual(f0, 100 * start / 12, places=1)          # it goes on where the time is

    def test_no_case_file_no_band(self):
        t, _ = ass(busy_ep(), style="phrase", timing=OLD_TIMING)
        self.assertFalse(band_lines(t))

    def test_no_number_yet_no_case(self):
        t, _ = ass(case_ep(no=None), style="phrase", timing=OLD_TIMING)
        texts = [plain(ln) for ln in events(t, 33)]
        self.assertIn("LAVENDER'S CASE FILE", texts)
        self.assertFalse(any(x.startswith("CASE ") for x in texts))

    def test_long_name_drops_to_case_file(self):
        t, _ = ass(case_ep(name="Maximiliana Wilhelmi"), style="phrase", timing=OLD_TIMING)
        texts = [plain(ln) for ln in events(t, 33)]
        self.assertIn("CASE FILE", texts)
        self.assertIn("CASE 11", texts)
        self.assertFalse(any("MAXIMILIANA" in x for x in texts))
        t, _ = ass(case_ep(name=""), style="phrase", timing=OLD_TIMING)
        self.assertIn("CASE FILE", [plain(ln) for ln in events(t, 33)])

    def test_counter_dropped_when_the_chapter_is_too_wide(self):
        t, _ = ass(case_ep(chapters=["A VERY LONG CHAPTER NAME"]), style="phrase", timing=OLD_TIMING)
        texts = [plain(ln) for ln in events(t, 33)]
        self.assertIn("A VERY LONG CHAPTER NAME", texts)
        self.assertFalse(any("/" in x for x in texts))

    def test_keyword_line_not_counted(self):
        ep = case_ep()
        ep["cta"] = {"word": "OWL"}
        ep["shots"][2]["line"] = "Comment OWL and I'll send you more."
        t, _ = ass(ep, style="phrase", timing=OLD_TIMING)
        texts = [plain(ln) for ln in events(t, 33)]
        self.assertIn("02 / 02", texts)
        self.assertFalse(any("/ 03" in x for x in texts))

    def test_face_in_the_band_drops_its_rows_never_the_line(self):
        tm = json.loads(json.dumps(OLD_TIMING))
        tm["shots"][0]["face"] = {"her": [[1, 0.3, 0.09, 0.12, 0.7, 0.4]]}          # into row 2
        tm["shots"][1]["face"] = {"her": [[121, 0.3, 0.02, 0.05, 0.7, 0.4]]}        # into row 1
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            t, _ = ass(case_ep(), style="phrase", timing=tm)
        logs = out.getvalue().splitlines()
        rows = [(ln.split(",")[1], plain(ln)) for ln in events(t, 33) if "\\p1" not in ln]
        self.assertIn(("0:00:00.00", "LAVENDER'S CASE FILE"), rows)
        self.assertFalse(any(a < "0:00:08.00" and x in ("THE CLAIM", "01 / 03", "WHAT WE KNOW", "02 / 03")
                             for a, x in rows), rows)
        self.assertFalse(any("0:00:04.00" <= a < "0:00:08.00" and "CASE" in x for a, x in rows), rows)
        self.assertEqual(events(t, 34)[0].split(",")[1], "0:00:00.00")            # the progress line goes on
        self.assertEqual(sum("[case file]" in x for x in logs), 2)

    def test_band_gives_way_to_her_phone(self):
        ep = case_ep()
        t, _ = ass(ep, style="phrase", timing=OLD_TIMING)
        banner = (8.0 + 0.2 + 0.0, None)                                            # her text drops in on shot 3
        import phone
        a = phone.text_times(ep["shots"], OLD_TIMING["shots"], 30)[0][0]
        for ln in band_lines(t):
            s, e = ln.split(",")[1:3]
            self.assertTrue(e <= R.ass_time(a) or s >= R.ass_time(a + phone.BANNER_S), ln)
        ep["shots"][1]["phone"] = "home"
        t, _ = ass(ep, style="phrase", timing=OLD_TIMING)
        self.assertFalse(any("0:00:04.00" <= ln.split(",")[1] < "0:00:08.00" for ln in band_lines(t)))


class ReviewRound(unittest.TestCase):
    """The second agent's findings on A (2026-12-19)."""

    def test_top_overlays_give_way(self):
        ep = case_ep()
        ep["shots"][0]["hud"] = [{"kind": "header", "text": "OWL FACTS"},
                                 {"kind": "meter", "name": "YOU", "value": 12, "look": "battery"},
                                 {"kind": "search", "text": "can owls turn"}]
        for res in ((216, 384), (1080, 1920)):
            H = res[1]
            t, _ = ass(ep, style="phrase", res=res, timing=OLD_TIMING)
            self.assertFalse([ln for ln in events(t) if ",Header," in ln])
            band = [(ln.split(",")[1], ln.split(",")[2]) for ln in band_lines(t)]
            for ln in events(t):
                if ln in band_lines(t) or ",Hud," not in ln:
                    continue
                m = re.search(r"\\(?:pos|move)\((-?\d+),(-?\d+)", ln)
                s, e = ln.split(",")[1:3]
                if m and any(s < b and a < e for a, b in band):
                    self.assertGreaterEqual(int(m[2]), H * case_file.BAND["line"][1] - 1, ln)
            self.assertTrue(any("YOU" in plain(ln) for ln in events(t)))        # the battery is a meter now
        t, _ = ass(old_eps()[0] | {"shots": ep["shots"]}, style="phrase", timing=OLD_TIMING)
        self.assertTrue([ln for ln in events(t) if ",Header," in ln])            # without a Case File: as before

    def test_never_with_the_desk(self):
        t, _ = ass(desk_ep(case_file=dict(CASE), character={"name": "Lavender"}))
        self.assertFalse(band_lines(t))
        title = next(ln for ln in t.splitlines() if ln.startswith("Style: Title,"))
        self.assertEqual(title.split(",")[21], str(round(384 * 0.06)))

    def test_band_stops_at_the_end_card(self):
        ep = case_ep()
        ep["shots"][2].pop("texts")
        t, _ = ass(ep, style="phrase", timing=OLD_TIMING, brand={"end_text": "FOLLOW", "end_seconds": 2.0})
        self.assertTrue(band_lines(t))
        self.assertTrue(all(ln.split(",")[2] <= "0:00:10.00" for ln in band_lines(t)))
        self.assertIn("\\fscx100.0)", events(t, 34)[-1])
        self.assertEqual(events(t, 34)[-1].split(",")[2], "0:00:10.00")


class MovesForIt(unittest.TestCase):
    def test_title_card_under_the_band_only_then(self):
        for ep, v in ((busy_ep(), 0.06), (case_ep(), case_file.TOP_WITH_BAND)):
            t, _ = ass(ep, style="phrase", timing=OLD_TIMING)
            title = next(ln for ln in t.splitlines() if ln.startswith("Style: Title,"))
            self.assertEqual(title.split(",")[21], str(round(384 * v)))

    def test_top_watermark_to_the_bottom_corner_only_then(self):
        for corner, an in (("top-right", "\\an9"), ("top-left", "\\an7")):
            brand = {"watermark": "@owl", "watermark_corner": corner}
            t, _ = ass(busy_ep(), style="phrase", brand=brand, timing=OLD_TIMING)
            self.assertTrue(any(an in ln for ln in events(t, 2) if ",Mark," in ln))
            t, _ = ass(case_ep(), style="phrase", brand=brand, timing=OLD_TIMING)
            marks = [ln for ln in events(t, 2) if ",Mark," in ln]
            self.assertTrue(marks)
            self.assertFalse(any("\\an" in ln for ln in marks))                     # the Mark style: bottom, same side
            style = next(ln for ln in t.splitlines() if ln.startswith("Style: Mark,"))
            self.assertEqual(style.split(",")[18], "3" if corner.endswith("right") else "1")

    def test_build_text_and_status_tag_under_the_band(self):
        cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})
        for ep, least in ((busy_ep(), 0.0), (case_ep(), case_file.TOP_WITH_BAND)):
            words = R.sentence_words(ep, ep["shots"], OLD_TIMING, [216, 384], R.episode_caption_look(ep, cap), {})
            self.assertTrue(words)
            self.assertGreaterEqual(min(w["y"] for w in words), least * 384 - 1)
        t, _ = ass(busy_ep(), style="build", timing=OLD_TIMING)
        before = [pos_y(ln) for ln in events(t, 4)]
        self.assertTrue(before)
        t, _ = ass(case_ep(), style="build", timing=OLD_TIMING)
        tags = [pos_y(ln) for ln in events(t, 4)]
        self.assertTrue(tags)
        self.assertTrue(all(y >= round(384 * case_file.TOP_WITH_BAND) or y > 384 * 0.5 for y in tags), tags)

    def test_text_only(self):
        self.assertIn("case_file", R.PICTURE_SKIP)
        js = (ROOT / "web" / "js" / "vtimeline.js").read_text(encoding="utf-8")
        for name in ("VT_SKIP_TOP", "VT_DIRECTED"):
            self.assertIn('"case_file"', re.search(name + r" = \[[^\]]*\]", js)[0], name)


class NeverOverlaps(unittest.TestCase):
    def test_band_never_overlaps(self):
        """A top-corner watermark, a title card, a status tag, a phone banner, Big sentence text and a 20-character name
        at once: nothing else is drawn inside the band while the band is drawn."""
        import phone
        for res in ((216, 384), (1080, 1920)):
            W, H = res
            for corner in ("top-right", "top-left"):
                ep = case_ep(name="Maximiliana Wilhelmi")
                for style in ("build", "phrase"):
                    t, _ = ass(ep, style=style, res=res, brand={"watermark": "@owl", "watermark_corner": corner},
                               timing=OLD_TIMING)
                    band = [(ln.split(",")[1], ln.split(",")[2]) for ln in band_lines(t)]
                    self.assertTrue(band)
                    bottom = H * case_file.BAND["line"][1]
                    title = next(ln for ln in t.splitlines() if ln.startswith("Style: Title,"))
                    self.assertGreaterEqual(int(title.split(",")[21]), bottom)
                    for ln in events(t):
                        if ln in band_lines(t) or ",Title," in ln or ",Mark," in ln:
                            continue
                        m = re.search(r"\\(?:pos|move)\((-?\d+),(-?\d+)", ln)
                        if not m or "\\an2" in ln or "\\an3" in ln or "\\an1" in ln:
                            continue
                        s, e = ln.split(",")[1:3]
                        if any(s < b and a < e for a, b in band):
                            self.assertGreaterEqual(int(m[2]), bottom - 1, (res, corner, style, ln))
                    self.assertFalse(any("\\an7" in ln or "\\an9" in ln for ln in events(t, 2) if ",Mark," in ln))
                    words = R.sentence_words(ep, ep["shots"], OLD_TIMING, list(res),
                                             R.episode_caption_look(ep, S.deep_merge(S.DEFAULTS["captions"],
                                                                                    {"style": style})), {})
                    self.assertTrue(all(w["y"] >= bottom for w in words))
                    self.assertTrue(phone.text_times(ep["shots"], OLD_TIMING["shots"], 30))


class Readable(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_letters_inside_their_rows(self):
        """Drawn by libass at both sizes: every row's letters (outline too) stay inside its 0.04 H row, at least
        0.032 H tall as a font size."""
        for res in ((216, 384), (1080, 1920)):
            W, H = res
            t, _ = ass(case_ep(), style="phrase", res=res, timing=OLD_TIMING)
            head = t.split("[Events]")[0] + "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, " \
                "Effect, Text\n"
            for row in ("row1", "row2"):
                top, bot = (H * v for v in case_file.BAND[row])
                lns = [ln for ln in events(t, 33) if "\\p1" not in ln and abs(pos_y(ln) - top) < 2]
                self.assertTrue(lns)
                with tempfile.TemporaryDirectory() as d:
                    p = Path(d) / "b.ass"
                    p.write_text(head + "\n".join(lns) + "\n", encoding="utf-8")
                    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i",
                                          f"color=black:s={W}x{H}:d=0.1", "-vf", "ass=b.ass", "-frames:v", "1",
                                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, cwd=d).stdout
                ink = [r for r in range(H) if max(raw[r * W:(r + 1) * W]) > 12]
                self.assertTrue(ink, row)
                self.assertGreaterEqual(ink[0], top - 0.5, (res, row, ink[0], ink[-1]))
                self.assertLessEqual(ink[-1], bot, (res, row, ink[0], ink[-1]))
                self.assertGreaterEqual(min(font_size(ln) for ln in lns), round(H * 0.032))


# ---- A2: the number ----

import episode_edit  # noqa: E402
import server  # noqa: E402


def remember(ep, d):
    """server.remember_look on a file, settings fixed (no random look): -> the file's bytes after."""
    cfg = json.loads(json.dumps(S.DEFAULTS))
    cfg["looks_random"] = []
    p = Path(d) / f"e{len(list(Path(d).glob('e*.json')))}.json"
    p.write_text(json.dumps(ep), encoding="utf-8")
    with mock.patch.object(S, "load_settings", return_value=cfg):
        server.remember_look(p)
    return p


class Numbers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.counter = self.d / "output" / "case_files.json"
        self.eps = self.d / "episodes"
        self.eps.mkdir()
        self.p = [mock.patch.object(case_file, "COUNTER_FILE", self.counter),
                  mock.patch.object(case_file, "EPISODES", self.eps)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def test_first_then_next(self):
        self.assertEqual(case_file.next_no(), 1)
        self.assertEqual(case_file.next_no(), 2)
        self.assertEqual(json.loads(self.counter.read_text(encoding="utf-8")), {"last": 2})

    def test_typed_40_makes_the_next_41(self):
        case_file.next_no()
        (self.eps / "a.json").write_text(json.dumps({"case_file": {"kind": "claim", "no": 40}}), encoding="utf-8")
        (self.eps / "b.json").write_text("{broken", encoding="utf-8")
        self.assertEqual(case_file.next_no(), 41)

    def test_two_at_once_get_two_numbers(self):
        got, gate = [], threading.Barrier(8)

        def one():
            gate.wait()
            got.append(case_file.next_no())
        ts = [threading.Thread(target=one) for _ in range(8)]
        for x in ts:
            x.start()
        for x in ts:
            x.join()
        self.assertEqual(sorted(got), list(range(1, 9)))

    def test_written_atomically_under_a_lock(self):
        with mock.patch.object(S, "write_json", wraps=S.write_json) as w:
            case_file.next_no()
        w.assert_called_once()
        self.assertIsInstance(case_file._NO_LOCK, type(threading.Lock()))

    def test_remember_look_gives_one_once(self):
        p = remember({"title": "Is it true?", "shots": [{"line": "Hi."}], "case_file": {"kind": "claim", "no": None}},
                     self.eps)
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["case_file"]["no"], 1)
        server.remember_look(p)                                               # rendered again: kept
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["case_file"]["no"], 1)
        q = remember({"title": "Typed", "shots": [], "case_file": {"kind": "claim", "no": 7}}, self.eps)
        self.assertEqual(json.loads(q.read_text(encoding="utf-8"))["case_file"]["no"], 7)

    def test_remix_keeps_feature_test_takes_none(self):
        ep = {"title": "x", "shots": [], "case_file": {"kind": "claim", "no": 3}}
        p = remember(json.loads(json.dumps(ep)), self.eps)                    # a remix is a deep copy
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["case_file"]["no"], 3)
        p = remember({"title": "x", "shots": [], "feature_test": "classic", "case_file": {"kind": "claim", "no": None}},
                     self.eps)
        self.assertIsNone(json.loads(p.read_text(encoding="utf-8"))["case_file"]["no"])
        self.assertFalse(self.counter.exists())

    def test_preview_and_storyboard_take_none(self):
        """Previews, storyboards and the keyword copy run run_episode directly, never queue_render: only it numbers."""
        import inspect
        self.assertIn("next_no", inspect.getsource(server.remember_look))
        self.assertFalse("next_no" in (ROOT / "pipeline" / "run_episode.py").read_text(encoding="utf-8"))

    def test_remember_look_without_case_file_as_before(self):
        """Bytes written by remember_look for an episode without case_file: hashes from the code before part 6 A."""
        got = [hashlib.sha256(remember(ep, self.eps).read_bytes()).hexdigest()[:16] for ep in (
            {"title": "Owls", "template": "method", "shots": [{"line": "Hi."}]},
            {"title": "Owls", "template": "method", "look": {}, "captions": {}, "branding": {}, "shots": [{"line": "Hi."}]})]
        self.assertEqual(got, ["4684522abe9bf9f7", "d46940f599892119"])
        self.assertFalse(self.counter.exists())

    def test_editor_open_while_the_number_is_written_no_409(self):
        ep = {"title": "Is it true?", "shots": [{"line": "Hi."}],
              "case_file": {"kind": "claim", "no": None, "chapters": ["THE CLAIM"]}}
        base, page = json.loads(json.dumps(ep)), json.loads(json.dumps(ep))
        page["case_file"]["chapters"] = ["THE CATCH"]                         # directed again in the editor
        disk = json.loads(remember(json.loads(json.dumps(ep)), self.eps).read_text(encoding="utf-8"))
        self.assertTrue(episode_edit.catch_up(base, disk, page, {}))
        self.assertEqual(page["case_file"], {"kind": "claim", "no": 1, "chapters": ["THE CATCH"]})
        page.pop("case_file")                                                 # Case File switched off: stays off
        base = json.loads(json.dumps(ep))
        episode_edit.catch_up(base, disk, page, {})
        self.assertNotIn("case_file", page)


    def test_counter_not_a_dict(self):
        self.counter.parent.mkdir(parents=True)
        for bad in ("[3, 4]", "7", '{"last": "x"}'):
            self.counter.write_text(bad, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(case_file.next_no(), 1)
            self.counter.unlink()


if __name__ == "__main__":
    if sys.argv[1:] == ["snap"]:
        print(json.dumps(all_hashes()))
    else:
        unittest.main()
