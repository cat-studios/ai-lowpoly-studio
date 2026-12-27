# Gameplay tab, part 1: Upload and cut - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development, task by task. Steps use `- [ ]`.

**Status 2026-12-27:** the code of tasks 1-13 is in, in fewer commits than planned; the boxes below weren't ticked along the way. Still open: the update
and the tries in production. Where this plan and the code differ, the code and the `EGM.md` tables win ("Gameplay part 1" in `docs/claude-history.md` says why).

**Goal:** the user uploads a raw recording, or picks a Steam recording, and by itself gets a finished vertical video of its best
parts, with names blurred and game sound, as an ordinary entry on the Videos page. No character yet.

**Architecture:** the server only stores recordings in `recordings/<id>/` and starts one job, `pipeline/gameplay.py make`. That job
measures (ffmpeg), looks (this PC's Ollama), chooses, and cuts everything in one ffmpeg encode. A Steam recording is first joined
into the same folder, so everything after that is one path. Each AI step can fail alone: the measurements then choose.

**Tech stack:** Python 3.15 stdlib, ffmpeg / ffprobe 9, Ollama over `llm.chat_json`, plain JS. Whisper from the existing
`tools/voice-venv` (production only). No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-26-gameplay-tab-design.md` (the authority). Part 1 of its "Order of work".

## Global constraints

- Output 1080×1920, 30 fps, H.264 `yuv420p` (tv range), AAC 48 kHz, `+faststart`, -14 LUFS. No VHS filter, no captions.
- No upload limit. A full disk is refused with the space needed and the space left. A broken upload goes on where it stopped.
- Footage stays on this PC: only its own Ollama sees stills **or the descriptions made from them**, also with cloud AI or the big server on.
- **Stills are never kept (the user):** not in the logs, not in the trace, not on disk after the job. The log says only that pictures were looked at.
- Steam's folder is only read. The studio never deletes a recording by itself; removing = `recordings/.trash`.
- Never load a whole recording or joined file into memory: copy in blocks of at most 1 MB.
- `recordings/` is gitignored. Tracked files hold no private paths, user names, Steam ids, addresses or real footage: tests make
  their media with ffmpeg `testsrc2` / `sine` in a temporary folder and never touch the real Steam folder, Ollama or GPU.
- Time limits in the job use `awake`, never `time.time()`. ffmpeg gets `-nostdin` (except where stdin is the input).
- Nothing is posted by itself. Emoji in labels become line icons (`EMOJI_ICON` has 🎮 and ✂). No page scrolls sideways at 375 px.
- Before each commit: `python -m unittest discover tests`. Commit straight on `main`, **only the files of the task**
  (`git add <files>`: other work may be open in this tree), push after each task. No test on :8765.
- Not in part 1: character, mode, hint, comments, captions, editor, preview copy of the raw recording.

## Already there: use it

| Need | Existing |
|---|---|
| Routing to an area module | `server.AREAS` -> `handle(h, method, parts)`; PIN, Origin and errors are done before it |
| Body to a file in 1 MB blocks | `Handler.body_to_file` (limit `MAX_UPLOAD` 300 MB **per request**, fine for pieces) |
| Job, progress, retry, resume after a restart, gaming mode freeze | `submit(Job(...))`, `progress.report`, `jobsave`, `gaming` (nothing to add) |
| Encode with progress, loudness | `run_episode.encode_with_progress(cmd, cwd, seconds, lo, hi)`, `run_episode.measure_lufs(cmd, chains, mix, ffmpeg, cwd)` |
| Vision and text calls, JSON answer | `llm.chat_json(url, model, system, user, temperature, images=)` |
| Videos list | `videos_web.list_videos` shows any `output/<key>.mp4`; `_cover.jpg`, `_check.json`, `labels.json` are optional |
| Trash and sizes | `storage_web.GROUPS`, `TRASH_DIRS`, `_size`; `settings.write_json` / `read_json` |
| Page parts | `watchJob`, `jobLine`, `openModal`, `uiConfirm`, `pageOpen`, `guard`, `options`, `fmtBytes` |

Three gaps found: (1) without an episode a post's title is the bare file name (`postiz.episode_for`) and Stats counts the video as
the kind `what_if` (`stats._about`): Task 4. (2) Nothing in `llm.py` forces local; text goes to the cloud or big server when set: Task 7.
(3) `Handler.body_to_file` always starts a new file: Task 2.

## Measured on 2026-12-26 (two real 10 min HEVC 1080p recordings, CPU only)

- Keyframes only (`-skip_frame nokey`) + `signalstats` (YDIF = movement, YAVG = light): 5-8 s for 10 min alone, 20 s while the PC was
  busy. Every frame: 7-14 s for **2** min. Sound per second (`astats`): 1-2 s for 10 min.
- **Target: a 2 h recording is measured in under 4 min on a busy PC, about 1.5 min on a free one.** Steam has a keyframe every 3 s.
- Of the 8 best moments of the slow trial method the fast one found 8 and 5. So more candidates are watched (up to 40, 2-3 s each).
- Black loading screens scored high: they are left out by light.
- Three parts (18 s) with a pixelated box, crop and scale in one encode: 14 s.
- Steam: a piece's own timestamp (`start_time` of init + piece) is the time since `bg_<...>_<date>_<time>` began, also in clips and
  when the first number isn't 1. The feed of the video through stdin with a small joined audio file works.

## Review focus

1. A phone upload breaks off at 80 % and the page is reloaded: it goes on, and the bytes are right (Task 2, `test_goes_on_after_a_break`).
2. A Steam recording whose first pieces are gone, or that loses one while it is joined (Task 5, `test_first_pieces_gone`, `test_a_piece_vanishes`).
3. Footage leaves the PC because cloud AI is on (Task 7, `test_never_leaves_this_pc`).
4. A recording without sound, or without any AI, still gives a video, and no sound is said at the start (Task 3, `test_silent_is_said_first`; Task 8, `test_ai_off`).
5. The blur sits in the wrong place after the crop, so a name stays readable (Task 11, `test_blurred_before_the_crop`).

## Files

**New**
- `pipeline/gameplay.py`: the job: probe, measure, candidates, watch, choose, crop, cut, finish. CLI `make`.
- `pipeline/steamrec.py`: Steam's recordings: find, list, names, achievements, still, join. Only reads there.
- `pipeline/gamenames.py`: where a game shows other players' names: ready list, the user's boxes, the filter.
- `pipeline/listen.py`: what is said around the candidates (runs in voice-venv).
- `web/gameplay_web.py`: `/api/gameplay`. `web/js/gameplay.js`: the page.
- `tests/test_gameplay.py`, `test_gameplay_web.py`, `test_steamrec.py`, `test_gamenames.py`, `test_gameplay_js.py`; `tests/gamemedia.py` (generated clips).

**Changed:** `web/server.py` (area, lane, `body_to_file(at)`), `web/index.html` (nav, script), `web/style.css` (few rules),
`web/storage_web.py` + `web/js/settings.js` (disk group, Steam folder), `pipeline/settings.py`, `pipeline/llm.py` (`only_here`),
`pipeline/postiz.py`, `pipeline/stats.py`, `pipeline/learn.py`, `.gitignore`, the docs.

## Data

`recordings/<id>/recording.json` (`id` = `slug(name)[:40]` + `_` + 8 hex of sha1 over name|size|modified, or over the Steam id):
```json
{"id": "", "name": "", "size": 0, "modified": 0, "added": 0, "file": "source.mkv", "game": "", "steam": "", "seconds": 0.0,
 "w": 0, "h": 0, "tracks": [{"index": 0, "title": ""}], "silent": false, "achievements": [{"at": 0.0, "name": ""}], "videos": ["<key>"]}
```
No `seconds` = the upload or join isn't finished (`source.part` grows). `found.json` beside it keeps the measured and watched moments:
`{"game": "", "moments": [Moment]}`, used again when the game name is the same.

- **Moment** `{"at": s, "score": float, "achievement"?: str, "said"?: str, "seen"?: Seen}`
- **Seen** `{"screen", "changed", "result", "exciting": 0-10, "scoreboard": bool}`
- **Part** `{"start": s, "end": s, "crop": 0-1, "whole": bool}` (`whole` = blurred all over). **Box** `{"x","y","w","h"}`, 0-1 of the full picture.
- Video key: `gameplay_<slug of game or name, 30>_<yymmdd_HHMMSS>`. The prefix is how Stats knows it; the time keeps a deleted
  video's post records from landing on a new one.

---

## Task 1: a recording file becomes a vertical video of its liveliest parts

**Files:** new `pipeline/gameplay.py`, `tests/gamemedia.py`, `tests/test_gameplay.py`.

**Interfaces (produced)**
- `gamemedia.clip(path, seconds=60, burst=(30, 33), sound=True, size="640x360", black=None, tracks=1)`: grey and quiet, moving and loud in
  `burst`, black in `black`; keyframe every second.
- `probe(path) -> {"seconds", "w", "h", "tracks"}` (turned phone videos: w / h as seen); not a video = `ValueError`.
- `measure(path, seconds, tracks=(0,), tick=None) -> {"loud": [dB], "move": [0-255], "light": [0-255]}`, one value a second each.
- `candidates(m) -> [Moment]` best first. `LENGTHS = {"15-30": (15, 30), "30-60": (30, 60), "60-90": (60, 90)}`; `BEFORE, AFTER = 3, 5`.
- `pick(moments, length, seconds) -> [Part]` in the order of the recording.
- `cut(path, parts, out, info, sound="on", tracks=(0,), work=None, lo=0.7, hi=0.97)`; `sound` on / quiet / off.

- [ ] Write the failing tests:
  - `probe`: 60 ± 0.1 s, 640×360, one track; a text file named `.mp4` raises `ValueError`; a clip with `-display_rotation 90` gives 360×640.
  - `measure`: three lists of 60; `max(range(60), key=loud.__getitem__)` in 30..33 and the same for `move`; without sound `loud == [-90.0] * 60`.
  - `candidates`: the first is within 2 s of 30..33; no two closer than 9 s; none with `light < 20` (clip with `black=(45, 55)`);
    a 2 h list of made-up numbers gives at most 40.
  - `pick`: "30-60" on moments every 20 s: total 30-60 s, `start >= 0`, `end <= seconds`, sorted, no overlap (closer ones become one part);
    a recording of 25 s = one part `0..25`; no moments = parts spread evenly, never an empty list.
  - `cut` with two parts: ffprobe says 1080×1920, 30 fps, `yuv420p`, one aac track of 48000, `abs(duration - sum) < 0.1`, sound and
    picture within 0.1 s; `measure_lufs`-style reading -14 ± 1.5 for on, at least 8 lower for quiet, silent for off; the clip without sound works
    and has a silent track; a 360×640 source works; two tracks with `tracks=(0, 1)` are both heard.
- [ ] Run `python -m unittest tests.test_gameplay`: fails with `ModuleNotFoundError: gameplay`.
- [ ] Implement. Choices:
  - Movement: `-skip_frame nokey ... scale=96:54,format=gray,signalstats,metadata=print`, a keyframe's value counts for the seconds since the one before.
    `# shortcut: a recorder with a keyframe every 10+ s is measured coarsely, decode every frame for those when it matters`.
  - Score: each list minus its median over ±30 s, divided by its spread, loud + move (the trial's method); count `min(40, max(6, seconds // 25))`.
  - `cut`: one ffmpeg run, `-ss -t -i` per part, `fps=30`, crop `min(iw,ih*9/16)` : `min(ih,iw*16/9)`, `scale=1080:1920:out_range=tv`, `concat`; each part's
    sound padded and trimmed to its length with 0.05 s fades (no clicks). Gain as in `run_episode` (measured once, one fixed gain + limiter); quiet = 10 dB less.
    Written in `work`, then moved to `out`: a stopped job never leaves half a video in `output/`.
- [ ] Run again: OK. Look at one frame of a real cut only if a working copy is at hand; no encode over 20 s.
- [ ] Commit `🎮 Gameplay: measure a recording and cut its liveliest parts to 9:16`.

## Task 2: uploads without a limit that go on after a break

**Files:** new `web/gameplay_web.py`, `tests/test_gameplay_web.py`; `web/server.py`, `.gitignore` (`recordings/*`).

**Interfaces**
- `Handler.body_to_file(self, dest, at=0)`: `at > 0` writes on from there. All callers today stay as they are.
- `"gameplay_web": ("gameplay",)` in `AREAS`. `RECORDINGS = SV.ROOT / "recordings"` read when called (tests patch `ROOT`).
- `POST /api/gameplay/upload {name, size, modified}` -> `{"id", "have", "ready"}`. `PUT /api/gameplay/upload/<id>?at=<n>` (raw piece) -> the same.
- `need_room(bytes)`: `ValueError` "Not enough room: this needs X GB, Y GB is free" when `free < bytes + 5 GB` (my call: 5 GB to work in).
- `VIDEO_EXT = .mp4 .mov .m4v .mkv .webm .avi .flv` (no `.ts`: ffmpeg lands on a later key picture there). Ids match `[a-z0-9_]{1,60}`.

- [ ] Failing tests (server on port 0, as in `test_visuals_web.py`):
  - `test_goes_on_after_a_break`: a generated clip in pieces of 100,000 bytes; one request says `Content-Length` 100,000, sends 40,000 and closes; asking
    `upload` again with the same three values gives the same `id` and `have` = what the file on disk has; the rest is sent; the file's bytes equal the original's;
    `recording.json` has `seconds`, `tracks`, `silent: false`.
  - The wrong `at` = 409 and the file is unchanged. Two different ids can grow at once.
  - A finished one asked for again: `ready: true`, no bytes needed.
  - `mock disk_usage` with too little: 400, both numbers in the message, no folder made. Only what is still missing is asked for.
  - A `.mp4` of random bytes: at the last piece 400 "couldn't read this as a video", and the folder is in `recordings/.trash`.
  - `.exe`, size 0 and ids like `../x` are refused. The older callers' `body_to_file(dest)` still replaces an existing file.
- [ ] Run `python -m unittest tests.test_gameplay_web`: fails with "unknown API call".
- [ ] Implement. The file's size on disk is the only truth for `have` (nothing to keep in step). One lock per id around a piece. When complete:
  `source.part` -> `source.<ext>`, `probe`, `silent`. `silent(path, seconds, tracks)` in `gameplay.py`: `volumedetect` on 10 spots of 5 s, all under
  -60 dB; quick also for 2 hours.
- [ ] Run: OK, with `tests.test_who_may_ask`. Commit `🎮 Gameplay: uploads of any size that go on after a break`.

## Task 3: the Gameplay page: drop a file, get a video (first thing the user can use)

**Files:** `pipeline/gameplay.py` (CLI), `web/gameplay_web.py`, `web/server.py`, new `web/js/gameplay.js`, `web/index.html`, `web/style.css`,
`tests/test_gameplay_web.py`, `tests/test_gameplay_js.py`.

**Interfaces**
- CLI `gameplay.py make <recording id> --key <key> --game <g> --length 30-60 --sound on --tracks 0`, prints `VIDEO=<key>`. Stages by name:
  "Watching the game", "Best parts", "Cutting". `make(rid, key, game, length, sound, tracks, root=ROOT) -> Path`.
- `GET /api/gameplay` -> `{"recordings": [recording.json + "job": id | null], "games": [str], "free": bytes}`, newest first; unfinished uploads
  with `have`. `POST /api/gameplay/make {id, game, length, sound, tracks}` -> `{"job": Job, "note": str}`. `DELETE /api/gameplay/<id>` -> to `recordings/.trash`.
- Job kind `gameplay`, `result {"video": key, "recording": id}`, lane `render` (`lane_of`): one heavy job at a time; "other" would wait behind a whole auto-make batch.
- JS: `pageGameplay`, `gpUpload(file, {onProgress})`, `GP_PIECE = 16 MB`, `localStorage lp_gameplay {length, sound}`.

- [ ] Failing tests:
  - `make` on a generated 60 s clip: `output/<key>.mp4` exists, `videos` in `recording.json` has the key, `found.json` is written; a second run with the same
    game doesn't call `measure` again (mock), with another game it keeps the measured part and only looks again.
  - Web: `make` submits a job with this command, kind and lane; an unknown length or sound, tracks not in the recording, an unfinished recording = 400.
  - `test_silent_is_said_first`: `silent: true` -> the answer of `make` has the note "This recording has no sound. The video is made without game sound."; the note is there before any job has run.
  - `DELETE` while its job is queued or running = 400; else the folder is in `recordings/.trash` and the finished video stays.
  - JS in Node (`js()` as in `test_pages_js.py`): `gpUpload` with a fake `fetch` that fails once after the second piece asks `upload` again and goes on from the
    server's `have`; it gives up with a message after 20 failures in a row; file names are escaped; the length and sound chosen last come back.
- [ ] Run both files: fail (`gameplay.js` missing, 404 for `make`).
- [ ] Implement. The page, top to bottom: drop field + file button; Game (text field with a `datalist` of games used before), Length, Sound; the recordings
  with date, length, size, buttons **Make a video** and 🗑; under a running one the `watchJob` line, when done the video itself and "Open on the Videos page".
  Dropping a file uploads and then starts by itself. `beforeunload` warns only while a file is being sent; another page of the studio doesn't stop it.
  Tracks: checkboxes on a recording's row only when it has more than one; the first is ticked (my call: OBS puts the whole mix there), a remake uses the others.
- [ ] Run: OK. Browser check on `studio-dev` :8766 with a generated clip: upload, reload in the middle, choose the file again, finished video plays; same at 375 px.
- [ ] Commit `🎮 Gameplay: the page, from a dropped recording to a finished vertical video`. **The user can try this one.**

## Task 4: an ordinary entry: name, cover, check, posting, Stats

**Files:** `pipeline/gameplay.py` (`finish`), `pipeline/postiz.py`, `pipeline/stats.py`, `pipeline/learn.py`, `tests/test_gameplay.py`, `tests/test_stats.py`, `tests/test_postiz.py`.

**Interfaces:** `finish(key, title, parts, moments, issues, root=ROOT)` writes `output/<key>_cover.jpg` (1080×1920, the frame of the best moment),
`output/<key>_check.json` `{"issues": [...]}`, `labels.json`, `build/<key>/timing.json` `{"total_frames", "fps"}` (Stats' length).
Title: "`<game>`: best moments" or "Gameplay, 26 December".

- [ ] Failing tests:
  - After `make`, `videos_web.list_videos()` has the key with `thumb`, `check`, and `/api/videos` shows the title; `delete_video` moves all of its files.
  - `igpost.spec_problems(igpost.probe(mp4), size) == []`; `ytpost.problems` and `ttpost.problems` the same.
  - `postiz.episode_for("gameplay_x_261226_120000")` with a label: `{"title": <label>, "shots": []}`; without a label as today.
  - `stats.facts(key)` has `template == "gameplay"`, `title` = the label, `seconds` = the video's; a key without the prefix stays `what_if`.
  - `learn.scores` leaves rows of the kind `gameplay` out: they would teach the writer about scripts and lengths that don't exist.
  - An existing `labels.json` keeps its other names.
- [ ] Run: fails on the missing cover. Implement (write labels with `settings.write_json`). Run with `test_stats`, `test_learn`, `test_postiz`: OK.
- [ ] Commit `🎮 Gameplay videos: cover, name, posting texts and Stats like any other`.

## Task 5: Steam recordings: find, list, join

**Files:** new `pipeline/steamrec.py`, `tests/test_steamrec.py`; `pipeline/settings.py` (`"gameplay": {"steam_folder": ""}`).

**Interfaces**
- `steam_root() -> Path | None` (registry `HKCU\Software\Valve\Steam`, `SteamPath`). `folders(root=None, extra="") -> [Path]`: every `userdata/*/gamerecordings`, every
  `BackgroundRecordPath` in `userdata/*/config/localconfig.vdf` (`\\` unescaped), and `extra` from Settings; existing ones, each once.
- `listing(folders, names) -> [{"id", "kind": "recording"|"clip", "appid", "game", "at", "seconds", "size", "folder"}]`, newest first; `id` = `bg_...` or `clip_....bg_...`.
  Shorter than 15 s is left out (a changed window size leaves many of a few seconds). `game_names(root) -> {appid: name}` from every library in `libraryfolders.vdf`.
- `still(rec, out)`: a clip's `thumbnail.jpg`, else a frame of the middle piece.
- `join(rec, dest, tick=None) -> {"start": s}`: `dest` = one `.mkv`; `start` = the time of the first piece since the recording began.
- `achievements(rec, start, seconds) -> [{"at", "name"}]`.

- [ ] Failing tests. The fake Steam: `ffmpeg -f dash -seg_duration 3 -use_timeline 0 -use_template 1` writes the very same file names; ids like `111`, game "Some Game":
  - `folders`: the default and the moved one from a hand-written vdf, without doubles; no Steam = `[]`; a missing drive is skipped.
  - `listing`: right name, date and length from `PT1H46M7.48S` / `PT21.0S` (no `mediaPresentationDuration`, as while still recording: pieces × 3 s);
    a broken or empty folder is skipped; an unknown appid gives `game: ""`.
  - `test_first_pieces_gone`: pieces 1 and 2 deleted from both streams, 21 s: the joined file has 15 ± 0.5 s, picture and sound start within 0.1 s, `start` = 6 ± 0.1.
  - `test_a_piece_vanishes`: `open` of the third piece raises `FileNotFoundError`: what came before is kept and the join ends well; when it is the first piece, it goes on with the next.
  - The folder's names, sizes and times are the same before and after everything here.
  - No file is read in more than 1 MB blocks (a mock on `read` notes the sizes).
  - `achievements`: a timeline that began 4 s before the recording, entry at 10,000 ms, `start` 0 = at 6.0; `start` 3 = at 3.0; outside the length is dropped; other entry
    types and a file without `entries` are fine; of two timelines the newest that began before the recording counts.
- [ ] Run `python -m unittest tests.test_steamrec`: fails (`ModuleNotFoundError`).
- [ ] Implement. `join`: sound pieces into a small temporary mp4 on disk, then `ffmpeg -i pipe:0 -i <sound> -c copy -avoid_negative_ts make_zero -f matroska` with the
  picture's pieces written to stdin one after the other (no second 7 GB copy, no long command line, one file open at a time). Only numbers both streams have, the last run without a gap.
  Times: both names carry the same clock (UTC, seen while building), so `at = ms / 1000 - (recording's name - timeline's name) - start`.
- [ ] Run: OK. Commit `🎮 Gameplay: reads Steam's own recordings and joins a working copy`.

## Task 6: pick a Steam recording on the page

**Files:** `web/gameplay_web.py`, `web/js/gameplay.js`, `web/js/settings.js`, `pipeline/gameplay.py`, their tests.

**Interfaces**
- `GET /api/gameplay/steam` -> `{"items": [listing without "folder"], "found": bool}`; `GET /api/gameplay/steam/<id>/picture` (kept in `build/gameplay_thumbs/`).
- `POST /api/gameplay/make {steam: <id>, ...}`: makes `recordings/<rid>/recording.json` with `steam`, then the same job. `make` joins when there's no source yet
  (stage "Fetching the recording"), then `probe`, `silent`, `achievements`.
- `steamrec.silent(rec)`: the same rule as in Task 2 on 10 sound pieces, so the note is there before the join.

- [ ] Failing tests: the list never contains a path; an id not in the list (also `..`) = 404; `make` refuses without room for all pieces + 5 GB; the game's name fills `game` when the
  box is empty and what the user typed wins; picked twice = one folder, joined once; a silent recording gives the note at once; stopped during the join and run again = whole
  file (`source.part` is started over, never taken as finished); an achievement is always in the parts, up to the length.
  JS: the popup shows game, date, length, picture; without Steam it says where to set the folder.
- [ ] Run: fail. Implement: button "Pick a Steam recording" beside the drop field, a popup with cards (`pageSlice` 24 a page, pictures `loading="lazy"`). A click = the recording is chosen and
  the job starts. Settings -> Making videos: tab "🎮 Gameplay", one field "Steam recordings folder (empty = Steam's own setting)".
- [ ] Run: OK. Browser check with a fake Steam folder set in dev's Settings; phone size too. Commit `🎮 Gameplay: pick a Steam recording`.

## Task 7: only this PC's AI sees footage

**Files:** `pipeline/llm.py`, `tests/test_cloud.py`.

**Interface:** `with llm.only_here():` ... calls inside go to this PC's Ollama or fail with `llm.LocalOff`, for pictures and text.

- [ ] Failing test `test_stills_are_not_logged`: a call inside `only_here` with `images=` writes no picture into `logs/trace` (`studiotrace.save_image`
  isn't called) and the event's text says how many pictures were seen; a call outside still saves its pictures as today. Wire it where
  `_trace_ai` calls `studiotrace.messages_for`.
- [ ] Failing test `test_never_leaves_this_pc`: cloud on with key and models, big server on with scope "text": inside, `chat_json` with and without `images` never calls
  `openrouter_chat`, and `_req` only gets the local address; `ollama.url` on another machine = `LocalOff`, nothing sent; `ai.local` off = `LocalOff`; when the local call fails, no other is
  tried; outside, and after an exception inside, routing is as before.
- [ ] Run `python -m unittest tests.test_cloud`: fails (`no attribute 'only_here'`). Implement as a `contextvars` flag like `job()`, checked first in `_chat_routed` with `_this_pc`.
- [ ] Run with `test_bigserver`, `test_gaming`: OK. Commit `🔒 AI calls that must stay on this PC`.

## Task 8: the AI watches, and the best parts tell a small story

**Files:** `pipeline/gameplay.py`, `tests/test_gameplay.py`.

**Interfaces**
- `stills(path, at, seconds) -> [base64 JPEG]`: 5, 1.5 s apart from `at - 2`, 768 px wide, inside the recording.
- `look(path, moments, game, info, cfg, tick) -> moments` with `seen`. `seen(raw) -> Seen | None`: only known keys; `result` one of won, died, hurt, reward, menu, playing,
  unclear (else unclear); `exciting` a number 0-10 (text "8" too, else 0); texts at most 160 characters; `scoreboard` only when really `true`.
- `choose(moments, length, seconds, game, cfg) -> ([Part], how)`; `how` = "ai" or "measured".

- [ ] Failing tests (mock `llm.chat_json`):
  - The game's name is in the prompt when given; without it the prompt asks only for the kind of game, and no answer's name reaches title, label or log line.
  - `seen` on odd answers: extra keys (`"died": false`), a list, `null`, `"exciting": "high"`, `result: "victory"`.
  - Menus and `exciting <= 2` are left out; when that leaves nothing, the measured ones stay. An achievement stays whatever was seen.
  - A `scoreboard` moment is left out; with an achievement in it the part gets `whole: true`.
  - `choose`: the model's `{"parts": [3, 1, 3, 99]}` = moments 1 and 3 in the recording's order, filled up by excitement to the shortest length, cut to the longest, the last chosen part (the ending) kept.
  - `test_ai_off`: `LocalOff`, a timeout, no such model or nonsense at the first or fifth moment: `make` still gives a video; the check says "picked by sound and movement only" (info).
    After 2 failures in a row the rest isn't asked.
  - Every call happens inside `only_here` (the mock looks at the flag).
- [ ] Run: fail. Implement: the trial's prompt with `"scoreboard": true if a list of player names fills the screen` added; vision model `ollama.vision_model`, text model `ollama.model`, one
  text call. Rank without AI = the measured score. Part order is always the recording's (my call: a game that jumps back in time confuses).
- [ ] Run: OK. Commit `🎮 Gameplay: the local AI watches the candidates and picks a small story`.

## Task 9: what the user says counts too

**Files:** new `pipeline/listen.py`; `pipeline/gameplay.py`, `tests/test_gameplay.py`.

**Interface:** `listen.py jobs.json` in voice-venv: `[{"wav", "out"}]` -> each `out` = `{"text": str}` (faster-whisper `base.en`, `import torch` first, as in `local_tts.py`; CPU when there's no CUDA).
`heard(path, moments, info, work) -> moments` with `said` (at most 200 characters); `EXCITED` = no way, oh my god, what the, let's go, holy, oh no, come on, yes yes.

- [ ] Failing tests (mock `awake.run`): "no way" adds 1.0 to the score, other words 0; `said` is in the choice's prompt; no voice-venv, a crash or a time-out (300 s) = the moments unchanged; a silent
  recording isn't listened to.
- [ ] Implement: only the 8 s around each candidate (a 2 h recording = about 5 min of sound; my call). Run: OK. Commit `🎮 Gameplay: "no way" counts`.

## Task 10: the crop follows the action

**Files:** `pipeline/gameplay.py`, `tests/test_gameplay.py`.

**Interface:** `crop_x(path, start, end, info) -> float` 0-1 (0.5 = middle), stored as the part's `crop`, used by `cut`.

- [ ] Failing tests: movement only in the right quarter: over 0.8; all over or none: exactly 0.5; a bit more on one side: 0.5; an upright recording: 0.5; the finished picture shows the coloured block that
  moves at the right.
- [ ] Implement: 96×54 grey at 4 fps of this part only, differences per column, the 9:16 window with the most movement wins only with at least twice the middle's. One crop a part, no panning. Run: OK.
- [ ] Commit `🎮 Gameplay: the crop goes where the action is`.

## Task 11: other players' names are blurred

**Files:** new `pipeline/gamenames.py`, `tests/test_gamenames.py`; `pipeline/gameplay.py`.

**Interfaces**
- `boxes(game, root) -> ([Box], where)`, `where` = "yours", "ready" or "usual". Yours are in `recordings/boxes.json` `{<game, lower case>: [Box]}`; an empty list of yours = nothing to blur.
- `USUAL` = top right `(.70, .02, .29, .28)`, top left `(.01, .02, .29, .28)`, bottom left `(.01, .58, .34, .34)` as x, y, w, h.
- `READY` (start values, my call, to be checked against real frames): Minecraft bottom left + `(.30, .02, .40, .45)` (player list); Roblox top left + top right; Fortnite, Valorant, Counter-Strike 2 and
  Call of Duty top right + bottom left. Found by whole words in the name ("Call of Duty®: ..." too).
- `chain(label_in, label_out, boxes, w, h) -> str`: filters on the full picture.

- [ ] Failing tests:
  - `boxes`: yours > ready > usual; names with other case and signs; a broken `boxes.json` = as if none, a copy kept (`settings.read_json`).
  - `chain`: inside a box of a `testsrc2` picture neighbouring pixels in 24 px blocks are the same, outside every pixel is as before; boxes at the edge, 1 % small and overlapping ones work with odd sizes (853×479).
  - `test_blurred_before_the_crop`: a white word at x 0.75, `crop` 1.0: in the 1080×1920 result its place has no sharp edge; without boxes it does.
  - `whole: true` blurs the whole part and only that one.
  - `make`: "usual" gives the check `{"level": "warn", "kind": "names", "what": "Check for names: ..."}`, "ready" and "yours" don't.
- [ ] Run: fail. Implement: crop, scale down to blocks of about 24 px, scale up with `neighbor`, overlay: works for any size (`boxblur` refuses small boxes) and fits the studio's look. Run: OK.
- [ ] Commit `🎮 Gameplay: other players' names are blurred`.

## Task 12: draw the boxes for a game once

**Files:** `web/gameplay_web.py`, `web/js/gameplay.js`, `web/style.css`, their tests.

**Interfaces:** `GET /api/gameplay/<id>/still?at=<s>` (JPEG, 960 px wide), `GET /api/gameplay/boxes?game=` -> `{"boxes", "where"}`, `PUT /api/gameplay/boxes {game, boxes}`. JS `gpBoxes(rec)`, `gpBox(a, b) -> Box`.

- [ ] Failing tests: at most 12 boxes, numbers 0-1, clipped to the picture, `NaN` / text / no game = 400; saved for "Some Game" and read for "some game "; a still past the end = the last frame; `gpBox` gives the
  same box in all four drawing directions.
- [ ] Run: fail. Implement: button "Names" on a recording's row (asks for the game's name first); a popup with a still, a slider for the time, drag = a new box, tap a box = away, "Usual places"
  brings them back. Pointer events with `touch-action: none` on the picture, so it works with a finger. Saving says: used from the next video of this game, press Make a video again for this one.
- [ ] Run: OK. Browser check with mouse and at phone size. Commit `🎮 Gameplay: mark once where a game shows names`.

## Task 13: disk space, docs, whole check

**Files:** `web/storage_web.py`, `web/js/settings.js` (`DISK_GROUPS`), `tests/test_storage.py`, `README.md`, `CLAUDE.md`, `docs/claude-history.md`, the three `EGM.md`.

- [ ] Failing tests: group `recordings` counts `recordings/*/` without `.trash` and `boxes.json`; its button moves them to `recordings/.trash` (in `TRASH_DIRS`, so Empty the trash frees it); `boxes.json` stays; a
  folder with an unfinished upload changed in the last hour stays, and so does one in use. Update the existing size test.
- [ ] Implement `_recordings` with `action: "trash"`. Run: OK.
- [ ] Docs: README (a Gameplay section, Steam, names, "look before you post"); CLAUDE.md: the topic's bullets **and** the gameplay exception to the content rule, by shortening others (it has 49,971 of 50,000
  characters); history: the measured numbers above; EGM tables: modules, routes, `recordings/`.
- [ ] `python -m unittest discover tests`: OK, nothing skipped that ran before. A second agent reviews all commits of this part against the spec.
- [ ] Tell the user to update. In production, when they ask: one Steam recording, one phone upload, one with sound off; check frames, loudness (-14 ± 1), time for a long recording against the target, names, and
  that 🔎 Logs shows "this PC's Ollama" for each look.
- [ ] Commit `🎮 Gameplay part 1: disk space and docs`.

---

## Self-review against the design

| Design | Task |
|---|---|
| Upload and done, any size, goes on, full disk refused | 2, 3 |
| Steam: list, name, both folders, Settings, only read, late first piece, achievements, no sound said first | 5, 6 |
| Optional Game box, games used before, a guessed name never said | 3, 8 |
| Measured > speech > watching > choice; works without AI | 1, 9, 8 |
| Crop: middle unless the movement is clearly elsewhere | 10 |
| Names: ready list, own boxes, usual corners + "check for names", scoreboards | 11, 12, 8 |
| Sound on / quiet / off, choice per track | 1, 3 |
| Footage stays here | 7, 8 |
| Own folder, gitignored, disk entry, gaming mode, phone width, no dependency | 2, 13, 3 |
| Ordinary video: posting, covers, Stats | 4 |
| Character, mode, hint, comments, captions / editor, preview copy | parts 2 / 3 |

Known limits: stills miss what happens between them; a name outside the boxes stays readable; the descriptions the AI writes stay in the logs
(not the stills).
