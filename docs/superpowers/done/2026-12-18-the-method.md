# The Method Implementation Plan (part 4 of "one method")

**Status:** Built (history: "The method, sub-part A" to "F"). Not done: task B4 step 2, the ten spec topics written by the real writer. Kept as a record: the code wins, old paths and boxes below aren't updated.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

## In plain words (for you, before anything is built)

You give a topic. The studio picks how to tell it: a little story, an explainer, a list, a chat between two characters, or
a fake-out (sweet start, then she breaks it and teases you). Then it decides what each sentence does: a number shows a
number, a comparison shows two bars, a thing shows its picture or its 3D model, a joke shows her face close.

Every video gets one staging: on the theatre stage, out at a place, face to face with you, or two characters together.
Each has its own cameras. The camera drifts slowly through each sentence, no cut inside it; a fall is filmed still.

Some places get a night version with neon and a glowing sign, our own cat pun or made-up shop name. Fake-outs can use
The Void: on one word the place is gone, black, one spotlight, and she carries on.

In the editor every clip says what was decided ("a number: number on screen"), and you can change it.

What stays: the N64 / VHS look, Story mode, old videos, the old kinds (under "Advanced"), one camera a line.

Auto-make keeps working as now until you have approved three method videos. Then about half of auto-made videos use the
method, spread over the four stagings. Stats count stagings too.

What you decide: the questions at the end, each with my recommendation. Nothing is built until you say yes.

---

**Goal:** a script picks its own shape, each sentence its own job, and the whole video one staging with its own moving
cameras, places and lights, without changing any old video.

**Architecture:** one new pure-Python module, `pipeline/method.py`, holds every decision (shape, jobs, staging, cameras,
drift, neon sign words, the Void plan) and writes plain fields onto the episode and its shots. The writer, the director,
`run_episode` and Blender only read those fields. Everything is gated on `ep["template"] == "method"` or on a field that
old episodes don't have, so old videos take the same path as today.

**Tech Stack:** Python 3.15 stdlib, Blender 5.3, Ollama through `llm.chat_json`, vanilla JS.

**Spec:** `docs/superpowers/specs/2026-12-15-one-method-design.md`, "Part 4: The method" (plus "Where things go in the code",
"Risks", "What stays the same").

## Decisions (where the spec and the code meet)

1. **One camera a line vs "one drift per sentence".** CLAUDE.md: one camera a line, at most one re-framing. The method uses
   the stricter half of that: one camera a line and **no** re-framing; its one movement is the drift. A line is the unit
   (a script line holding two sentences keeps one camera). Done by directing method videos with `beat_words=0` (one shot
   per line, `templates.pacing` already supports it) and the staging's own `cams` cycle (already skips `steady_cameras`).
   `cams` also skips `direct_story.frame_holds` (autodirect.py:657-659), so `method.apply` calls `frame_holds(shots, cast)`
   itself after its camera changes (a held thing needs waist or wider).
   CLAUDE.md's camera bullet gets "(method videos: none, one slow drift)". Old kinds are untouched.
2. **The five Void moves already exist** (`finger_poke`, `belly_laugh`, `loser_l`, `trip`, `dust_off`; commit 73039d7,
   History "The Void's five moves", `tests/test_void_moves.py`). No task builds them; the Void only uses them. Known
   leftovers from `clipcheck`: `loser_l`'s forearm in front of her bangs, fingertips touching, a brush of the skirt. None
   of the five has a production render yet.
3. **One internal kind.** `templates.TEMPLATES["method"]` + `templates.INTERNAL = {"method"}`. Everything that walks all
   kinds skips `INTERNAL` unless it asks for it: `weekly.pick`, `weekly.spec_for` (weekly.py:128 builds its kind list from
   `TEMPLATES`), `autopick.fitting_kinds`, `templates.as_list` consumers, and `tests/test_even_mix.py` (lines 99 and 153
   list every kind).
4. **Shapes reuse kinds underneath.** `SHAPE_KIND = {"story": "mini_story", "explainer": "how_it_works", "list":
   "top_five", "conversation": "conversation", "fakeout": "talk_to_you"}` drives `wants_game`, `ONE_OBJECT` and the
   writer's old path. Examples are chosen by the shape id itself (new starters, see Task A2).
5. **Facts by shape.** explainer = the fact kinds' rules (source, else Wikipedia, else `grounded.GUESS` as now).
   list = may use well-known facts without a page: `LIST_NO_SOURCE` note, studies fixed against an empty text (as the
   GUESS path), numbers left, and `factcheck.applies` is true so every claim is checked against Wikipedia before render.
   story / conversation / fakeout = `MADE_UP` rules (only a source you gave).
