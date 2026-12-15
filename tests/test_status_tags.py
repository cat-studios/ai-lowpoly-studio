"""Status tags ("[status: NIGHT 1 ok / NIGHT 2 ok]"): a small dark tag that fills in while she says the line."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import overlays as OV  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402

RES = [216, 384]


def tag(*parts):
    return [{"kind": "status", "parts": list(parts)}]


def one_line(*cameras, hud, line="Your nose picks your perfect match every single night"):
    """One script line said over len(cameras) shots of 2 s, the overlay on the first."""
    s = [{"line": line, "talk": 1.5, "lead": 0.15, "camera": c, "beat_group": 1} for c in cameras]
    s[0]["hud"] = hud
    t = {"fps": 24, "total_frames": 48 * len(s), "shots": [{"f0": 1 + 48 * i, "n": 48} for i in range(len(s))]}
    return s, t


def ass(shots, timing, style="build", brand=None, **cap):
    cap = S.deep_merge(S.DEFAULTS["captions"], {"style": style, **cap})
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "c.ass"
        R.write_captions(p, {"title": "My title"}, shots, timing, RES, cap, brand or {})
        return p.read_text(encoding="utf-8")


def rows(text, word):
    """[(start, end, y)] of the Dialogue lines that draw `word`, in seconds and pixels."""
    sec = lambda t: sum(float(x) * m for x, m in zip(t.split(":"), (3600, 60, 1)))
    out = []
    for ln in text.splitlines() if isinstance(text, str) else text:
        if ln.startswith("Dialogue:") and word in ln:
            f = ln.split(",", 9)
            out.append((sec(f[1]), sec(f[2]), float(re.search(r"\\pos\([\d.]+,([\d.]+)\)", f[9]).group(1))))
    return out


class Status(unittest.TestCase):
    def items(self, s):
        return OV.parse(s)[0]

    def test_parts(self):
        self.assertEqual(self.items("status: night 1 ok / night 2 ok"),
                         [{"kind": "status", "parts": ["NIGHT 1 OK", "NIGHT 2 OK"]}])

    def test_a_fraction_is_one_part(self):
        self.assertEqual(self.items("status: kiss 77 / 168")[0]["parts"], ["KISS 77 / 168"])
        self.assertEqual(self.items("status: kiss 77/168 | hug 3 / 9 done")[0]["parts"], ["KISS 77 / 168", "HUG 3 / 9 DONE"])

    def test_three_parts_and_a_long_one_keeps_its_end(self):
        parts = self.items("status: a / b / c / d")[0]["parts"]
        self.assertEqual(parts, ["A", "B", "C"])
        for end in (" OK", " 77 / 168"):
            p = self.items("status: volunteers who agreed to kiss" + end)[0]["parts"][0]
            self.assertLessEqual(len(p), 24)
            self.assertTrue(p.startswith("VOLUNTEERS") and p.endswith(end), p)

    def test_the_rest_of_the_bracket_survives(self):
        items, rest = OV.parse("status: small study, happy")
        self.assertIn("happy", rest)
        self.assertEqual(items[0]["parts"], ["SMALL STUDY"])

    def test_its_words_are_not_directions(self):
        d, text = AD.parse_directions("[status: hug 77 / 168, happy] It worked.", [])
        self.assertEqual((d["hud"], text), (tag("HUG 77 / 168"), "It worked."))
        self.assertNotIn("hug", d)
        self.assertEqual(d["expression"], "happy")

    def test_drawn_inside_its_shot(self):
        shots = [{"line": "x", "talk": 1.5, "hud": self.items("status: night 1 ok / night 2 ok")}]
        tm = {"fps": 24, "shots": [{"f0": 1, "n": 48}]}
        ls = OV.events(shots, tm, [216, 384], 2.0, 2.0)
        self.assertTrue(any("NIGHT 1" in ln for ln in ls) and any("NIGHT 2" in ln for ln in ls))
        self.assertFalse(any("OK" in ln for ln in ls))
        first, second = rows(ls, "NIGHT 1"), rows(ls, "NIGHT 2")
        self.assertLess(first[0][0], second[0][0])                       # one after another
        self.assertTrue(all(b <= 2.0 for _, b, _ in first + second))

    def test_the_count_runs_up(self):
        s, t = one_line("medium", hud=tag("KISS 77 / 168"))
        shown = [int(n) for n in re.findall(r"KISS (\d+) / 168", ass(s, t))]
        self.assertEqual((shown[0], shown[-1]), (0, 77))
        self.assertEqual(shown, sorted(shown))

    def test_it_stays_for_the_whole_line(self):
        s, t = one_line("medium", "medium", "medium", hud=tag("NIGHT 1", "NIGHT 2", "NIGHT 3"))
        a = ass(s, t)
        starts = [rows(a, f"NIGHT {n}")[0][0] for n in (1, 2, 3)]
        self.assertGreater(starts[2], 2.0)                                # spread over all its shots
        self.assertGreater(max(b for _, b, _ in rows(a, "NIGHT 1")), 5.9)

    def test_never_where_the_sentence_is(self):
        for cams in (("medium",), ("closeup",), ("macro",), ("medium", "closeup"), ("closeup", "medium")):
            s, t = one_line(*cams, hud=tag("NIGHT 1 OK", "NIGHT 2 OK", "NIGHT 3 OK"))
            cap = S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})
            words = R.sentence_words({}, s, t, RES, cap, {})
            text = ass(s, t)
            for n in (1, 2, 3):
                for a, b, y in rows(text, f"NIGHT {n}"):
                    for w in words:
                        if w["t"] < b - 0.02 and w["end"] > a + 0.02:        # (ASS times are hundredths)
                            apart = y + 12 <= w["y"] or y >= w["y"] + w["size"]
                            self.assertTrue(apart, (cams, n, a, b, y, w))

    def test_not_over_her_eyes(self):
        s, t = one_line("macro", hud=tag("NIGHT 1"))
        self.assertEqual(rows(ass(s, t), "NIGHT 1"), [])                  # her face is all there is

    def test_never_over_a_face(self):
        three = tag("NIGHT 1 OK", "NIGHT 2 OK", "NIGHT 3 OK")
        boxed = re.compile(r"Dialogue: 4,.*\\pos\((\d+),(\d+)\).*\\p1\}(.*)")
        for face, shown in (((0.3, 0.13, 0.17, 0.7, 0.39), True), ((0.05, 0.1, 0.12, 0.45, 0.35), True),
                            ((0.55, 0.1, 0.12, 0.95, 0.35), True), ((0.05, 0.03, 0.05, 0.95, 0.4), False)):
            s, t = one_line("waist", hud=three)
            t["shots"][0]["face"] = {"main": [[0, *face]]}
            got = boxed.findall(ass(s, t))
            self.assertEqual(bool(got), shown, face)
            for x, y, path in got:
                nums = [float(n) for n in re.findall(r"-?[\d.]+", path)]
                x1, y1 = int(x) + max(nums[::2]), int(y) + max(nums[1::2])
                self.assertTrue(x1 <= face[0] * RES[0] or int(x) >= face[3] * RES[0]
                                or y1 <= face[2] * RES[1] or int(y) >= face[4] * RES[1], (face, x, y, x1, y1))

    def test_gone_when_the_end_card_comes(self):
        s, t = one_line("medium", "medium", hud=tag("NIGHT 1", "NIGHT 2"))
        got = rows(ass(s, t, brand={"end_text": "follow me", "end_seconds": 2.0}), "NIGHT")
        self.assertTrue(got)
        self.assertTrue(all(a < b <= 2.0 for a, b, _ in got), got)

    def test_only_with_sentence_text(self):
        for style in R.CAPTION_STYLES:
            s, t = one_line("medium", hud=tag("NIGHT 1"))
            self.assertEqual("NIGHT 1" in ass(s, t, style), style == "build", style)

    def test_its_switch(self):
        s, t = one_line("medium", hud=tag("NIGHT 1"))
        self.assertTrue(S.DEFAULTS["captions"]["hud_kinds"]["status"])
        self.assertNotIn("NIGHT 1", ass(s, t, hud_kinds={"status": False}))

    def test_game_overlays_off_leaves_it(self):
        both = tag("NIGHT 1") + [{"kind": "label", "text": "MOO-3000"}]
        s, t = one_line("medium", hud=both)
        a = ass(s, t, hud=False)
        self.assertIn("NIGHT 1", a)
        self.assertNotIn("MOO-3000", a)
        self.assertNotIn("NIGHT 1", ass(s, t, hud=False, hud_kinds={"status": False}))
        self.assertNotIn("NIGHT 1", ass(s, t, "phrase", hud=False))

    def test_the_writer_may_use_it_with_game_overlays_off(self):
        import llm_lines
        off = llm_lines.off_overlays({"captions": {"hud": False, "hud_kinds": {"status": True}}})
        self.assertIn("meter", off)
        self.assertNotIn("status", off)
        self.assertIn("status", llm_lines.off_overlays({"captions": {"hud": False, "hud_kinds": {"status": False}}}))

    def test_not_on_a_phone_a_dialog_or_a_text_banner(self):
        for extra in ({"phone": "call"}, {"phone": "lock"}, {"phone": "home"}, {"texts": ["hello??"]}):
            s, t = one_line("medium", hud=tag("NIGHT 1"))
            s[0].update(extra)
            self.assertEqual(rows(ass(s, t), "NIGHT 1"), [], extra)
        box = [{"kind": "dialog", "text": "Shut down?", "sub": ""}]
        s, t = one_line("medium", hud=tag("NIGHT 1") + box)
        self.assertEqual(rows(ass(s, t), "NIGHT 1"), [])
        self.assertTrue(rows(ass(s, t, hud_kinds={"dialog": False}), "NIGHT 1"))      # the box isn't drawn: room again
        s, t = one_line("medium", "medium", hud=tag("NIGHT 1") + box)                  # only that shot
        self.assertEqual(rows(ass(s, t), "NIGHT 1")[0][0], 2.0)

    def test_the_count_ends_on_the_real_number(self):
        for end, talk in ((None, 1.5), (None, 0.3), (1.0, 1.5), (1.5, 1.5)):           # a short line / an early end card
            s, t = one_line("medium", hud=tag("NIGHT 1", "NIGHT 2", "KISS 77 / 168"))
            s[0]["talk"] = talk
            text = ass(s, t, brand={"end_text": "bye", "end_seconds": end} if end else None)
            last = max(rows(text, "KISS"), key=lambda r: r[1], default=None)
            if last:
                self.assertIn((last[0], last[1]), [r[:2] for r in rows(text, "KISS 77 / 168")], (end, talk))
                self.assertGreater(last[1] - last[0], 0.03, (end, talk))
        s, t = one_line("medium", hud=tag("KISS 77 / 168"))
        s[0]["talk"] = 0.4
        got = rows(ass(s, t, brand={"end_text": "bye", "end_seconds": 1.4}), "KISS 77 / 168")     # 0.15 to 0.6 s
        self.assertEqual(got[-1][1], 0.6)
        self.assertGreater(got[-1][1] - got[-1][0], 0.2)

    def test_several_on_one_line_are_one_tag(self):
        s, t = one_line("medium", "medium", hud=tag("NIGHT 1", "NIGHT 2") + tag("NIGHT 3", "NIGHT 4"))
        s[1]["hud"] = tag("NIGHT 5")
        text = ass(s, t)
        self.assertEqual(len({y for n in (1, 2, 3) for _, _, y in rows(text, f"NIGHT {n}")}), 3)
        for n in (4, 5):
            self.assertNotIn(f"NIGHT {n}", text)

    def test_only_what_the_font_can_draw(self):
        self.assertEqual(self.items("status: 🎉 night 1 🌙 ok / 🎉 / -- ok / ✓ / kiss ⭐ 7 / 9")[0]["parts"],
                         ["NIGHT 1 OK", "KISS 7 / 9"])
        self.assertEqual(self.items("status: night 1 ✅ / night 2 ✓ 🎉")[0]["parts"], ["NIGHT 1 ✅", "NIGHT 2 ✓"])
        self.assertEqual(self.items("status: 🎉 / --"), [])

    def test_huge_numbers(self):
        part = self.items("status: kiss " + "9" * 14 + " / " + "8" * 14)[0]["parts"][0]
        self.assertEqual(part, "9" * 14 + " / " + "8" * 14)                # the name goes, not a piece of it

    def test_the_writers_cleanup_keeps_it(self):
        import llm_lines
        self.assertIn("status", llm_lines.KEYED)

    def test_it_stays_beside_the_sentence_text(self):
        import sentence_text
        self.assertIn("status", sentence_text.HUD_OK)


class CallMark(unittest.TestCase):
    def marks(self, style, corner, phones):
        s, t = one_line(*["medium"] * len(phones), hud=[])
        for x, p in zip(s, phones):
            x["phone"] = p
        text = ass(s, t, style, brand={"watermark": "@her", "watermark_corner": corner})
        return sorted((ln.split(",", 9) for ln in text.splitlines() if ln.startswith("Dialogue:") and ",Mark," in ln),
                      key=lambda f: f[1])

    def test_clear_of_the_call_button(self):
        for style in R.CAPTION_STYLES:
            for corner in ("bottom-right", "top-left", "under-captions"):
                got = self.marks(style, corner, ["", "call", ""])
                self.assertEqual([m[1:3] for m in got], [["0:00:00.00", "0:00:02.00"], ["0:00:02.00", "0:00:04.00"],
                                                         ["0:00:04.00", "0:00:06.00"]], (style, corner))
                ys = [re.search(r"\\pos\(108,(\d+)\)", m[9]) for m in got]
                self.assertEqual(int(ys[1][1]), round(384 * R.CALL_MARK_Y), (style, corner))

    def test_other_videos_keep_one_mark(self):
        for phones in (["", ""], ["lock", "home"]):
            got = self.marks("phrase", "bottom-right", phones)
            self.assertEqual([(m[1], m[2], m[9]) for m in got], [("0:00:00.00", "0:00:04.00", "@her")])


if __name__ == "__main__":
    unittest.main()
