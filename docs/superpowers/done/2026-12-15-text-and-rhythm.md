# Text and Rhythm Implementation Plan

**Status:** Built. Changed later: the text is placed by measured faces and the sparkle plays once a line (history: "Big text keeps off faces"). Kept as a record: the code wins, old paths and boxes below aren't updated.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One switch per video that turns on sentence captions, the big last word with sparkle, the twist stamp, status tags and a transition after every sentence.

**Architecture:** A pure module (`sentence_text.py`) turns shots + timing into timed, placed words, then into ASS lines drawn at render resolution like every other caption. A second pure module (`transitions.py`) returns ffmpeg filters and ASS lines for the cuts between script lines. `run_episode.py` only calls them, and only when the caption style is `build`.

**Tech Stack:** Python 3.15 standard library only, ASS subtitles (libass through ffmpeg 9), unittest, vanilla JS.

**Spec:** `docs/superpowers/specs/2026-12-15-one-method-design.md`, Part 1 only.

## Global Constraints

- Standard library only in `pipeline/` and `web/`; no new dependencies.
- Everything is drawn at render resolution (`res`, usually 216 x 384) before the pixel upscale.
- The one switch is `captions.style == "build"`. With any other style the ASS file, the ffmpeg command and the sounds are exactly what they were.
- Transitions are silent.
- No 3D change: nothing here may alter `picture_key` or any `blender_*.py`.
- At most one big word per script line; sparkles at least 1.2 s apart; a transition is at most 0.3 s and never covers speech.
- Comments say why, in plain words, like the surrounding code. Lines up to 120 characters.
- Python files are LF or CRLF: keep each file's own line endings.
- Run tests from the repo root: `python -m unittest discover tests` (1007 pass before this plan).
- Work on `main`; commit per task, do not push. Never touch `%USERPROFILE%\ai-lowpoly-studio` (production).

## Review Focus

