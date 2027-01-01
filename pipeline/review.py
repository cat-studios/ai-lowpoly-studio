"""
The check after every render: the problems found by looking at test videos by hand, looked for automatically, so
they show up as a ⚠️ on the Videos page before the video is posted instead of after.

    output/<name>_check.json = {"time", "issues": [{"level": "warn"|"info", "what", "shots": [1-based], "fix"?}]}

Checks (all cheap; one vision call per 8 shots):
- her missing or hidden in a shot that should show her (the picture model looks at each shot's middle frame -
  she vanished in 2 fps storyboards, a kudu stood between her and the camera)
- cutaways too short to see (one landed on the two words "Number 5:")
- cutaways the script asked for that didn't make it into the video (all 7 animals of a Top 5 were dropped)
- made props shown although they failed their look check
- captions over a face for half a second or more (the words as drawn, the faces as Blender measured them)
- the prop that acts never moved (its word wasn't said)
- cast members squeezed into a spot away from her (Blender's "no free spot" warning)
- two sound effects at the same moment
- video and audio of different lengths (a broken encode)
- the pace (the reel-factory guide's aims): her first word, the pauses between lines, how much of the time someone
  talks, stretches with nothing new (no real cut, sound or arrival), shots held too long - saved as "pace"
Run again by hand: python pipeline/review.py episodes/<id>.json
"""
import base64
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import byhand  # noqa: E402

SHORT_CUTAWAY = 1.0          # seconds - shorter and it's a flash nobody can read
SOUND_GAP = 0.35             # two sounds closer than this play on top of each other
BATCH = 8                    # shots per picture-model look


def _issue(out, level, what, shots=(), fix="", kind=""):
    out.append({"level": level, "what": what, "shots": sorted({int(s) for s in shots}), **({"fix": fix} if fix else {}),
                **({"kind": kind} if kind else {})})


def hand_issues(timing, out):
    """Somebody a camera placed by hand should follow wasn't in the shot (byhand.build)."""
    for k, t in enumerate(timing.get("shots") or []):
        if t and t.get("camera_lost"):
            who = t["camera_lost"]
            _issue(out, "warn", f"{who[:1].upper()}{who[1:]} isn't in this shot, so the studio's own camera filmed it, not the one you placed", [k + 1])


def cutaway_issues(ep, timing, requested, out):
    fps = float(timing["fps"])
    shown = [k for k, s in enumerate(ep["shots"]) if s.get("cutaway") or any(e.get("cutaway") for e in s.get("events") or [])]
    short = [k + 1 for k in shown if k < len(timing["shots"]) and timing["shots"][k]
             and timing["shots"][k]["n"] / fps < SHORT_CUTAWAY]
    if short:
        _issue(out, "warn", f"{len(short)} cutaway(s) last under {SHORT_CUTAWAY:.0f} s - too quick to see", short,
               "Give that line more words, or turn off 'Cut to a new shot every few words'.")
    lost = [k + 1 for k in requested if k not in shown]
    if lost:
        _issue(out, "warn", f"{len(lost)} of {len(requested)} cutaway(s) the script asked for weren't shown", lost,
               "The render log says why: it didn't look like the thing (swap it on Custom Video's 🎭 Who and what "
               "appears cards - one of your models, or Draw it), or its line doesn't name it.")


def visual_issues(ep, timing, out):
    """A picture on cue that Blender found hidden most of its time in a clip (timing "visual", blender_visuals)."""
    hidden = [k + 1 for k, (s, t) in enumerate(zip(ep["shots"], timing["shots"]))
              if s.get("visual_on") and ((t or {}).get("visual") or {}).get("shown", 1) < 0.5]
    if hidden:
        _issue(out, "warn", f"{len(hidden)} clip(s) hide their picture more than half of the time", hidden,
               "Give the picture another place, or that clip another camera.")


def act_issues(timing, out):
    """Part 7: a prop that acts whose word never came, so it stood still (timing "act", blender_cast.explain_moves)."""
    still = [k + 1 for k, t in enumerate(timing["shots"]) if (t or {}).get("act") is False]
    if still:
        _issue(out, "info", f"The prop beside her didn't move in {len(still)} clip(s): its word wasn't said", still,
               "Direct the script again: its words changed since.")