6. **Desk is a hook only.** `STAGINGS` lists `"desk"` with its weights, `READY` leaves it out; part 5 adds it to `READY`.
7. **Two signs for a two-choice last question** belong to Case File (part 6). Here a last question = her, straight to the
   camera. A "fact card" is part 5; here a number = part 2's code-drawn number (`visual kind number`).
8. **Text-only fields:** shot `job` -> `SHOT_SKIP` + `VT_SKIP_SHOT`; episode `shape`, `staging` -> `PICTURE_SKIP` +
   `VT_SKIP_TOP`. 3D fields (`drift`, `neon`, shot `void`, `walk_off`, `empty`) stay in the picture key.

## Global Constraints

- The N64 / VHS look never changes. Old videos (no `template == "method"`, none of the new fields) direct, resolve and
  render as before. Blender files are hashed into the picture key, so their frames re-render once, identically.
- Story mode stays the default and the method works with `simple=True`; what the script's brackets ask still wins.
- Nothing appears unless its line names it (`visuals.clean`, `named_in`). Better nothing than something wrong.
- Signs: words only, drawn by our code, from our own word lists; never a brand or a topic word; only in places where
  `wall_pictures.neon_fits(name, night=True)` agrees and the place has a hand-placed `neon_spot`.
- AI down or answering nonsense = shape `story`, job `her`, staging by code; the video still directs and renders.
- Stdlib only, no new dependencies, no new outside assets. Tests never touch Ollama, ComfyUI, the network or user files.
- No renders or long encodes in dev; stills at 540x960, `_no_render` builds and storyboards are fine. Never touch
  `%USERPROFILE%\ai-lowpoly-studio` or port 8765. Production test videos only when the user asks.
- Files on disk are the user's: nothing hard-deleted. CLAUDE.md stays under 50,000 characters.
- Each sub-part: tests, a second agent reviews, `python -m unittest discover tests`, push to `main`, the user updates.

## Review Focus

1. An old episode directed again (any of the 21 kinds, Story mode on and off): the shots are identical to before. Test:
   `test_method.OldKinds.test_direct_unchanged` (Task B1) snapshots `autodirect.direct` for 3 old kinds before the change.
2. Ollama off, or it answers `{"jobs": "thing"}` / a list of the wrong length / unknown words: shape `story`, those lines
   `her`, a staging still picked. Tests in A1 and B1.
3. You chose the place or wrote `[closeup]`: your set and your brackets win over the staging's set and cameras (B2).
4. A translated video (`language: lt`): the Void and a job's cue land at the same share of the line, not on an English
   word that is no longer said (D1 test `test_void_at_share_when_translated`).
5. The editor's method panel at 375 px: no sideways scrolling, every select reachable (E1 browser check).

---

## Sub-part A: Shapes (the writer)

Ships alone: "The method" can be forced in the Script panel's kind menu and writes a script in the right shape; it is
directed like Story mode today.

### Task A1: `method.py` shapes and the internal kind

**Files:** Create `pipeline/method.py`, `tests/test_method.py`; Modify `pipeline/templates.py`, `pipeline/weekly.py`,
`pipeline/autopick.py`, `tests/test_even_mix.py`

**Interfaces:**
- Produces: `SHAPES = ("story", "explainer", "list", "conversation", "fakeout")`; `SHAPE_KIND` (Decision 4);
  `SHAPE_RULES: dict[str, str]` (writer text per shape); `LIST_RX`; `pick_shape(title: str, others: list, source: dict|None,
  url: str, model: str, log=print) -> str`; `templates.INTERNAL = {"method"}`.

- [ ] **Step 1: failing tests** (`llm.chat_json` patched)
  - `pick_shape("Top 5 weirdest cat facts", [], None, ...)` == `"list"` without calling the AI; "7 signs your cat ..." and
    "The 3 worst ..." too.
  - With one co-star in `others` -> `"conversation"`, no AI call.
  - Otherwise one AI call answering one of `SHAPES`; `"fakeout"` accepted; anything else, an exception or a timeout -> `"story"`.
  - `"method" in templates.TEMPLATES`, and neither `weekly.pick(db, 5)` nor `weekly.spec_for(...)` returns `"template":
    "method"`; `autopick.fitting_kinds` never lists it; `tests/test_even_mix.py` filters `templates.INTERNAL`.