1. A very long single word ("SUPERCALIFRAGILISTIC") or a wide one at big size: it shrinks to the frame width, never cut off. (Task 1)
2. No word times from the voice (`word_t` missing or the wrong length): words are spread by length, in order, inside the line. (Task 1)
3. A line split over several shots with a close-up in the middle: the text block doesn't jump; it stays low for that whole block. (Task 1)
4. Lines with almost no pause between them, a one-line video, or a silent shot: no transition over speech, no crash. (Task 3)
5. Text holding ASS characters (`{`, `}`, `\`), emoji, or only a dash: drawn safely or skipped. (Task 2)

---

### Task 1: Measure text and plan the sentence

**Files:**
- Modify: `pipeline/fonts.py`
- Create: `pipeline/sentence_text.py`
- Test: `tests/test_sentence_text.py`

**Interfaces:**
- Produces, in `fonts.py`: `text_width(text: str, family: str, size: float) -> float` - width in the ASS file's pixels of `text` at ASS font size `size`. Falls back to `0.68 * size * len(text)` when the family or a table isn't found. Cached per family.
- Produces, in `sentence_text.py`:
  - `STYLE = "build"`, `is_on(cap: dict) -> bool`
  - `roles(words: list[str], small: set[str], turn: bool = False, allow_big: bool = True) -> list[str]` - one of `"small" | "plain" | "key" | "big" | "stamp"` per word
  - `plan(shots, timing, res, font, small, lead_default, low_cams, low_shots=()) -> list[dict]` - one dict per word:
    `{"text", "t", "end", "x", "y", "size", "role", "color", "line", "block", "low"}`; `t` = seconds it's said, `end` = seconds its block leaves, `x, y` = its left edge and baseline-box top (ASS `\an7`) in render pixels, `color` = `"#rrggbb"`, `line` = script line number, `block` = running block number

**Rules the numbers come from (constants at the top of the module):**
- `WORD = 0.052`, `BIG = 0.115` (share of the frame height), `LEADING = 1.12`, `STEP = 0.025` (each text line starts this share of the width further right), `LEFT = 0.06`, `RIGHT = 0.95`, `TOP = 0.075`, `LOW_TOP = 0.60`, `MAX_LINES = 4` (the big word's line included)
- `GREY = "#b9b4c6"` small, `WHITE = "#ffffff"` plain, `COLORS = ["#ff8ab4", "#ffd05a", "#36d6c3", "#8fb8ff"]` for key and big words in turn through the video, `RED = "#ff2e3a"` for `RED_WORDS` = no, not, never, wrong, killed, dead, fake, false, lie, lies, and for a stamp
- `POWER` words that win the big spot = `RED_WORDS` plus nothing, half, zero, twist, opposite; any word with a digit also wins
- Big word: the last `POWER`/digit word of the line; else the last word of 4+ letters not in `small`, when it is one of the line's last three words. None for lines under 4 words, none when `allow_big` is False. `plan` passes `allow_big=False` for a line under 6 words right after a line that had one - except the turn line, which always keeps its stamp.
- Key words: up to 3 per line besides the big one: digits first, then the longest words of 4+ letters not in `small`; never two next to each other.
- `turn=True` turns `"big"` into `"stamp"`. `plan` finds the turn line itself: the first line from 35 % in, never the last, with the same test as `run_episode.turn_line` - move `TURN_RX` and `turn_line` into `sentence_text.py` and import both back in `run_episode.py` (other code and tests use them from there).
- A script line = consecutive shots sharing a `beat_group` (no group = its own line), like `run_episode.speech_spans`. Word times: shot start + `lead` + `word_t[k]`, else spread by `len(word) + 2` over `talk`.
- The big word always sits alone on its own text line at its own size; words after it go on the next one.
- A new block starts when the next word needs a fifth text line; prefer to break after a word ending in `, . ! ? ; :`. A block ends when the next block's first word is said; the line's last block ends at the end of the line's last shot.
- `low` is decided per block: True when any shot shown during it has a camera in `low_cams` or its index in `low_shots`. Low blocks start at `LOW_TOP`.
- Words are displayed without commas and dashes (the caller passes shots whose `line` is already cleaned word by word is NOT assumed: `plan` takes `clean=` as an optional callable applied per word, default identity); an empty cleaned word is skipped but keeps its time slot.

So the final signature is `plan(shots, timing, res, font, small, lead_default, low_cams, low_shots=(), clean=lambda w: w)`.

- [ ] **Step 1: Write the failing tests** in `tests/test_sentence_text.py`

```python
SMALL = {"the", "a", "is", "of", "your", "that's", "only", "for", "and"}
RES = [216, 384]

def shots_of(*lines, camera="medium", talk=2.0):
    """One shot per line, 2.5 s each at 24 fps."""
    s = [{"line": ln, "talk": talk, "lead": 0.15, "camera": camera} for ln in lines]
    t = {"fps": 24, "total_frames": 60 * len(s), "shots": [{"f0": 1 + 60 * i, "n": 60} for i in range(len(s))]}
    return s, t

def plan(*lines, **kw):
    s, t = shots_of(*lines, **kw)
    return ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ("closeup",))

class Width(unittest.TestCase):
    def test_wider_text_is_wider(self):
        self.assertGreater(fonts.text_width("WWWW", "Arial Black", 20), fonts.text_width("iiii", "Arial Black", 20) * 2)
    def test_scales_with_size(self):
        a, b = (fonts.text_width("Hello", "Arial Black", s) for s in (10, 20))
        self.assertAlmostEqual(b, 2 * a, places=3)
    def test_unknown_font_falls_back(self):
        self.assertAlmostEqual(fonts.text_width("abcd", "No Such Font", 10), 0.68 * 10 * 4)

class Roles(unittest.TestCase):
    def test_power_word_wins(self):
        self.assertEqual(ST.roles("That's only half true".split(), SMALL)[2], "big")
    def test_number_wins(self):
        self.assertEqual(ST.roles("Only 46 percent kissed romantically".split(), SMALL)[1], "big")
    def test_last_strong_word(self):
        self.assertEqual(ST.roles("Your nose picks your perfect match".split(), SMALL)[-1], "big")
    def test_short_line_has_none(self):
        self.assertNotIn("big", ST.roles("Smell still matters".split(), SMALL))
    def test_turn_is_a_stamp(self):
        self.assertIn("stamp", ST.roles("But here comes the twist".split(), SMALL, turn=True))
    def test_small_words(self):
        self.assertEqual(ST.roles("the nose of a catgirl smells trouble".split(), SMALL)[0], "small")

