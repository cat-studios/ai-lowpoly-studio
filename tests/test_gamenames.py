"""Gameplay: where a game shows other players' names, and the blur over them (pipeline/gamenames.py)."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import gamenames as N  # noqa: E402


def box(x, y, w, h):
    return {"x": x, "y": y, "w": w, "h": h}


def planes(boxes, w, h, fmt="yuv420p"):
    """One picture before and after the blur: [(before, after, plane width, plane height, bytes a value)] each plane."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=30", "-filter_complex",
                        f"[0:v]trim=start_frame=5:end_frame=6,setpts=0,scale={w}:{h},setsar=1,format={fmt},split[a][b];"
                        f"{N.chain('b', 'c', boxes, w, h)};"
                        f"[a][c]concat=n=2,format={fmt}[v]", "-map", "[v]", "-fps_mode", "passthrough",
                        "-f", "rawvideo", "-"], capture_output=True)
    if r.returncode:
        raise AssertionError(r.stderr.decode("utf-8", "replace"))
    size = 2 if "10" in fmt else 1
    small = (w, h) if "444" in fmt else ((w + 1) // 2, (h + 1) // 2)
    out, at, raw = [], 0, r.stdout
    half = len(raw) // 2
    for pw, ph in ((w, h), small, small):
        n = pw * ph * size
        out.append((raw[at:at + n], raw[half + at:half + at + n], pw, ph, size))
        at += n
    assert at == half, (at, half)
    return out


class Boxes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "recordings" / "boxes.json"
        self.file.parent.mkdir()

    def ask(self, game):
        self.said = io.StringIO()
        with contextlib.redirect_stdout(self.said):
            return N.boxes(game, self.root)

    def save(self, data):
        self.file.write_text(json.dumps(data), encoding="utf-8")

    def test_yours_then_ready_then_usual(self):
        self.assertEqual(self.ask("Some Game"), (N.USUAL, "usual"))
        self.assertEqual(self.ask(""), (N.USUAL, "usual"))
        self.assertEqual(self.ask(None), (N.USUAL, "usual"))
        self.assertEqual(self.ask("Minecraft"), (N.READY["minecraft"], "ready"))
        mine = [box(.1, .1, .2, .2)]
        self.save({"minecraft": mine, "some game": []})
        self.assertEqual(self.ask("Minecraft"), (mine, "yours"))
        self.assertEqual(self.ask("Some Game"), ([], "yours"))          # nothing to blur: the user said so

    def test_found_by_whole_words(self):
        for name in ("Call of Duty®: Black Ops 6", "CALL OF DUTY", "call  of duty™"):
            self.assertEqual(self.ask(name), (N.READY["call of duty"], "ready"), name)
        self.assertEqual(self.ask("Counter-Strike 2")[1], "ready")
        for name in ("Robloxia", "Valorantish", "Duty Calls", "®"):
            self.assertEqual(self.ask(name)[1], "usual", name)
        self.save({"some game: deluxe": [box(.1, .1, .2, .2)], "": []})
        self.assertEqual(self.ask(" Some Game® - DELUXE ")[1], "yours")
        self.assertEqual(self.ask("®")[1], "usual")

    def test_a_broken_file_is_as_if_none(self):
        for raw in ('{"minecraft": [', "[]", ""):
            self.file.write_text(raw, encoding="utf-8")
            self.assertEqual(self.ask("Minecraft")[1], "ready", raw)
            self.assertTrue(list(self.file.parent.glob("boxes.broken-*.json")))

    def test_unusable_boxes_never_mean_no_blur(self):
        good = box(.1, .1, .2, .2)
        nan, inf = float("nan"), float("inf")
        for bad in ("text", None, 5, {}, box(nan, .1, .2, .2), box(.1, .1, inf, .2), box("0", 0, 1, 1), box(.1, .1, 0, .2),
                    box(1, .1, .2, .2), box(-.1, .1, .2, .2), box(.1, .1, .2, -.2), box(True, 0, 1, 1), box(10 ** 400, 0, 1, 1),
                    box(0, 0, 10 ** 400, 1)):
            self.save({"minecraft": [good, bad]})
            self.assertEqual(self.ask("Minecraft"), ([good] + N.READY["minecraft"], "usual"), bad)
            self.assertIn("can't be used", self.said.getvalue())
            with self.assertRaises(ValueError):
                N.chain("a", "b", [good, bad], 640, 360)
        for bad in ("text", None, {"x": 1}, 0):
            self.save({"minecraft": bad})
            self.assertEqual(self.ask("Minecraft"), (N.READY["minecraft"], "usual"), bad)

    def test_saved_once_for_every_spelling(self):
        old, mine = [box(.5, .5, .1, .1)], [box(.1, .1, .2, .2), box(.9, .8, .5, 1)]
        self.save({"Some Game": old, "some game®": old, "other": old})
        N.save(" SOME  game ", [{**b, "more": "x"} for b in mine], self.root)
        saved = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual(sorted(saved), ["other", "some game"])
        self.assertEqual((saved["other"], saved["some game"][0]), (old, mine[0]))
        self.assertEqual({k: round(v, 6) for k, v in saved["some game"][1].items()}, box(.9, .8, .1, .2))      # cut at the edge
        self.assertEqual(self.ask("Some-Game")[1], "yours")
        N.save("Some Game", [], self.root)
        self.assertEqual(self.ask("some game"), ([], "yours"))

    def test_what_cant_be_saved(self):
        good = box(.1, .1, .2, .2)
        self.save({"some game": [good]})
        before = self.file.read_bytes()
        for bad in (None, "x", {}, [good] * (N.MOST + 1), [None], ["x"], [box(float("nan"), 0, 1, 1)], [box("0", 0, 1, 1)], [box(0, 0, 1.1, 1)],
                    [box(-.1, 0, 1, 1)], [box(1, 0, 1, 1)], [box(0, 0, 0, 1)], [box(True, 0, 1, 1)], [{"x": 0}]):
            with self.assertRaises(ValueError, msg=bad):
                N.save("Some Game", bad, self.root)
        for name in ("", None, " ® "):
            with self.assertRaises(ValueError, msg=name):
                N.save(name, [good], self.root)
        self.assertEqual(self.file.read_bytes(), before)

    def test_a_damaged_file_is_never_written_over(self):
        self.file.write_text('{"minecraft": [', encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "damaged"):
            N.save("Some Game", [], self.root)
        self.assertEqual(self.file.read_text(encoding="utf-8"), '{"minecraft": [')
        self.assertEqual(self.ask("Some Game"), (N.USUAL, "usual"))

    def test_the_lists_are_usable_and_a_copy(self):
        for each in (N.USUAL, *N.READY.values()):
            N.chain("a", "b", each, 640, 360)
        self.ask("x")[0].clear()
        self.assertTrue(N.USUAL)

    def test_call_of_duty_covers_what_real_frames_showed(self):
        """Middles and ends of the names in a recording of 10 minutes, as shares of the picture."""
        def hidden(x, y):
            return any(b["x"] <= x <= b["x"] + b["w"] and b["y"] <= y <= b["y"] + b["h"] for b in N.READY["call of duty"])
        for x, y in ((.02, .505), (.26, .62), (.02, .72), (.10, .72),       # kill feed, quick messages
                     (.38, .84), (.555, .83), (.39, .86),                   # killed by, best play
                     (.78, .144), (.965, .15),                              # announcements, whispers
                     (.69, .285), (.795, .32), (.69, .61), (.795, .69),     # who hit you, whom you hit
                     (.87, .426), (.945, .426)):                            # who is talking
            self.assertTrue(hidden(x, y), (x, y))
        for x, y in ((.5, .5), (.5, .7), (.06, .12), (.06, .35), (.85, .9)):    # the aim, the weapon, map, score, ammunition
            self.assertFalse(hidden(x, y), (x, y))


class Chain(unittest.TestCase):
    def check(self, boxes, w, h, fmt="yuv420p"):
        """In each box every block is one colour (the last box lies on top), and outside nothing changed."""
        size = N.block(h)
        rects = [(int(b["x"] * w) // 2 * 2, int(b["y"] * h) // 2 * 2, min(w, (b["x"] + b["w"]) * w),
                  min(h, (b["y"] + b["h"]) * h)) for b in boxes]
        for before, after, pw, ph, n in planes(boxes, w, h, fmt):
            half = 1 if pw == w else 2
            changed = before != after
            self.assertTrue(changed, "nothing was blurred")
            for k, (x0, y0, x1, y1) in enumerate(rects):
                for by in range(y0, int(y1), size):
                    for bx in range(x0, int(x1), size):
                        ex, ey = min(bx + size, x1), min(by + size, y1)
                        if any(bx < c + 2 and ex > a - 2 and by < d + 2 and ey > b - 2 for a, b, c, d in rects[k + 1:]):
                            continue
                        left, right = bx // half, max(bx // half + 1, int(ex) // half)
                        first = after[(by // half * pw + left) * n:][:n]
                        for y in range(by // half, max(by // half + 1, int(ey) // half)):
                            row = after[(y * pw + left) * n:(y * pw + right) * n]
                            self.assertEqual(row, first * (right - left), (fmt, k, bx, y))
            for y in range(ph):
                x = 0
                spans = sorted((a // half, int(c) // half + 2) for a, b, c, d in rects if b // half <= y < d / half + 2)
                for a, c in spans + [(pw, pw)]:
                    if a > x:
                        was, now = (p[(y * pw + x) * n:(y * pw + a) * n] for p in (before, after))
                        if "j" in fmt:                  # full range goes through tv range, as at the end of `cut`: rounding only
                            self.assertLessEqual(max(abs(p - q) for p, q in zip(was, now)), 2, (fmt, y))
                        else:
                            self.assertEqual(was, now, (fmt, y))
                    x = max(x, c)

    def test_blocks_inside_and_nothing_else_changed(self):
        self.check([box(.70, .02, .29, .28), box(.01, .58, .34, .34)], 640, 360)

    def test_odd_sizes_edges_tiny_and_overlapping(self):
        self.check([box(0, 0, .2, .2), box(.9, .8, .1, .2), box(.5, .5, .01, .01), box(.3, .3, .3, .3), box(.45, .4, .3, .3),
                    box(.99, .1, .5, .013), box(.9999, .5, 1e-20, 1e-20)], 853, 479)
        self.check([box(0, 0, 1, 1)], 853, 479)

    def test_every_kind_of_picture(self):
        for fmt in ("yuvj420p", "yuv420p10le", "yuv444p", "yuv444p10le", "yuvj444p"):
            self.check([box(.61, .11, .39, .28), box(.013, .58, .34, .42)], 427, 239, fmt)

    def test_a_see_through_picture_hides_nothing_less(self):
        """The blocks took the picture's transparency, and the sharp picture under them stayed."""
        for fmt in ("yuva420p", "bgra"):
            r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360", "-filter_complex",
                                f"[0:v]format={fmt},colorchannelmixer=aa=0,format={fmt}[a];" + N.chain("a", "v", [box(0, 0, 1, 1)], 640, 360),
                                "-map", "[v]", "-frames:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                               capture_output=True, check=True)
            size = N.block(360)
            for x in range(0, 640 - size, size):
                self.assertEqual(len(set(r.stdout[x:x + size])), 1, (fmt, x))

    def test_the_block_grows_with_the_picture(self):
        for w, h in ((1920, 1080), (2560, 1440), (3840, 2160)):
            self.assertAlmostEqual(N.block(h) / h, 1 / 22, delta=.001)      # letters a tenth of the picture high are gone
        self.assertEqual(N.block(20) % 2, 0)
        self.check([box(.70, .02, .29, .1)], 3840, 2160)

    def test_no_boxes_changes_nothing(self):
        for before, after, *_ in planes([], 640, 360):
            self.assertEqual(before, after)

    def test_a_turned_video_is_blurred_where_it_is_seen(self):
        """And a picture that turns out larger than was said keeps the blur in the same place."""
        with tempfile.TemporaryDirectory() as d:
            flat, turned = Path(d) / "a.mp4", Path(d) / "b.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=5:d=1", "-c:v", "libx264",
                            str(flat)], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-display_rotation", "90", "-i", str(flat), "-c", "copy",
                            str(turned)], check=True)
            for path, w, h in ((turned, 360, 640), (flat, 320, 180)):
                r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-filter_complex",
                                    N.chain("0:v", "v", [box(.5, 0, .5, .25)], w, h), "-map", "[v]", "-frames:v", "1", "-pix_fmt",
                                    "gray", "-f", "rawvideo", "-"], capture_output=True, check=True)
                self.assertEqual(len(r.stdout), w * h)
                first = r.stdout[w // 2:w // 2 + N.block(h)]
                self.assertEqual(len(set(first)), 1)
                self.assertGreater(len(set(r.stdout[w * h - w:])), 1)

    def test_two_chains_in_one_graph(self):
        b = [box(.1, .1, .3, .3), box(.5, .5, .3, .3)]
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "testsrc2=s=640x360", "-filter_complex",
                        f"[0:v]split[a][b];{N.chain('a', 'n0', b, 640, 360)};{N.chain('b', 'n1', b, 640, 360)};[n0][n1]hstack[v]",
                        "-map", "[v]", "-frames:v", "1", "-f", "null", "-"], check=True)


if __name__ == "__main__":
    unittest.main()