def desk_issues(ep, build, out):
    """Part 5 Desk: a planned fact card that wasn't drawn (build/desk.json from write_captions: its number no longer said
    or backed, no room above her chin, a picture on its line), and a ticker that was planned but not shown."""
    p = Path(build) / "desk.json"
    if not p.exists():
        return
    got = json.loads(p.read_text(encoding="utf-8"))
    cards = got.get("cards") or {}
    lost = {int(k): why for k, why in cards.items() if why != "shown" and int(k) < len(ep.get("shots") or [])}
    if lost:
        _issue(out, "warn", f"{len(lost)} fact card(s) weren't shown: " + "; ".join(sorted(set(lost.values()))),
               [k + 1 for k in lost], "Say the number as the source has it, or give that line a closer camera.")
    if ((ep.get("desk_news") or {}).get("ticker") and not got.get("ticker")) and ep.get("shots"):
        _issue(out, "info", "The ticker wasn't shown (a translated video, or its phrases had brackets or links)")


def case_issues(build, out):
    """Part 6 Case File (build/case.json from write_captions): a claim's planned two signs that weren't drawn."""
    p = Path(build) / "case.json"
    got = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    why = got.get("signs")
    if why and why != "shown":
        _issue(out, "info", f"The two answer signs weren't shown: {why}", (),
               "Give the question line a wider camera, or nothing else on it and the line after.")


FACE_CHIN = 0.2       # the lowest fifth of a face is chin: words there hide nothing
CAP_HIGH = 0.08       # of the rest's height: one row of words over the eyes or mouth of a close face hides 10-15 %
CAP_WIDE = 1 / 3      # of the face's width: less is a letter beside her cheek
CAP_SECONDS = 0.5     # shorter than this nobody notices (most word groups last about a second)


def caption_boxes(ass):
    """Every row of ordinary caption text in a captions.ass, as drawn: [(from, to, left, top, right, bottom)] in seconds
    and shares of the frame. Letters only (about 0.2-0.75 of a row), the whole row when it has a box."""
    import fonts
    W, H = (int(re.search(rf"PlayRes{a}: *(\d+)", ass)[1]) for a in "XY")
    st = re.search(r"^Style: Caption,(.+)$", ass, re.M)[1].split(",")
    font, size, gap, boxed, pad = st[0], float(st[1]), float(st[12]), st[14] == "3", float(st[15])
    side, low = float(st[18]) + float(st[19]), float(st[20])
    secs = lambda t: sum(float(x) * m for x, m in zip(t.split(":"), (3600, 60, 1)))              # noqa: E731
    out = {}                                        # (the game style draws a caption once a colour band: one box)
    for ln in ass.splitlines():
        p = ln.split(",", 9)
        if not ln.startswith("Dialogue:") or p[3] != "Caption":
            continue
        fs, words = size, [[]]
        for tag, text in re.findall(r"\{([^}]*)\}|([^{]+)", p[9]):
            got = re.findall(r"\\fs(\d+)", tag)
            fs = float(got[-1]) if got else fs
            for k, part in enumerate(re.split(r"\s+", text)):
                if k:
                    words.append([])
                if part:
                    words[-1].append((part, fs))
        grow = {a: float((re.findall(rf"\\fsc{a}(\d+)", p[9]) or [100])[-1]) / 100 for a in "xy"}     # once its pop is over
        words = [(sum(fonts.text_width(s, font, z) + gap * len(s) for s, z in w) * grow["x"], max(z for _, z in w) * grow["y"])
                 for w in words if w]

        def wrap(room):
            rows = []
            for w, z in words:
                space = fonts.text_width(" ", font, z) * grow["x"] + gap
                if rows and rows[-1][0] + space + w <= room:
                    rows[-1] = [rows[-1][0] + space + w, max(rows[-1][1], z)]
                else:
                    rows.append([w, z])
            return rows

        room = W - side if "\\q2" not in p[9] else math.inf
        rows = wrap(room)
        while 1 < len(rows) < len(words) and len(wrap(room - 1)) == len(rows):    # (libass makes rows about equally long)
            room -= 1
            rows = wrap(room)
        y = H - (float(p[7]) or low)
        for w, z in reversed(rows):
            top, end = (y - z - pad, y + pad) if boxed else (y - 0.75 * z, y - 0.2 * z)
            out[secs(p[1].split()[-1]), secs(p[2]), (W - w) / 2 / W, top / H, (W + w) / 2 / W, end / H] = True
            y -= z
    return list(out)


