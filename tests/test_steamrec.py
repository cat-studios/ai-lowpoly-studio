"""Steam's own recordings: found, listed and joined, and nothing of Steam's is touched (pipeline/steamrec.py).
The Steam here is made up in a temporary folder; ffmpeg's DASH writer uses the same file names as Steam."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import steamrec as S  # noqa: E402

BG = "bg_111_20261225_235102"
T0 = 1798242662             # 2026-12-25 23:51:02 UTC


def record(folder, seconds=21, codec=("libx264", "-preset", "ultrafast"), sounds=1, begins=0, late=0, volume=1):
    """A recording as Steam keeps it: session.mpd, init-stream<n>.m4s and pieces of 3 s."""
    folder.mkdir(parents=True)
    ins = ["-f", "lavfi", "-i", f"testsrc2=s=320x180:r=30:d={seconds}"]
    maps = ["-map", "0:v"]
    for k in range(sounds):
        ins += ["-itsoffset", str(late), "-f", "lavfi", "-i", f"sine=f={440 * (k + 1)}:r=48000:d={seconds},volume={volume}"]
        maps += ["-map", f"{k + 1}:a"]
    subprocess.run(["ffmpeg", "-y", "-nostdin", "-v", "error", *ins, *maps, "-c:v", *codec, "-pix_fmt", "yuv420p", "-g", "90",
                    "-force_key_frames", "expr:gte(t,n_forced*3)", "-c:a", "aac", "-output_ts_offset", str(begins), "-f", "dash",
                    "-seg_duration", "3", "-use_timeline", "0", "-use_template", "1", "session.mpd"], cwd=folder, check=True,
                   env={**os.environ, "SVT_LOG": "0"})
    return folder


def streams(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,start_time",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    return float(d["format"]["duration"]), d["streams"]


def ends(path):
    """When the last packet of the picture and of the sound comes."""
    out = []
    for kind in "va":
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "packet=pts_time", "-of",
                            "csv=p=0", str(path)], capture_output=True, text=True, check=True)
        out.append(max(float(x.strip(",")) for x in r.stdout.split()))
    return out


def state(root):
    return sorted((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob("*"))


class FakeSteam(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.made = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.made.cleanup)
        cls.master = record(Path(cls.made.name) / BG)

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        self.root = self.tmp / "Stéam's own"
        self.home = self.root / "userdata" / "222" / "gamerecordings"
        self.home.mkdir(parents=True)
        self.out = self.tmp / "out"
        self.out.mkdir()
        p = mock.patch.object(S, "steam_root", return_value=self.root)
        p.start()
        self.addCleanup(p.stop)

    def put(self, name=BG, clip="", home=None):
        base = home or self.home
        to = (base / "clips" / clip if clip else base) / "video" / name
        shutil.copytree(self.master, to)
        return to

    def rec(self, folder):
        return next(r for r in S.listing(S.folders(), {}) if r["folder"] == folder)

    def drop(self, folder, *numbers):
        for n in numbers:
            for p in folder.glob(f"chunk-stream*-{n:05d}.m4s"):
                p.unlink()

    def mpd(self, folder, change):
        p = folder / "session.mpd"
        p.write_text(change(p.read_text("utf-8")), "utf-8")


class FindTest(FakeSteam):
    def config(self, text, user="222", encoding="utf-8"):
        p = self.root / "userdata" / user / "config" / "localconfig.vdf"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode(encoding))

    def path_line(self, path):
        return '"X"\n{\n\t"BackgroundRecordPath"\t\t"%s"\n}\n' % str(path).replace("\\", "\\\\")

    def test_default_and_moved(self):
        moved = self.tmp / "Vidéos & more"
        moved.mkdir()
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "cp1252"):
            self.config(self.path_line(moved), encoding=encoding)
            self.assertEqual(S.folders(), [self.home, moved], encoding)
        self.config(self.path_line(str(moved).upper()), user="333")
        self.assertEqual(S.folders(extra=f' "{moved}" '), [self.home, moved])

    def test_missing_ones_are_skipped(self):
        for bad in ("", "relative", "Q:\\gone\\there", "bad\\x\\"):
            self.config('"BackgroundRecordPath" "%s"' % bad)
            self.assertEqual(S.folders(), [self.home], bad)
        self.assertEqual(S.folders(extra=str(self.tmp / "nowhere")), [self.home])
        with mock.patch.object(S, "steam_root", return_value=None):
            self.assertEqual(S.folders(), [])
            self.assertEqual(S.folders(extra=str(self.tmp)), [self.tmp])

    def test_the_folder_from_settings_is_never_on_the_network(self):
        real = os.path.isdir
        for bad in (r"\\host\share", "//host/share", r"\/host\share", ' " \\\\host\\share" ', r"\\?\UNC\host\share", r"\\.\x"):
            with mock.patch.object(S.os.path, "isdir", side_effect=lambda p: real(p)) as asked:
                self.assertEqual(S.folders(extra=bad), [self.home], bad)
            self.assertFalse([c for c in asked.call_args_list if "host" in str(c)], bad)      # asking is already a visit
            self.assertTrue(S.network(bad), bad)
        for odd in (None, 5, ["x"], {}, ""):
            self.assertEqual((S.folders(extra=odd), S.network(odd)), ([self.home], False), odd)
        self.assertFalse(S.network(str(self.tmp)))

    def test_game_names(self):
        lib = self.tmp / "Games"
        for where, app, name in ((self.root, "111", 'Some \\"Game\\"'), (lib, "112", "Ünother")):
            (where / "steamapps").mkdir(parents=True)
            (where / "steamapps" / f"appmanifest_{app}.acf").write_text(
                f'"AppState"\n{{\n\t"appid"\t\t"{app}"\n\t"name"\t\t"{name}"\n}}\n', "utf-8")
        (lib / "steamapps" / "appmanifest_113.acf").write_bytes(b"\x00\x00")
        (self.root / "steamapps" / "libraryfolders.vdf").write_text('"libraryfolders"\n{\n' + "".join(
            '"%d"\n{\n"path"\t\t"%s"\n"apps"\n{\n"111"\t\t"5"\n}\n}\n' % (k, str(p).replace("\\", "\\\\"))
            for k, p in enumerate((self.root, lib, "Q:\\gone"))) + "}", "utf-8")
        self.assertEqual(S.game_names(self.root), {"111": 'Some "Game"', "112": "Ünother"})
        self.assertEqual(S.game_names(None), {})
        (self.root / "steamapps" / "libraryfolders.vdf").write_bytes(b'"path" "C:\\a\0b"')
        self.assertEqual(S.game_names(self.root), {"111": 'Some "Game"'})


class RootTest(unittest.TestCase):
    def test_from_the_registry(self):
        with tempfile.TemporaryDirectory() as t, mock.patch("winreg.OpenKey"), mock.patch("winreg.QueryValueEx") as value:
            value.return_value = (t, 1)
            self.assertEqual(S.steam_root(), Path(t))
            value.return_value = (t + "/gone", 1)
            self.assertIsNone(S.steam_root())
            value.side_effect = FileNotFoundError
            self.assertIsNone(S.steam_root())


class ListTest(FakeSteam):
    def test_what_is_listed(self):
        a = self.put()
        self.put("bg_999_20261224_100000")
        clip = self.put(clip="clip_111_20261226_001020")
        for bad in ("bg_111_20261225_000000", "bg_111_20269999_999999", "other"):
            (self.home / "video" / bad).mkdir()
        broken = self.put("bg_111_20261225_000001")
        (broken / "session.mpd").write_text("<MPD", "utf-8")
        got = S.listing(S.folders(), {"111": "Some Game"})
        self.assertEqual([r["id"] for r in got], [f"clip_111_20261226_001020.{BG}", BG, "bg_999_20261224_100000"])
        c, r, unknown = got
        self.assertEqual((r["kind"], r["appid"], r["game"], r["at"], r["folder"]), ("recording", "111", "Some Game", T0, a))
        self.assertAlmostEqual(r["seconds"], 21, delta=0.1)
        self.assertEqual(r["size"], sum(p.stat().st_size for p in a.glob("chunk-*")
                                        if int(p.stem[-5:]) <= 7))      # ffmpeg writes one more of the sound
        self.assertEqual((c["kind"], c["at"], c["folder"]), ("clip", T0 + 1158, clip))
        self.assertEqual(unknown["game"], "")

    def test_lengths(self):
        self.assertAlmostEqual(S._seconds("PT1H46M7.48S"), 6367.48)
        self.assertEqual(S._seconds("PT21.0S"), 21)
        self.assertEqual(S._seconds("P1DT1M"), 86460)
        self.assertIsNone(S._seconds(None))
        self.assertIsNone(S._seconds("soon"))

    def test_still_recording(self):
        a = self.put()
        self.mpd(a, lambda t: t.replace("mediaPresentationDuration", "soon"))
        self.assertEqual(self.rec(a)["seconds"], 18)        # the newest piece may be half written

    def test_short_ones_are_left_out(self):
        self.drop(self.put(), 1, 2, 3)
        self.assertEqual(S.listing(S.folders(), {}), [])

    def test_unreadable_and_double(self):
        self.put()
        other = self.tmp / "copy"
        self.put(home=other)
        self.assertEqual(len(S.listing([self.home, other, self.tmp / "gone"], {})), 1)
        with mock.patch.object(S.os, "listdir", side_effect=PermissionError):
            self.assertEqual(S.listing([self.home], {}), [])

    def test_twice_there_the_longer_one_wins(self):
        short, other = self.put(), self.tmp / "copy"
        whole = self.put(home=other)
        self.drop(short, 1, 2)
        for folders in ([self.home, other], [other, self.home]):
            one, = S.listing(folders, {})
            self.assertEqual((one["folder"], round(one["seconds"])), (whole, 21))

    def test_numbers(self):
        self.assertEqual(S._longest_run({1, 2, 5, 6, 7}), [5, 6, 7])
        self.assertEqual(S._longest_run({1, 2, 3, 5}), [1, 2, 3])
        self.assertEqual(S._longest_run({1, 2, 5, 6}), [5, 6])
        self.assertEqual(S._longest_run({99999, 100000, 100001}), [99999, 100000, 100001])
        self.assertEqual(S._longest_run(set()), [])


class JoinTest(FakeSteam):
    def test_whole(self):
        a = self.put()
        rec, before, told = self.rec(a), state(self.root), []
        out = self.out / "it's a söurce.mkv"
        self.assertAlmostEqual(S.join(rec, out, told.append)["start"], 0, delta=0.1)
        seconds, found = streams(out)
        self.assertAlmostEqual(seconds, 21, delta=0.3)
        self.assertEqual([s["codec_type"] for s in found], ["video", "audio"])
        self.assertEqual(told[-1], 1)
        self.assertEqual(told, sorted(told))
        S.still(rec, self.out / "a.jpg")
        self.assertEqual((self.out / "a.jpg").read_bytes()[:2], b"\xff\xd8")
        S.achievements(rec, 0, 21)
        self.assertEqual(state(self.root), before)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["a.jpg", out.name])

    def test_first_pieces_gone(self):
        a = self.put()
        self.drop(a, 1, 2)
        self.assertAlmostEqual(self.rec(a)["seconds"], 15, delta=0.1)
        out = self.out / "a.mkv"
        self.assertAlmostEqual(S.join(self.rec(a), out)["start"], 6, delta=0.1)
        seconds, (v, s) = streams(out)
        self.assertAlmostEqual(seconds, 15, delta=0.5)
        self.assertAlmostEqual(float(v["start_time"]), float(s["start_time"]), delta=0.1)
        self.assertLess(float(v["start_time"]), 0.15)

    def test_the_longest_run_without_a_gap(self):
        a = self.put()
        (a / "chunk-stream1-00001.m4s").unlink()
        self.drop(a, 2)
        self.assertAlmostEqual(S.join(self.rec(a), self.out / "a.mkv")["start"], 6, delta=0.1)

    def test_steam_deletes_the_oldest_meanwhile(self):
        a, real = self.put(), S._open
        rec = self.rec(a)

        def opener(path):
            if Path(path).name == "chunk-stream1-00004.m4s":
                self.drop(a, 1, 2)
            return real(path)
        with mock.patch.object(S, "_open", opener), mock.patch.object(S, "SPARE", 1):
            self.assertAlmostEqual(S.join(rec, self.out / "a.mkv")["start"], 9, delta=0.1)      # not the first piece alone
        self.assertAlmostEqual(streams(self.out / "a.mkv")[0], 12, delta=0.3)
        self.assertEqual([p.name for p in self.out.iterdir()], ["a.mkv"])

    def test_an_empty_first_piece(self):
        a = self.put()
        for s in "01":
            (a / f"chunk-stream{s}-00001.m4s").write_bytes(b"")
        self.assertAlmostEqual(S.join(self.rec(a), self.out / "a.mkv")["start"], 3, delta=0.1)

    def test_never_into_steams_folder(self):
        for a in (self.put(), self.put(clip="clip_111_20261226_001020")):
            rec, before = self.rec(a), state(self.root)
            for out in (a / "x.mkv", self.home / "video" / "x.mkv", self.home / "clips" / "x.mkv"):
                for write in (S.join, S.still):
                    with self.assertRaisesRegex(ValueError, "only read"):
                        write(rec, out)
            self.assertEqual(state(self.root), before)
        S.join(rec, self.home / "x.mkv")                    # Steam may be told to use a whole drive

    def test_a_piece_vanishes(self):
        a, real = self.put(), S._open
        rec = self.rec(a)

        def gone(*names):
            def opener(path):
                if Path(path).name in names:
                    raise FileNotFoundError(path)
                return real(path)
            return mock.patch.object(S, "_open", opener)
        for names, start, length in (
                (["chunk-stream0-00003.m4s"], 0, 6), (["chunk-stream1-00003.m4s"], 0, 6),
                (["chunk-stream0-00001.m4s"], 3, 18), (["chunk-stream1-00001.m4s"], 3, 18)):
            out = self.out / "a.mkv"
            with self.subTest(names), gone(*names):
                self.assertAlmostEqual(S.join(rec, out)["start"], start, delta=0.1)
                self.assertAlmostEqual(streams(out)[0], length, delta=0.3)
                picture, sound = ends(out)
                self.assertAlmostEqual(picture, sound, delta=0.3)
        with gone(*[f"chunk-stream0-{n:05d}.m4s" for n in range(1, 8)]), self.assertRaises(ValueError):
            S.join(rec, self.out / "b.mkv")
        self.assertFalse((self.out / "b.mkv").exists())

    def test_small_blocks(self):
        a, real, sizes = self.put(), S._open, []
        rec = self.rec(a)

        class Noted(io.BufferedReader):
            def read(self, size=-1):
                sizes.append(size)
                return super().read(size)
        with mock.patch.object(S, "_open", lambda p: Noted(real(p).detach())):
            S.join(rec, self.out / "a.mkv")
        pieces = [n for n in sizes if n != 65536]            # the XML reader's own blocks
        self.assertGreater(len(pieces), 14)
        self.assertTrue(all(0 < n <= 1 << 20 for n in pieces), set(pieces))

    def test_steam_may_delete_what_is_being_read(self):
        a = self.put()
        piece = a / "chunk-stream0-00001.m4s"
        size = piece.stat().st_size
        with S._open(piece) as f:
            piece.unlink()
            self.assertEqual(len(f.read()), size)

    def test_no_sound_and_two(self):
        silent = record(self.home / "video" / "bg_111_20261225_100000", 16, sounds=0)
        two = record(self.home / "video" / "bg_111_20261225_110000", 16, sounds=2)
        for folder, n in ((silent, 0), (two, 2)):
            S.join(self.rec(folder), self.out / "a.mkv")
            seconds, found = streams(self.out / "a.mkv")
            self.assertEqual([s["codec_type"] for s in found], ["video"] + ["audio"] * n)
            self.assertAlmostEqual(seconds, 16, delta=0.3)

    def test_other_codecs(self):
        for k, (name, codec) in enumerate((("hevc", ("libx265", "-preset", "ultrafast", "-x265-params", "log-level=none")),
                                           ("av1", ("libsvtav1", "-preset", "12")))):
            a = record(self.home / "video" / f"bg_111_20261225_10000{k}", 16, codec, begins=50)
            with self.subTest(name):
                self.assertAlmostEqual(S.join(self.rec(a), self.out / "a.mkv")["start"], 50, delta=0.1)
                seconds, (v, s) = streams(self.out / "a.mkv")
                self.assertEqual(v["codec_name"], name)
                self.assertAlmostEqual(seconds, 16, delta=0.3)
                S.still(self.rec(a), self.out / "a.jpg")

    def test_sound_that_begins_later_stays_later(self):
        a = record(self.home / "video" / "bg_111_20261225_100000", 16, late=1)
        S.join(self.rec(a), self.out / "a.mkv")
        v, s = (float(x["start_time"]) for x in streams(self.out / "a.mkv")[1])
        self.assertAlmostEqual(s - v, 1, delta=0.1)

    def test_ffmpeg_dies(self):
        a = self.put()
        rec, real, kids = self.rec(a), subprocess.Popen, []

        def popen(args, **kw):
            p = real(args, **kw)
            if "pipe:0" in args:
                kids.append(p)
                p.kill()
                p.wait()
            return p
        old = self.out / "a.mkv"
        old.write_bytes(b"old")
        with mock.patch.object(S.subprocess, "Popen", popen), self.assertRaisesRegex(RuntimeError, "couldn't join"):
            S.join(rec, old)
        self.assertEqual(len(kids), 1)
        self.assertEqual([p.name for p in self.out.iterdir()], ["a.mkv"])
        self.assertEqual(old.read_bytes(), b"old")

    def test_says_why(self):
        a = self.put()
        rec = self.rec(a)
        for n in range(1, 8):
            (a / f"chunk-stream0-{n:05d}.m4s").write_bytes(os.urandom(300_000))
        (a / "init-stream0.m4s").write_bytes(b"nonsense" * 50)
        with self.assertRaisesRegex(RuntimeError, "couldn't join the recording: .{10}"):
            S.join(rec, self.out / "a.mkv")
        self.assertEqual(list(self.out.iterdir()), [])
        shutil.rmtree(a)
        with self.assertRaisesRegex(ValueError, "gone"):
            S.join(rec, self.out / "a.mkv")

    def test_stopped(self):
        a, real, kids = self.put(), subprocess.Popen, []

        def popen(args, **kw):
            kids.append(real(args, **kw))
            return kids[-1]

        def stop(done):
            raise KeyboardInterrupt
        with mock.patch.object(S.subprocess, "Popen", popen), self.assertRaises(KeyboardInterrupt):
            S.join(self.rec(a), self.out / "a.mkv", stop)
        self.assertTrue(kids and all(p.poll() is not None for p in kids))
        self.assertEqual(list(self.out.iterdir()), [])

    def test_killed_and_started_again(self):
        """The studio stops a job by killing it, so nothing is cleaned up then: what is left lies in the copy's own folder."""
        rec, dest = self.rec(self.put()), self.out / "source.mkv"
        temp = self.tmp / "temp"
        temp.mkdir()
        code = ("import os, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import steamrec\n"
                "rec = {'kind': 'recording', 'folder': Path(sys.argv[2])}\n"
                "steamrec.join(rec, sys.argv[3], lambda x: os._exit(9))")
        r = subprocess.run([sys.executable, "-c", code, str(Path(S.__file__).parent), str(rec["folder"]), str(dest)],
                           env={**os.environ, "TEMP": str(temp), "TMP": str(temp)}, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertEqual([p for p in temp.rglob("*") if p.suffix == ".mp4"], [])
        self.assertIn("source.1.part", [p.name for p in self.out.iterdir()])
        (self.out / "source.7.part").write_bytes(b"of a recording with more sounds")
        (self.out / "recording.json").write_bytes(b"{}")
        for _ in range(50):                                 # its ffmpeg ends by itself a moment later
            try:
                (self.out / "source.part").unlink(missing_ok=True)
                break
            except PermissionError:
                time.sleep(0.1)
        S.join(rec, dest)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["recording.json", "source.mkv"])

    def test_a_drive_that_fails_is_no_short_video(self):
        a, real = self.put(), S._open
        rec = self.rec(a)

        def opener(path):
            if Path(path).name == "chunk-stream0-00004.m4s":
                raise PermissionError("no")
            return real(path)
        with mock.patch.object(S, "_open", opener), self.assertRaises(PermissionError):
            S.join(rec, self.out / "a.mkv")
        self.assertEqual(list(self.out.iterdir()), [])


