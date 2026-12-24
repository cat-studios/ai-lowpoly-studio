# Pictures on cue (part 2) Implementation Plan

**Status:** Built, and tested in production 2026-12-17 (pictures, board, stage). Not built: a script bracket for pictures (left for later on purpose). Screens came with part 5. Kept as a record: the code wins, old paths and boxes below aren't updated.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a sentence can show one checked picture, number, bars or words exactly on its word: floating by her, on a board, or on the screen behind her.

**Architecture:** one new pure-Python module (`pipeline/visuals.py`) chooses, checks, draws, caches and times; it writes plain numbers into the resolved episode. One new Blender module (`pipeline/blender_visuals.py`) only reads those and builds each visual as a small group of parts, the same group wherever it hangs. The editor gets one panel per clip and one small API area.

**Tech Stack:** Python 3.15 stdlib, Blender 5.3, ComfyUI (Z-Image Turbo), Ollama, ffmpeg, vanilla JS.

**Spec:** `docs/superpowers/specs/2026-12-15-one-method-design.md`, "Part 2: Pictures on cue" (and parts 4-5 for what comes later).

## Global Constraints

- The N64 / VHS look stays. Old videos without a picture render as before; every other caption style stays byte for byte the same.
- Words and numbers are always drawn by our code, never by an AI picture.
- No stock photos. AI-drawn only. They look drawn, never like a photo of a real event or person. No brands, no famous characters.
- No unchecked AI picture is ever shown. Picture model off = no new AI picture. A failed picture is drawn once more, then words or nothing.
- Never stretched: drawn in the shape of its place, then cropped.
- At most 8 pictures a video. A picture, a card and a big word never share a sentence.
- A picture never covers a face.
- A video still renders with ComfyUI, Ollama and the internet off.
- Stdlib only on the system Python. No new dependencies. No new outside assets.
- Files on disk are the user's: nothing is hard-deleted. `assets/visuals/` is gitignored.
- No video renders or long encodes in dev. Single still frames at 540x960 are fine. Never touch `C:\Users\kat5\ai-lowpoly-studio` or port 8765.
- CLAUDE.md stays under 50,000 characters.

## Decisions (where the spec and the code disagree)

1. **Everything is drawn in the 3D scene**, also the floating ones: only that gives "behind her", and one mechanism serves all places. Cost: changing a picture re-renders the frames. So `visual` is NOT in `SHOT_SKIP`.
2. **No switch.** A video has pictures when its shots have `visual`. The editor button "Choose pictures" fills them in. Auto-made videos get none until part 4.
3. **No script bracket** for now. "Direct again" keeps a picture when its line's text is unchanged.
4. **`wall_pictures.check` is the model for the check**, not `make_set.judge_picture`: it can tell "failed" from "nobody looked".
5. **Surfaces now**, by the kinds in a recipe's `props` (never `surround`): `base_board_*` (chalk, only in a classroom: made shops use it as a menu board), `base_whiteboard_*` and `st_whiteboard_stand*` (marker), `st_projector_screen*` and the new `st_stage_screen*` (screen). TVs, `big_screen` and monitors wait for part 5.
6. **Theatre Stage is a new ready place** (`r_theatre_stage`) beside the cinema, colours fixed: variants turned the cinema's red curtains blue.
7. **Blender never imports `visuals.py`.** Everything it decides is written into `resolved.json`, which the picture key hashes.

## Review Focus

1. The cue word is in a later beat than the one holding the field, occurs twice, or the line is translated: the picture still appears at that word's moment and lasts to the sentence's end.
2. The word is the sentence's last: the picture is still on screen at least 1.2 s.
3. ComfyUI or the picture model goes off half way: the render goes on with words or nothing, and says which in the log.
4. An open editor, undo, split, merge or "Direct again": no picture doubled, lost without reason, or attached to another sentence.
5. Guests, POV, cutaways, falls and walks: no picture over a guest's face, none left hanging over a cutaway.

## Data