def caption_issues(ep, timing, build, out):
    """Ordinary captions over a face Blender measured (timing.json "face"; without it nothing is said). Big sentence text
    keeps off faces by itself. No kind: another camera would only move the face, so it's never redone by itself."""
    import phone
    import run_episode as R
    p, shots, tms, fps = Path(build) / "captions.ass", ep["shots"], timing["shots"], float(timing["fps"])
    boxes = caption_boxes(p.read_text(encoding="utf-8")) if p.exists() else []
    if not boxes or not any("face" in (t or {}) for t in tms):
        return
    skip = [s.get("camera") == "back" or screen == "lock" for s, screen in zip(shots, phone.screen_of(shots))]
    dx, dy = R.FACE_GAP
    heads = [(a, b, l + dx, top + dy, r - dx, top + dy + (chin - top - 2 * dy) * (1 - FACE_CHIN))
             for a, b, l, ears, top, r, chin in R.text_boxes(ep, shots, timing) if ears != top]     # (pictures, screens: equal)

    def hides(c, l, top, r, end):                   # how much of the face's height a row of words hides
        wide = min(r, c[4]) - max(l, c[2]) >= CAP_WIDE * (r - l)
        return max(0, min(end, c[5]) - max(top, c[3])) if wide else 0

    hits, step = [], max(1, round(fps / 12))                  # (blender_faces measures every `step` frames)
    for k, tm in enumerate(tms):
        if "face" not in (tm or {}) or skip[k]:
            continue
        over, on = [], {fr + d for pts in tm["face"].values() for fr, *_ in pts for d in range(-step, step + 1)}
        for f in sorted(on & set(range(tm["n"]))):            # (text_boxes keeps a face that left until the shot's end)
            t = (tm["f0"] - 1 + f + 0.5) / fps
            words = [c for c in boxes if c[0] <= t < c[1]]
            if any(sum(hides(c, *face) for c in words) >= CAP_HIGH * (face[3] - face[1])
                   for a, b, *face in heads if words and a <= t < b):
                over.append(t)
        if len(over) / fps >= CAP_SECONDS:
            hits.append((k + 1, int(over[0]), len(over) / fps))
    if hits:
        _issue(out, "warn", f"The captions cover a face in {len(hits)} shot(s): " + ", ".join(
            f"at {t // 60}:{t % 60:02d} for {n:.1f} s" for _, t, n in hits), [k for k, *_ in hits],
            "Give those lines another camera, or use 'Big sentence text' (Text panel): it keeps off faces.")


def cast_issues(ep, build, out):
    cast = ep.get("cast") or {}
    weak = []
    for who, info in cast.items():
        d = (info or {}).get("def") or {}
        if d and d.get("source") != "imported" and d.get("checked") is False and not d.get("sprite"):
            weak.append((who, d.get("look_score")))
    if weak:
        used = {e.get("who"): k + 1 for k, s in enumerate(ep["shots"]) for e in s.get("events") or []}
        _issue(out, "info", "Shown although it didn't quite look like itself: " + ", ".join(
            f"{w.replace('_', ' ')} ({sc}/10)" if sc else w.replace("_", " ") for w, sc in weak),
            [used[w] for w, _ in weak if w in used], "Swap it on the 🎭 Who and what appears cards.")
    logs = [build / "blender.log"] + sorted(build.glob("scene*/blender.log"))
    squeezed = []
    for lg in logs:
        if lg.exists():
            squeezed += re.findall(r"no free spot beside her .*? for a ([\d.]+) m cast member", lg.read_text(
                encoding="utf-8", errors="replace"))
    if squeezed:
        _issue(out, "info", f"{len(squeezed)} arrival(s) had no room beside her and were put further away",
               fix="A smaller set or fewer things in it gives them room.")
    held_issues(ep, logs, out)


HELD_BIG = 0.6        # m: a hand-held thing whose model is bigger than this is probably the wrong model


def held_issues(ep, logs, out):
    """Hand-held things whose model was far bigger than a hand (Blender logs "held - 0.89 m on its biggest side"):
    usually the wrong model - a candle shelf played "a small hand-held candle" (production, 2026-12-08)."""
    big = {}
    for lg in logs:
        if lg.exists():
            for who, size in re.findall(r"\[cast\] (\S+): held - ([\d.]+) m on its biggest side",
                                        lg.read_text(encoding="utf-8", errors="replace")):
                if float(size) > HELD_BIG:
                    big[who] = float(size)
    if big:
        used = {e.get("who"): k + 1 for k, s in enumerate(ep["shots"]) for e in s.get("events") or []}
        _issue(out, "warn", "She holds something whose model is far too big for a hand (probably the wrong model): "
               + ", ".join(f"{w.replace('_', ' ')} ({m:.1f} m)" for w, m in sorted(big.items())),
               [used[w] for w in big if w in used], "Swap it on the 🎭 Who and what appears cards.", kind="held")