class Plan(unittest.TestCase):
    def test_words_in_order_inside_the_line(self):
        w = plan("Your nose picks your perfect match", "Men wore the same shirt for two nights")
        self.assertEqual([x["t"] for x in w], sorted(x["t"] for x in w))
        self.assertTrue(all(x["t"] < x["end"] for x in w))
    def test_everything_fits_the_frame(self):
        w = plan("Supercalifragilisticexpialidocious nonsense happens because nobody measured SUPERCALIFRAGILISTIC")
        for x in w:
            self.assertLessEqual(x["x"] + fonts.text_width(x["text"], "Arial Black", x["size"]), 216 * 0.95 + 1, x)
    def test_long_line_makes_blocks_of_four_lines(self):
        w = plan("Security researchers gave several agents two whole hours to break into a fake cloud "
                 "setup they built to be hacked by everyone", talk=8.0)
        blocks = {}
        for x in w:
            blocks.setdefault(x["block"], set()).add(x["y"])
        self.assertGreater(len(blocks), 1)
        self.assertTrue(all(len(ys) <= 4 for ys in blocks.values()))
    def test_close_shot_in_the_middle_keeps_one_place(self):
        s, t = shots_of("Your nose picks", "your perfect", "match today")
        for x, cam in zip(s, ("medium", "closeup", "medium")):
            x.update(beat_group=1, camera=cam)
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ("closeup",))
        self.assertEqual({x["low"] for x in w if x["block"] == w[0]["block"]}, {True})
    def test_word_times_from_the_voice(self):
        s, t = shots_of("Your nose picks your match")
        s[0]["word_t"] = [0.0, 0.3, 0.9, 1.2, 1.5]
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertAlmostEqual(w[2]["t"], 0.15 + 0.9, places=3)
        s[0]["word_t"] = [0.0, 0.3]                      # the wrong number: spread by length
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertEqual(len(w), 5)
        self.assertLess(w[-1]["t"], 0.15 + 2.0)
    def test_no_big_word_twice_in_a_row_on_short_lines(self):
        w = plan("Nobody expected this strange result today", "That is completely wrong again")
        self.assertEqual({x["line"] for x in w if x["role"] in ("big", "stamp")}, {0})
    def test_silent_shots_and_nothing(self):
        self.assertEqual(plan("", ""), [])
        s, t = shots_of("\u2014 hello there everybody listening")
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, (), clean=lambda x: x.replace("\u2014", ""))
        self.assertEqual(w[0]["text"], "hello")
```

- [ ] **Step 2: Run** `python -m unittest tests.test_sentence_text` - expected: fails, no module `sentence_text`.
- [ ] **Step 3: Implement `fonts.text_width`.** Read `head.unitsPerEm`, `hhea.numberOfHMetrics`, `hmtx`, `cmap` format 4 and `OS/2` usWinAscent / usWinDescent from the family's regular file. libass sizes a font by its Windows height, so width = `size * sum(advances) / (usWinAscent + usWinDescent)`. A missing character counts as the average advance of the text's other characters.
- [ ] **Step 4: Implement `sentence_text.py`** up to `plan`, and move `TURN_RX` there.
- [ ] **Step 5: Run** `python -m unittest tests.test_sentence_text` - expected: OK. Then `python -m unittest discover tests` - expected: OK.
- [ ] **Step 6: Commit** `git add pipeline/fonts.py pipeline/sentence_text.py pipeline/run_episode.py tests/test_sentence_text.py` - message "🔤 Sentence text: measure the words and plan where each one goes".

---

### Task 2: Draw it, and use it in the captions

**Files:**
- Modify: `pipeline/sentence_text.py`, `pipeline/run_episode.py` (`CAPTION_STYLES`, `write_captions`, `hud_shots`)
- Test: `tests/test_sentence_text.py`

**Interfaces:**
- Consumes: `plan(...)`, `is_on(cap)` from Task 1.
- Produces:
  - `styles(font) -> list[str]` - one ASS style line named `Build` (`\an7`, outline 1, shadow 0, dark `#101018` outline)
  - `ass_lines(words, res, font, seed=0) -> list[str]` - Dialogue lines, layers 20-29
  - `HUD_OK = {"label", "card", "dialog", "hp", "gauge", "arrow", "status"}` - the overlays that may stay beside this text