```
shot["visual"] = {                 # on the FIRST beat of a line (its beat_group)
  "kind":    "icon" | "picture" | "words" | "bars" | "number",
  "subject": "a white pill",       # icon / picture: what is drawn
  "word":    "pill",               # appears when she says it
  "where":   "auto" | "float" | "surface",
  "side":    "left" | "right",     # optional, float only; missing = the side with more room
  "text":    "THE END",            # words
  "value":   46, "unit": "%", "count": true,          # number; count = runs up to it
  "bars":    [{"label": "men", "value": 46}, {"label": "women", "value": 44}],
  "cross":   true,                 # a red X over it
  "file":    "assets/visuals/ab12.png"                # drawn or uploaded; missing = made at render
}
```
Written into the resolved episode only, on EVERY shot where it is visible:
`shot["visual_on"] = {**visual, "place": "float"|"surface", "t0": s, "t1": s, "pop": bool}` (seconds from that shot's start;
`pop` only on the first shot). For a surface also `"surface": {pos, rot, w, h, style, hide}` in that shot's place.

---

### Task 1: Choosing and timing

**Files:** Create `pipeline/visuals.py`, `tests/test_visuals.py`.

**Interfaces — produces:**
- `lines(shots) -> list[tuple[int, int, str]]`: (first shot, end shot, whole line) per sentence, by `beat_group`.
- `spoken_numbers(text) -> set[float]`: digits, decimals, thousands commas, percent, and number words up to millions.
- `clean(visual, line) -> dict | None`: the rules below; None = not usable.
- `choose(shots, title="", ollama=None, log=print) -> dict[int, dict]`: first-shot index -> visual. Never raises; AI off = `{}`.
- `set_times(shots) -> None`: writes `visual_on`.
- Constants `MAX_PICTURES = 8`, `MIN_SHOWN = 1.2`, `KINDS`.

**Rules of `clean`:** `word` must be a whole word of the line (case and punctuation ignored; plural = singular). `value` and every bar value must be in `spoken_numbers(line)`. Bars without numbers may carry `relation` `"more" | "less" | "equal"` instead, which becomes heights 1 : 0.6, 0.6 : 1, 1 : 0.95 and prints no figures. Bar labels and `text` use only words of the line, `text` at most 3. `subject` is refused by `propwords.FRANCHISE`, `ideas.name_problem`, `llm_lines.is_hate` / `is_explicit`, or when it uses a word that is capitalised mid-sentence in the line; the model is told to write subjects in lower case. `FRANCHISE` is a set: check word by word. Do NOT use `is_junk`, `not_a_thing` or `_is_body`: they refuse a nose, a heart and rain.

**`choose`:** one `llm.chat_json` call with numbered lines, through `llm.py` only. Nothing is the default answer and the prompt says so. No real example object in the prompt (small models copy it). Then in code: drop lines that have a cutaway, `show`, `hold`, `phone`, `texts` or any `hud`; the first line only with Big sentence text on (the title sits there otherwise); at most `MAX_PICTURES`; never three sentences in a row.

**`set_times`:** the moment = the word's `word_t` in the beat holding it (through `sentence_text.word_times`), else `overlays`-style word-length weights. Translated lines: the word's position in `line_src`, at the same share of `line`. It stays to the end of the line's last shot. Less than `MIN_SHOWN` left = it starts earlier, not before the line. Nothing on shots with `cutaway`.

- [ ] **Step 1: failing tests** in `tests/test_visuals.py`, with these assertions at least:

```python
def test_numbers():
    assert spoken_numbers("About forty-six percent of 4,003 people, 1.5 times") == {46, 4003, 1.5}
    assert spoken_numbers("two hundred and five") == {205}
def test_clean():
    line = "Forty six percent of men have a bigger nose."
    assert clean({"kind": "number", "value": 46, "unit": "%", "word": "percent"}, line)
    assert clean({"kind": "number", "value": 64, "word": "percent"}, line) is None
    assert clean({"kind": "icon", "subject": "a nose", "word": "nose"}, line)
    assert clean({"kind": "icon", "subject": "a nose", "word": "ear"}, line) is None
    assert clean({"kind": "picture", "subject": "Pikachu", "word": "nose"}, line) is None
def test_times_word_in_a_later_beat():       # first beat holds the field, the word is in beat 2
    assert "visual_on" not in shots[0] and shots[1]["visual_on"]["pop"] is True
    assert shots[2]["visual_on"]["pop"] is False and shots[2]["visual_on"]["t0"] == 0
def test_last_word_still_shows_long_enough():    # total shown >= 1.2, never before the line
def test_translated_line_uses_line_src():
def test_word_said_twice_uses_the_first():
def test_choose_survives_garbage():          # chat_json patched: list, strings, None, missing keys, OSError
def test_choose_limits():                    # 12 offered -> at most 8, never 3 sentences in a row, none on a cutaway line
```

- [ ] **Step 2:** run `python -m unittest tests.test_visuals`: fails (no module). **Step 3:** build it. **Step 4:** passes, then the whole suite. **Step 5:** commit.

### Task 2: Drawing, checking, keeping

**Files:** Modify `pipeline/visuals.py`, `pipeline/comfy.py` (split the cutting out of `object_sprite`), `.gitignore` (`assets/visuals/*`); create `assets/visuals/.gitkeep`; test `tests/test_visuals_draw.py`.

**Interfaces — produces:**
- `comfy.cut(src, out_png, max_px) -> dict | None`, used by `object_sprite` too (same result as before).
- `draw(visual, line, shape, style, log=print) -> str | None`: project-relative path of a checked picture. `shape` = (width, height) of the place in metres; `style` = `"float" | "screen" | "marker" | "chalk"`.
- `prepare(ep, log=print) -> None`: gives every `visual` of kind icon / picture its `file`, or turns it into words / removes it.
- CLI `python pipeline/visuals.py draw <json file>`: prints `PROGRESS` lines and `VISUAL=<json>`.

**How:**
1. Look in `assets/visuals/index.json` first (key = normalised subject + style + rounded shape). Written with `settings.write_json`; re-read just before writing so two processes don't drop each other's entries.
2. `comfy.txt2img` at the place's ratio, sides a multiple of 64, about one megapixel or less; `mode` "off" respected. Icon = plain background, cut out, at most 256 px. No voice-venv or no clean cut: the icon becomes a `picture`.
3. The check: the two questions of the spec asked apart. Blind first, as `wall_pictures.check` does it (what does it show, extra limbs, melted, writing); then text model: same thing as the subject? Then one question with the picture at 128 px: readable small, right for this sentence, in the look of the video, nothing in it that belongs somewhere else? A failing check gives the reason, and the second drawing asks for the opposite (`wall_pictures.FIXES` pattern).
4. `OSError` from the picture model = nobody looked = not used.
5. Refused twice: noted in the index so renders don't try again; only the editor's Change does.
6. One render: stop drawing after 600 s or when ComfyUI fails twice in a row. Preview (`STUDIO_PREVIEW`), `--no-render`, `--redo-shots` and `--no-keyword`: only pictures that already exist.
7. Not drawn: kind `words` with the line's cue word in capitals, if it has 4 letters or more; else removed. One log line says why.

- [ ] **Step 1: failing tests** (ComfyUI and Ollama patched): checked and kept; second call draws nothing; blind answer differs -> redrawn once -> refused and remembered; picture model off -> None and NOT remembered; ComfyUI off -> words; preview draws nothing; asked size has the place's ratio within 5 % and is a multiple of 64; two writers keep both entries; `object_sprite` still returns the same dict.
- [ ] **Steps 2-4:** fail, build, whole suite passes. **Step 5:** one real drawing each for icon, picture, marker and chalk if ComfyUI on :8666 answers; look at them, put them in the report, say so if it was off. **Step 6:** commit.