SAME_RUN = 10                                  # straight-on shots of one place in a row before it reads as one shot
STRAIGHT = {"waist", "closeup", "medium", "dramatic", "macro", "selfie"}


def sameness_issues(ep, out):
    """A long run of straight-on shots in one place: the names differ (waist, closeup...) but the pictures look the
    same - a stomach video had ~20 in a row (production, 2026-12-08)."""
    runs, cur, place = [], [], ep.get("set")
    for k, s in enumerate(ep["shots"]):
        place = s.get("set") or place
        cut = s.get("cutaway") or any(e.get("cutaway") for e in s.get("events") or [])
        if s.get("camera") in STRAIGHT and not cut and (not cur or cur[-1][1] == place):
            cur.append((k, place))
            continue
        if len(cur) >= SAME_RUN:
            runs.append(cur)
        cur = [(k, place)] if s.get("camera") in STRAIGHT and not cut else []
    if len(cur) >= SAME_RUN:
        runs.append(cur)
    for r in runs:
        _issue(out, "info", f"Shots {r[0][0] + 1}-{r[-1][0] + 1}: {len(r)} straight-on shots in a row in one place - "
               "they look alike", [k + 1 for k, _ in r], "Give a few of them a side, low or wide camera.",
               kind="sameness")


def sound_issues(ep, timing, cfg, out):
    import run_episode as R
    import settings as S
    ev = sorted(R.sfx_events(ep, timing, S.deep_merge(cfg["sfx"], ep.get("sfx", {}))), key=lambda x: x[1])
    fps = float(timing["fps"])
    clash = []
    for a, b in zip(ev, ev[1:]):
        if b[1] - a[1] < SOUND_GAP:
            k = next((i for i, t in enumerate(timing["shots"]) if t and (t["f0"] - 1) / fps <= a[1] < (t["f0"] - 1 + t["n"]) / fps), None)
            clash.append((a[0], b[0], k))
    if clash:
        _issue(out, "info", "Two sound effects at the same moment: " + ", ".join(f"{a} + {b}" for a, b, _ in clash),
               [k + 1 for *_, k in clash if k is not None])


def stream_issues(mp4, out):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0",
                            str(mp4)], capture_output=True, text=True, timeout=60)
        lens = {}
        for line in r.stdout.splitlines():
            kind, _, dur = line.partition(",")
            if dur and dur != "N/A":
                lens[kind] = float(dur)
        if "video" in lens and "audio" in lens and abs(lens["video"] - lens["audio"]) > 0.25:
            _issue(out, "warn", f"Video ({lens['video']:.1f} s) and sound ({lens['audio']:.1f} s) have different "
                                "lengths - the encode may be broken", fix="Render it again.")
        if lens.get("video", 0) > 90:
            _issue(out, "info", f"{lens['video']:.0f} s long - Reels over 90 s may not be shown as Reels")
    except Exception:
        pass


def dead_air_issues(ep, timing, mp4, ffmpeg, out):
    """The sound dying mid-video (silent from a few seconds in to the end - the cat treaty video, 2026-12-01)."""
    import run_episode as R
    fps = float(timing["fps"])
    voiced = [(t["f0"] - 1) / fps + float(s.get("lead", R.AUDIO_LEAD))
              for s, t in zip(ep["shots"], timing["shots"]) if s.get("line") and t]
    gap = R.dead_air(mp4, max(voiced or [0.0]), ffmpeg)
    if gap:
        _issue(out, "warn", f"The sound goes silent at {gap[0]:.1f} s" + (f" until {gap[1]:.1f} s" if gap[1] else "")
               + " while she should still be talking", fix="Render it again (the sound is mixed again).")


# The pace aims (the reel-factory guide, 2026-12-08): aims, not rules - shown as info, never fails anything
FIRST_WORD = 0.5             # s: the first word inside half a second
LINE_GAP = 0.4               # s: the pause between one line and the next
TALK_SHARE = 0.5             # someone talks at least half the running time
QUIET = 5.0                  # s: no stretch this long without a real cut, a sound or an arrival
LONG_SHOT = 4.0              # s: one picture held longer (not the last one)
SLOW_WPS = 2.0               # words a second inside a line - slower reads as dragging