class StillTest(FakeSteam):
    def test_a_clips_own_picture(self):
        a = self.put(clip="clip_111_20261226_001020")
        thumb = a.parents[1] / "thumbnail.jpg"
        thumb.write_bytes(b"\xff\xd8 picture")
        S.still(self.rec(a), self.out / "a.jpg")
        self.assertEqual((self.out / "a.jpg").read_bytes(), b"\xff\xd8 picture")
        thumb.unlink()
        S.still(self.rec(a), self.out / "a.jpg")
        self.assertGreater((self.out / "a.jpg").stat().st_size, 1000)


class SilentTest(FakeSteam):
    def test_silent(self):
        a = self.put()
        before = state(self.root)
        self.assertFalse(S.silent(self.rec(a)))
        self.assertEqual(state(self.root), before)
        self.assertTrue(S.silent(self.rec(record(self.home / "video" / "bg_111_20261225_100000", 16, sounds=0))))
        muted = record(self.home / "video" / "bg_111_20261225_110000", 16, volume=0)
        self.assertTrue(S.silent(self.rec(muted)))

    def test_not_sure_is_not_silent(self):
        a = self.put()
        rec = self.rec(a)
        for p in a.glob("chunk-stream1-*"):
            p.write_bytes(os.urandom(5000))
        self.assertFalse(S.silent(rec))
        shutil.rmtree(a)
        self.assertFalse(S.silent(rec))