- [ ] **Step 2:** `python -m unittest tests.test_method` fails.
- [ ] **Step 3: implement.** `SHAPE_RULES` texts (exact intent; wording may be tightened):
  - explainer: "Claim, what we know, the catch, the verdict - one step a line or two."
  - list: "Number the entries out loud (Number 3: ...); each entry one or two lines; the best one last."
  - conversation: "She and the other character talk to each other, not to the camera; they disagree once."
  - fakeout: "A sweet or serious set-up, a pause line ('...'), then she breaks it and teases the viewer. Optional:
    `[walk_off]` at the start of the line before the last - she walks off, comes back and something goes wrong; the
    last line covers it up."
  - story: `""` (Story mode's rules as they are).
  `TEMPLATES["method"] = {"name": "The method", "icon": "✨", "about": "The script decides the style", "title_starts": [],
  "title_hint": "", "script": "", "tone": "funny", "lines": [6, 8], "direct": {}}`.
- [ ] **Step 4:** tests pass. **Step 5:** commit `✨ The method: five story shapes, picked from the title`.

### Task A2: The writer writes in that shape

**Files:** Modify `pipeline/llm_writer.py` (`generate_script`, `story_script`), `pipeline/llm_lines.py` (`KEYED`,
`_bracket_ok`), `pipeline/direct_lines.py` (`parse_directions`: `walk_off`), `pipeline/factcheck.py` (`applies`),
`pipeline/story_editor.py` (`stage`), `web/make_web.py` (`ai/script`), `assets/examples/starters.json`;
Test `tests/test_method_writer.py`

**Interfaces:**
- Consumes: `method.pick_shape`, `SHAPE_KIND`, `SHAPE_RULES`.
- Produces: `method.cap_places(lines: list[str], most: int) -> list[str]`; `method.tools_for(title: str, shape: str) -> str`;
  `generate_script(..., kind="method")` sets `report["shape"]`; `story_script(..., example_kind="")`;
  `POST /api/ai/script` answers `shape`; the episode keeps `shape`; `factcheck.applies(ep)` true for `shape == "list"`;
  `grounded.LIST_NO_SOURCE` (text).

- [ ] **Step 1: failing tests** (`llm.chat_json` / `_draft` patched, prompts captured)
  - kind `method`, shape `list`, no source, nothing on Wikipedia: the prompt holds `SHAPE_RULES["list"]` and
    `LIST_NO_SOURCE`, not `NO_FACTS`; `grounded.fix` runs with `check == " "`; `story_script` gets `kind="top_five"`.
  - shape `explainer`, nothing found: the GUESS path as for `how_it_works` today (prompt contains `grounded.GUESS`).
  - shape `fakeout`: `examples.note` asked with `"fakeout"`; `[walk_off]` survives `tidy_writer_lines` and parses to
    shot `walk_off: True`; any other unknown bracket word is still dropped.
  - shape `explainer` with a `[show: x]` whose `x` passes `story_editor.in_library`: `stage` keeps the show, not a picture.
  - `factcheck.applies({"template": "method", "shape": "list"})` is true; `"story"` with no source is false.
  - Places: a method script is written with `scenes="move"`, so `story_script` skips `stay_put` (llm_writer.py:915);
    `method.cap_places(lines, 2)` then keeps the first two `[@ ...]` changes and strips the rest (spec: "at most twice a
    video"). Old kinds keep their own `scenes`.
  - Ingredients (spec "Where the old kinds go"): a title about phones / texting / chats allows `[phone:]` and `[texts:]`,
    one about a computer / desktop `[desktop:]`, in the writer's `tools`; face_to_face and together shapes allow `[emote:]`.
    Nothing else is added: a script without those words is told no such brackets.
  - Byte for byte: an old kind's prompt (`mini_story`, `top_five`) is unchanged (captured before the change).
- [ ] **Step 2:** run, expect failures.
- [ ] **Step 3: implement.** `LIST_NO_SOURCE = "No page was found: use only well-known facts most people could check, with
  no numbers, dates or studies."` Two new example scripts each for `explainer`, `list`, `fakeout` in `starters.json`
  (`"kind"` = the shape id; our own topics, no real names), listed in the commit message for the user to read.
- [ ] **Step 4:** tests pass, full suite. **Step 5:** commit `✍ The method writes a story, explainer, list, chat or fake-out`.

### Task A3: The writer learns `[status:]`

**Files:** Modify `pipeline/llm_lines.py` (new `STATUS_NOTE`), `pipeline/llm_writer.py` (`story_script` `tools`);
Test `tests/test_method_writer.py`

**Interfaces:** Produces `STATUS_NOTE` (text) given only when the video's captions are `build` and `"status"` is not in
`off_overlays()`.

- [ ] **Step 1: failing tests:** with build captions, shape `list`: the system prompt allows `[status: ...]` with the example
  shape `[status: <WORD> 1 ok / <WORD> 2 ok]` (no real object); without build captions or with status off: not
  mentioned, and a `[status: X]` the model writes anyway is dropped (`drop_off_overlays`). At most one status a line.
- [ ] **Step 2-4:** fail, implement, pass. **Step 5:** commit `🏷 The writer may use a status tag beside Big sentence text`.

**Sub-part A ships:** second-agent review, full suite, push, the user updates.

## Sub-part B: Jobs, staging, cameras, drift

Ships alone: a method video is staged, filmed by its staging's cameras, and the camera drifts.

### Task B1: A job per line and a staging per video

**Files:** Modify `pipeline/method.py`; Test `tests/test_method.py`

**Interfaces:**
- Consumes: `sentence_text.TURN_RX` / `turn_line(spans)` (it takes the spoken lines' spans as `sentence_text` builds them,
  not plain strings: `label` builds those spans from the lines), `visuals.spoken_numbers`, `autopick.SERIOUS`.
- Produces: `JOBS = ("number", "talk", "place", "twist", "question", "comparison", "thing", "feeling", "her")`;
  `JOB_TEXT: dict[str, str]` (editor labels, e.g. `"number": "a number: number on screen"`);
  `label(lines: list[str], speakers: set[str], url, model, log=print) -> list[str]`;
  `STAGINGS = ("stage", "on_location", "face_to_face", "together", "desk")`; `READY = STAGINGS[:4]`;
  `WEIGHTS: dict[str, dict[str, float]]`; `score(jobs: list[str], shape: str) -> dict[str, float]`;
  `pick_staging(scores: dict, last: str, n_speakers: int) -> str`; `last_staging(folder=None) -> str`.

- [ ] **Step 1: failing tests**
  - Code first, in this order: a line by another speaker than her, with her also speaking in the video -> `talk`; a number
    she says (`spoken_numbers`) -> `number`; `[@ ...]` or a time word (`yesterday|tonight|in 1990|at midnight|...`) ->
    `place`; `turn_line` -> `twist`; the last line ending in `?` -> `question`.
  - The rest go in ONE AI call answering `{"jobs": [...]}` from `comparison|thing|feeling|her`; wrong length, a string,
    unknown words or an exception -> those lines `her` (Review Focus 2). Lines code labelled are never sent.
  - `WEIGHTS = {"stage": {"number": 2, "comparison": 2, "thing": 2}, "on_location": {"place": 3, "shape:story": 2},
    "face_to_face": {"feeling": 2, "question": 1, "her": 1, "shape:fakeout": 4}, "together": {},
    "desk": {"number": 2, "shape:explainer": 1}}`; `score` sums per job plus the shape bonus.
  - `pick_staging`: two or more speakers -> `together`; else the best of `READY`; if it equals `last`, the second best when
    its score > 0; all zero -> `face_to_face`. `desk` is never returned.
  - `last_staging` reads the newest `episodes/*.json` with a `staging` (tmp folder in the test).
- [ ] **Step 2-4:** fail, implement, pass. **Step 5:** commit `🎬 The method labels every line and picks one staging`.

### Task B2: The director stages it

**Files:** Modify `pipeline/method.py`, `web/make_web.py` (`direct_script` = `POST /api/autodirect`, `ai/script`),
`pipeline/run_episode.py` (`PICTURE_SKIP`, `SHOT_SKIP`, copy `drift`), `web/js/vtimeline.js` (`VT_SKIP_*`); callers of
`/api/autodirect` (`web/js/create.js:260`, `pipeline/batch.py:312`) send `template` already, check they pass `staging` through; Test `tests/test_method_direct.py`

**Interfaces:**
- Consumes: B1, `autodirect.direct(cams=..., beat_words=0, simple=True)`, `visuals.choose`, `direct_places.match_set`.
- Produces: `STAGING_SETS = {"stage": ("r_theatre_stage", "r_classroom", "r_lab"), "face_to_face": ("home",),
  "together": ("cafe", "r_living_room")}` (on_location: the script's place, else `autodirect.auto_set`);
  `STAGING_CAMS = {"stage": ("side", "waist", "low", "wide"), "on_location": ("wide", "lead", "high", "side", "back"),
  "face_to_face": ("selfie", "closeup", "waist", "dramatic"), "together": ("face_off", "medium", "side")}`;
  `direct_kwargs(staging: str, title: str) -> dict`; `apply(shots: list, jobs: list, staging: str, title: str) -> None`;
  `POST /api/autodirect` with `template == "method"` answers `staging`, `shape`, and shot `job`.

- [ ] **Step 1: failing tests**
  - `direct_kwargs` has `beat_words == 0`, `simple is True`, `cams == STAGING_CAMS[staging]`; a `SERIOUS` title adds
    `calm=True`, `line_voice="calm"` and, outdoors only, `weather="rain"`.
  - After `direct` + `apply`: one shot per script line, `job` on each; `number` / `comparison` / `thing` lines keep the
    `visual` `visuals.choose` gave them, every other line has none; `feeling` -> `closeup`; `question` (last) -> `closeup`,
    `move: push_in`; `talk` -> a two-shot (`both: True`) when the other speaker is on screen (spec: "both of them");
    `twist` -> `light` `"stage"` (stage, face_to_face) or `"sunset"` (the others) and the next line back to
    the place's own light.
  - Straight-on views (`waist`, `medium`, `closeup`) are under half of the shots for stage, on_location and together on a
    6-line fixture; face_to_face may be more.
  - `frame_holds` ran: a `[hold:]` line is waist or wider (Decision 1). On location follows the script's `[@ ...]`
    places (at most two, A2).
  - Your set (anything but `"auto"`) and a script's `[camera]` win (Review Focus 3); `r_theatre_stage`, `r_classroom`,
    `r_lab` each give `visuals.surface_of(recipe)` a surface (else drop it from the tuple).
  - `job` in `SHOT_SKIP` and `VT_SKIP_SHOT`; `shape`, `staging` in `PICTURE_SKIP` and `VT_SKIP_TOP` (the existing
    copy test passes).
  - `OldKinds.test_direct_unchanged`: three old kinds' `direct` output equals the snapshot taken before this task.
- [ ] **Step 2-4:** fail, implement, pass. **Step 5:** commit `🎬 Method videos are staged: their own place, cameras and jobs`.

### Task B3: The slow, always-moving camera

**Files:** Modify `pipeline/method.py` (`drift`), `pipeline/run_episode.py` (copy `ep["drift"]` like `glide`),
`pipeline/blender_build.py` (`DRIFT`); Test `tests/test_method_direct.py`, one `_no_render` build

**Interfaces:**
- Produces: `DRIFTS = {"stage": ("glide",), "on_location": ("orbit", "glide", "follow"), "face_to_face": ("push_in",
  "glide"), "together": ("orbit", "glide")}`; `drift(shots: list, staging: str) -> None` (one move a line, in turn, never
  `static`, never `shake`; walks keep `follow`; falls keep `static` from `direct_story.trips`); `ep["drift"] = True`;
  `blender_build.DRIFT = bool(EP.get("drift"))`, `DRIFT_SOFT = 0.5`.

- [ ] **Step 1: failing tests:** every non-cutaway method shot has a move from `DRIFTS[staging]` except falls; the
  episode has `drift`; an old episode has no `drift`.
- [ ] **Step 2-3:** implement. In Blender, with `DRIFT`: a `static` shot becomes `glide` (as `GLIDE` does, same blocked-view
  checks), and `orbit` / `push_in` use `DRIFT_SOFT` of their usual amount, so it's slow.
- [ ] **Step 4:** a `_no_render` build of a 4-line method episode in the scratchpad finishes; `timing.json` written; the
  `[cam]` log shows one camera per line.
- [ ] **Step 5:** commit `🎥 Method videos: one slow drift per line, no cut inside it`.

### Task B4: The ten-topic measure (storyboards, dev)

**Files:** Modify `pipeline/method.py` (`measure`); Test `tests/test_method.py`

**Interfaces:** Produces `measure(eps: list[dict]) -> {"straight": float, "stagings": int, "repeats": int}` (`repeats` =
the same staging twice in a row while the second one's runner-up scored > 0; needs `ep["staging_scores"]`, also in
`PICTURE_SKIP` / `VT_SKIP_TOP`).

- [ ] **Step 1:** unit tests of `measure` on fixtures.
- [ ] **Step 2:** with the real writer (`gemma3:12b`, this PC only) write and direct the spec's ten test topics in order,
  then storyboards (`--preview storyboard`). Save scripts, shapes, jobs, stagings to the workspace's `trial/`.
- [ ] **Step 3: done when** `straight < 0.5`, `stagings >= 3`, `repeats == 0`, and the Roman telescope script names it
  after the astronomer Nancy Grace Roman, not a goddess (the spec's part 3 check, still true with the method). A table of "should become" vs chosen goes in
  the history note (the two Desk topics become Stage until part 5). A miss is fixed in code, then all ten again.
- [ ] **Step 4:** commit `📏 The method's mix, measured on ten topics`.

**Sub-part B ships** (review, suite, push, update; first production test video only when the user asks).

## Sub-part C: Neon night places

Ships alone: an On location or Together video in a place where a sign belongs can be at night with a glowing sign.

### Task C1: Sign words and the choice

**Files:** Modify `pipeline/method.py`, `pipeline/ready_sets.py` (`neon_spot` on fitting `PLACES`), `pipeline/wall_pictures.py`
(`NEON_PLACES`); Test `tests/test_neon.py`

Today `neon_fits("bakery", night=True)` is False: `NEON_PLACES` has no bakery word. Add `bakery|bakeries|bakehouse|
patisserie|donut|ice cream|noodle bar|ramen` to it. `wall_pictures.py` is in `PICTURE_CODE`, so every video's picture key
changes once (frames re-render once, identically); wall pictures in bakeries may now get neon, as in a cafe. Say so in the commit.

**Interfaces:**
- Produces: `NEON_SIGNS: dict[str, tuple[str, ...]]` (keys: place words such as `bakery`, `cafe`, `bar`, `arcade`, `shop`,
  `diner`, `street`, plus `_spooky` and `_any`); `NEON_COLOURS = ("#ff3fa4", "#3ff0ff", "#b04dff", "#ffb13f", "#47ff8a")`;
  `sign_words(place: str, title: str) -> str`; `neon_for(place_id: str, title: str, script: str) -> dict | None` =
  `{"text", "colour", "spot"}`; PLACES entries may carry `neon_spot: [x, z]` on the back wall (hand-placed).

- [ ] **Step 1: failing tests**
  - `sign_words("bakery", "...")` is one of `NEON_SIGNS["bakery"]` (e.g. `"PURRFECT BUNS"`); a spooky title (`autopick`'s
    or a `spooky|haunted|creepy|silence` word) -> `"OPEN LATE"`; a place with no list -> `_any`. Same title, same words.
  - Every sign in `NEON_SIGNS` is upper case, at most 16 characters, and passes `ideas.name_problem` (no brand).
  - `neon_for` is `None` when the place has no `neon_spot` or `neon_fits(name, night=True)` is false (a library, a school,
    her room); otherwise the night version when the script says night / a spooky title, or 1 in 3 by a hash of the title.
  - `wall_pictures.neon_fits("bakery", night=True)` and `neon_fits("Bakery", night=True)` (r_bakery's name) are True; a
    library, school and museum stay False.
  - Every ready place with a `neon_spot` passes `neon_fits`; the spot is not within 1.2 m (x) of a mark.
- [ ] **Step 2-4:** fail, implement (place the spots by eye in `ready_sets.preview` stills, 540x960), pass.
- [ ] **Step 5:** commit `🌃 Neon night: sign words of our own, only where a sign belongs`.

### Task C2: Built in the scene

**Files:** Modify `web/make_web.py` (method direct sets `ep["neon"]` for on_location / together), `pipeline/run_episode.py`
(`embed_set`: `ready_sets.add_neon`), `pipeline/ready_sets.py`, `pipeline/blender_sets.py`; Test `tests/test_neon.py`,
one still

**Interfaces:** Produces `ready_sets.add_neon(rec: dict, neon: dict) -> dict` (sets `rec["light"] = "night"`, `rec["neon"]`);
`blender_sets.neon_sign(rec)`: a dark panel at the spot, the words by `sign_text` with an unlit material of the colour, one
point light of that colour (60 W).

- [ ] **Step 1: failing tests:** `add_neon` on a ready recipe sets night and the sign; the mirrored variant (`vary` 1 / 3)
  mirrors the spot's x; no `neon` -> the recipe is unchanged byte for byte.
- [ ] **Step 2-3:** implement. Lamps and dark windows already follow night (`blender_lights.night_lamps`, `night_windows`).
- [ ] **Step 4:** one 540x960 still of a bakery-like place at night: the sign reads, isn't behind her, nothing else glows
  wrongly. Shown to the user with the commit.
- [ ] **Step 5:** commit `🌃 Ready places get a neon night version with a glowing sign`.

## Sub-part D: The Void

Ships alone: a fake-out in Face to face can vanish its place on a word, use the empty stage, and stays quiet.

### Task D1: The plan

**Files:** Modify `pipeline/method.py`, `web/make_web.py`; Test `tests/test_void.py`

**Interfaces:** Produces `void(shots: list, jobs: list, shape: str, staging: str) -> None`: only for shape `fakeout` with
staging `face_to_face`, at most once a video, on the twist line (`twist` job, else the line after the pause line): shot
`void = {"share": float}` = the turn word's position / the line's words; `ep["captions"]["style"] = "phrase"`, no
`visual`, no `hud` from the first shot on (quiet). `walk_off` (from A2): that line ends with `walk_to` to `"off"`, then
one inserted shot `{"line": "", "empty": True, "duration": EMPTY_S}` (`EMPTY_S = 1.0`), then the next line starts with her
walking back in from `"off"`.

- [ ] **Step 1: failing tests:** a fake-out gets exactly one `void`; a story shape or a stage video none; the share is the
  turn word's; `test_void_at_share_when_translated` (Review Focus 4): `run_episode` turns `share` into seconds from
  `word_t` of the spoken (translated) line; quiet: captions phrase, no visual / hud; `walk_off` gives the three shots;
  `void` is not in `SHOT_SKIP`.
- [ ] **Step 2-4:** fail, implement, pass. **Step 5:** commit `🕳 The Void: planned on the fake-out's turn word`.

### Task D2: In Blender

**Files:** Create `pipeline/blender_void.py`; Modify `pipeline/blender_build.py` (call it, the `"off"` mark, `empty`
hides her); Test `tests/test_void.py`, stills

**Interfaces:** Produces `blender_void.apply(B)`: from the void frame on, every set object (recipe props, rooms,
`around_*`, floor, sky) `hide_render`, light key `"stage"`, a new `blender_fx.FX["void_specks"]` around her (today's
`specks` are falling, lit cubes, blender_fx.py:37: the new one = `shape="ico"`, `colors=["#ffffff", "#c8c8d8"]`, `n=40`,
`vel=(0, 0, 0.05)`, `wob=0.3`, `size=(0.02,)*3`, `unlit=True`: slow drifting dots); keyed at both ends (Gotcha:
Blender eases between keys). The `"off"` mark = beside the frame: `x = ±(0.36 * (y + 6) + 1.0)` on her side of the room,
routed like a walk, and checked against room walls, `around_*` walls and map walls (`_wall_clear` / `MAP_BVH`): a mark
past a wall is pulled 0.4 m inside it; if that spot is still in the frame, `walk_off` is dropped (she stays, a log line).

- [ ] **Step 1: failing tests** (pure helpers): the void frame from `void_t`; the off mark lies outside the wide frame;
  in a 10 x 8 m room the mark stays inside the side wall, and a mark that can't leave the frame drops `walk_off`.
- [ ] **Step 2-3:** implement. No transition at the void frame (it's inside a shot: nothing to skip).
- [ ] **Step 4:** stills at 540x960 just before and after the void frame, and of the empty shot. **Step 5:** commit
  `🕳 The Void: the place is gone on a word; the empty stage`.

## Sub-part E: The editor

Ships alone: you see and change what the method decided.

### Task E1: The method panel, the kind menu, the approve button

**Files:** Create `web/method_web.py` (an `AREAS` entry), `web/js/method.js`; Modify `web/js/videos.js` (`editorPage`
mounts it beside `visualPanel`), `web/js/create.js` (kind menu), `web/index.html` (script order), `web/js/icons*.js` if an
icon is new, `pipeline/method.py` (`apply_job`, `approve`, `approved`); Test `tests/test_method_web.py`

**Interfaces:**
- Produces: `GET /api/method` -> `{"approved": int, "needed": 3, "ready": bool}`; `POST /api/method/job {episode, line,
  job}` -> `{shots}` (that line's shots only); `POST /api/method/approve {id, ok}` -> `{approved}`;
  `method.apply_job(shots, line: int, job: str, title: str) -> list` (for `number`, `comparison`, `thing`: `visuals.choose`
  on that one line; `feeling`: closeup; `her`: the visual removed); `READY_AFTER = 3`; approvals in
  `output/method_ok.json` (`settings.write_json`; `output/` is gitignored).

```
Clip 3   "That's only HALF."
What it does: [ a number: number on screen  v ]      (changing it = quick if only text changed, else Full re-render)
Staging: [ Stage v ]   Shape: list                   [ Good method video ]  2 of 3 approved
```

- [ ] **Step 1: failing tests:** `apply_job` on each changeable job (`number`, `comparison`, `thing`, `feeling`, `her`);
  `talk`, `place`, `twist`, `question` are shown, not offered; `approve` twice counts once; un-approve removes;
  `ready` true at 3; only `template == "method"` videos can be approved.
- [ ] **Step 2-3:** implement. The staging select re-directs through `POST /api/autodirect` with `staging` (the panel says "Full
  re-render"). The Script panel: the kind menu becomes "✨ The method" by default with a closed "Advanced: force a kind"
  holding the 21 kinds (the spec decided this; Question 1 confirms it). Dialogs via `openModal` / `uiConfirm`; no `prompt()`.
- [ ] **Step 4:** browser check on `studio-check` (:8767) with AI answers faked, desktop and 375 px: no sideways scroll, no
  console errors (Review Focus 5). **Step 5:** commit `🧭 Editor: what the method decided, per clip, and yours to change`.

## Sub-part F: Auto-make, the mix, learning

Ships alone; changes nothing in production until three method videos are approved.

### Task F1: The gate and the even mix

**Files:** Modify `pipeline/autopick.py` (`recent_videos` adds the staging; `wants_method`), `pipeline/weekly.py`
(`pick`), `pipeline/batch.py` (a `method` item: writer + direct as in A2 / B2; the Void forces phrase captions over
`wants_sentences`), Settings' Auto-make text in `web/js/settings*.js`; Test `tests/test_method_auto.py`

**Interfaces:** Produces `autopick.recent_videos` -> `(kind, build, staging)` tuples (callers updated);
`autopick.wants_method(recent) -> bool` (fewer than half of the last 10 auto-made were `method`, and `method.ready()`).

- [ ] **Step 1: failing tests**
  - `method.ready()` false -> `weekly.pick` behaves exactly as now (same items with a fixed `rng`).
  - Ready, and 3 of the last 10 were method -> the next item is `method`; 5 of 10 -> an old kind (the least made lately,
    as now). Old kinds and stagings each stay spread: over 40 simulated picks no staging (with a fitting topic) is used
    more than twice another's count.
  - An explainer-shaped method item keeps its 3D model (`[show:]` from A2) and pictures; `wants_sentences` still gives
    Big sentence text to about half (not on Void videos).
  - The Settings switch shows "Uses the method after 3 approved method videos (N so far)".
- [ ] **Step 2-4:** fail, implement, pass. **Step 5:** commit `🌙 Auto-make: the method after three approved videos, half and half`.

### Task F2: Stats count stagings

Low value for now: learning (`learn.on`) is off in production, so this only shows stagings on the Stats page until you
switch learning on. It can wait or be skipped.

**Files:** Modify `pipeline/stats.py` (row `staging`), `pipeline/learn.py` (`DIMS["staging"] = "Staging"`, `traits`),
`pipeline/method.py` (`pick_staging` asks `learn.choose("staging", ...)` among the stagings within 1 point of the best,
only when learning is on); Test `tests/test_learn.py`

- [ ] **Step 1: failing tests:** a row of an old video has staging `"-"`; `lifts` includes staging; learning off ->
  `pick_staging` result identical to B1's; on -> only among the close fits, never one scoring 0, never `together` without
  two speakers.
- [ ] **Step 2-4:** fail, implement, pass. **Step 5:** commit `📊 Stats count stagings the way they count kinds`.

### Task F3: Papers

**Files:** Modify `CLAUDE.md` (Writer, Director, Cameras, Sets, Ideas bullets; the camera rule of Decision 1; Next =
part 5), `README.md`, `pipeline/EGM.md`, `web/EGM.md`, `web/js/EGM.md`, `docs/claude-history.md` ("The method" section
with the B4 table)

- [ ] **Step 1:** papers, full suite. **Step 2:** whole-branch review by a second agent, fixes, push, the user updates.
- [ ] **Step 3:** the user's first three method renders in production, only when they ask (spec "Done when").

## Left out on purpose

- Desk staging, fact cards, ticker (part 5); two-sign endings and Case File frames (part 6); props that act (part 7).
- Dressing a place for the topic (part 7). A sign never uses the topic's own words (brand risk).
- New AI-made places. Neon on made sets and game maps (only ready places with a hand-placed spot).
- A per-video staging bracket in the script (the editor's select does it).
- Automatic emotes, gestures and reactions in method videos (Story mode's `simple` keeps them off; only `[emote:]` the
  script writes, A2).

## Questions only you can answer

**Answered 2026-12-18:** "Do all 9 go go": every recommendation below is approved (approval = the button, 3 videos).


1. **Script panel default (confirm).** The spec already says the Script panel shows no kind menu, only "Advanced: force a
   kind". OK to do that when sub-part E ships? *Recommendation: yes; auto-make still waits for your three approvals.*
2. **The mix once approved.** About half of auto-made videos use the method and half the old kinds (each half spread
   evenly)? *Recommendation: yes; we can move it after a week of Stats.*
3. **Approval.** Is a "Good method video" button on the video (and in the editor) the right way to approve, counting only
   videos made after sub-part E ships? *Recommendation: yes, 3 needed.*
4. **Neon nights.** Night with a sign when the script says night or the topic is spooky, plus 1 in 3 of the others, only
   in places where a sign belongs? *Recommendation: yes.*
5. **The Void.** Only in fake-out videos, or sometimes in other Face to face videos too? *Recommendation: fake-outs only
   at first.*
6. **Lists without a page.** Well-known facts allowed, no numbers, dates or studies, every claim checked against
   Wikipedia before rendering? *Recommendation: yes.*
7. **Cameras.** Method videos: one camera a line with no re-framing, only the slow drift (old kinds unchanged)?
   *Recommendation: yes, and CLAUDE.md says so.*
8. **Example scripts.** We write two short example scripts each for the explainer, list and fake-out shapes (our own
   topics); you read them in the commit. Or would you rather send your own? *Recommendation: ours now, yours win later.*
9. **The Void's captions.** A Void video is quiet: plain white captions, no big words, sparkle, pictures or extras. That
   overrides your caption choice for that video (also Big sentence text you ticked). OK? *Recommendation: yes, the
   editor shows it and you can tick Big sentence text again.*