### Task 3: Into the render (no Blender yet)

**Files:** Create `pipeline/blender_visuals.py` (only `float_box`); modify `pipeline/visuals.py`, `pipeline/run_episode.py`, `pipeline/sentence_text.py`, `pipeline/review.py`; test `tests/test_visuals_render.py`.

**Interfaces — consumes:** Tasks 1-2. **Produces:**
- `blender_visuals.float_box(faces, aspect, smallest, side=None) -> (left, top, right, bottom) | None`, shares of the frame. A pure function only Blender calls: it lives in `pipeline/blender_visuals.py`, above any `bpy` use, with `bpy` imported inside the functions that need it, so tests can import it.
- What Task 4 writes and this task reads: `timing["shots"][k]["visual"] = {"shown": 0..1, "boxes": [[frame_in_shot, left, top, right, bottom], ...]}`.

**How:**
1. In `run_episode.main`, after the voices and before `resolved.json`: `prepare`, then `set_times`.
2. Writing a found `file` back: only `file`, re-read the episode first, match a `visual` without a file by kind, subject and word, **never by index** (a home bookend shifts all shots). Words and removals are not written back. Nothing is written back with `--preview`, `--no-keyword`, `--no-render`, `--redo-shots`.
3. `float_box`: beside or above the heads, top half, the side with more room unless `side` says. Touches no face in any measured frame. Smaller until it fits; `smallest` = 0.22 of the width for icon and picture, 0.40 for words, number and bars. Doesn't fit = None.
4. `text_boxes` adds the visual's `boxes`, with the same fisheye bend as the others. A sentence with `visual_on` on any of its shots has `allow_big` False, also on the twist (no stamp).
5. The two places that merge `timing.json` of several scenes copy `visual` too.
6. Storyboard: a shot whose picture pops in later than the frame it takes now uses a frame after `t0` + 0.25 s.
7. `review.visual_issues`: shown less than half of its time = a warning on that clip, no automatic redo.

- [ ] **Step 1: failing tests:** `float_box` (one face, a guest, no room, forced side, keeps the ratio); write-back with a bookend lands on the right shot, and an edit made meanwhile is kept; no big word and no stamp on a picture's line; text keeps off the box; storyboard frame; review warning; an episode without `visual` gives the same `resolved.json`, captions and key inputs as before.
- [ ] **Steps 2-4:** fail, build, whole suite passes. **Step 5:** commit.

### Task 4: Floating by her

**Files:** Modify `pipeline/blender_visuals.py`, `pipeline/blender_build.py`, `pipeline/blender_faces.py`; create `tests/test_visuals_blender.py`.

**Interfaces — consumes:** `visual_on`, `float_box`. **Produces:** `build(ep, shot_cams, timing)`; `group(visual, w, h, style) -> root object` (everything in a w × h box, used again by Task 5); `timing.shots[k].visual`.

**How:**
1. `build` is called right AFTER the `blender_faces.measure` block at the end of `blender_build.py` and before `timing.json` is written: that's the first moment the faces are known. A shot with `visual_on` is measured under `_no_render` too, never under `_still`. Measuring failed = no float in that shot, logged.
2. One group per shot, parented to that shot's camera. With H = 36 / lens × depth and W = 9/16 H: local x = (u - 0.5) W, y = (0.5 - v + `shift_y`) H, z = -depth. POV keys `shift_y` on every frame: key y on every frame there.
3. Depth = her LARGEST distance in the shot + 0.35 m. Scenery nearer than that along the rays to its corners: it comes forward to just before it. The box doesn't touch a face, so coming forward never covers one.
4. Hidden outside its own shot (other cameras could see it) and outside `t0`-`t1`. Key both ends; new keys are CONSTANT by then, so the pop and the float are keyed on every frame.
5. Pop within 0.25 s with a small overshoot, then a slow float. Bars grow in 0.5 s. A text's content can't be keyed: `count` = at most 24 text objects over 0.8 s, switched by keyed `hide_render`.
6. Unlit, exact colours, no fog, no shadow. Icon: hard cut-out plus a soft glow disc (BLENDED). Picture: a thin light frame, cropped with `wall_pictures.crop`'s maths. Text: `blender_sets.SIGN_FONTS` (not the captions' font: that isn't in the picture key), letters at least 0.042 of the frame's height.
7. Object names start with `visual_`, so lights, windows, physics and rooms leave them alone.