**What each role draws:**
- Every word: appears at `t`, leaves at `end`, coming into focus (`\blur3`, alpha to 0, over 0.14 s) at its `\pos`.
- `big`: scales 60 % -> 112 % -> 100 % in 0.24 s; for its first 0.18 s two copies behind it, red shifted left and cyan shifted right by 2 px then 1 px; eight 2-px squares in its colour fly outward from its middle and fade within 0.5 s (positions from `random.Random(seed + word number)`, so a re-render is identical).
- `stamp`: red, tilted `\frz4`, in a red rectangle outline (a `\p1` drawing) with a small gap, scaling 160 % -> 100 % in 0.12 s, no colour copies.
- All text goes through the same escaping as `run_episode.ass_text` (`\` removed, braces to parentheses).

**In `write_captions`, only when `is_on(cap)`:**
- `styles(...)` joins the style block; `ass_lines(plan(...))` replaces the per-shot caption loop. `small` = `FILLER`, `low_cams` = `CLOSE_CAPTION_CAMS`, `low_shots` = shots with a phone screen (`on_screen`) or inside `desk_spans`, `clean` = `cap_word` honouring `clean_punct`.
- The last words leave when the end card starts (`total - end_seconds` when there is `end_text`): clip every word's `end` to it and drop words that would start after it.
- No title card (`title_end` stays 0).
- `hud_shots` keeps only `HUD_OK` kinds, and no sound stickers.
- `CAPTION_STYLES["build"] = {"uppercase": False}`.

- [ ] **Step 1: Write the failing tests** (append; `ass(style, shots, timing)` writes a file like `tests/test_caption_styles.py` does, with `{"title": "My title"}`)

```python
class Draw(unittest.TestCase):
    def test_other_styles_unchanged(self):
        for style in ("phrase", "pixel", "boxed"):
            t = ass(style)
            self.assertNotIn("Style: Build", t)
            self.assertIn(",Title,", t)
    def test_build_replaces_captions_and_title(self):
        t = ass("build")
        self.assertIn("Style: Build", t)
        self.assertNotIn(",Title,,", t)
        self.assertFalse([ln for ln in t.splitlines() if ln.startswith("Dialogue:") and ",Caption," in ln])
    def test_same_video_same_text(self):
        self.assertEqual(ass("build"), ass("build"))
    def test_ass_characters_are_safe(self):
        s, t = shots_of(r"She wrote {\b1} backwards \N everywhere today")
        for ln in ST.ass_lines(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ()), RES, "Arial Black"):
            self.assertNotIn(r"\b1", ln)
    def test_the_stamp_has_a_box(self):
        s, t = shots_of("Everybody believed this story completely", "Nobody checked the old story again",
                        "But here comes the twist", "So now you know everything")
        lines = ST.ass_lines(ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ()), RES, "Arial Black")
        self.assertTrue(any(r"\p1" in ln and r"\frz4" in ln for ln in lines))
    def test_headers_make_room(self):
        t = ass("build", hud=[{"kind": "header", "text": "STEP 2", "sub": ""}])
        self.assertNotIn("STEP 2", t)