def real_cuts(ep):
    """Shot indexes (1..) where the picture really changes: another camera, place, speaker's camera or a cutaway
    (one camera kept over a line's beats is the same picture - steady_cameras)."""
    out = []
    prev = None
    for k, s in enumerate(ep["shots"]):
        cut = bool(s.get("cutaway")) or any(e.get("cutaway") for e in s.get("events") or [])
        key = (s.get("camera"), s.get("set") or ep.get("set"), s.get("speaker") or "main", cut, s.get("move"))
        if prev is not None and key != prev:
            out.append(k)
        prev = key
    return out


def aims(cfg):
    """(first word, line gap) aims: never stricter than your own intro / pause settings allow - with a 0.7 s intro every
    video was told "first word at 0.8 s (aim: by 0.5 s)" (all 20 auto-made videos of 2026-12-08)."""
    a = (cfg or {}).get("audio") or {}
    lead = float(a.get("lead", 0.15) or 0.0)
    return (max(FIRST_WORD, float(a.get("intro", 0.0) or 0.0) + lead + 0.1),
            max(LINE_GAP, float(a.get("tail_pad", 0.0) or 0.0) + lead + 0.1))


def pace(ep, timing, cfg):
    """The pace numbers: first word, pauses, talk share, words a second, cuts, quiet stretches, long shots."""
    import run_episode as R
    import settings as S
    fps = float(timing["fps"])
    tms = timing["shots"]
    last = max((t for t in tms if t), key=lambda t: t["f0"], default=None)
    if not last:
        return {}
    dur = (last["f0"] - 1 + last["n"]) / fps
    spans = R.speech_spans(ep, timing)
    if not spans:
        return {"seconds": round(dur, 1)}
    gaps = [round(b["start"] - a["end"], 2) for a, b in zip(spans, spans[1:])]
    rates = [len(sp["text"].split()) / max(0.1, sp["end"] - sp["start"]) for sp in spans if len(sp["text"].split()) >= 3]
    cuts = real_cuts(ep)
    start = lambda k: (tms[k]["f0"] - 1) / fps if k < len(tms) and tms[k] else None     # noqa: E731
    marks = [0.0] + [start(k) for k in cuts if start(k) is not None]
    marks += [at for _, at, _ in R.sfx_events(ep, timing, S.deep_merge(cfg["sfx"], ep.get("sfx", {})))]
    for k, s in enumerate(ep["shots"]):
        t0 = start(k)
        if t0 is None:
            continue
        marks += [t0 + float(e.get("at") or 0) for e in s.get("events") or []]
        if s.get("react_at") is not None:
            marks.append(t0 + float(s["react_at"]))
    end = spans[-1]["end"]                     # the held ending after the last word is the outro, not dead time
    marks = sorted(m for m in marks if 0 <= m <= end) + [end]
    quiet = [(a, b) for a, b in zip(marks, marks[1:]) if b - a > QUIET]
    pictures = [0] + cuts + [len(ep["shots"])]
    long = []
    for a, b in zip(pictures, pictures[1:]):
        if start(a) is None:
            continue
        if b >= len(ep["shots"]):               # the closing shot is held on purpose - unless it's most of the video
            if dur - start(a) > 2 * LONG_SHOT + float(cfg.get("audio", {}).get("outro", 1.3)):
                long.append(a)
        elif start(b) is not None and start(b) - start(a) > LONG_SHOT:
            long.append(a)

    def shot_at(t):
        return next((k for k in range(len(tms)) if tms[k] and start(k) <= t < start(k) + tms[k]["n"] / fps), 0)

    return {"seconds": round(dur, 1), "first_word": round(spans[0]["start"], 2),
            "gap_avg": round(sum(gaps) / len(gaps), 2) if gaps else 0.0, "gaps_over": sum(g > aims(cfg)[1] for g in gaps),
            "talk_share": round(sum(sp["end"] - sp["start"] for sp in spans) / dur, 2),
            "words_per_s": round(sorted(rates)[len(rates) // 2], 1) if rates else 0.0,
            "cuts": len(ep["shots"]) - 1, "real_cuts": len(cuts),
            "quiet": [[round(a, 1), round(b, 1), shot_at(a) + 1] for a, b in quiet],
            "long_shots": [k + 1 for k in long]}


def pace_issues(ep, timing, cfg, out, res):
    p = pace(ep, timing, cfg)
    res["pace"] = p
    if "first_word" not in p:
        return
    miss = []
    first_aim, gap_aim = aims(cfg)
    if p["first_word"] > first_aim and not ep["shots"][0].get("teaser"):     # a cold open is on purpose
        miss.append(f"first word at {p['first_word']:.1f} s (aim: by {first_aim:.1f} s)")
    if p["gaps_over"]:
        miss.append(f"pauses between lines {p['gap_avg']:.1f} s on average (aim: {gap_aim:.1f} s or less)")
    if p["talk_share"] < TALK_SHARE:
        miss.append(f"someone talks {p['talk_share'] * 100:.0f} % of the time (aim: half or more)")
    if 0 < p["words_per_s"] < SLOW_WPS:
        miss.append(f"{p['words_per_s']:.1f} words a second inside lines (slow)")
    if miss:
        _issue(out, "info", "Pace: " + "; ".join(miss),
               fix="Settings -> Sound & voice: 'Intro before first line', 'Pause before / after each line'. Aims "
                   "from a reel-making guide - trust your ear.", kind="pace")
    if p["quiet"]:
        _issue(out, "info", f"{len(p['quiet'])} stretch(es) over {QUIET:.0f} s with nothing new (no real cut, sound "
                            "or arrival): " + ", ".join(f"{a}-{b} s" for a, b, _ in p["quiet"]),
               [k for *_, k in p["quiet"]], "A camera change, a cutaway or a sound there keeps it moving.", kind="pace")
    if p["long_shots"]:
        _issue(out, "info", f"{len(p['long_shots'])} picture(s) held over {LONG_SHOT:.0f} s", p["long_shots"],
               "A cut to her face or a cutaway mid-line.", kind="pace")


def shows_her(shot, ep):
    """Should this shot show her? Not when someone else speaks it on their own camera (a two-shot still does)."""
    sp = shot.get("speaker")
    main = {"main", "", None, str((ep.get("character") or {}).get("id") or "")}
    return sp in main or bool(shot.get("both") or shot.get("pair"))


EMPTY = "mostly empty background"


def her_frames(s, t, fps):
    """How many frames of a shot (t: its timing) show her from its start: a Desk line cuts to the monitor at its picture
    (blender_build.cam_spans), a whole monitor line never does."""
    if not s.get("monitor"):
        return t["n"]
    return 0 if s.get("camera") == "screen" else min(t["n"], round(float(s["visual_on"]["t0"]) * fps))


def picture_issues(ep, timing, build, ffmpeg, ollama, out, log=print):
    """The picture model looks at the middle frame of every shot that should show her, 8 at a time."""
    if not ollama:
        return
    import llm
    frames = build / "frames"
    fps = float(timing["fps"])
    todo = []
    for k, (s, t) in enumerate(zip(ep["shots"], timing["shots"])):
        if not t or s.get("cutaway") or s.get("see_fire") or any(e.get("cutaway") for e in s.get("events") or []):
            continue
        if not shows_her(s, ep):
            continue                   # someone else's line, filmed on them (5 of 60 checks flagged those, 2026-12-05)
        n = her_frames(s, t, fps)          # (at the Desk's monitor she isn't in it: only her part is looked at)
        f = frames / f"f_{t['f0'] + max(0, n // 2):04d}.png"
        if f.exists() and n / fps >= 0.4:
            todo.append((k, f))
    if not todo:
        return
    who = (ep.get("character") or {}).get("name") or "the main character"
    looks = (ep.get("character") or {}).get("looks") or "a cartoon girl with cat ears"
    bad = {}
    tmp = build / "check_tiles"
    for b0 in range(0, len(todo), BATCH):
        part = todo[b0:b0 + BATCH]
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        for n, (_, f) in enumerate(part):
            shutil.copyfile(f, tmp / f"c_{n:02d}.png")
        cols = min(4, len(part))
        rows = math.ceil(len(part) / cols)
        grid = build / "check_grid.png"
        subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp / "c_%02d.png"), "-vf",
                        f"scale=216:384,tile={cols}x{rows}:padding=6:color=white", "-frames:v", "1", str(grid)],
                       check=True)
        try:
            # yes/no per frame: asked for a list of "problems", the 4B model listed shots where she was
            # merely far away ("visible but seen from a distance")
            r = llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                              f"These are {len(part)} frames from a cartoon video, in a grid of {cols} columns and {rows} "
                              f"rows, numbered 1 to {len(part)} left to right, top row first. The main character is "
                              f"{looks}. For EVERY frame answer two questions: can you see her at all (even small or far "
                              "away counts as yes)? Does a big object stand between her and the camera, covering most "
                              "of her? Is more than half of the frame plain empty background (bare sky or a bare wall, "
                              'nothing in it)? Reply with JSON only: {"frames": [{"frame": number, "visible": true or '
                              'false, "blocked": true or false, "empty": true or false}]}', "Answer for every frame.", 0.1,
                              images=[base64.b64encode(grid.read_bytes()).decode("ascii")])
        except Exception as exc:
            why = exc.__class__.__name__
            try:                       # Ollama says why in the answer's body ("HTTPError" alone told nothing)
                why += ": " + exc.read().decode("utf-8", "replace")[:160]
            except Exception:
                pass
            log(f"  check: the picture model couldn't look at shots {part[0][0] + 1}-{part[-1][0] + 1} ({why})")
            continue
        for p in (r.get("frames") or []) if isinstance(r, dict) else []:
            try:
                n = int(float(p.get("frame"))) - 1
            except Exception:
                continue
            if not 0 <= n < len(part):
                continue
            if p.get("visible") is False or str(p.get("visible")).lower() == "false":
                bad[part[n][0] + 1] = "she isn't in it"
            elif p.get("blocked") is True or str(p.get("blocked")).lower() == "true":
                bad[part[n][0] + 1] = "something is in front of her"
            elif (p.get("empty") is True or str(p.get("empty")).lower() == "true") and \
                    ep["shots"][part[n][0]].get("camera") not in ("wide", "tiny", "high", "top", "silhouette", "screen"):
                bad[part[n][0] + 1] = EMPTY      # far shots are meant to show a lot of sky / room
    shutil.rmtree(tmp, ignore_errors=True)
    # a second look at each flagged frame on its own, full size: only what it says twice is reported (in a grid it
    # missed her in a small top-down shot)
    frame_of = {k + 1: f for k, f in todo}
    for shot_no in list(bad):
        try:
            r = llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                              f"Look closely at this frame from a cartoon video. Is {looks} anywhere in it (even "
                              "small or far away)? Is a big object in front of her, covering most of her? Is more than "
                              "half of the frame plain empty background (bare sky or a bare wall)? Reply with JSON "
                              'only: {"visible": true or false, "blocked": true or false, "empty": true or false}',
                              "Check the frame.", 0.1,
                              images=[base64.b64encode(frame_of[shot_no].read_bytes()).decode("ascii")])
        except Exception:
            continue                                   # no second look: keep what the first one said
        vis = str(r.get("visible")).lower() if isinstance(r, dict) else ""
        blk = str(r.get("blocked")).lower() if isinstance(r, dict) else ""
        emp = str(r.get("empty")).lower() if isinstance(r, dict) else ""
        if bad[shot_no] == EMPTY:
            if emp != "true":
                bad.pop(shot_no)
        elif (bad[shot_no] == "she isn't in it" and vis != "false") or \
                (bad[shot_no] != "she isn't in it" and blk != "true" and vis != "false"):
            bad.pop(shot_no)
    empty = {k: w for k, w in bad.items() if w == EMPTY}
    bad = {k: w for k, w in bad.items() if w != EMPTY}
    if bad:
        _issue(out, "warn", f"The picture model thinks {who} is missing or hidden in {len(bad)} shot(s): "
               + "; ".join(f"shot {k}: {w}" for k, w in sorted(bad.items()) if w)[:300], list(bad),
               "Look at those shots (🎞 Shots) - the picture model can be wrong.", kind="hidden")
    if empty:
        _issue(out, "warn", f"Mostly empty background (bare sky or wall) in {len(empty)} shot(s): "
               + ", ".join(str(k) for k in sorted(empty)), list(empty),
               "Look at those shots (🎞 Shots) - a camera aimed too high or too far.", kind="empty")