class AchievementTest(FakeSteam):
    def timeline(self, name, data):
        p = self.home / "timelines" / f"timeline_{name}.json"
        p.parent.mkdir(exist_ok=True)
        p.write_text(data if isinstance(data, str) else json.dumps(data), "utf-8")

    def entry(self, ms, name="WON", kind="achievement"):
        return {"id": "1", "time": str(ms), "type": kind, "achievement_name": name}

    def test_times(self):
        rec = {"appid": "111", "folder": self.home / "video" / BG}
        self.assertEqual(S.achievements(rec, 0, 21), [])
        self.timeline("11120261225_200000", {"entries": [self.entry(13_870_000, "OLD")]})
        self.timeline("11120261225_235058", {"entries": [
            self.entry(20_000, "LATER"), self.entry(10_000), self.entry(1_000, "BEFORE"), self.entry(90_000, "AFTER"),
            self.entry(11_000, kind="event"), self.entry("x"), "odd", {}]})
        self.timeline("11120261225_235103", {"entries": [self.entry(5_000, "NEXT")]})
        self.timeline("11120269999_999999", {})
        self.timeline("99920261225_235100", {"entries": [self.entry(5_000, "OTHER GAME")]})
        self.assertEqual(S.achievements(rec, 0, 21), [{"at": 6.0, "name": "WON"}, {"at": 16.0, "name": "LATER"}])
        self.assertEqual(S.achievements(rec, 3, 10), [{"at": 3.0, "name": "WON"}])
        for odd in ({"endtime": "5"}, {"entries": None}, [], "{"):
            self.timeline("11120261225_235058", odd)
            self.assertEqual(S.achievements(rec, 0, 21), [], odd)


if __name__ == "__main__":
    unittest.main()