```

- [ ] **Step 2: Run** `python -m unittest tests.test_sentence_text` - expected: the new class fails.
- [ ] **Step 3: Implement** `styles`, `ass_lines` and the `write_captions` branch.
- [ ] **Step 4: Run** the file, then `python -m unittest discover tests` - expected: OK.
- [ ] **Step 5: Look at it.** With a scratch script outside the repo, burn `write_captions` output onto 216 x 384 stills taken from `build/zz_test_post_office_v4/frames` (medium, close-up and wide), upscale with `flags=neighbor` to 540 wide, and read the pictures. Text must be readable, inside the frame and off her face. Adjust only the constants of Task 1. Report the picture paths.
- [ ] **Step 6: Commit** "🔤 Sentence text drawn: words come into focus, the big word slams in, the twist is stamped".

---

### Task 3: Transitions and sparkle

**Files:**
- Create: `pipeline/transitions.py`
- Modify: `pipeline/sentence_text.py` (sparkles), `pipeline/run_episode.py` (filter chain, sound list), `pipeline/settings.py` (`sfx.sparkle`)
- Test: `tests/test_transitions.py`

**Interfaces:**
- Consumes: `plan(...)` words from Task 1.
- Produces:
  - `transitions.cuts(shots, tshots, fps, lead_default, first_set="") -> list[dict]` - `{"t", "a", "b", "kind"}` for each cut where a new script line starts; `t` = the cut, `a`/`b` = when the effect starts and ends, `kind` = `"blocks"` when the set changes there, else `"smear"`
  - `transitions.smear_filters(cuts, fps) -> list[str]` - ffmpeg filters for the smear cuts, `[]` for none
  - `transitions.block_lines(cuts, res, fps, seed=0) -> list[str]` - ASS Dialogue lines (style `Build`, layer 60) for the block cuts
  - `sentence_text.sparkles(words, mode="all", taken=()) -> list[tuple[float, float]]` - `(seconds, volume)`

**Rules:**
- `REACH = 0.15`: `a = max(t - REACH, end of the speech before)`, `b = min(t + REACH, start of the speech after)`. Speech = `lead` .. `lead + talk`. A cut with `b - a < 0.08` gets no effect. Never on the first shot, never inside a beat group.
- Smear: horizontal-only blur (`gblur` with `sigmaV=0`) at sigma 3, 8, 16 rising to the cut and falling after it, plus black boxes at 0.2, 0.5, 0.8, each `enable`d for its own slice of `a..t` and `t..b`. It goes into the chain at render resolution, right after `subtitles=captions.ass`, so the text smears too and stays chunky.
- Blocks: a 12-column grid of squares in black, `#e3201b` and `#f2ede2`, filling from the top over `a..t` and clearing from the top over `t..b`; the frame is fully covered at `t`.
- With `build` on, `line_flash` and the `wipe` blobs are skipped. They are unchanged for other styles.
- Sparkles: big and stamp words volume 0.5, key words 0.18 (mode `"all"`); mode `"big"` only the first; `"off"` none. Nothing within 1.2 s of another sparkle, a big word wins over a key word; nothing within 0.35 s of a time in `taken` (the other sound effects).
- `run_episode` adds them after `sfx_events(...)` with the built-in `sparkle` slot, only for `build`; times `sfx.volume / 0.55`.
- The words come from the same call for the captions and the sparkles (one small helper in `run_episode.py`), with the same shots (the bleeped copy when bleeping is on).
- Settings default `"sparkle": "all"` inside `sfx`.

- [ ] **Step 1: Write the failing tests** in `tests/test_transitions.py`

