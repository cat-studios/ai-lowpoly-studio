# Gameplay tab, part 2: Her in the corner - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development, task by task. Steps use `- [ ]`.

**Status:** approved by the user and built on 2026-12-27, not run in production yet. Ticked = in the code with its tests, or written. Open: the boxes without a tick.
Where the code differs from this plan, the code is right (`docs/claude-history.md`, "Gameplay part 2").

**Goal:** a gameplay video comes out with the chosen main character in the bottom right corner, talking about what happens in it.

**Architecture:** `gameplay.make` cuts as today, but into `build/<key>/`. The finished cut is then looked at once more, comments are
written from that (`commentary.py`), spoken, played by Blender on an empty see-through stage and laid over the cut
(`gameplay_host.py`). Every step can fail alone: no AI = safe reactions; no voice or Blender = the video without her, and it says so.

**Tech stack:** Python 3.15 stdlib, ffmpeg 9, Blender 5.3 (`blender_build.py`), this PC's Ollama, the studio's own voices. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-26-gameplay-tab-design.md` ("Her comments", "Her on screen", "Sound"). Part 2 of its "Order of work".

## Decided by the user (2026-12-27)

- **Look C, at the size shown:** cut out, thighs up, chunky pixels, bottom right, fully animated (gesture and feeling on every comment).
- They never talk in their recordings: she is the only voice. **The game's own sound stays**, quieter while she talks.

## Global constraints

- Look C exactly: rendered 1000×1200, 4 samples, camera `waist`, `move` static; crop 1000×900 at (0, 140); nearest-neighbour down to 210
  wide, nearest-neighbour up to 1050 (one of her pixels = 5×5); laid at x = 270, touching the bottom edge. Rendering at 210 directly was tried: speckled hair.
- The game picture stays sharp: no VHS filter, no pixels on it. 1080×1920, 30 fps, H.264 `yuv420p`, AAC 48 kHz, -14 LUFS, `+faststart`.
- Voice dry, never reverb or echo. No music. Captions never over her face.
- Footage and everything seen in it goes only to this PC's Ollama: only through `gameplay._ask`. Stills are never kept.
- Never another player's name in a comment, a log or a test. Never a claim about something that wasn't seen. "Log" includes `logs/trace`,
  `build/jobs_open.json` and the voice job's own output: the hint and what was seen stay out of all of them, as `Said:` does today.
- **Her comments are spoken only by voices on this PC** (`local`, `kokoro`, `windows`): `edge` and `elevenlabs` are online services, and the
  lines tell what was in the footage. A character with an online voice, or a missing local one, gets the Windows voice, and the check says so.
- Adult audience; `llm_lines` HATE and EXPLICIT filters apply; teasing is about the play, never the person.
- Old and normal videos stay byte for byte the same: the see-through stage is behind one episode flag.
- Job time limits use `awake`; ffmpeg gets `-nostdin`. It stays one job in the render lane; a stopped job leaves no half video in `output/`.
- No test on :8765, no AI run or rendered frames without the user's yes (a `_no_render` build check is fine). Tests make their own media (`testsrc2`, `sine`) in a temporary folder.
- `CLAUDE.md` stays under 50,000 characters: trim before adding. Commit on `main`, only the task's files, no private names or paths.
- **Not in part 2:** changing cuts or comments by hand (part 3), two characters, stickers.

## Review focus

1. A silent recording (the user's first one is): her voice alone still reaches -14 LUFS, no ffmpeg error from the missing game sound.
2. A calm game, nothing exciting seen: safe reactions and remarks about what is on screen, never an invented win or death.
3. A line that turns out longer than its room: moved or dropped, never overlapping the next one or cut off at the end.
4. Ollama off, no voice installed, or Blender failing: a finished video comes out, with a plain note of what is missing.
5. The job stopped or the PC restarted half way, then resumed: one video, no double entry, no left-over half file.

---

### Task 1: A see-through stage in Blender

**Files:** Modify `pipeline/blender_build.py` (render settings, look at the game). Test `tests/test_gameplay_host.py`.

**Produces:** episode flag `"overlay": true`; shot field `"glance"` (radians her head turns, > 0 = towards the left of the picture).

- [x] Test: the setup is one small function, called with fake objects. Flag on: `RGBA`, `film_transparent`, every mesh in `SET_OBJS` and every
  `blob_shadow*` / `shadow_*` object hidden for the whole video, her own meshes not. Flag off: `RGB`, nothing touched.
- [x] Implement right before `_still`, after everything that keys `hide_render` (clear that object's hide keys). Lights stay: the set is `cafe`.
- [x] `glance` eases in over 0.35 s like `look_at_lens`, head and eyes only: `p["turn"] -= glance` (a positive `turn` is the picture's right). Missing = 0 = today's motion.
- [x] Build check with `_no_render` on one existing dev episode before and after: same `timing.json`. Commit.

### Task 2: What she says

**Files:** Create `pipeline/commentary.py`, `tests/test_commentary.py`.

**Consumes:** `gameplay._still`, `_ask` (gets a `max_tokens` argument, 1,500 for drafts: 15 comments don't fit in 600), `_each`, `seen`; `llm_lines` filters.

**Produces:**
- `watch(cut, parts, game, cfg) -> [{"at": s, "part": k, "seen": {...}}]`: the finished cut (cropped, blurred: what the viewer sees), one look
  about every 5 s. Its own loop, not `look()`, whose stills run from 2 s before to 4 s after and would cross a cut: here all stills of a look lie inside
  one part, the prompt gives their real spacing and says that big blocks hide something. A part blurred all over (`whole`) isn't looked at.
- `write(seen, total, mode, character, game, hint, cfg) -> ([{"at": s, "line": str, "feeling": str}], "ai" | "reactions")`.
- `FEELINGS`: feeling -> gestures, chosen in code, never the same gesture twice in a row. Feelings are `catalog.EXPRESSIONS`.
- `REACTIONS[mode]`: about 25 lines that are true over any game ("okay. okay okay okay.").

- [x] Tests, AI faked:
  - about one comment per 6 s, at most 12 words, first `at` <= 2.0, last one belongs to the last thing seen;
  - Player never says "you" about the player, Teasing never "I" as the player (rule in the prompt, checked by the judge question);
  - names: the per-line check also asks "is a person's or player's name in it?", and a capitalised word that isn't an ordinary word, "I" or part of the
    game's name counts too, also at a sentence start. "Marko got me again." and "marko got me" both become a reaction;
  - 15 comments (90 s) come through whole; no still of a look is outside its part;
  - a line the check calls unbacked is replaced by a reaction; so are HATE / EXPLICIT lines and `WORN` phrases ("seriously", "oh come on");
  - no answer, half an answer or `seen` empty: all reactions, no exception;
  - the hint and what was seen are neither printed nor in the AI trace.
- [x] Implement: 3 whole drafts at `ollama.model` (temperature 0.9) -> a judge picks -> one yes / no question per line, "is this backed by what was seen?".
  The prompt asks for the user's mix: short natural reactions plus one absurd excuse or running joke that returns in the last line; no example object
  in the prompt (small models copy it). A hint is taken as true. A game's name that was only guessed isn't said. Commit.

### Task 3: Her voice and her performance

**Files:** Create `pipeline/gameplay_host.py`. Test `tests/test_gameplay_host.py`.

**Consumes:** Task 1's flag, Task 2's comments, `run_episode.prefetch_local`, `tts`, `mouth_track`, `resolve_character`, `settings.layered_voice`.

**Produces:**
- `speak(comments, character, work) -> [{..., "wav": path, "seconds": s, "words": [...]}]`.
- `fit(spoken, total) -> spoken`: no overlap, at least 0.8 s between lines, first starts within 2 s, last ends 0.3-1.0 s before the end.
- `stage(spoken, total, character, side) -> episode dict`: `glance` goes towards the game, so its sign follows the side; comment shots with the quiet shots between them; frames add up to `round(total * 30)`.
- `perform(episode, work) -> frames folder`: Blender as `run_episode` starts it (`FrameWatcher`, log checked for a traceback).

- [x] Tests: `fit` with a line too long for its gap, two lines at one moment, a 5 s video, silence trimmed off a take's end; `stage` frame sum exact
  for 15.0, 30.0 and 89.97 s; quiet shots have `glance` (left of the picture when she is right, and the other way round) and an idle action, comment shots look at the viewer; `mouth` length = the take's.
- [x] Implement. `resolved.json`, `timing.json` and the key live in `build/<key>/her/` (`finish` writes its own `build/<key>/timing.json`); frames in
  `build/<key>/frames`, where Free up disk space finds them (90 s is about 1.7 GB). A half-done set goes on after a restart as in `run_episode`
  (`partial.key`, `_drop_last_frame`, `_resume_frames`). Commit.

### Task 4: Laying her over the game

**Files:** Modify `pipeline/gameplay_host.py`. Test `tests/test_gameplay_host.py`.

**Produces:** `lay_over(cut, frames, spoken, out, side="right", size="normal", captions=...)`. On / quiet / off is applied by `cut` alone.
`placed(box, side, size)`: a box in shares of her 1000×1200 frame -> pixels of the video (right, normal: x = 270 + 1050·fx, y = 975 + 1.05·(1200·fy - 140)).

- [x] Tests with a made-up cut and drawn RGBA frames: her pixels are 5×5 blocks at the place above, the game's own pixels beside her unchanged
  (within encoding noise), `side="left"` mirrors the place, not her; size `small` = 80 %; length equals the cut's; `.part` then `os.replace`.
- [x] Sound: its own `sidechaincompress` values (`duck_mix` only takes about 5 dB off). Tests: game quieter by at least 6 dB while she talks and back within 0.5 s; whole mix -14 LUFS ± 1 with game sound, with a silent
  recording and with `off`; peak <= -1 dB.
- [x] Captions through `run_episode.write_captions` in the user's style (`build` and `desk` fall back to `phrase`), `res` (216, 384), burned onto the
  1080×1920 picture: sharp text with the usual outline (at 1080×1920 the outline would be 1 pixel). The style is resolved first with `caption_look`, then
  passed as `pixel` (an empty style) with our `position`: a style's own position wins otherwise and lands on her chin. No title, overlays, watermark or
  end text. Rows at most 860 wide (clear of the app buttons), lowest one above her ears in every frame.
  Tests: `placed` with one known box; the caption box and the placed face boxes never meet, both sides, both sizes.
- [x] Implement as one second pass; the first cut is then made at crf 14 so nothing is visibly lost. Commit.

### Task 5: One job from upload to finished

**Files:** Modify `pipeline/gameplay.py` (`make`, `main`, `finish`). Test `tests/test_gameplay_make.py` or the file that tests `make` today.

**Produces:** CLI `--character <id|none> --mode player|teasing --side right|left --size normal|small`; `recording.json` keeps them, and the hint,
which is never on the command line (job commands are logged).

- [x] Tests: `--character none` gives exactly part 1's video; each of watch / write / speak / perform / lay_over failing, once with `RuntimeError` and
  once with `SystemExit` (the voice code and a missing Blender leave that way), still gives a video
  in `output/`, with an issue in `_check.json` ("She is missing in this video: ..." or "Her comments are only reactions: ..."); stages report
  Cutting > Writing > Voice > Video; the check says so when the recording has no sound.
- [x] `build/<key>/parts.json` (with how / looked) and `comments.json` are saved and reused for the same `--key`, as is the cut: otherwise a resumed job
  gets other parts and other comments, and her frames never fit. Test: stopped after `write`, run again: no AI call, one entry. (Part 3 edits these files.)
- [x] Fix found in the user's first video: with only calm moments (`exciting` <= 2) the text model isn't asked at all. Then ask it with the calm
  ones that aren't menus, so the parts still tell a small story. Test with 12 calm moments. Commit.

### Task 6: The page

**Files:** Modify `web/gameplay_web.py`, `web/js/gameplay.js`. Test `tests/test_gameplay_web.py`.

- [x] API: `character` must be a main character or `none`, `mode`, `side`, `size` from their lists, `hint` at most 300 characters, written to
  `recording.json`; the others passed as `--name=value`. Missing fields = the active character, `player`, `right`, `normal`: an old open page keeps working.
- [x] Page: Character (main characters, then "No one"), Mode ("She's the player" / "She teases you"), and closed under "More": hint, side, size.
  Character, mode, side and size keep their last choice (`gpKeep`); the hint doesn't. Mode and More are hidden for "No one".
- [x] Browser check at 1280 and 375 px on the dev preview: no sideways scroll, a line icon for each new emoji. Commit.

### Task 7: Notes, whole check, handing over

- [x] README (Gameplay), `pipeline/EGM.md`, `web/js/EGM.md`, `docs/claude-history.md`; `CLAUDE.md` trimmed first, then its Gameplay topic changed; the spec's status and
  its line on her place (the user's choice: at the bottom edge).
- [x] Whole test suite in 6 parts, 3 at a time. A fresh reviewer reads the whole change against the spec and the Review focus.
- [ ] **Ask the user** for one real try in dev (AI + Blender, no other job running): their own recording, both modes. Look at the frames, measure the sound.
  Dev has only the Windows voice: her own voice is first heard in production.
- [ ] Privacy scan of the diff, push, tell the user to update. First production video: they watch it, the log and check are read.