- [ ] **Step 1:** failing tests for what runs without Blender (local position maths incl. `shift_y`, the count's steps, key times). **Steps 2-3:** fail, build. **Step 4:** `_no_render` builds: one scene, several scenes, bookend, guest, POV, cutaway, with and without a cast. **Step 5:** stills at 540×960 of every kind at waist, medium and close-up, one with a guest, one fisheye, one during a push-in, one with Big sentence text. Look at each. **Step 6:** whole suite; commit.

### Task 5: Boards and screens

**Files:** Modify `pipeline/visuals.py`, `pipeline/blender_visuals.py`, `pipeline/blender_build.py`, `pipeline/run_episode.py`, `pipeline/review.py`; test `tests/test_visuals_surface.py`.

**Interfaces — produces:** `visuals.surface_of(recipe) -> dict | None` (`pos`, `rot`, `w`, `h`, `style`, `hide`: parts drawn in front of the face); camera name `screen`, internal: NOT in `catalog.py`.

**How:**
1. Each shot's place is resolved as the render does it: `embed_set({"set": sid, "title": ..., "set_variant": ...})`, leaving out a missing variant. Without the title another variant is picked, and left and right swap. The surface's numbers go into `visual_on["surface"]`.
2. `where: "auto"` = the surface when the place has one, else float. `"surface"` without one = float.
3. The group hangs just in front of the face. What was drawn on that board is hidden for the whole video when the board shows a picture. Screen pictures glow. On a whiteboard a `picture` is taped up with two bits of tape and an `icon` is a marker drawing; on a blackboard everything is chalk. A picture is drawn in the shape of the surface.
4. On those lines the default talking cameras (waist, medium, closeup, wide) become `screen`. Other cameras, two-shots and walks stay. After two such sentences in a row the third becomes a close-up, only when it has no `visual`.
5. `screen` is its own branch, like `cut`: centre, distance and aim are computed from the surface and her (whole surface, her head to at least her hips). It skips `_clear_view`, the focus re-framing, the side clamp, GLIDE and DOF. Walls may only shorten it. `review.fix_plan` skips these shots.
6. She points at the surface's middle in the beat with the word, unless that shot already has an action. `_at_xy` and `_at_z` must work without a cast.
7. Where she stands: a surface whose lower edge is above her head = under it, to one side of its middle; a low one = beside it. The point is added to that recipe's `marks` as `visual`, in `ep["set_recipe"]` and in `segment_episode`'s sub (which only keeps starts that are mark names). Used only when the episode starts at the default mark, has no walk, and the point is clear of the furniture's real footprint. Otherwise she keeps her start.

- [ ] **Step 1: failing tests:** `surface_of` for classroom, office, lab, cinema and all their variants, None for a park and for a board in a made shop; auto / surface / float; camera, close-up and pointing only on the right shots; the start point in a one-set and a several-set episode and with a bookend; `fix_plan`. **Steps 2-3:** fail, build. **Step 4:** stills at 540×960: classroom, office, lab, cinema, and one mirrored variant. The whole surface in view, nothing cut off or in the way. **Step 5:** whole suite; commit.

### Task 6: Theatre Stage

**Files:** Modify `pipeline/ready_sets.py`, `pipeline/full_rooms.py` (kind `stage`), the `stock_*.py` that fits; build `assets/ready_sets/r_theatre_stage.*`; tests `tests/test_places_1208.py`, `tests/test_visuals_surface.py`; counts in README.md and CLAUDE.md.

Red curtains, a big screen (`stage_screen`, sized so that it and she fill the 9:16 frame: about 3.7 m across at 5.1 m, 28 mm), rows of seats along the bottom edge and below the camera's view line, small aisle lights (new prop), a spotlight on her. `light="stage"`, `fixed_colours`. Its words must not take topics from `r_cinema`, `r_talk_show` or `r_backstage`.

- [ ] **Steps:** failing tests (counts, words, `surface_of`, room to stand) -> build -> `python pipeline/ready_sets.py build r_theatre_stage` -> stills: wide with her pointing, then her face, with a picture, a number and bars on the screen -> whole suite -> commit.

### Task 7: The editor's API

**Files:** Create `web/visuals_web.py`; modify `web/server.py` (area, `/visualimg/<name>`); test `tests/test_visuals_web.py`.

**Interfaces — produces:** `POST /api/visuals/choose` `{title, shots, captions}` -> `{visuals: {index: visual}}`; `POST /api/visuals/draw` `{visual, line, set, title, set_variant}` -> a job (lane `other`), result from its `VISUAL=` line; `POST /api/visuals/upload` raw body + `X-Filename` -> `{file}`.

Upload: PNG or JPEG only, checked by the first bytes, at most 20 MB, a new name every time, an incomplete one is refused. A `file` from the page must match `assets/visuals/<name>` and nothing else. Uploads aren't judged by AI: they're the user's.

- [ ] **Steps:** failing tests (choose, AI off, draw job, upload good / wrong type / too big / cut short / path tricks, 404) -> build -> whole suite -> commit.

### Task 8: The editor's page

**Files:** Modify `web/js/videos.js`, `web/js/vtimeline.js`, `web/js/create.js`, `web/style.css` if needed.

**What the user sees:**
1. One button "Choose pictures". It fills in clips without one and never replaces a picture you chose. AI off = it says so.
2. Every clip's panel (computer and phone popup, so in `fixBody` / `bindFix`): a small picture or a text chip, the word it appears on (a menu of the line's words), **Change** (kind, what it shows, draw it now), **Upload my own**, **Move** (auto / by her left / by her right / board or screen), **Remove**.
3. It belongs to the sentence: the same on all its beats, always editing the first one.