```python
def video(*shots):
    """(line, seconds, lead, talk, group, set) -> shots, tshots at 24 fps."""
    out, ts, f = [], [], 1
    for line, sec, lead, talk, group, sid in shots:
        out.append({"line": line, "lead": lead, "talk": talk, "beat_group": group, "set": sid})
        ts.append({"f0": f, "n": round(sec * 24)})
        f += round(sec * 24)
    return out, ts

class Cuts(unittest.TestCase):
    def test_only_between_lines(self):
        s, t = video(("a", 2, .15, 1.6, 0, "x"), ("b", 2, 0, 1.6, 0, "x"), ("c", 2, .15, 1.6, 1, "x"))
        c = TR.cuts(s, t, 24, 0.15)
        self.assertEqual([round(x["t"], 3) for x in c], [4.0])
        self.assertEqual(c[0]["kind"], "smear")
    def test_a_new_place_is_blocks(self):
        s, t = video(("a", 2, .15, 1.6, 0, "x"), ("b", 2, .15, 1.6, 1, "y"))
        self.assertEqual(TR.cuts(s, t, 24, 0.15)[0]["kind"], "blocks")
    def test_never_over_speech(self):
        s, t = video(("a", 2, .15, 1.80, 0, "x"), ("b", 2, .10, 1.6, 1, "x"))
        c = TR.cuts(s, t, 24, 0.15)[0]
        self.assertGreaterEqual(c["a"], 1.95 - 1e-6)
        self.assertLessEqual(c["b"], 2.10 + 1e-6)
    def test_no_pause_no_effect(self):
        s, t = video(("a", 2, .15, 1.85, 0, "x"), ("b", 2, .02, 1.6, 1, "x"))
        self.assertEqual(TR.cuts(s, t, 24, 0.15), [])
    def test_one_line_and_silent_shots(self):
        s, t = video(("a", 2, .15, 1.6, None, "x"))
        self.assertEqual(TR.cuts(s, t, 24, 0.15), [])
        s, t = video(("", 1, 0, 0, None, "x"), ("b", 2, .15, 1.6, None, "x"))
        self.assertEqual(len(TR.cuts(s, t, 24, 0.15)), 1)

class Effects(unittest.TestCase):
    CUT = {"t": 2.0, "a": 1.85, "b": 2.15}
    def test_smear_is_horizontal_and_bounded(self):
        f = TR.smear_filters([dict(self.CUT, kind="smear")], 24)
        self.assertTrue(any(x.startswith("gblur") and "sigmaV=0" in x for x in f))
        self.assertTrue(all("enable=" in x for x in f))
        self.assertEqual(TR.smear_filters([dict(self.CUT, kind="blocks")], 24), [])
    def test_ffmpeg_accepts_it(self):
        f = TR.smear_filters([dict(self.CUT, kind="smear")], 24)
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=216x384:r=24:d=3", "-vf", ",".join(f),
                            "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr.strip()), (0, ""))
    def test_blocks_stay_in_their_time(self):
        ls = TR.block_lines([dict(self.CUT, kind="blocks")], [216, 384], 24)
        self.assertTrue(ls)
        self.assertEqual(ls, TR.block_lines([dict(self.CUT, kind="blocks")], [216, 384], 24))
        self.assertEqual(TR.block_lines([dict(self.CUT, kind="smear")], [216, 384], 24), [])

class Sparkle(unittest.TestCase):
    W = [{"t": 1.0, "role": "key"}, {"t": 1.5, "role": "big"}, {"t": 4.0, "role": "key"}, {"t": 4.2, "role": "small"}]
    def test_big_beats_key_and_gap(self):
        self.assertEqual(ST.sparkles(self.W), [(1.5, 0.5), (4.0, 0.18)])
    def test_modes(self):
        self.assertEqual(ST.sparkles(self.W, "big"), [(1.5, 0.5)])
        self.assertEqual(ST.sparkles(self.W, "off"), [])
    def test_not_on_another_sound(self):
        self.assertEqual(ST.sparkles(self.W, taken=[1.4]), [(1.0, 0.18), (4.0, 0.18)])
```

- [ ] **Step 2: Run** `python -m unittest tests.test_transitions` - expected: fails, no module `transitions`.
- [ ] **Step 3: Implement** `transitions.py` and `sparkles`, wire both into `run_episode.py`, add the setting.
- [ ] **Step 4: Run** the file, then `python -m unittest discover tests` - expected: OK.
- [ ] **Step 5: See it in a real encode.** Copy `episodes/zz_test_post_office_v4.json` to a scratch episode of a new name with `"captions": {"style": "build"}`, copy `build/zz_test_post_office_v4/frames` and `timing.json` to that name's build folder, and run `python pipeline/run_episode.py <copy> --no-render`. Extract 12 frames a second around two cuts and read them; confirm the sparkle lines in the log and that the original output file is untouched. Report the paths.
- [ ] **Step 6: Commit** "✨ A silent transition after every sentence, sparkle on the coloured words".

---

### Task 4: Status tags, the editor switch, settings and notes

