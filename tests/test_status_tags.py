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
        self.assertEqual(rows(ass(s, t), "NIGHT 1"), [])                  # the text is at the top, the rest is her face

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

    def test_the_writers_cleanup_keeps_it(self):
        import llm_lines
        self.assertIn("status", llm_lines.KEYED)

    def test_it_stays_beside_the_sentence_text(self):
        import sentence_text
        self.assertIn("status", sentence_text.HUD_OK)


if __name__ == "__main__":
    unittest.main()