def fact_issues(ep, build, out):
    """The fact check before the render (factcheck.py): contradicted facts are a warning, unchecked ones a note.
    A check of an earlier script (the lines changed since) is ignored."""
    import factcheck
    p = Path(build) / "facts.json"
    if not p.exists():
        return
    res = json.loads(p.read_text(encoding="utf-8"))
    if res.get("key") and res["key"] != factcheck.script_key(factcheck.spoken_lines(ep), factcheck.given(ep)):
        return
    for c in res.get("claims") or []:
        if c.get("verdict") == "contradicted":
            pasted = c.get("from") == "yours" and not c.get("source")
            _issue(out, "warn", f"A fact may be wrong: \"{c['claim']}\" - "
                   + (c.get("note") or ("your text" if pasted else "the article") + " says otherwise"), [c.get("shot") or 0],
                   fix="Check it (source: " + (c.get("source") or ("your text" if pasted else "none")) + ") and reword the line")
        elif c.get("verdict") == "unknown":
            _issue(out, "info", f"Not checked: \"{c['claim']}\" ({c.get('note') or 'no source found'})", [c.get("shot") or 0])


FIX_CAMS = {"hidden": ("medium", "waist"), "empty": ("waist", "closeup")}   # the first that isn't the shot's own


def fix_plan(ep, issues):
    """{shot index (0-based): camera} for the shots the picture check flagged (she's hidden / missing, mostly empty
    frame): run_episode renders just those again once with a straight-on camera (--redo-shots). Not POV shots, a
    picture on the place's board or a co-star walking in: another camera would lose it. Nor a camera placed by hand."""
    plan = {}
    for i in issues:
        cams = FIX_CAMS.get(i.get("kind"))
        for n in i.get("shots") or [] if cams else []:
            k = int(n) - 1
            if 0 <= k < len(ep["shots"]) and k not in plan and ep["shots"][k].get("camera") not in ("pov", "screen") \
                    and not ep["shots"][k].get("arrive") and not byhand.held_in(ep["shots"][k], "camera"):
                plan[k] = next(c for c in cams if c != ep["shots"][k].get("camera") or c == cams[-1])
    return plan