**Rules:** the field always sits on the first beat of the sentence that holds its word. Split into two sentences = it goes with its word; still one sentence = it stays on the first beat. Moving or deleting the first beat passes it on. Merge = the first one that has one wins. "Direct again" carries visuals over to lines with the same text, in `makeShots`. A finished draw job finds its clip by line text, not index. Undo works for every button. Line icons, nothing wider than the screen at 375 px, dialogs through `openModal`.

- [ ] **Steps:** build -> dev preview (`studio-check` :8767) on a copy of an episode: choose, change, upload, move, remove, undo, split, merge, move a clip, direct again, remix; at desktop size and 375 px; no console errors -> whole suite -> commit.

### Task 9: Test videos and papers

**Files:** `pipeline/feature_tests.py`, README.md, CLAUDE.md, the `EGM.md` files, `docs/claude-history.md`.

Feature tests `pictures` (floating: icon, picture, number, bars, words, one crossed out), `board` (classroom) and `stage` (Theatre Stage, with Big sentence text), each with fixed `visual` fields; `make()` takes them along. README: how to use it. CLAUDE.md: data format, file map, editor, counts. History: what was tried.

- [ ] Tests first, build, whole suite, `feature_tests.py list` shows all three, commit.

---

**After Task 9:** whole-branch review on the most capable model, one fix wave, merge to `main`, push, the user updates. Then the three test videos in production: frames and sound checked. That rendering works with ComfyUI off is proven by the tests and a `_no_render` build. **Done** = a picture in each of the three places, each on its word.

**Left for later parts:** pictures picked by themselves for auto-made videos (4), monitor, TV and fact card (5), a script bracket. The small leftovers of part 1 (`_whose` in `llm_writer.py`, `model3d.py` in `PICTURE_CODE`) are a separate small commit.