**Files:**
- Modify: `pipeline/overlays.py`, `pipeline/run_episode.py` (`HUD_KINDS`), `pipeline/settings.py` (`hud_kinds`), `pipeline/llm_lines.py` (`KEYED`), `web/js/videos.js`, `web/js/settings.js`, `README.md`, `CLAUDE.md`
- Test: `tests/test_status_tags.py`

**Interfaces:**
- Consumes: `captions.style == "build"`, `sfx.sparkle`.
- Produces: overlay kind `status`: `[status: NIGHT 1 ok / NIGHT 2 ok]`, `[status: KISS 77 / 168]` -> `{"kind": "status", "parts": [str, ...]}`

**Rules:**
- A `/` or `|` splits parts, except a `/` with a digit on both sides (spaces allowed): `KISS 77 / 168` is one part. Up to 3 parts of 24 characters, upper case. A trailing `ok`, `✓` or `done` becomes a drawn green tick (`\p1` drawing, not a font character).
- Drawn as a small dark rounded box with the `Hud` text in `#36d6c3`, left edge 0.06 W, at 0.46 H; parts appear one after another, spread evenly over the shot's line; it leaves when the shot ends. A part `NAME a / b` counts from 0 to a in 0.8 s.
- Settings -> On-screen extras and the editor's extras list get "🏷 Status tags" (default on).
- Editor, Text panel, above the extras: a tick "Big sentence text - whole sentences that build up word by word, a big last word, a transition after every sentence". Ticking sets `ep.captions.style = "build"` (remembering the old style for the session); unticking puts the old style back. `"build"` also joins the style list in `videos.js` (not the one in Settings: it is per video for now).
- Settings -> Sound & timing, under the story cues: `sfx.sparkle`, select `all` "All coloured words (default)", `big` "Only the big word", `off` "Off"; help: "Only in videos with Big sentence text."
- README: one short section for the user. CLAUDE.md: a dated section naming the two new modules, the one switch, what gives way, and "NOT yet rendered in production"; add both modules to the file map.

- [ ] **Step 1: Write the failing tests** in `tests/test_status_tags.py`

```python
class Status(unittest.TestCase):
    def items(self, s):
        return OV.parse(s)[0]
    def test_parts(self):
        self.assertEqual(self.items("status: night 1 ok / night 2 ok"),
                         [{"kind": "status", "parts": ["NIGHT 1 OK", "NIGHT 2 OK"]}])
    def test_a_fraction_is_one_part(self):
        self.assertEqual(self.items("status: kiss 77 / 168")[0]["parts"], ["KISS 77 / 168"])
    def test_the_rest_of_the_bracket_survives(self):
        items, rest = OV.parse("status: small study, happy")
        self.assertIn("happy", rest)
        self.assertEqual(items[0]["parts"], ["SMALL STUDY"])
    def test_drawn_inside_its_shot(self):
        shots = [{"line": "x", "talk": 1.5, "hud": self.items("status: night 1 ok / night 2 ok")}]
        tm = {"fps": 24, "shots": [{"f0": 1, "n": 48}]}
        ls = OV.events(shots, tm, [216, 384], 2.0, 2.0)
        self.assertTrue(any("NIGHT 1" in ln for ln in ls) and any("NIGHT 2" in ln for ln in ls))
        self.assertFalse(any("OK" in ln for ln in ls))
    def test_the_writers_cleanup_keeps_it(self):
        import llm_lines
        self.assertIn("status", llm_lines.KEYED)
    def test_it_stays_beside_the_sentence_text(self):
        import sentence_text
        self.assertIn("status", sentence_text.HUD_OK)
```

- [ ] **Step 2: Run** `python -m unittest tests.test_status_tags` - expected: fails.
- [ ] **Step 3: Implement** the overlay, the two lists, the editor tick, the setting and the notes.
- [ ] **Step 4: Run** the file, then `python -m unittest discover tests` - expected: OK. Run `node --check` on the two changed JS files if node is available.
- [ ] **Step 5: Check in the browser** with the `studio-dev` preview server: open an episode, tick the switch, save, reload: it is still ticked; untick: the old style is back; no console errors. Do not render from there.
- [ ] **Step 6: Commit** "🏷 Status tags, and one tick per video for Big sentence text".