def check(ep, timing, build, mp4, cfg, requested=(), ffmpeg="ffmpeg", log=print):
    """All the checks -> the issues list (also saved next to the video as <name>_check.json)."""
    out = []
    res = {"time": time.time(), "issues": out}
    for fn, args in ((cutaway_issues, (ep, timing, list(requested), out)), (visual_issues, (ep, timing, out)), (act_issues, (timing, out)),
                     (cast_issues, (ep, build, out)), (desk_issues, (ep, build, out)),
                     (hand_issues, (timing, out)), (case_issues, (build, out)), (caption_issues, (ep, timing, build, out)),
                     (sound_issues, (ep, timing, cfg, out)), (stream_issues, (mp4, out)),
                     (dead_air_issues, (ep, timing, mp4, ffmpeg, out)),
                     (fact_issues, (ep, build, out)), (pace_issues, (ep, timing, cfg, out, res)),
                     (sameness_issues, (ep, out)),
                     (picture_issues, (ep, timing, build, ffmpeg, cfg.get("ollama"), out, log))):
        try:
            fn(*args)
        except Exception as exc:                       # a check that breaks never fails the video
            log(f"  check '{fn.__name__}' couldn't run: {exc.__class__.__name__}: {str(exc)[:120]}")
    for i in out:
        mine = [n for n in i.get("shots") or [] if 0 < n <= len(ep["shots"]) and byhand.held_in(ep["shots"][n - 1], "camera")] if i.get("kind") in FIX_CAMS else []
        if mine:
            i["what"] += f" (camera by hand in shot {', '.join(map(str, mine))}: not changed)"
    Path(mp4).with_name(Path(mp4).stem + "_check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return out


def requested_cutaways(ep_path):
    """Shots whose script asked for a cutaway (0-based), read from the episode file before the render drops any."""
    try:
        disk = json.loads(Path(ep_path).read_text(encoding="utf-8-sig"))
        return [k for k, s in enumerate(disk.get("shots") or []) if s.get("cutaway")]
    except Exception:
        return []


def main():
    import run_episode as R
    import settings as S
    ap_path = Path(sys.argv[1])
    name = R.slug(ap_path.stem)
    build = ROOT / "build" / name
    mp4 = ROOT / "output" / f"{name}.mp4"
    if not (build / "resolved.json").exists() or not mp4.exists():
        sys.exit("Render the video first.")
    ep = json.loads((build / "resolved.json").read_text(encoding="utf-8-sig"))
    timing = json.loads((build / "timing.json").read_text(encoding="utf-8-sig"))
    issues = check(ep, timing, build, mp4, S.load_settings(), requested_cutaways(ap_path), R.tool("ffmpeg", "FFMPEG"))
    for i in issues:
        print(f"[{i['level']}] {i['what']}" + (f" (shots {', '.join(map(str, i['shots']))})" if i["shots"] else ""))
    print(f"{len(issues)} thing(s) to look at" if issues else "Nothing found.")


if __name__ == "__main__":
    main()
