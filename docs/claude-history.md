<!-- Low Poly Studio: the full dated notes up to 2026-12-15 (the old CLAUDE.md, word for word). Not loaded automatically.
Where they disagree with CLAUDE.md or the code, those win. Search by function name, date or zz_check name; new stories go at the end. -->

# Low Poly Studio - notes for AI assistants

Automated pipeline + local web app that turns a short script into a vertical (1080×1920) Instagram Reel in an
N64 / VHS low-poly style, starring the user's VRoid **catgirl** (the character system is generic: catgirl is just
the active profile; other main characters can join a video as co-stars). The user writes or AI-generates
"What if…?" scripts; everything after that is automated.
README.md is the user-facing guide; this file is the developer map. Keep both up to date when you change things.

## Run it

```powershell
python web/server.py --lan          # web app on :8765 (LAN for the user's phone); or start-studio.bat
python pipeline/run_episode.py episodes/<id>.json [--fresh-voice] [--no-render] [--no-tts]
python pipeline/make_set.py [--idea "haunted bakery"] [--where inside|outside] [--light day|sunset|night] [--ai auto|off] [--comfy required|auto|off] [--replace <id>]
python pipeline/music_gen.py --style "lofi chill" --seconds 60 [--engine auto|ace|synth]
python pipeline/sfx.py              # (re)synthesise the 24 built-in sounds
python pipeline/run_episode.py episodes/<id>.json --preview storyboard|rough   # quick look, output/previews/
python -m unittest discover tests   # quick tests (director, script cleanup, cutaways, ideas filter) - run before pushing
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python pipeline/prepare_character.py -- assets/characters/<x>.vrm --out assets/characters/<id>.blend
```
- `--no-tts` = no voice; `--no-render` re-encodes existing frames (the web app's "Re-apply look only" =
  `reuse_frames`) - only when the shots are the same as in that render (it stops otherwise).
- Checking Blender code without rendering: an episode with `"_no_render": true` builds the whole scene,
  animation, cast and cameras and writes `timing.json`, but no frames. Use it (on a copy in the scratchpad) to
  test `blender_*.py` changes when the user hasn't asked for a render. `run_episode` stops after the Blender
  build(s) with "Build check done" (multi-scene episodes build every scene).
- **Development vs production (since 2026-11-24):** this folder (`%USERPROFILE%\git\ai-lowpoly-studio-dev`, a git
  repo pushed to GitHub, branch `main`) is the development copy - all code changes happen here. The user's
  production install is a separate folder, `%USERPROFILE%\ai-lowpoly-studio` (started with its own
  `start-studio.bat`, port **8765** with `--lan`, holding their characters, voices, sets, videos and settings).
  **Test scenes and test videos run in production** (the user's decision, 2026-11-25: the dev copy lacks voice-venv
  and their assets, so tests there hit errors): push the change, ask the user to `git pull` there and restart, then
  test on :8765. Never edit production code, and never pull or restart it yourself; they move changes over:
  production is a clean clone of the same GitHub repo (`main`), so the route is dev branch → merged into `main` on
  GitHub → `git pull` in production → restart the studio. All personal data is gitignored, so a pull never touches
  it - keep it that way when adding new data folders (add them to `.gitignore`). Never run `git clean` there.
- Preview servers for Claude's browser pane (`.claude/launch.json`): `studio-dev` (:8766) and `studio-check`
  (:8767), for checking the web pages of dev code. Don't start a server on :8765 - that's production (already
  running from its own folder; test videos go through it, see above).
- **The server imports pipeline modules once - restart it after editing any `.py`** (web files are re-read per
  request; reload the page with a cache-busting query like `?v=N`). A 404 on a new route = not restarted yet.

## Environment (Windows 11, PowerShell)
- **Python 3.15** (`python`) runs the pipeline and server - stdlib only, no pip deps (except `edge-tts`).
- **tools/voice-venv** = Python 3.11 with chatterbox-tts, torch 2.6.0+cu124 (CUDA - the pip default was CPU and
  had to be force-reinstalled), faster-whisper, Pillow. Used for local TTS (`local_tts.py`), icons, `sprite_cut.py`
  and `picture_colors.py`.
- **Blender 5.3** at `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, run headless with
  `--factory-startup`. Engine id is `BLENDER_EEVEE`. VRM add-on = `bl_ext.blender_org.vrm` (installed with
  `--online-mode -c extension install -s -e vrm`); enabling it needs `addon_utils.enable(..., default_set=True)` or
  the importer crashes on missing add-on preferences.
- **ffmpeg** 9 (gyan full build, has libass). GPU: RTX 4070 12 GB (Blender, Chatterbox and ComfyUI share it).
- **Ollama** at :11434, default model `deepseek-v4.1-flash-1017` (send `"think": false`);
  vision model `qwen3.5:4b` (`settings.ollama.vision_model`).
- **ComfyUI Desktop** at **:8666** (`settings.DEFAULTS` and the user's `config/settings.json` both say 8666;
  `comfy.find_server()` also probes 8188/8189/8000). Image model =
  **Z-Image Turbo** (`z_image_turbo_bf16` via UNETLoader + CLIPLoader `qwen_3_4b` type `lumina2` + VAE `ae`,
  8 steps, CFG 1, `res_multistep`/`simple`, ModelSamplingAuraFlow shift 3, no negative prompt → put "no text" in
  the positive prompt). Music model = **ACE-Step 1.5** (`ace_step_1.5_turbo_aio` checkpoint +
  `TextEncodeAceStepAudio1.5`). The only "checkpoint" is the music model, so `comfy.image_models()` filters out
  audio/video models.

## Status (updated 2026-11-26)
- **Dev copy**: no `tools/voice-venv` (Edge voices only, no sprites, no picture colours - see README "Installing on
  a new PC"); the user's imported packs were copied in for testing, `config/settings.json` points 3D design at the
  big server. Test renders happen in production (see above); dev is for code, unit tests (73), Blender
  build checks (`_no_render`) and `--preview storyboard` runs. The only voice-venv is production's
  (`%USERPROFILE%\ai-lowpoly-studio\tools\voice-venv`; its `pip.exe` launchers point at an old path - use
  `python -m pip`). The old folder `%USERPROFILE%\git\ai-low-poly` was deleted on 2026-11-24.
- **Last production tests** (2026-11-26): `zz_test_new_features` (holding, reactions, faces, story weather, covers),
  `zz_test_new_actors` (animated imported actors, generic stand-in), `zz_test_vroid_mom` (a VRoid actor; fixes for
  her tail and the park-tree camera pushed after it, not re-rendered yet).
- **Newest features, by area** (details in the dated sections below): Create = the video editor as a page (✍ Script
  panel, timeline, storyboard / rough previews; since 2026-12-13 - Random / Series / Batch / Custom Video are gone); 💡 Ideas (trending
  sources, batch, weekly plan); templates (9 kinds incl. Conversation); Actors (generic / rigged incl. VRoid upload /
  imported incl. animated packs; regulars with catchphrase, gag, history); after every render: cover A + B, the
  check (`_check.json`), regulars' lines remembered, her room's souvenir; Videos: Guests, Variation, Remix +
  Compare; 📊 Stats.

Open items:
- Never run end to end: her room's souvenirs in a real render (dev storyboard only), the weekly plan firing on its own, the Instagram stats
  fetch (no token), Postiz drafts from the weekly plan, ElevenLabs (no API key), importing a VRM on the Characters
  page (actors' VRoid upload works through the page), MDL converters on real game files, starter sets + regenerate
  popup from the browser, the 3D viewer beyond one scene (three.js from unpkg), the app on a real phone.
- VRoid actors keep their model's own size (a tall one is 1.92 m next to her 1.66 m); there's no height
  control for rigged actors yet. Deleting a rigged actor leaves its `assets/actors/rigs/<id>.*` files.
- Fact-heavy kinds (Myth or fact, Quick facts) can carry wrong facts from the local model - no fact check step yet.
- `PROP_PASS` / `SPRITE_BELOW` were lowered while the look check judged her instead of the prop - worth revisiting.
- Whole-video loudness is ~-16 LUFS (voice -14; quiet intro/outro); the reference videos are -14.
- A cast member's spot is picked beside where she stands when they arrive; if she walks on during that shot they can
  end up between her and the camera for a moment.
- Tall floor props (>= `TALL_H` 1.2 m with a known radius: `TALL_PROPS`) block cameras like the park's trees
  (beside the lens / in the frame's width), since 2026-11-27 (a floor lamp filled half the ghost's close-ups).
- Scene jobs can run while a video renders: Blender and ComfyUI can fight for the 12 GB GPU, and regenerating a set
  changes it under a video that's rendering with it.
- The local Ollama model's Lithuanian needs checking (🌐 Check translation) - it wrote "Laukinis" for a plane.
- Sets made before 2026-11-24 can contain stacked props (a theme's tables at (0, 0.3)); older sets name imported
  props' walk-to places `imp_table` (new sets: `table`).
- Cast warning "no free spot ... moved to (x, y), clearance N m" = `spot()` found nothing beside her and
  `_roomiest()` picked a place instead (expected in crowded sets; it stays within ~3.5 m of her now).

## 2026-11-27 work (unit-tested + dev API/browser checks; NOT yet rendered in production)
- **Stats: YouTube** (`stats.fetch_youtube`, `fetch_all` = Instagram and/or YouTube, one failing doesn't stop the
  other): Data API with `ideas.youtube_key` + `youtube.channel_id` (uploads playlist -> views/likes/comments, channel
  subscriberCount kept in `db["youtube"]["history"]`), optional Analytics (OAuth `client_id/client_secret/
  refresh_token`, secrets) -> per video `avg_view_pct`, `avg_view_secs`, `subs_gained`; stored per video under
  `"yt"` (merged, so a fetch without Analytics keeps old retention), matched by title (`match`). `summary()["yt_by"]`
  = by kind. Never run against the live API (no key in dev).
- **Big server switch** `ollama.big_server` (default on): off = `llm._remote_for` and `propgen.design_call` never
  use `design_url`; with a big server set up (on or off), `design_model` names ITS model, so the main Ollama falls
  back to `ollama.model`.
- **Loudness**: the final mix = amix -> `loudnorm=I=-14:TP=-1.5:LRA=11` -> `aresample=44100` -> apad -> fades
  (loudnorm outputs 192 kHz: without the resample the AAC was 96 kHz; after the fades it lifted them back).
- **Fact check** (`pipeline/factcheck.py`, Quick facts + Myth or fact, Settings `facts.check`): before Blender,
  the local model lists the facts the video states as true (a myth line -> the true fact), each is looked up on
  Wikipedia (search -> whole plain-text article -> `relevant()` = intro + the paragraphs sharing the claim's words,
  3,500 chars; Wikipedia's own `exchars` stops at 1,200 = the intro only) and judged supported / contradicted /
  unknown -> `build/<name>/facts.json` (`key` = hash of the lines: a re-render with the same script reuses it).
  `review.fact_issues`: contradicted = warn, unknown = info. Live test: "octopuses have three hearts" supported
  from the Octopus article; the small judge also called "bananas grow on trees" supported (lenient).
- **Writer**: `llm.HOOK_STYLES` (one picked per script, `hook_rule`) + `ENDING_RULE` (the last line echoes the
  first so the video loops).
- **Weekly plan by numbers**: `weekly.kind_rank()` (Stats averages, kinds with 2+ videos) orders `pick`'s kinds.
- **Idle auto-make** (`server.idle_loop`, Settings `idle {on, minutes, count, random_chance, brainrot_chance}`, its own
  Settings tab 🌙 Auto-make with the weekly plan): every minute; quiet = since max(last real request, last job
  finished) >= minutes and nothing queued/running -> `run_idle_batch` (old trending ideas fetched first; each video
  random with `random_chance` % = `randomvid.item()`, else `weekly.pick`), NO daily limit (the user, 2026-11-27: the
  old `per_day` 3 stopped it at 3 overnight - removed) but a pause while the disk has under `IDLE_MIN_FREE_GB` 15 GB
  free (logged once); `idle_day/idle_count` in `build/weekly_plan.json` are info only, never Postiz, not the week's
  plan. `idle_state()` (why: off / busy / not quiet + `wait` seconds / low disk) drives the loop and `GET /api/idle`;
  `PUT /api/idle {on}` changes ONLY `idle.on` (logged "IDLE AUTO-MAKE switched on/off"). "Real request" =
  `counts_as_use`: not `IDLE_IGNORE` polling, not `X-Studio-Job` (sent by `series.call`), and only from a browser
  (UA has "Mozilla": a script on the user's PC asks `/api/health` every ~15 min).
  - UI (2026-11-27, after it silently did nothing all day): the Create page's 🌙 button is GONE - it flipped the
    setting while its text read like a status, and the log showed one click turned it off at 11:43. Now a real
    switch (row type `switch`, applies at once, no Save) + a live line (`idlelive`, `idleText`) in Settings ->
    🌙 Auto-make, and a 🌙 pill in the top bar (`#idle-pill`, only while on: auto / making / paused, polled every
    30 s, click = that tab). Settings' 💾 Save always sends the server's current `idle.on` (a page opened earlier
    can't flip it back).
  - **Just on / off** (the user, 2026-12-10: "it's an off or on switch, when on it will just start making videos
    constantly"): no quiet wait (`idle.minutes` row gone, `idle_state` never says "not quiet") - a round starts as soon
    as nothing is queued or running; still pauses on low disk. The ▶ Make videos now button is gone from Settings
    (`POST /api/idle/run` stays).
  - **▶ Make videos now** (2026-12-06, the user: "add option to manually enable auto making"): `server.run_idle_now`
    = `POST /api/idle/run` -> `run_idle_batch` in a thread (old ideas are fetched first) with the Auto-make settings, no
    quiet wait, switch on or off (untouched); refused while a round is being set up (`IDLE_NOW`) or making, or on low
    disk. `idle_info().making` counts the set-up too. Button `#idle-now` under `idlelive` (asks first). `tests/test_idle.py`.
- **Local / cloud AI** (the user, 2026-11-27: "a way in the settings to enable local ai, and cloud ai"): Settings
  `ai {local, cloud}` + `openrouter {key (secret), text, model, vision, vision_model, design, design_model}`.
  `llm._chat` routes every call: job = "vision" when it has images, else `llm._JOB` (contextvar, `llm.job("design")`
  around `propgen.design_call`), else "text". `_openrouter_for(job)` = cloud on + key + the job ticked + a model
  (`cloud_model`: design "" = the writing model) and not marked down -> `openrouter_chat` (OpenAI-style
  `openrouter_payload`: images -> data: URLs, `format: json` -> `response_format`, retried without it on a 400;
  answers in Ollama's shape). A failure marks `openrouter:<model>` down `OR_RETRY` 300 s (shared file, like the big
  server) and `_or_why` names it (402 = out of credit...). Then local (big server rules unchanged) unless
  `ai.local` is off -> `LocalOff` (a ConnectionError, so callers treat it like Ollama offline). `design_call` skips
  the big server when local is off. `web/cloud_web.py`: `GET /api/cloud/models` (public `/models`, `trim`: chat
  models, no `:batch`, price per 1M, vision, free; cached 1 h), `GET /api/cloud/check` (`/key`: used / limit / left).
  UI: Settings -> AI tools -> "🧠 Which AI to use" (two `switch` rows, saved with 💾; `aisummary` = `aiSummary(st)`,
  which AI does each job), "☁️ Cloud AI (OpenRouter)" (key, `orcheck` line, per-job tick + `ormodel` picker = search
  box + select, price/vision/context line), the old Ollama group = "🖥 Local AI (Ollama)". Status dot: "Cloud AI
  (OpenRouter)" row; Ollama rows say "switched off". OpenRouter's Gemini is paid; Google's free tier needs a Google
  AI Studio key (OpenRouter can use one as BYOK). Never run with a real key in dev (no key); `tests/test_cloud.py`.
  - **Daily limit** (`openrouter.daily_limit`, default $2, 0 = none; asked for because idle auto-make has no limit):
    every request sends `usage: {include: true}`; `call_cost` = the answer's `usage.cost`, else tokens x the model's
    price (`_price`: public `/models`, once per process; marked `estimated`) -> `add_spend` -> `build/cloud_spend.json`
    `{day, spent, calls, estimated}` (one file for every job process, atomic replace, a new day starts at 0).
    `_openrouter_for` returns None once `over_limit` (logged once per process) -> local AI until midnight; with
    local off -> `LocalOff` "today's cloud AI limit". `GET /api/cloud/check` adds `today` (`cloud_web.today`);
    Settings shows "Today: $x of $y · N calls"; the status dot warns when it's reached.
- **Four production videos reviewed** (2026-11-27 evening: egg building, T-rex guess, data on Earth, gravity on a
  mist planet - per-shot grids from the mp4s; fixes checked with `tests/test_script_slips.py`, the four scripts
  directed again offline, and a fall/float storyboard on a copy of the production sky set):
  - `autodirect.tidy_line` runs on every script line BEFORE beats are cut (the "[ ... )" typo fix in
    `parse_directions` came too late: "[mid, sneeze," was a spoken beat): mismatched `[ )` / `( ]` brackets, a doubled
    label ("Wizard: +Wizard:"), "Enter +wizard, smug He..." -> `[+wizard enter] He...` (`ENTER_WORDS`).
  - `[cutaway: macro]` / `[cutaway: zoom_in]` = camera / move words, not a thing to show.
  - AI scene step: `place_words` = only the place's NAME (before " - "), minus cast names, people, stage verbs, anims -
    "The Void - ... where she is drifting" matched the line's "drifting", "Enter Wizard - a room with a smug wizard"
    was built as a whole new set mid-video. Empty = no scene change.
  - `tidy_events` (end of `direct` and `add_cast_plan`): one entrance per stay (the wizard entered 3 times), people
    are never `hold`.
  - `held_things`: `BIG_WORDS` before the noun ("bounce on this giant shell") = not hand-held.
  - `DAY_ARC` lost "all day / one day / whole day / my day" ("I walked all day" lit a sky set orange, then night).
  - A walk/run away from the camera gets `lead` + follow also when the brackets named a camera ("[mid, run_to]").
  - `animlib.NOT_ACTIONS` (nya, fast, moon, shine, closer, angle, hold, seed, noodle, omega, blink, drooling...):
    `animgen.ensure` never makes them, `catalog.ANIMS` skips saved ones, `run_episode.resolve_animations` turns an
    older shot's action into idle. Production had made poses for all of these; the files stay on Assets ->
    Animations for the user to delete. `CAM_WORDS` + closer/closerup.
  - `blender_fx`: weather particles never inside (also when a line asks: "[rain falling]" in a starship).
  - Air sets: `a_fall` arms up over the shoulders, flapping (spread level at raise 1.5 = a T-pose from the front for
    every shot of a `motion: fall` sky set - run_episode makes every shot there "fall"); `a_float` arms only a little
    away from her sides (raise 0.9 was level too).
  - Not fixed (writer quality): the T-rex title vs a mosquito-bite script on a "boat", made-up facts.
- **Game-HUD ideas** (the user, 2026-11-27, from two creators' low-poly Reels - techniques only, nothing copied):
  - `pipeline/overlays.py`: `[meter: stress 99]` (bar + name + %, slides to each new value in `STEPS` over `TWEEN`
    0.6 s, "-39%" floats up; green/yellow/red the right way round by `BAD_METERS`), `[count: pats 397]` (ticks),
    `[tag: BOSS: ME]` (corner box until the next tag / `off`), `[label: X-O-MATIC]` (orange sign for the shot, at
    0.47 H), `[bubble: in...]` (white box by her head), `[sticker: NOM NOM]`. `parse` runs in
    `autodirect.parse_directions` -> shot `hud` (first beat of the line); `events()` adds the ASS lines from
    `run_episode.write_captions` (styles from `styles()`, everything at render resolution = pixelated), gone when the
    end card starts. `hud` is in `SHOT_SKIP` (frames reused). Settings `captions.hud`, `captions.stickers`.
  - Sound stickers: `overlays.sound_stickers` = every one-shot sound effect's word (the line's trigger word
    "KABOOM!", else `STICKER_WORDS`), tilted, colour-cycled, `STICKER_GAP` 1.2 s, `MAX_STICKERS` 10.
  - Selfie camera `CAMS["selfie"]` ((0.15, -0.95, 1.42), head, 24 mm) + `selfie_pose` (`SELFIE_ARM`: right arm to
    the lens, out of frame at the edge) and her talk gestures move to the LEFT hand (`secondary` added to the right
    arm on even shots and lifted it straight up - storyboard `zz_check_selfie`). `CAM_WORDS` facecam/vlog/phone ->
    selfie; captions sit low on it; a `CLOSE_CAMS` member (no walks).
  - Templates `talk_to_you` (pacing `camera: "selfie"` -> `autodirect.direct(camera=)` locks every shot without a
    bracket camera, walks become idle; meter + bubbles, warm) and `gadget_story` (inventions with `[label:]`,
    a climbing `[count:]`, a `[tag:]` flipped by the twist). `templates.TWIST` appended to what_if, mini_story,
    conversation. `pacing(beats_on=False)` keeps the camera. The writer's system prompt lists the overlay words.
  - Checked: overlays burned onto a still at 216x384 (`hud_check`), selfie storyboards; not in a real render yet.
  - Production test 1 (the writer): `talk_to_you` wrote [wide]/[closeup] too - the template camera now wins over the
    writer's camera words (only cutaways / show shots keep theirs); the writer is told no camera words and no new
    name for herself. `gadget_story` used [label:] but skipped [count:]/[tag:] (allowed).
- **First production videos of the new kinds** (`zz_test_gadget_story`, `zz_test_talk_to_you`,
  `zz_test_twist_stickers`): meters (90 -> 10, -80%), bubbles, name signs, sound stickers (BOING!, EXPLODE!) and the
  selfie arm all render. Fixed: the free hand's talk gesture filled the selfie frame (`gesture_scale` 0.35 +
  `phone_arm` in `secondary`); "auto" picked the falling sky set "Deep Air Bedroom" for a bedroom story
  (`match_set` / `add_scene_plan` skip `air` sets unless `AIR_WORDS`; `catalog.all_sets` now carries `air`); a
  made-up "whispering" pose replaced her `land` (`resolve_animations` never replaces move / float_up / land /
  fall / float; whisper/shout/confused... in `NOT_ACTIONS`); "BED-SHAKER-O-MATIC 3000!" ran off both sides (a caption
  group wider than 0.92 W gets a smaller `s`). Shot 9 of the gadget video was inside a cloud (air sets' floating
  props don't block cameras - only seen there).
- **Second round** (`zz_test_*_v2`, 2026-11-27 evening): the writer used every overlay (gadget story: BOSS tag
  flipped for the twist, GADGETS 0 -> 3, ENERGY meter, BED-ALARM-3000 sign; Talk to you: stress 98 -> 20, in/out
  bubbles, selfie on every shot but one), stickers BOOM!/POP!, long captions fit, a normal bedroom, no endless float.
  Fixed: the AI cast step cast `[bubble: in...]` as a 3D bubble crashing in and the arrival made the shot wide
  (`add_cast_plan` skips overlay words; `_stage_for_events` leaves a selfie camera alone); a name sign covered her
  eyes in a close-up (`overlays.CLOSE` cameras put it at 0.62 H). A small room's wide (6 m) / tiny (11 m)
  cameras stood past the floor's edge - a white band at the bottom (popcorn v2 shots 4, 20): `blender_sets.floor_indoor`
  runs the floor `FRONT_APRON` 14 m on in front of the room (storyboard `zz_check_apron`: floor to the bottom).
- **Local 3D models** (the user, 2026-11-27: "generate 3D models with a local option"; they chose TRELLIS 2 and
  OK'd the download): `pipeline/model3d.py` - `draw` (Z-Image, `DRAW_PROMPT`, 1024 px, plain white background) ->
  `_upload` (/upload/image) -> `graph()` = ComfyUI's own "Pixal3D & TRELLIS.2: Image to Model" template, TRELLIS 2
  path only (RemoveBackground BiRefNet -> ImageCropToMask -> Trellis2Conditioning (dino_v3) -> structure / shape /
  texture KSamplers with the template's CFGOverride + RescaleCFG + ModelSamplingSD3), no upsample stage by default
  (`upsample=False`: the 512-voxel shape is plenty), then `RemeshMesh` (solid, `REMESH` 160, smooth 2 - straight
  decimation of the raw mesh shattered the first duck into loose triangles) -> `DecimateMesh` (`FACES` 3000) ->
  `PaintMesh` (voxel colours onto the corners) -> `SaveGLB`; `run` polls /history and fetches the GLB (`_find_file`).
  The files (Comfy-Org repackages, ~8.9 GB) are in ComfyUI Desktop's shared models folder
  (`AppData/Local/Comfy-Desktop/ComfyUI-Shared/models`): `FILES`; `missing_files` / `ready`. Newer nodes list choices
  as `["COMBO", {"options": [...]}]` - `comfy._options` reads both; dynamic-combo sub-inputs go in as
  `"sign_mode.fill"` etc. (all required in the API format; a 400 names the missing ones).
  `imported.add_made` puts the GLB in pack `made_3d` ("Made 3D", `MADE_PACK`): measured (`_probe`), pictured, matched
  and reused like any import; `.glb` is a `MODEL_FORMATS` format and `blender_models.load_model` imports it
  (`import_scene.gltf`; a GLB's cameras/lights dropped) with `vertex_colour_materials` (the colour attribute -> base
  colour + 0.35 emission, flat like her). `propgen.made_3d` runs in `design` after imported / library / preview and
  before the AI's shapes (not for signs); Settings `model3d {on (default True), faces}` (AI tools, under ComfyUI).
  First duck: 9 min (cold model load, upsample stage on) and shattered. With remesh + no upsample: TRELLIS 2 28 s
  (warm), the whole thing (drawing + TRELLIS + measure + picture) 73 s for a fire hydrant; storyboard
  `zz_check_made3d`: a whole, bright, faceted rubber duck at 0.3 m as a cutaway and beside her. `made_3d` returns
  it through `imported_def` so it gets the real height (hydrant 1.0 -> 0.75 m) and size words like any import.
  Production test (`zz_test_made3d`, snails): snail 41 s + slime trail 30 s made at render and used. The snail came
  out a dark purple blob: Z-Image had drawn it as a FLAT outlined sticker ("low poly game asset, flat colors") and
  TRELLIS painted the outlines on as smudges - `DRAW_PROMPT` now asks for a 3D-rendered toy figurine, soft studio
  light, no black outlines, not a flat drawing (dev retest: a clean snail with a spiral shell and eye stalks; the
  "old enamel lamp" made with it via Make it real 3D: clean, 30 s).
- **Make it real 3D** (Assets -> Props, the user's pick): `propgen.can_make_real` (shape props; not signs, explainers,
  imported or already made), `make_real(kind)` (model3d.make + imported.add_made -> the library prop gets
  `made: {id, at}` and KEEPS its parts), `made_def(d)` = its Made 3D model at the prop's own height (None when the model
  is gone -> the shapes). Used by `propgen.design` (library path), `run_episode.embed_set` (every set using it) and
  `resolve_cast` (older videos' cast copies, also via `library_kind`). CLI `propgen.py make3d <kind>... | all`;
  `POST /api/assets/props/<kind>/make3d`, `POST /api/assets/props/make3d_all` (job kind `props`), `PUT {form:
  "shapes"}` drops the link ("↩ Use the shapes again"). `prop_info` gives `made` (the model's picture) and
  `can_make_real`; Assets cards: 🧊 button + "🧊 real 3D" chip, a "Make all N real 3D" panel, the dialog's buttons.
- **Tidy-up**: Assets -> Animations marks `animlib.NOT_ACTIONS` ones "🧹 made up" and `POST /api/anims/tidy` moves
  them all to `assets/anims/.trash` (`anims_web._to_trash`). The production sets "Enter Wizard" / "The Void" were
  moved to `sets/.trash` with the user's OK (the data / gravity videos need their shots redone to render again).
- **Look check**: `PROP_PASS` back to 6 (lowered to 5 while the check judged her); `SPRITE_BELOW` 3 is the user's
  choice and stays; the set / animation checks were never affected by that bug.
- **Ghost and shadow people** (from an eerie explainer Reel, the user's pick): `autodirect.cast_style` = a style word
  after the verb (`STYLE_OPTIONS`: `[+mom enter ghost]`, `[+crowd appear shadow]`), else the name (`GHOST_NAMES`
  ghost/spirit/memory/phantom..., `GHOST_PHRASES` past_self/other_me..., `SHADOW_NAMES` shadow/silhouette...), else the
  looks (ghostly, translucent / silhouette, faceless); `apply_styles` (end of `direct` and `add_cast_plan`) writes cast
  `style` and makes a ghost/shadow name a person (`FIGURE_WORDS`: "shadow_figure" was a rock on a box). Blender:
  `blender_cast.build` notes the objects before each styled cast member and `styled()` gives every new mesh one
  flat material (`STYLES`: ghost = pale blue-white, emission 0.9, alpha 0.42 BLENDED - dithered was a speckle at 1
  sample - no ground shadow; shadow = near-black, opaque-ish, keeps its blob shadow). Works for the studio body, VRoid
  actors, imported models, crowds. The writer is told (eerie / memory stories only). Storyboard `zz_check_ghosts`. From the first production ghost video: `tidy_line` joins two leading bracket groups ("[wide, scared] [+past_self appear ghost] ..." - the second was spoken), `label_speaker` / `fix_labels` read "Past Lavender:" (her name or a style word + part of a speaker's name) as past_self, ghost-styled names count as speakers in the pre-scan, the AI cast step skips a half-named copy ("past" beside past_self), `wide_eyes` = surprised. Her other selves (`autodirect.is_self`: past_self, future_me, evil_self, mirror_me...) are played by HER
  own model (`resolve_cast`: `actor_model` = the character's .blend, `self_of`) and speak with her voice
  (`speaker_voice`); with the ghost style she's a pale see-through double (dev storyboard checked).
- **Spelled-out words** (the user: "she speaks the letters of words"): words in capitals for emphasis ("an EGG",
  "going UP") were read as abbreviations. `run_episode.speakable` lower-cases them for the voice (`tts` and
  `prefetch_local`, so the cache key matches); `SPELLED` abbreviations (TV, NASA, DNA, OK...) keep their capitals.
  Captions are unchanged; `word_starts` already compares case-insensitively. Lines with capitals get a new take once.
- **Her name** (production "My name is Lila"; earlier videos "I'm Luna", "I'm Cat"): the writer is told
  `llm.name_rule(character)` - the Name box on the Characters page is her only name (the user: "pull her name from the
  character box"; they renamed "Catgirl" to her real name) - and `fix_self_names` rewrites "my name is X" /
  "Hey guys, I'm X!" in her lines to it (an empty box = the clause goes). Other speakers' lines are left alone.
- **Reaction sounds one by one** (the user: "toggle the sound effects like giggling"): Settings
  `audio.reaction_sounds {gasp, giggle, hmm, yay, aww, nya}` (Render & audio, under the main switch), checked at
  render in `run_episode` (old videos too); `tests/test_reaction_switches.py` keeps director, texts and rows in step.
- **Random videos on the server** (`pipeline/randomvid.py`): the 🎲 cards (`CARDS` - `tests/test_randomvid.py`
  checks them against `web/js/create.js` `MW_STEPS_BASE`), never `conversation` (needs a co-star); in `batch.py` a `"random"`
  item writes for `new:<place>`, makes that set first (`/api/sets/generate` + `wait_job`), then directs there.
- **Brain rot mode** (🧠 checkmark on the Create page, kept in localStorage `lp_brainrot`; Settings tab
  `brainrot {words, words_per_video, beat_words, one_word_captions}`): `/api/ai/script` `brainrot: true` ->
  `llm.pick_brainrot_words` + `brainrot_rule` in the writer's notes; `/api/autodirect` `brainrot: true` -> the
  tab's `beat_words` (the endpoint otherwise takes words-per-shot from the template - sending a number did
  nothing) and `move_every` 2; episodes carry `"brainrot": true` -> `run_episode` sets caption `group` 1. Wired in:
  random video, Custom Video popup, old Create page, Series, Batch (+ Ideas batches). Not: idle, weekly, remixes.
  Settings rows gained types `list` (textarea, one per line) and `note`.
- **Check facts before rendering**: Custom Video's last step -> 🔎 Check facts (`POST /api/factcheck {id}` saves
  first, job `factcheck.py episodes/<id>.json` -> `build/<slug>/facts.json` = the render's own folder, reused while
  the lines hash to the same `key`; `review.fact_issues(ep, ...)` ignores a check of an older script). Guards
  learned live: a claim must share a word with its line and not start with a pronoun (`NOT_A_SUBJECT`: "It is a
  secret" from "Just between us"); the article is the first of 3 hits whose TITLE shares a word with the claim
  (search words, then the claim itself - "honey" once led to Jessica Alba); `_keywords` = 5-letter stems
  (octopuses ~ octopus); `_wiki` waits `WIKI_GAP` 1 s and honours 429 Retry-After (Wikipedia rate-limits bursts);
  optional `facts.contact` goes in the User-Agent only when the user fills it in. Live: octopus hearts, honey,
  bananas = berries, Venus day > year all supported with the right articles (6-26 s).
- **Big server down = shared**: `llm._mark_down/_down_since` keep the skip in `build/remote_down.json`, so every job
  (its own process) skips a slow big server - each job waited `REMOTE_TIMEOUT` 120 s before (132 s -> 4 s).
- **Hook style recorded**: `llm.HOOK_STYLES` is a dict of ids; `/api/ai/script` picks one (`pick_hook_style`),
  passes `generate_script(hook_style=)` and returns `hook_style`; every caller stores `ep["hook_style"]` (random,
  old page, Custom Video `W.hookStyle`, batch, series). Stats: `by["hook"]`, `by["brainrot"]`, `yt_by_hook`.
- **Bank words highlighted**: `run_episode.highlight_marks` (phrases too, case/punctuation ignored) ->
  `{\c<brainrot.highlight_color>&}` on the word and a bigger pop (ends at 115 %) for its caption; a fixed size tag
  on the word would have cancelled the caption's pop-in. Settings `brainrot.highlight`, `highlight_color`.
- **Brain rot by chance**: `idle.brainrot_chance`, `plan.brainrot_chance` (0-100, default 0) ->
  `weekly.roll_brainrot` sets `"brainrot": True` per batch item.
- **Frames reused when the picture is unchanged** (`run_episode.picture_key`): a fingerprint of the resolved
  episode minus `PICTURE_SKIP` (captions, branding, look, music, ambience, translations, ...) and `SHOT_SKIP` (sfx),
  plus the Blender code (`PICTURE_CODE`), the animation library, fx overrides and every file the episode names
  (path, mtime, size). Saved as `build/<name>/picture.key` after a good render (deleted before each render); a
  match + `frames_complete` = Blender skipped (same path as `--no-render`). `--full-render` forces it. Checked
  with storyboards: same episode twice -> reused; music + look changed -> reused; one camera changed -> rendered.
- **Cutaway subjects inside her** (production `being_an_adult_in_the_1920s_or_today_63y5a`: a horse stood inside
  her for 4 shots and inside the car's cutaway): a cutaway subject stands where she stands, and
  `blender_cast.event_frames` only made it vanish when it was never used again - a second cutaway kept it there.
  Now it vanishes after every cutaway shot unless its next event starts right then (an event always shows it
  again). And a one-frame vanish was drawn full size on its frame (`u` from 0): counted from 1 now. Checked with a
  storyboard of that episode: the horse and car only in their own shots. People (`animate_person`) had the same
  one-frame vanish - fixed too (storyboard: a pirate in two cutaways, only in its own shots).
- **Her raised arm** (production `what_if_you_walked_through_pure_gold_112701551`, `are_catgirls_real_6weho`): the
  writer asked `[float_up]` and never landed her, and `blender_build.airborne` raised her right hand whenever she
  floated (made for balloon strings) - an arm up for the rest of both videos. Now the hand holds on only in
  `LIFTED` shots (holding something whose name has a `LIFTERS` word: balloon, kite, umbrella, parachute), and the
  director lands her (`autodirect.FLOAT_LINES` 2) on the first beat of the script line after next when nothing
  holds her up - the loop runs per BEAT, so script lines are counted (`line_no`). Balloons still float until a
  landing word or "pop". Storyboard of the gold video: floating, arms relaxed.
- **Signs, tags, symbols** (production `what_is_black_friday_80ltx`: the "massive discount tag" was a yellow cone,
  two red boxes and a ball - primitive parts can't show writing): a template like animals/vehicles
  (`propgen.sign_family` by the name's last word - `SIGN_FAMILIES` tag / board / banner / round, `SIGN_NOT` dog tag,
  name tag...; `sign_text` = `SIGN_TEXT` words -> "-50%", "SALE", "$9.99", "FREE", "STOP"..., else the name's own
  words: "BAKERY"; `SIGN_COLORS`). `make_sign` = portrait shapes (the 9:16 cutaway crops wide things) + `d["sign"]
  {text, color, x, y, z, w, h}`; `blender_sets.sign_text` writes it on the face (Arial Black, as tall as the face,
  then measured and shrunk to its width). No AI design for signs (the template is the design), no look-check
  redesign (it would lose the text), shown in previews too; old library signs are rebuilt once (old file ->
  `assets/props/.trash`). Imported models still come first. Storyboard: tag, board, banner, price tag, badge,
  "WELCOME" all readable.

- **Deep theory kind** (the user, from an eerie explainer Reel): template `deep_theory` (slow, serious, honest
  that it's a theory, last line repeats the first). Its pacing carries a mood for `autodirect.direct` (kept with beats
  off: `templates.MOOD_KEYS`): `weather` ["rain"] on every shot (blender_fx drops it indoors), `light` night on the
  opening, `line_voice` (rate -12%, Chatterbox exaggeration 0.3 / cfg 0.3) as every spoken shot's voice, `calm` (no
  gasps / face close-ups, no shake / orbit / hops), `loop_end` (`set_mood`: the last line goes back to the opening's
  place, light, weather and camera, static). Not changed: music and ambience (pick rain ambience by hand).
- **Production tests 2026-11-27** (`zz_test_deep_theory`, `zz_test_fire_ghost` in Toy Box): fire in the windows, the
  past-self ghost as her own model + voice, kneel, lie on the bed, rain + night + calm voice + loop all render. Fixed
  after them: rain streaks within `near` 2.2 m of the lens hidden (blender_fx spec `near`, default 1.2; thinner, 120),
  a lie-down on furniture never gets a low / back camera, tall floor props block cameras.
- **Local voice batch**: a line said twice (Deep theory repeats the first line at the end) is voiced once (`prefetch_local` / `_local_jobs` dedupe by cache file) - production crashed moving the second copy.
- **Lying down and kneeling** (`blender_build.a_lie_down`, `a_kneel`, `a_kneel_place`; catalog anims `lie_down`,
  `kneel`, `kneel_place`): new pose channels `roll` (the whole body tipped onto her side about its own front axis,
  `LIE_ROLL`) and `lift` (raised), both sprung (`SPRINGS`), written on the root of both rigs; the blob shadow moves
  under her middle (`lying_shadow`). She lies on her side facing the camera, head on the lower arm. Shot / action
  `on` (bed, sofa, couch, bench...: `LIE_ON`) = she lies on the set's nearest prop of that kind (`point_target`; a
  mark of that name is beside it, so not used), body centred on it, at its height. Kneels turn her three-quarters
  (`KNEEL_TURN`: straight on she just looked short). Director: `POSE_WORDS` (graves, praying, placing flowers, lie
  down / in bed / fall asleep) win over any mood but angry / scared, `[sad] ...lay down` = sad face + the pose,
  `[lie_down bed]` = `on`, `low_poses` makes close cameras medium. Storyboard checked in a copy of a production
  bedroom (floor, on the bed, kneel, kneel + place from the front and the side).
- **Fire** (`pipeline/blender_fire.py`, run after blender_fx): shot `fire` = what burns, carried from shot to shot
  by the director until `[fire: off]` (`[fire: x off]` = just that one): `[fire: window]`, `[fire]` / `[on_fire]`
  (= "here"), words (`fire_of`: "the house is on fire", "the burning car", "caught fire"; "you're fired", "fire
  truck", "my heart is on fire" are not). Blender finds the name as a cast thing (flames parented to `cast_<x>`),
  else the set's props of that kind (`_props_named`: "window" finds base_window_l0; MAX_PROPS 4 nearest), else a
  ground fire beside her. Flat panels burn in their face, solid things on top. A flame = tongues of three unlit cones
  (red / orange / a yellow core in front) flickering every frame + an orange point light; `fire_pass` adds embers.
  Cast things named fire / flames / campfire / bonfire / inferno (`run_episode.fire_def`: an ash disc, campfires get
  logs and a stone ring) burn while they're on screen. Storyboard: burning window, bed, campfire, then out.

- **🔎 Logs page** (the user: "see what prompts and EVERYTHING is happening when rendering a video or prop... so I
  can suggest fixes", in the web app): `pipeline/studiotrace.py` `event(kind, title, **data)` -> JSON lines in
  `logs/trace/jobs/<job id>.jsonl` (the server starts every job with env `STUDIO_JOB_ID`) or, for the server's own
  work, `logs/trace/app-<day>.jsonl` tagged with the request (`studiotrace.source("POST /api/ai/script")` around
  every API call). Never raises; off under unittest (`STUDIO_TRACE_TESTS=1` turns it on for test_trace).
  Hooks: `llm._chat` (every AI call: caller found by walking the stack past llm's helpers, the route that answered
  - `_note_route`: cloud / big server / this PC + why it fell back - model, options, format, every message with
  vision pictures saved once to `logs/trace/img/<sha1>.<ext>` (`/traceimg/`), the answer or error, seconds);
  `comfy._json("/prompt")` (`trace_workflow`: prompt words, models, sizes, seeds - covers txt2img, TRELLIS, music);
  `run_episode.tts` (each line, engine, voice, cached or a new take), the shots sent to each Blender pass (`plan`),
  each Blender run (seconds, frames, its `[cast]`/`[fire]`/`[sets]` lines + the log's end), the final ffmpeg pass
  (filters, command); `progress.report` stages become `step` events (counters like 3/12 or 40% skipped); the server
  adds job start / finish and every job log line (`log`, or `warn` / `error` by its words).
  `web/trace_web.py`: `GET /api/trace` (jobs in memory + older trace files, app days), `/api/trace/job/<id>?after=N`
  (+ the live job), `/api/trace/app/<day>?after=N`. `web/js/logs.js` (page `#logs`, `#logs/job/<id>`,
  `#logs/app/<day>`; `route()` uses the hash's first part): job list, header with progress / ETA / counts, the steps
  strip with each step's time, filter chips per kind, search, follow-new, events appended live (1.2 s while running);
  an event opens to its details (AI: instructions, prompt, pictures, answer; shots as a table; copy buttons). The job
  panel's open job has "🔎 Everything". Checked in dev with a storyboard and an animation job (write + vision check
  with its picture), desktop and phone. Trace files: cleaned after 30 days since 2026-12-16 (`studiotrace.prune`).
- **Look preset "Toy Box"** (the user liked the storyboard frames): the low-res render as it is - no blur, fringe,
  grain, scanlines, vignette, tint; 8-bit colour, sharp pixels.
- **No console windows on the desktop**: `server.NO_WINDOW` for jobs; the app's Restart gives the new server a
  hidden console (it had none: DETACHED_PROCESS).

- **Review of the overnight auto-make videos (2026-11-28, 18 videos + 3 more)**: scripts were nonsense - all from the
  small local model (cloud AI was switched off, the big server off) and a prompt listing ~15 features (cameras,
  walks, floating, ghosts, overlays, sounds, lighting...) that the model sprinkled everywhere ("zero gravity" in 10
  of 18). Fixed:
  - `llm.writer_system(title, tone, extra, scenes, explain, others, hook_style)`: the story rules first (every line
    about the title, cause -> effect, true facts or her guess, nothing random, no third-person narration), brackets
    optional (expressions + actions only; the director picks cameras), and each tool only when the title / kind /
    notes call for it (`_about`: `FLOAT_WORDS`, `GHOST_WORDS`, `TIME_WORDS_W`, `OVERLAY_WORDS`, "cutaway").
  - `llm.tidy_writer_lines(lines, character)` after the polish pass: only known bracket words (`_bracket_ok`: camera
    typos by difflib - closet/hight; `+x_crash_in` split; `[do:point]` = the anim; `[cutaway: the thing]` = a copied
    placeholder, dropped), directions out of the spoken words (`SPOKEN_DIRECTIONS`: +name verb -> brackets, do:x,
    crash_in, mid-line [..]), stray quotes, "the X says/claims" tails (`SAY_TAIL`), lines narrating her ("Lavender
    zooms...") and empty lines (their +cast goes to the next line); "+scientist bow:" = brought in + speaks. A script
    with more than a third of its lines fixed or too few left is written once more (`_retry`, cooler temperature).
  - Titles keep their idea (`batch.on_topic`: a shared word stem, 3+ letters; else `idea_title` = the angle when it's
    a question, else "What is <topic>?") - "Exoplanet Atmosphere" had become "What happens when your fur gets wet?".
  - Brain rot: still slang and speed, but ONE followable story; the words only in the spoken text.
  - Live (dev, local model): on-topic scripts, no junk brackets; facts still weak (a cloud "outweighs mountains").
- **Big server: automatic model** (the user: its models are swapped a lot): `llm.big_server_model(big, wanted)` = the
  named model if the server still has it, else the one loaded (`/api/ps`), else its newest; None (down / no models)
  -> this PC. Used by `_remote_for` and `propgen._design_call`. Settings: "✨ Automatic" is the empty choice. The
  server had `qwen3.8:27b` loaded but didn't answer a 3-word prompt in 200 s on 2026-11-28 (busy?).
- **Overlay kinds on/off** (the user: the "BOSS: ME" tag "really doesn't fit"): `captions.hud_kinds {meter, count,
  tag (off), label, bubble}` (Settings rows under Game overlays; `run_episode.hud_shots` filters), the writer prompt
  and gadget_story no longer use `[tag:]`; video editor Text tab: "On-screen extras in this video" ticks (only the
  kinds the video uses + sound words) -> `ep.captions.hud_kinds` / `stickers`; 🎬 Save & re-render reuses frames.
- **Silent videos** (pigeon: sound only for 3 s; 3 of 24): one-pass `loudnorm` (moving gain) died after the first
  line when ambience + sound effects summed loud. Now `measure_lufs` (audio-only ebur128 pass) -> one fixed
  `volume` gain to -14 LUFS + `alimiter` 0.84; pigeon rebuilt: -14.5 LUFS, peak -1.3 dB, no silence.

- **Imported models that can't be used** (the user: "why have some failed... should I remove them?"): production had
  293 failed, ALL ASCII (text) FBX from the "assorted" pack (Blender's importer reads binary FBX only; 287 exist in
  no other format there). The matcher already skips them. Assets -> Imported: `impWhy(note)` in plain words on each
  card, a "⚠ Can't be used · N" chip, a panel grouped by reason with what to do (re-download as OBJ/GLB) and
  "🗑 Move all N to the trash" (`POST /api/imported/delete`). Text FBX converter (the user's pick): `pipeline/fbx_ascii.py` - a token parser of the
  FBX text tree, Models' T * PreRotation * R * S down the hierarchy (+ Geometric*), PolygonVertexIndex n-gons,
  LayerElementMaterial ByPolygon/AllSame -> `usemtl` + MTL `Kd` from DiffuseColor; UpAxis 2 -> Y-up; FBX 6.x meshes
  inside Model blocks too. Used by `import_zip` (like MDL: `_converted/`, `source_file` = the .fbx) and
  `imported.convert_text_fbx` (`imported.py convert`, `POST /api/imported/convert`, "🔧 Convert the N text FBX
  models" in the failed panel) for models imported before it. Dev: 7 of the user's files (alien in 6 parts, chair,
  TV...) converted, measured and pictured, `CONVERTED=7 LEFT=0`.
- **Animation GIF previews** (the user): `animgen.preview_gif(a)` = one medium-camera render with her real model
  (216x384 @ 12 fps, the animation twice when it loops) -> `assets/anims/<name>.gif` (180x320, 96 colours, bayer);
  made after every `make`, and for the rest by `animgen.py gifs [--redo]` = `POST /api/anims/gifs` (job). Cards show
  the GIF (🔍 = the AI's 4-moment check strip); a panel offers "Make the N GIFs". Dev: salute, 36 s, 34 frames, 96 KB.
- **✅ Verified** (the user: "override the AI automatic scoring"): animations `animgen.set_verified(name, on)` (PUT
  `/api/anims/<name> {verified}`; `verified` kept by `animlib.validate`) = checked True whatever the score, undo = the
  score decides; made props `propgen.set_verified(d, on)` (PUT `/api/assets/props/<kind> {verified}`) = checked,
  current `check_v`, back to 3D unless you made it a sprite, and `look_checked` returns it untouched. Cards show
  "✅ verified (AI: n/10)" and a ✅ / ↩ button; prop cards also show the look score.
- **Low-poly drawings for image-to-3D** (the user: models looked weird): `model3d.DRAW_PROMPT` asks for a low-poly
  3D model of large flat-shaded triangular facets, one solid colour per part, no textures or small details. Dev:
  a faceted snail and hydrant; the snail became a GLB in 51 s.

- **The imported model list was lost (2026-11-28, production)**: a delete on Assets -> Imported (server) and the "Make
  60 props real 3D" job (`add_made`, its own process) saved `assets/imported/index.json` at the same moment through the
  same `index.tmp` -> broken JSON; the job's next `load_index` read it as EMPTY and saved a list with only its new model
  (3,462 models gone from the list; every file stayed on disk). Fixed in `imported.py`:
  - `load_index`: a broken list -> `index.backup.json`, else `IndexBroken` (never an empty list); remembers what it read.
  - `save_index`: a lock file (`_Lock`, all processes, stale after 120 s), its own temp name, the previous good list ->
    `index.backup.json` + one snapshot a day (`index.snapshots/`, 14 kept), and a three-way `merge` (base = what this
    process loaded) when someone else saved meanwhile: only this process's own additions/removals/edits go on top.
  - `rebuild_index(sources)`: the list from the pack folders with the SAME ids (pack + slug(stem) + md5 of the Windows
    relative path; Made 3D: stem), converted MDL / text-FBX OBJs found again, details borrowed by id from every copy
    (current, backup, snapshots, `index.*.json` - production got `index.recovery-dev-copy.json`), the rest measured
    in Blender (150 per `_probe`), pictures reused / drawn (categories borrowed too). CLI `imported.py rebuild [--from ...]`,
    `POST /api/imported/rebuild`, Assets -> Imported -> Packs -> "🛠 Rebuild the list". Dev test: list cut to 3 models
    -> rebuilt 596/596 with identical ids and pictures; a pack's sizes measured again = identical.
  - `tests/test_index_safety.py`: two writers keep both changes, a broken list is never empty, snapshots.

- **Editing and renaming** (the user, 2026-11-28): Sets -> ✏️ Edit (`editSet`, `PUT /api/sets/<id> {name, description,
  light, ambience}`, `settings.write_json`; not the code-built Legacy sets) - the description is what `match_set` /
  `auto_set` and the writer read. Made props: a Name field (`PUT /api/assets/props/<kind> {name}` -> `name` +
  `renamed`; `propgen._save` keeps a renamed name through redesigns/rebuilds); matching stays by `kind` (the id), so
  a rename is a label only. Imported models' names DO steer matching (✏️ there since 2026-11-25). Animations: ✏️ =
  `animgen.rename(old, new)` (files move, the old word goes to `aliases`; `animlib.aliases()`; `ensure` and
  `run_episode.resolve_animations` map old words - scripts and older videos keep working; a taken word is refused).

- **The writer in steps** (the user: better writing with local models / the big server only):
  `llm.generate_script(steps=True)` = `research(title)` (the model names the Wikipedia article that explains the real
  subject - `_article_text` exact title; refused when its first line says film/album/company..., `NOT_A_SUBJECT_PAGE`,
  or it shares no word with the title; else `factcheck.article` search; cached `build/research/`) -> `plan_script`
  (JSON answer + one beat per line + punchline, from the facts) -> two `_draft`s (temperature t and t-0.25, each
  cleaned + `tidy_writer_lines`) scored in code (`score_script`: slips, length, title words, beats followed, repeats)
  -> `review_script` (only the lines a check names as wrong get a new line; `polish_script` rewrote every line and the
  small model made good lines worse) -> tidy. `steps=False` = the old one draft + polish. Comparison on 6 titles with
  the local 8B (first run): the title-word Wikipedia search found the film "Moving Violations" for the Sun and
  biogas for plants - hence the model-named article; after that: plants/deja vu clearly better, fur slightly, cloud /
  goldfish about the same, the Sun still nonsense (no facts + 8B). 11-22 s a script (was 7-340 s). Plan words copied as
  labels ("Punchline:", `+punchline enter`) and a bare "@ place" are tidied (`NOT_SPEAKERS`, `_bracket_ok`).

- **Cast fixes from production** (2026-11-28): "What happens if the internet runs out of Wi-Fi": `+mail_truck crashes_in`
  wasn't a known verb (read as enter), the stand-in Ambulance drove from off-screen right to a spot on her left -
  through her. `autodirect.VERB_FORMS` maps other forms (crashes_in, enters, flies_by, disappears, shakes...) to the
  cast verbs; `blender_cast.offstage(target, e, side, fr, radius)` checks the straight path against where she stands
  (`_seg_dist`, `CROSS_GAP` 0.9 m + its size) and then starts from the frame's edge on the target's own side, else
  straight out away from her (enter, crash_in, exit; people and things). Dev storyboard: an ambulance crash-in and a bus
  stop beside her, never through her. "What if no iPhones existed": the AI cast step added a shadowy "bystander".
  Video editor tab "👥 Who & what appears" (`drawThings`, `castAct`): every cast member with 🗑 Remove (cast entry +
  its events + `show`; their lines become hers), 📦 My model (`pickImportedModel`; things -> `cast_models` imp:, people
  who don't speak -> `model_id`), 🧍 Actor (`pickActor` -> `actor`), ✨ Make its own, ↩ Auto; and every shot cutaway
  with 🗑. Browser-checked on a copy of the iPhones episode (bystander removed, saved).

- **Evening review of 12 auto-made videos** (2026-11-28): all were written by the OLD writer - production had pulled
  the steps writer at 16:20 but the server ran since 14:27 (it imports llm once; job processes like batch.py do get
  new code). The old `polish_script` answered with `"lines": [1.1, 2.3...]` / `[""]` and was ignored every time.
  Cleanup gaps found in their raw answers and fixed in `tidy_writer_lines`: a `+name` bracket with a description
  (only the name + ONE verb + style/from_ stay: `+globber enter`), hyphenated names (`+cloud_o_matic`), a bare
  `+name` inside a sentence keeps its words ("Here comes robot hiccup") and comes on, mid-line `[label:/count:/...]`
  move to the front (and carry over with a dropped line), "Lavender spins I'd pick..." keeps what she says, her name +
  any verb = narration, participle stage directions ("holding a lantern...") and cut-off lines ("...crashes in with")
  dropped, "I'm Lavender, and..." intros cut, a line said twice dropped (after the review). Random videos' titles:
  `batch.title_for` asks once more with "EVERY title must name <topic>", else keeps the best title, last resort
  `idea_title` = "What's so special about <topic>?" ("What is octopuses?"). Local re-test of 4 of those titles with the
  steps writer: magnet (true, on topic), squirrel, cloud gadget story clearly better; the mini story still fiction.

- **Captions without commas / dashes** (the user, 2026-12-02): `run_episode.cap_word` strips commas and em/en dashes
  (`DASHES`, a lone "-" / "--") from each caption word in `write_captions`; the word LIST keeps its length (an
  emptied word is skipped when drawn, a group with nothing left draws no line) so `word_t` and the hook index still
  line up. Captions only - the voice, title and end card are unchanged. Settings `captions.clean_punct` (default on).

- **People named only by a label** (production "Tubby Custard", 2026-12-01: the Business Man never appeared and she
  read "Business Man:" aloud): the draft had `Business Man: [+business_man enter] I run...` and `tidy_writer_lines`
  threw away brackets after a label / mid-line (whole). Now brackets right after a label are the line's directions,
  and a mid-line bracket keeps its `+name` parts. Safety net `autodirect.bring_labelled` (start of `direct`): a
  1-3 word label that isn't a speaker / cast member / spoken list label and is a person word or used on 2+ lines =
  `[+slug enter]` on its first line.
- **Sound dying a few seconds in** (production "What if the world signed a secret cat treaty?": silent from 4.47 s to
  the end in 2 of 4 renders with IDENTICAL filters; the same mix alone was fine every time - the 2026-11-28 loudness
  change didn't cure it): `run_episode.render_mix` mixes the sound in its OWN audio-only pass to
  `build/<name>/audio/mix.wav` (gain, limiter, apad, fades), checks it with `dead_air` (a `silences` stretch >= 3 s
  starting before the last line's start) and makes it again once; the final encode just takes `[N:a]anull[a]` from
  the wav (the audio chains are left out of its filter graph). No wav = mixed in the encode as before.
  `review.dead_air_issues` warns when a finished video goes silent while she should be talking.
  - **The real cause** (2026-12-03, the flu video: the separate mix went silent too, both tries): the sound died at
    EXACTLY the end of her first line (0.85 + 2.717 = 3.567 s; the treaty: 0.85 + 3.618 = 4.468 s) - amix ended when
    its first input ran out, in the job's processes only (11 runs by hand never did it). Every audio input chain now
    ends with `apad=whole_dur=<video length>` (no input ends before the others), the render's ffmpeg gets `-nostdin`
    and the server starts jobs with `stdin=DEVNULL` (they read the studio's console before).

## Show it, move, look at you (2026-12-03, a viewer's comment; `tests/test_show_it.py`; dev storyboard
`zz_check_show_it`; NOT yet run in production)
A viewer on a Mars video: "demonstrate the topic using objects or movements, and look at the camera". Three
production space videos had 40+ shots each, 0 cutaways / shown / held things, ~60 % idle, a third side/high/tiny
(the AI scene step is asked for 2 cutaways at most and rarely gave any; 15 of the last 60 auto-made videos had one,
all from the writer). Three director passes (end of `direct`, after `conversations`; `story_fx`):
- `show_topic(shots, cast, title)` (`direct(topic=True)`; off for a template camera like selfie): every `DEMO_EVERY`
  2 lines at most, `MAX_TOPIC` 6 a video, the line's thing (`topic_thing`: `SHOW_WORDS` + `HOLDABLE` + the last word
  of every imported model's name; needs a determiner / number before it, a plural or the title; `SHOW_STOP` keeps
  the set's own furniture and generic words out; title things win; one thing twice at most) becomes a DEMO: cast
  `{type: thing, looks, demo: True}`, `appear` with `to` = 1.15 m beside where she stands (`_xy`, recorded per shot in
  the loop and fixed when a walk is dropped), she `point`s `at` it on the first beat, the line is medium static, it
  `vanish`es at the next line. Every third one is a `cutaway` instead. Never the hook, others' lines, lines that
  already show something (vanish/exit don't count), walks, poses (lie/kneel/sit), fire, place changes, two-shots.
  Blender: `blender_cast` sizes a demo `DEMO_H` 0.9 m tall and `demo_focus` frames her + it on every shot it's in.
- `gestures(shots)`: `GESTURE_CUES` words on idle beats -> `show_big` (arms wide, a close camera becomes medium),
  `show_small` (hands together at the chest), `count_off` (finger up, line-start first/second... or "number 2"),
  `shake_head`, `nod`, `think`; never the same on two beats in a row; at most 60 % of idle beats (min 3).
  `show_big` / `show_small` / `count_off` are `animlib.BUILTIN` animations (real names, listed in `catalog.ANIMS`)
  from new ARM poses `arms_wide`, `hands_small`, `finger_up`, each picked from 2-4 rendered variants.
- `eye_contact(shots)`: her talking shots from `AWAY_CAMS` (side, high, tiny, back, silhouette) capped at one in
  `AWAY_EVERY` 6, spaced; the rest -> dramatic / medium / wide / closeup. Brackets (`_set_cam`), walks, pointing,
  events, other speakers keep theirs. Blender `look_at_lens`: on her own lines her HEAD turns to a side / dramatic /
  low camera (`LENS_LOOK`, offsets copied from CAMS - defined after the pose loop) and looks up at a high one.

## Story loop + section headers (2026-12-03, from a storytelling Reel the user liked; `tests/test_story_loop.py`;
NOT yet run in production)
- Writer: `llm.loop_rule(n)` in `plan_script` = beat roles HOOK -> STAKES (why it matters to the viewer) -> BIG
  QUESTION -> HEAD FAKE (expect A, turn to B) -> RE-HOOK (n >= 8) -> punchline echoing the hook; the plan also returns
  `stakes` / `question` / `head_fake`, given to the drafts as "the story's spine"; role words copied into beats are
  stripped (`PLAN_NOTE_ROLE`) and as line labels dropped (`PLAN_LABEL`, "Re-hook:" in `fix_label`). `score_script`
  +1.5 for a question before the last line, +1.5 for a `TURN_WORDS` word in the middle. `writer_system` has the loop
  as a story rule (the one-draft path too).
- `[header: STEP 2 / The big question]` (`overlays.py` kind `header`, also heading/section/chapter; "/", "|", " - " or
  ":" splits the two lines): top centre where the title sits, line 1 in `title_color`, line 2 bigger in
  `title_color2`, waits for the title card (`events(title_end=)`), stays until the next header / off / the end card,
  pops in on a change, shrinks to fit. Settings `captions.hud_kinds.header` (on), editor Text tab tick.
  `autodirect.auto_header` (in `direct`): "Number 5: the blue whale, ..." / Step / Clue / Round / Reason / Tip / Part /
  Fact / Myth labels get `[header: Number 5 / the blue whale]` (subject = 1-4 words before the first punctuation).
  The writer is told about headers when the kind is made of parts (`HEADER_WORDS`).

## Reel styles (2026-12-03, from 5 reference Reels the user sent: a walk-and-talk lore duo, an AI talk show host,
a desktop meme, two game-HUD comfort POVs; `tests/test_reel_styles.py`, `tests/test_caption_styles.py`; dev storyboards
`zz_check_pov`, `zz_check_talkshow`, `zz_check_walk`; NOT yet run in production)
- **Caption looks** `captions.style` (`run_episode.CAPTION_STYLES`, `caption_look` merges it over the captions; a
  1-word brain rot group stays 1): `pixel` (as before), `boxed` (sentence case, 6 words, BorderStyle 3 box -
  OutlineColour = the box - low at 0.2 H, wraps instead of shrinking), `highlight` (sentence case, 4 words, outline,
  `key_word` = the group's hook-style word in `highlight_color` yellow). A template's `caption_style` is written into
  the episode's captions by `server.remember_look` on its first render. Settings row "Caption look"; the old
  `captions.mode` row is now "Words at a time". Editor Text tab: `style` select.
- **Overlays** (`overlays.py`): `[battery: you 12]` = a meter with `look: battery` drawn by `_battery` (outline,
  nub, fill green/yellow/red, % inside; at the top 0.075 H when there are no headers, starting after the title/POV,
  else in the HUD column); meters to `METER_MAX` 999 (`_bar` fill up to 1.8x the track, % pushed past it, bigger);
  `[arrow: X]` (`_arrow`: Sticker-style label + a bobbing vector arrow at 0.68 W / 0.36 H, the shot, <= 3 s);
  `[pov: a / b]` (`_pov`: rounded purple vector box at 0.07 H, "POV:" + text white, the part after "/" in the
  title's 2nd colour, `POV_SECONDS` 4; `write_captions` drops the title card when a POV shows and the HUD column
  moves below it only for items shown during it). `hud_kinds` gained `arrow`, `pov`. `llm.KEYED` keeps
  battery/arrow/pov/emote brackets.
- **Emotes** (shot `emote`: sweat, heart, anger, sparkle, question, exclaim): `[emote: x]` (`EMOTE_WORDS`;
  `[emote: off]` = "" blocks the automatic one and is removed at the end of `direct`), automatic `autodirect.emotes`
  (`EMOTE_FOR` by expression/action, `AWKWARD`, `LOVE` words; first beat of her lines, `MAX_EMOTES` 5, never on
  neighbouring lines). Blender `build_emotes(RIG)` (only kinds the video uses): unlit primitives / a "?"/"!" text
  object on an empty on the head bone beside the top of her head; `emote_amount` pops in with a bounce and shrinks
  at the shot's end, `EMOTE_SCALE` by camera (a wide shot 2.6x); `VRoidRig.write` keys the holders' scale. Main
  character only.
- **POV**: camera `pov` (`CAMS` (0, -1.45, 0.95), head, 26 mm: the viewer's low eyes; `look_at_lens` nods her head
  down; in `CLOSE_CAMS`, `overlays.CLOSE`, low captions; `CAM_WORDS` first_person/viewer, `pov` left `JUNK_WORDS`).
  Animation `pat` (`animlib` BUILTIN, loop, ARM `pat_up`/`pat_down` (-0.95/-0.8, 0.25, -0.5, 0.45/0.3) - a level
  arm read as a raised hand from the low camera; picked from 3 rendered candidates). `[do:<known anim>]` = that
  action now (not a "want"); `LINE_LONG` (pat) carries over every beat of its line. Template `pov` (camera pov, POV
  card, battery / fear meter, pats, emotes, `caption_style` highlight).
- **Talk show**: light `stage` (`LIGHT_KEYS`: a near-black world; when any shot uses it a SPOT light `spotlight`
  tracks her `aim_body` from (+0.4, -2.2, +5 m) of her, energy 1600 on the shots where stage is the current light);
  `catalog.LIGHTS` + alias spotlight. Template `talk_show` (pov card, puns, sweat/sparkle emotes, creepy-cute last
  line, `light: stage`, `place`). A template `place` is used by `autodirect.auto_set(template=)` instead of asking
  the AI (callers: `/api/ai/script`, `/api/autodirect`, `/api/scenes/plan` (Custom Video sends `template`),
  `run_episode`).
- **Walk and talk**: `direct(stroll=True)` (templates `MOOD_KEYS`) -> `walk_and_talk`: every shot but cutaways /
  shows / arrivals gets `stroll`, her walks go, cameras cycle `STROLL_CAMS` (medium follow, lead, wide follow,
  closeup) unless the script chose one; no show_topic demos. Blender `build_track`: a stroll shot restarts everyone
  at `STROLL_HOME` (her spot at the first stroll shot; co-stars `STROLL_SIDE` 0.9 m beside her) and walks them
  towards the camera at `STROLL_SPEED` 0.8 m/s when the action is in `STROLL_WALK` and the camera isn't close (a
  close-up = they stop for a beat); walking listeners keep facing ahead (`fix_faces`); the camera frames the pair
  (aim = a keyed empty at their middle, 1.2x further). Co-stars (main characters) only - cast people / regulars
  don't stroll yet. Template `walk_talk` (funny future "history" + cute reactions, `caption_style` boxed).
- **Hug** (the user: "DO THIS"; `tests/test_hug.py`; dev storyboards `zz_check_hug_twin/_mom/_solo`): `[hug]`,
  `[hug mom]`, `[hug: +twin]` or a line of hers with `HUG_WORDS` -> `autodirect.hugs` (before the LINE_LONG carry): the
  partner = the named one, else the speaker of this / the line before / after (a co-star or cast person), else the last
  person who came on, else nobody (she hugs the camera); shot `hug: <who>`, action hug for the whole line, a close /
  side camera becomes medium; a cast person also gets a `{who, do: "hug"}` event. Blender: `build_track` walks a
  co-star to `hug_spot` (`HUG_GAP` 0.3 m to her screen-right) and both play animlib `hug` (ARM `hug_arms`, picked from
  rendered candidates: hands behind the other's back) turned `HUG_YAW` 1.15 rad to each other; `blender_cast` does the
  same for a cast person (event hug: walk over, then hug to the shot's end). Alone: `hug_you` (arms open to the lens
  `hug_open`, then closed round nobody `hug_air`). The writer is told about `[hug]`.
- **Dark flash between lines** (`look.line_flash`, default on; Settings -> Look; `tests/test_line_flash.py`):
  `run_episode.flash_times` = the cuts where a new script line starts (not between one line's beats, not on a wipe; shot
  `flash` true/false forces it), `flash_filters` = two full-frame `drawbox` black boxes (0.55 for 2 frames each side,
  0.85 on the last frame of the old line and the first of the new) at the start of the ffmpeg tail (before grain).
- **Desktop meme** (the user: "use a made up desktop"; `pipeline/desktop.py`, `tests/test_desktop.py`, dev rough
  preview `zz_check_desktop`): template `desktop` (`"desktop": True`; episode `desktop` wins) = her frames shrunk into a
  window (`WIN_*` shares, nearest-neighbour) over a gradient wallpaper (`wallpaper_cmd`, ffmpeg `gradients`) at RENDER
  res, before the low-res chain (so tint / pixels / captions treat it like the picture): `run_episode.desk_spans` ->
  `desktop.filters` (overlay enabled on desk shots only). The chrome (frame, lilac title bar "catcam", two round
  buttons), taskbar (paw start button, "PurrOS", 11:11), three icons and the drag cursor are ASS drawings
  (`ass_lines`, layer 0, written before the captions so they stay under them). Shot `desk` (`[step_out]`,
  `[desktop: off|on]`) carries on to later shots; `drag` (`[drag]`, carried over the line's beats, merged into one
  span) moves the window `DRAG` out and back (ffmpeg expression + ASS `\move` halves). Overlay kind `dialog`
  (`[dialog: title / text]`, also popup / alert; `hud_kinds.dialog`): `desktop.dialog` = alert box at 0.15 H with OK /
  Cancel, a cursor gliding to OK, OK darkens near the end. Storyboards don't show it (no ffmpeg pass).

## Sets from Source engine maps (2026-12-03, the user asked about Garry's Mod .bsp maps; `tests/test_bsp_convert.py`;
dev storyboard `zz_check_bsp_map` on the test yard; NOT yet run in production, no real map tried - the user has none
picked yet: only maps they made or whose license allows reuse)
- `pipeline/bsp_convert.py` (stdlib, like mdl_convert): `Bsp` reads the header (VBSP 17-22; an L4D2-style lump table
  - version first - is detected by `_sane`), Valve LZMA lumps (`_unlzma` -> `lzma` FORMAT_ALONE). `polygons` = faces
  (planes, vertexes, edges, surfedges, texinfo, texdata + string table; `FACES` else `FACES_HDR`), each turned
  counter-clockwise from its front (`_orient` vs the plane normal + `side`), tool faces out (`SKIP_FLAGS`, `tools/`,
  `TOOL_WORDS`), displacements as a (2^power+1)^2 grid (`_displacement`, SDK order: corner 0 nearest startPosition,
  left = c0->c1, right = c3->c2, ndx = i*n+j - the orientation is untested on a real map), static props from the
  `sprp` game lump (entry size measured, origin + angles + model index) through `mdl_convert.parse_source` when the
  .mdl/.vvd/.vtx are in the pakfile or `--models`. `region`: centre = `pick_centre` (spawn classes, `ent:N`, `x,y,z`),
  ground = the highest up-facing face under it at most 12 units above its feet, turned so the spot's yaw looks along
  +y (`turn` adds degrees), metres (`UNIT` 0.01905), Sutherland-Hodgman clip to +-radius / -3 m..height.
  `colour_for`: texdata `reflectivity` (vrad's average texture colour, linear -> sRGB, saturation x1.25; the 0.5 grey
  default = none) else `NAME_COLOURS` else a hashed soft colour - never a texture. `write_obj` = Y-up OBJ (`v x z -y`).
  `wall_obstacles` (walls at 0.15-1.6 m -> circles r 0.35 every 0.5 m, 400 nearest), `walkable` (0.75 m grid on floors
  at |z| <= 0.35, clear of them), `marks` (center = the spot, front/back/left/right near the usual places inside the
  view cone, spot_1..4 spread out), `indoor` (a ceiling over the centre).
- `pipeline/bsp_set.py` `recipe_for` -> `sets/<id>/map.obj|mtl` + `source.bsp` + `sets/<id>.json` (theme `"map"`,
  `props: []`, `map {file, colours, obstacles, source, center, radius, height, turn}`), then `set_preview`. `--replace
  <id>` = a new region (old json/png to `sets/.trash/replaced-...`). Prints `SET_ID=`.
- Blender: `blender_sets.map_geometry` (instead of floor/walls when the recipe has `map`): loads the OBJ, swaps each
  material for a COPY of `H.mat(colour)` (fogged) with back-face culling (+ shadow culling: the sun shines in
  through a ceiling seen from above; a map only has faces looking into its rooms, so a camera outside a wall sees
  through it), and a floor-coloured skirt at -0.14 m. `blender_build._obstacles` adds `map.obstacles`. Known: a wall
  between two rooms has faces on both sides and still blocks a camera in the other room.
- Web: `POST /api/sets/from-map` (body = .bsp -> `build/maps/<stamp>-<name>.bsp`, answers info + `spots`),
  `POST /api/sets/from-map-make {file | set, name, center, radius, height, turn, light, props}` (job kind `set`),
  `GET /api/sets/<id>/map` (spots + current region). `list_sets` gives `map` (the source name). Sets page: "🗺 Set from
  a game map" panel, `openMapRegion` dialog, map cards show 🗺 and "🗺 New region" instead of Regenerate / Layout.
- **Spot picker** (the user, 2026-12-03: "manually set the point... the camera went inside walls... multiple spots for
  one map", "both [2D and 3D] but can swap between"; `tests/test_map_picker.py`; browser-checked in dev on the test
  yard, desktop + phone; NOT yet tried on a real map): `pipeline/bsp_view.py` `view_data` = floors (2D polygons,
  height, palette index), walls (segments + bottom / top), one triangle mesh (cm ints + a colour per triangle,
  `MAX_TRIS`), floor `levels`, spots, in map metres z-up; `cached` -> `<file>.view.json`; `pins` = spots of sets
  already made from that map (by `map.source`); `hammer_centre` -> `--center "x,y,z,yaw"` (Hammer units, +8 above
  the floor; `pick_centre` reads the 4th number as the yaw). `GET /api/sets/mapview?file=` (an upload) /
  `/api/sets/<id>/mapview` (`map_source`); `from-map-make {from_set}` = a NEW set from that set's source.bsp
  (`bsp_set --source-name` keeps the map's name so its spots group). `web/js/mappick.js` `openMapRegion({file|set|
  from_set})`: 🗺 Map (canvas: floors of the chosen level, lower ones faint; walls; click = spot on the floor under
  it, drag the arrow head = turn, drag = pan, wheel / pinch = zoom; the wide shot's cone from `MP_CAM_BACK` 6 m,
  red when a wall is nearer) / 🧊 3D (three.js 0.160 from unpkg, own orbit controls, roof clipped at level + 3.2 m,
  click a floor = spot, 🎥 Camera's view); per spot name, size (📐 Fit = 75th percentile of 24 wall rays), height,
  ⟲ ⟳, a camera-room note; ➕ Another spot; one job per spot. Sets page: "🗺 Move the spot" (data-mregion) and "➕
  Another spot" (data-mspot); a map's sets sit together, "spot k of n".
- **Cameras stop at map walls** (`blender_build.MAP_BVH`: a BVH of the meshes `map_geometry` tags `map_mesh`):
  `_wall_clear` casts from her head (`EYE` 1.2 m) to the camera (push/pull at 1.3x, orbit at +-0.6 rad); a wall
  pulls it in to `WALL_PAD` 0.35 m inside, and with under `WALL_MIN` 1.6 m left it swings round her to the most open
  side; logged `[cam] shot N: a map wall in the way`. Dev storyboard `zz_check_map_walls`: tiny 7.9 -> 3.5 m, inside.

## Code split (2026-12-03, the user's cleanup)
`autodirect.py` (2,231 lines) and `llm.py` (1,811) were split by moving code verbatim (a scratch splitter: each def to
its module, each constant to the lowest module that uses it, no import cycles), checked with a snapshot of the
director + writer cleanup over every dev episode's script and extra scripts (identical before / after) and the tests.
Both old modules re-export every name, so nothing else changed. Unused imports / constants were removed.
- **The web app** (2026-12-04, same verbatim-move approach): `web/app.js` (4,721 lines) -> `web/js/<part>.js` (core,
  editors, create, custom, ideas, stats, sets, assets, imported, videos, characters, settings, gif, + the old
  actors / logs / mappick, then `boot.js` last). They are plain scripts sharing one global scope, loaded in that
  order by `index.html`: only code that runs at load time cares about the order (`PAGES = {}` is in core, each page
  file adds itself, `boot.js` fills the rest and starts the router). `web/server.py` (2,281 -> ~960 lines): the API
  areas moved to `web/make_web.py`, `videos_web.py`, `sets_web.py`, `assets_web.py`, `characters_web.py`,
  `settings_web.py` (+ the helpers only they use) - `AREAS` / `ROUTES` in server.py send `/api/<head>` to
  `<module>.handle(h, method, parts)`. They `import server as SV` and read its names at call time;
  `sys.modules["server"]` is set to the running module so that is the same one when server.py runs as a script.
  Checked: every page and popup in the browser (no errors), every API area answers, a storyboard job, the tests.
- **The hidden old Create page is gone**: the random flow and Custom Video's finish call `saveEpisode()`,
  `renderEpisode({fresh})` and `directEpisode(script)` (create.js) on `CS` instead of clicking hidden fields. A
  random video always starts a NEW episode (before, a second random video reused the first one's file). Gone with
  it: Re-apply look only from the Create page (the video editor keeps its own), the JSON box, title chips.
- **Phone polish**: no page scrolls sideways at 375 px (Videos cards: `minmax(0, 1fr)` columns + long titles break;
  Stats tables scroll inside their panel; the video editor's on/off boxes no longer stretch), compact card buttons
  (two to a row), bigger ✕ / check chips on touch screens.

## Review of ~160 auto-made videos (2026-12-03, unit-tested `tests/test_auto_review.py`; NOT yet run in production)
- **Guests** (`pipeline/autopick.py`): idle auto-make and the weekly plan sent `regulars: []` - none of the user's 6
  regulars ever came. `plan_items` (Settings `idle/plan.guest_chance` 40 %) puts one regular on a batch item:
  `guest_fit` = the one whose role words fit the title/topic (`GUEST_TOPICS`: business -> money/stock..., beach/surfer
  -> ocean..., construction -> pyramids/bridges..., dragon -> myths/dinosaurs..., adventure -> space..., mom ->
  home/Christmas...), else any regular. `batch.py` reads `item["regulars"]` (writer note + `actor` on the cast); a
  random video's own guest card is dropped then; a Conversation kind is allowed only with a guest.
- **Kinds**: 76 of 158 were What if. `autopick.recent_kinds` (newest batch/idle episodes) -> `kind_order` / `next_kind`
  (least used first): random videos' kind, and `weekly.spec_for(rank=)` for idle ideas.
- **Sets**: ~150 new sets in four days. `new_set_chance` (30 %) - else `item["new_set"] = False` -> policy `"loose"`
  (`match_set` accepts a 0.25 fit instead of 0.5; random videos try their place card against your sets first).
  `match_set` drops camera words from a place ("Cutaway at Sunset" was a set).
- **Labels that became cast** (`llm.fix_label`, in `_clean_lines`, `tidy_writer_lines` and at the start of
  `autodirect.direct` so old scripts get it too): `SPOKEN_LABEL` takes one word before a list label ("Speed round:");
  `SEQ_WORDS` labels ("First:", "Then chaos:", "So:") are said with a comma; "X shrugs/says/is:" (`LABEL_VERBS`) =
  X's line, hers (no label) when X is her / a pronoun / `NOT_SPEAKERS`; "Cutaway: the Step Pyramid, ..." = a
  `[cutaway: the Step Pyramid]`. The `+slug` the writer added for such a label is taken out.
- **Writer**: `limit_nya` (at most 2 "nya" a script, first and last kept; ~40 % had one on every line); a sentence
  narrating her mid-line ("...Lavender turns red, tears in her eyes") goes; a steps script under 60 % of its lines
  gets one more draft ("Write ALL n lines"; 3-5 line videos).
- **Titles / ideas** (`ideas.name_problem`, `same_sides`): company / product brands, teams, stars (`BRAND_WORDS`:
  76ers, Boeing, Tesla...), letter+digit names and slashes (Fate/Apocrypha), titles about the catgirl herself, "a
  magnet or a magnet". Used by `pick_ideas` (dropped), `weekly.pick` (older ideas skipped) and `batch.title_for`
  (`title_ok`; items carry `trend`). **Pop culture is a topic** since 2026-12-11 (the user: "I'd like to talk about
  Minecraft and other pop culture, anime"): games / anime / films / memes are no longer dropped and `PICK` welcomes
  them; the picture stays original - `propwords.FRANCHISE` names (pikachu, creeper, hogwarts...) are `not_a_thing`,
  so no prop / cutaway / Made 3D model is built for them. The "capitalised word from the trending item" rule is gone
  (Title Case posts dropped "Best", "Flash", "Japan"); real people are left to `PICK`'s "no real person" rule.
  `BLOCK` gained body dump / true crime / serial killer.
- **Only real things on screen** (the user, same day: "better having nothing than something" - the Pokemon Top 5's
  cutaways "Pokemon Platinum"... were AI-designed consoles, kept in the prop library): `propgen.is_real(kind, looks,
  ollama)` = False for a FRANCHISE word, else the AI's yes/no (`IS_REAL`: one physical thing - objects, food, animals,
  vehicles, buildings, generic creatures; not games, films, brands, their characters, ideas, events, places),
  cached in `assets/props/.real_check.json`; no AI / preview = True. `design` asks it after an exact imported model
  and a stock prop, BEFORE an imported stand-in or the library -> `nothing_def` (a cutaway of it is dropped);
  `resolve_cast` the same for cast things (not built-in props), and a non-speaking franchise-named person nobody
  plays (`+pikachu enter`) is nothing too (a speaking one still gets a generic actor).
- **A thing comes on only when its line names it** (the user: "yes, only show a thing when its line names it"):
  `direct_story.named_in(name, said)` = the name's head word (`propwords.head`; 5-letter stem: consoles, van) in the
  spoken words. `limit_things` drops a planner thing (`appear ... object` = event kind thing, or `demo`) whose arrival
  line and the line after don't name it; `add_cast_plan` skips the AI cast step's things the same way. The script's own
  `+lamp enter` / `[hold: x]` brackets, people, KEEP_THINGS, frames, the pet and styled cast stay. Cutaways already
  need their line to name them (`resolve_cutaways`).
- **Famous people in ideas** (the user: "let in celebrities... the Beatles, John Lennon"): `PICK` welcomes musicians,
  bands, actors, artists, inventors, historic figures (private people, gossip, crime, tragedies still skipped);
  `BRAND_WORDS` lost bts / taylor / swift. On screen they're never modelled: `IS_REAL` says a named real person or
  band is no thing (nothing shown); a `+john_lennon` person gets a generic actor like any role.
- **Facts**: `factcheck.TEMPLATES` + how_it_works, deep_theory. In `batch.py` (render on) the check runs BEFORE saving;
  `factcheck.fix_lines` rewrites each contradicted line once from Wikipedia's note (`FIX`, local model), or leaves it
  out (never line 1, never a line with +cast / @ place), then the script is directed again.
- **Shapeless cutaways** (`autodirect.ABSTRACT_THINGS` / `is_abstract`): `resolve_cutaways` skips them (cold air,
  sunlight, immune system: 9 of 12 flu cutaways were dropped after designing), `[show: words]` is ignored, and the
  writer is told cutaways are solid things only.
- **Brain rot**: `/api/autodirect` raises beat_words until <= `MAX_BRAINROT_SHOTS` 48 (a pub video had 82 shots).
- Not changed: the local 9B model writes most of the nonsense; cloud AI (OpenRouter, key saved) is off in production.

## Adult audience + Duo vibe (2026-12-03, from a polished anime duo Reel the user sent; `tests/test_duo_vibe.py`;
dev storyboard `zz_check_opart` on the pattern set `zz_check_marble_8623`; NOT yet run in production)
- **Adult by default, no switch** (the user: "keep the adult mode as default with no switch"; all characters are
  adults, Lavender is the user's own persona): `llm_lines.AUDIENCE_RULE` in `writer_system` (swearing, drinks, bars,
  smoking / vaping, dark humour, horror OK), "family-friendly" gone from the brain rot rule, `review_script`,
  `polish_script` (flags slurs instead of swearing) and `ideas.PICK` (still skips real people, politics, tragedies,
  crime, betting).
- **Bleep** `audio.bleep` (default False; Settings -> Render & audio; episode `bleep` wins): `run_episode.SWEAR`
  words, `bleep_spans` (word times, else spread by length) -> the voice input gets `volume=0:enable=...` and a
  `sine` lavfi input per word (`BEEP_HZ`, `BEEP_VOLUME`) joins the mix; captions get `censor` ("f***").
- **Smoking / drinks** (`direct_story.vices`, before `held_things` in `direct`): `SMOKE_RX` / `DRINK_KINDS` on her own
  lines (`NOT_SMOKING` smoke alarm..., `NOT_DRINKING` drink water...) -> a held cast thing (`held`, `vice`) kept over
  consecutive lines about the same thing, `particles` += `smoke` on smoking lines; `MAX_VICES` 4. Built by
  `run_episode.VICE_PARTS` / `vice_kind` / `vice_def` (cigarette with a glowing tip, cigar, vape, lighter, beer, can,
  wine, cocktail, shot, champagne, whiskey; parts written with BOTTOM z, converted to middles) in `resolve_cast` -
  never AI-designed. `blender_fx` "smoke" is an EMITTER (`emit` = forward / side / up of her, `life`; `_emit` uses
  `TRACKS[PRIMARY]["yaw"]`), not a box.
- **Cheek kiss** (`direct_story.KISS_RX` in `hugs`): with a partner = hug + blush + heart emote; alone = the
  blow_kiss the line already has ("blow you a kiss" is never a hug).
- **Pattern worlds** (`pipeline/opart_set.py` recipe theme "opart" + `pattern {kinds, colors, speed, scale,
  change_every}`, `PALETTES`, `KINDS`; `blender_opart.py`): `blender_sets.build` calls `blender_opart.build` (a 26 m
  disc + dome, one unlit material: world Position warped by a 4D noise -> wave / checker branches (swirl = diagonal
  bands distortion 12, rings = RINGS "Z" (spherical went flat on the dome), stripes, zebra, checker) each times a
  Value-node weight, summed, smoothstep-sharpened, two colours); `blender_build` calls `blender_opart.animate` before
  blender_fire: noise W, wave phases and the weights keyed every frame, `kinds_per_shot` = shot `pattern` (script
  `[pattern: rings]` / `[world: next]`, carried on) else the next kind every `change_every` lines, `BLEND_S` 0.5 s.
  `make_set.create_set` returns `opart_set.make_for(idea)` when `wants_pattern` (trippy, psychedelic, op-art,
  swirling void...) or style "pattern" - so `new:` places at render make them too. Sets page panel "🌀 Trippy pattern
  world" -> `POST /api/sets/pattern {kind, palette, change_every, name}` (job kind `set`). Socket names differ by
  Blender version: `_sock` tries Fac/Factor.
- **Gradient captions** `CAPTION_STYLES["gradient"]` (small, sentence case, 5 words, low at 0.11 H; `gradient_text`
  colours each letter along `gradient` cyan -> pink -> yellow; the hook word keeps its own pop).
- **Duo vibe** template `duo_vibe` (needs a co-star: `randomvid.NEEDS_CO_STAR`; `caption_style` gradient, `place`
  a trippy op-art void, beat_words 3): `direct(vibe=, montage_end=)` (both in `templates.MOOD_KEYS`) ->
  `direct_story.vibe` (standing beats -> `VIBE_ACTS`, cameras `VIBE_CAMS`, others `listen` dance, medium / wide =
  `both`) and `montage_end` (the last line split into one-word shots sharing its beat_group, `MONTAGE_CAMS` /
  `MONTAGE_ACTS`, `flash` between them).
- **HD Anime** look preset: `hd_res` [540, 960] + `samples` 16 -> `run_episode` sets `render_res` / `samples` before
  Blender (an episode's own `render_res` wins) and `blender_build` uses `samples` for `taa_render_samples`. Her
  textures are still the importer's 128 px.
- **First production test** (`zz_test_duo_vibe` with puppygirl): the pattern world, gradient captions, montage and
  heart emote rendered. Fixed after it: the writer looked the title up on Wikipedia (an album: its sales figures) -
  `templates.MADE_UP` kinds skip `research` (`wants_facts` -> `generate_script(facts_first=)`); the plan was one
  character's so the co-star never spoke - `plan_script(others=)` names who says each beat, about half each;
  `show_topic` demos (a barrel for "the dark one", drawers) are off with `vibe`; `vibe` keeps only the script's
  sound words (`sfx` = `sfx.trigger` or "") and montage words are silent; shot `pair` -> Blender `CLOSE_PAIR`: the
  co-star starts `PAIR_GAP` 0.8 m beside her and the two-shot sits at >= 3 m (was 1.3 m apart, ~5 m back); swirl /
  zebra warp smoother (noise detail 0.6, wave distortion 4 / 2.5, detail 0.5 - was grainy blotches); captions keep a
  comma between digits (549,000). Dev storyboard `zz_check_duo_pair`.

## Fake lore + cinematic bits (2026-12-03, from a cinematic anime duo Reel - the "No Nut November" lore; the topic
itself was left to the user; `tests/test_fake_lore.py`; dev storyboard `zz_check_fake_lore` on the neon tunnel set
`zz_check_neon_tunnel_8232`; NOT yet run in production)
- **Audience loosened** (the user: "loosen it up"): `llm_lines.AUDIENCE_RULE` allows flirting, teasing, innuendo,
  double meanings and crude meme humour.
- **Labelled packages**: `direct_story.package_of` ("a bag of nuts" / "NUT bag" -> ("nuts_bag", "NUTS"); `PACKAGES`
  bag/box/can/jar/bottle + packet/pack/carton/tin/tube/pouch; "can" only with "of") in `held_things` (no hold cue
  needed), and `[hold: x]` (`direct_lines` -> `hold_thing`, any thing, past `MAX_HOLDS`); cast `label`, the line goes
  medium + push_in. `run_episode.package_def` builds it (never AI) with `sign` text on a cream label face
  (`blender_sets.sign_text`); `resolve_cast` checks `label` before vices.
- **Title card** `[card: WORD]` (`overlays` kind `card`, also title_card / interstitial; `hud_kinds.card`, Settings
  + editor tick): `_card` = layers 40-43 from the shot's START (not after the lead) for `CARD_SECONDS` 1.1: a black
  full-frame box, a dark-red blurred smear x3, the word in `CARD_FONT` Impact `CARD_COLOR` red popping in, two black
  scratches. Windows has no brush font (only Impact / Ink Free).
- **Cold open**: template `cold_open` (or episode `cold_open`) -> `run_episode.cold_open_at` = the end of the first
  script line; the title card starts there (title_end moves with it, headers wait).
- **Template `fake_lore`** (MADE_UP: no Wikipedia; caption style gradient): the writer starts with `[hold: bag of
  X]`, one `[card: WORD]`, co-stars doubt / add to the lore, last line back to today. Pacing `places` (MOOD_KEYS) =
  `[[place, light]...]`: `direct(places=)` matches each (`match_set`, else `new:`), `beat_sets` = the rest in turn,
  `beat_lights` set each line's `light`; `fisheye` = face_closeups and asked-for wink / blush / eye-roll use it.
- **Mood lights** `lamp`, `rays`, `backstage` (`catalog.LIGHTS` + aliases; `LIGHT_KEYS` dark sun / ambient / sky):
  the director keeps them on any line (`DAY_LIGHTS` only need time words). `pipeline/blender_lights.py` (replaces
  the stage spotlight block in blender_build): `PRACTICALS` per light = SPOT / POINT lights at offsets from her,
  keyed every frame, on while that light is current (`current_lights`); `rays` adds `SHAFTS` = tilted 8-sided
  cylinders, emission + transparent mix (0.14, BLENDED), scaled 0 outside rays shots; `direct_story.mood_light_fx`
  adds `dust` particles while rays lasts.
- **Cameras**: `fisheye` (CAMS (0.05, -0.62, 1.5), head, 13 mm; CLOSE_CAMS / overlays.CLOSE / low captions) +
  `run_episode.fisheye_spans` / `fisheye_filters` = split, `lenscorrection` k1 0.3 k2 0.08 (barrel), crop 1/1.3,
  scale back, overlay enabled on those spans, BEFORE the desktop / low-res chain. `face_off` (words profile,
  face_to_face...): Blender treats it as `both` at head height, 35 mm, `max(2.0, (span+0.6)/0.48)` back; `fix_faces`
  turns everyone all the way to the nearest other main; alone = her profile (CAMS (3.0, -0.4, 1.45)). Duo vibe:
  `VIBE_CAMS` gained fisheye, every other close duo shot is `face_off` (`FACE_OFF_EVERY` 2).
- **Neon tunnel** (`opart_set` `SHAPES` dome | tunnel, palette `neon` = 6 colours, `SHAPE_WORDS` tunnel/corridor/...,
  `--shape`, Sets panel Shape select, `POST /api/sets/pattern {shape}`): `blender_opart.material` runs `total`
  through a ColorRamp when there are > 2 colours (emission 1.5); `build` adds a 44 m open cylinder along y (r 4, centre
  z 1, y +6) with normals inward and the ONE material `use_backface_culling` (the dome flipped inward too), so side /
  high cameras outside it see through.
- Storyboard fixes: two-shots (`both`, `face_off`) now go through `_clear_view` too (aimed at the pair's middle; a
  park tree filled one), and when every side is blocked the camera comes in closer (0.75 / 0.55 / 0.4); `CLOSE_PAIR`
  also for face_off shots; weather never falls in an opart set; the fisheye sits a little above her eyes.
- **Co-stars lost their lines** (production "What would happen if puppygirl and Lavander made out forever?": the plan
  split the beats "Lavender: ..." / "puppygirl: ...", but both drafts came back with no labels and she said all 13):
  `writer_system(others=)` opens with "N characters ... who talk to EACH OTHER" + the Name: rule (the old "ONE
  animated character who talks to the camera" won over the co-star note), and `llm_writer.carry_speakers` gives an
  unlabelled draft line its beat's co-star name (same count = line by line, else the beat sharing 2+ word stems).
  `tests/test_co_star_lines.py`.
- **Auto-make with co-stars + trippy places** (the user, 2026-12-04: "is it genuinely randomized with everything?" -
  auto-made videos always sent `co_stars: []`): Settings `idle/plan.co_star_chance` (25 %, 👯 rows in 🌙 Auto-make)
  -> `autopick.plan_items(co_star_chance=)` puts `co_stars: [id]` (`co_star_ids` = your other characters with a model
  file, never the active one) on a batch item; `batch.py` passes them to the writer, the director and the episode,
  and a random video may then be Duo vibe / Conversation (no regular needed). 🎲 place cards (randomvid + web/js/create.js)
  gained a neon tunnel, a swirling trippy pattern void, a psychedelic rainbow dreamscape (`wants_pattern` makes them
  pattern worlds). `tests/test_auto_co_star.py`.

## Couch date (2026-12-04, from a cosy duo Reel the user sent: two on a sofa, touches, a kiss, a tea + smoke tag;
`tests/test_couch_date.py`; dev storyboards `zz_check_couch*` on the hand-made set `zz_check_couch_room` at 540x960 via
a scratch wrapper (the storyboard is 216x384); NOT yet run in production)
- Template `couch_date` (MADE_UP, `NEEDS_CO_STAR`, gradient captions, `place` a pastel bedroom with a big sofa; pacing
  `couch: True`, a MOOD_KEY): the writer gives short lines to each other, touch words, `[kiss]` before the line that
  leads to it, a dazed reaction, then a 1-2 line tag scene `[@ another place]` (tea, a drink or a smoke).
- Director `direct_story.couch_date` (end of `direct`, after hugs): every shot until the first place change gets
  `seat: "sofa"`; walks / poses / hugs go (a hug = a `cuddle` touch); auto confetti dropped; cameras `COUCH_CAMS`
  (two-shots `both`). Touches (`touch: {do, by, to}`, do = pat / poke / cuddle / arm_around / lap_sit): the script's
  action ([pat], [poke], [cuddle]...), else `TOUCH_CUES` words (boop, good girl, come here, hold me, lap), else
  `AUTO_TOUCHES` every `TOUCH_EVERY` lines, `MAX_TOUCHES` 6, by the speaker to the other; a heart emote when she's
  the one touched. `[kiss]`: the line is said to the other (`talk_to`, two-shot), then `KISS_CAMS` silent shots
  (`line ""`, `KISS_SHOT_S`, `kiss: <partner>`, `sfx ""`). Alone: no touches, `[kiss]` = blow_kiss. Catalog anims
  kiss / poke / cuddle / arm_around / lap_sit.
- Blender: `seat_act` (in `build_track`, before the hug code) puts every main character (`SEAT_ORDER`) on the seat
  `seat_place` finds (a set prop whose name has a `SEAT_H` word, built-in sofa/bed/bench heights x scale, else the
  floor), side by side (`SEAT_SLOT`; `CUDDLE_SLOT` for touches, `KISS_SLOT` for a kiss), the seat's yaw, and picks
  the act: kiss (both), the touch (`a_touch` for the toucher, `a_touched` for the other), else the shot's own action
  (standing-only ones -> idle). `seated()` runs after the animation in the frame loop (hips onto the seat, thighs
  forward, `raw_legs` so a cut doesn't slide her; hands in the lap for calm anims; head `_look` to the talker).
  `_side` +1 = the other one is on my left (+x): head `turn` / chest `twist` > 0 go that way. `TOUCH_ARMS` were
  picked from rendered storyboards (pat over the head, poke at the cheek, arm round the shoulders, lap = on their
  near knee, turned `LAP_TURN` away). `a_kiss`: twist + head turn to each other, a small lean, mirrored tilt, near
  arm round them, eyes closed (expression `kiss`, blush). A standing `kiss` shot with `hug` uses the hug spot.
  `fix_faces` leaves seated ones at the seat's yaw; cameras turn with a rotated sofa; seated two-shots are closer
  (`dist` 2.3+) and aimed lower.
- Smoke puff (`pipeline/blender_puff.py`, after blender_fire): shot `puff` (vices: the last beat of every smoking
  line of hers) = a cluster of emissive lilac-white balls from her mouth, swelling and drifting sideways, fading.
- Look preset "Dreamy Pink" (HD res, strong bloom, lifted rosy blacks, tint `pink`); never forced by the template.

## Job controls (2026-12-04, the user: "stop, pause... move the order of what is being rendered"; `tests/test_job_control.py`)
- Lanes (`server.LANES`) are lists of waiting jobs (was `queue.Queue`) guarded by `LANE_LOCK` (a Condition the
  workers wait on); `queue_place(job)` = 1-based place, `move_job(job, first|up|down|last)`.
- `stop_job`: a waiting job leaves its lane (never starts); a running one gets `stopped` and `proctree.kill` (Windows
  `taskkill /T /F` = the job's Python and every Blender / ffmpeg / voice process under it). A stopped job ends as
  status `failed` + `stopped: true`, so batch / series / `watchJob` waiting on it move on; status_web doesn't count it
  as a failure; ↻ Run it again = the normal retry. Stop on a job that finished meanwhile does nothing.
- `pause_job(job, on)`: `proctree.suspend/resume` = NtSuspendProcess / NtResumeProcess on every process of the tree
  (Toolhelp snapshot by parent id); the status stays `running` (`paused`, `paused_for` for the ETA), so the lane holds
  and idle auto-make still sees it busy. Elsewhere: SIGSTOP / SIGCONT on the job's own process only.
- API: `POST /api/jobs/<id>/stop|pause|resume`, `POST /api/jobs/<id>/move {to}`; `to_dict` gains `lane`, `place`,
  `stopped`, `paused`, `paused_for`. Panel (`drawJobPanel`): running first, then the line in its real order, then
  finished; ⏸ / ▶ / ⏹ (asks first) on running jobs, ⏫ Next / ▲ / ▼ / ✕ Remove on waiting ones. Dev-checked with
  storyboards (pause froze the progress, moves, remove, stop killed Blender), desktop and phone.

## AI answer cap (2026-12-04, production: "generating ideas hangs")
The local model (mimo-v2.6:9b) sometimes never stops writing: a title list ran to 15,900 tokens until the 300 s
timeout, and Ollama answers one request at a time, so every other AI step queued behind it and timed out too
(many `research` / `_draft` / `generate_titles` 300 s timeouts in the traces). `llm.chat` / `chat_json` now send
`num_predict` = `max_tokens` or `llm.MAX_TOKENS` 4096 (~70 s; OpenRouter gets `max_tokens`); titles 60 x count + 200,
`rank_titles` 80 x titles + 300. A cut-off JSON answer fails to parse like any bad answer. `tests/test_ai_cap.py`.

## Long lists a page at a time + delete several videos (2026-12-04, the user: browser lag on some pages)
Production had 345 videos (each card a video + a full-size cover), 3,462 imported models (all drawn on "All"),
299 sets and 446 props, all drawn at once. The APIs themselves are quick (videos 0.3 s, sets 0.17 s warm; the first
load after a reboot was 4-19 s - cold disk). `core.js` `pageSlice(key, list, size)` / `pagerHtml(key, pg, total,
bottom)` / `bindPager(key, redraw, root)` (`PAGER` keeps each list's page; a filter / search sets it back to 1):
Videos 24 (`drawVideos` redraws from `VID_ALL`, no refetch), Assets -> Imported 60 (grouped by category, headers for
what's on the page; `assetsImported(box, cached)` reuses `IMP.data` for pages, search, chips and select taps), Sets
36 (`pageSets(cached)`, `SETS_CACHE`), Props / Sprites 60. Videos -> ☑ Select (`VID_SEL`): tap cards, Pick this page,
Pick all N shown, 🗑 Delete N picked -> `POST /api/videos/delete {keys}` (each `delete_video` -> output/.trash;
answers `{deleted, failed: [{key, error}]}`). Imported's select gained Pick this page. Browser-checked in dev.

## Sitting modestly + plan labels after a name (2026-12-04, production videos)
- "You can see under her skirt" when she sat ("Your taste buds are doing their best impression of a concert", a
  couch date on the floor: knees up and apart, filmed from the front at seat height). New leg channels in
  `VRoidRig.write`: `knees_in` (both thighs turned in about the vertical, `KNEE_IN_SIGN` +1 = together) and `legs_side`
  (both turned the same way). `a_sit` and `seated()` use `SIT_KNEES_IN` 0.28 (0.35 crossed them on the sofa); on the
  floor the legs also angle aside (`SIT_LEGS_SIDE`, away from the other one). A seated / sit shot's camera never
  goes below `SEAT_CAM_Z` 1.15 m (x camera scale): low / pov rise. Dev storyboards `zz_check_modest2/3` (sofa + park
  floor; closeup, medium, low, dramatic). The Bolivia video the user named first has no sitting shot - nothing found.
- "Adventure Man: Re-hook: ..." / "puppygirl: The punchline: ..." were spoken ("What did a time traveler actually
  eat in Rome?"): `fix_label` only looked at the first label. `ROLE_AFTER_NAME` drops a plan role (hook, re-hook,
  stakes, big question, head fake, payoff, punchline, setup, beat N) at the start or right after a `Name:`.

## Signs, sized captions, writing on things (2026-12-04, from a history Reel the user sent; `tests/test_signs_and_sizes.py`;
dev storyboard `zz_check_signs` at 540x960 + captions burned on a still; NOT yet run in production)
- **Place and year signs**: `[sign: PRAGUE / 1601]` (also place_sign / road_sign / signpost / town_sign; `[sign: off]`)
  -> `parse_directions` `d["sign"]` (quotes stripped, case kept). `sign:` is NOT the name-sign overlay any more
  (overlays `KINDS` / `HUD_RX` lost it; `[label:]` is that). `direct_story.place_signs(shots, cast, auto=story_fx)`
  (in `direct` after held_things, before show_topic): the asked sign, else - with `auto` - a line whose set changed
  and that has `_place` (the "[@ place]" words as written, recorded by the peek in `direct`; not beat_sets / places /
  the AI scene step) gets `sign_name(place)` (capitalised words, stop words out: "Prague old town" -> PRAGUE; a plain
  1-2 word place only with a year) + `YEAR_RX` from the place/line, `MAX_AUTO_SIGNS` 4. Cast `sign_<text>` {thing,
  `sign_text`, `place_sign`}, `appear` `to` 1.25 m beside her `_xy` (+0.6 back), medium unless wide/medium/set by the
  script, she points at an asked one; vanish after `SIGN_LINES` 2 lines / at the next place / next sign.
  `run_episode.place_sign_def` (a wooden board on two posts, cream face 1.3 x 0.8 at 1.45 m, `SIGN_BOARD`) in
  `resolve_cast`; `blender_sets.sign_text` splits "/" or newlines into lines (else the old first-space split);
  `blender_cast` frames place signs with her (`demo_focus`). Castcards: "A sign saying ...". The writer is told
  (when the story moves, the title has a year / history / travel words).
- **Captions sized by importance** `captions.word_sizes` (default on; Settings -> Text & branding "Important words
  bigger"): `run_episode.line_key` (a word with a digit first, else `hook_word`, 4+ letters) = one key word per script
  line (beat group), never the hook line; `size_of` -> `KEY_SIZE` 1.3 in the highlight colour, `FILLER` (= HOOK_SKIP
  minus not/no/never/question words) `FILLER_SIZE` 0.78, as inline `\fs` around the word. Only words mode with
  group >= 2, not box / key / gradient styles, not brain rot bank words. The too-wide shrink is computed first
  (`gbase`, counting the sizes) and the inline tags return to it.
- **Writing on held things**: `[hold: paper "ETIQUETTE"]`, `[show: permit "EIFFEL TOWER TEST"]` (a quoted show =
  `hold_thing`, `direct_lines.QUOTED`) -> `direct_story.labelled` (noun + label, packages via `package_of`);
  `package_kind`: PACKAGES, `BOOKS` -> book, anything else -> sheet (`SHEETS` lists the usual papers). `package_def`
  gained sheet (0.3 x 0.38 cream paper) and book (a hardback). A labelled thing always gets medium + push_in unless the
  script set the camera; `blender_cast` lets a held thing with writing be 42 cm (35 otherwise).
- **Bug found on the way**: no package label was ever readable - Blender builds every part at least 2 cm thick
  (`blender_sets` half-size floor 0.01), so the 4 mm label face reached 1 cm out and buried the text 0.6 cm out. The
  text now sits `front + 0.015` out (bags, boxes, cans from Fake lore / "a bag of nuts" too).

## Phone mode + texts (2026-12-04, from a "you didn't text her back" Reel - techniques only, made-up apps, no real
logos; `tests/test_phone.py`; dev rough preview `zz_check_phone`; NOT yet run in production)
- `pipeline/phone.py`, built like desktop mode (ffmpeg for the picture, ASS drawings at render res written before the
  captions, helpers `_c/_t/_rect/_circle/_esc` from desktop). Shot `phone` (`[phone: lock|home|call|off]`,
  `SCREEN_WORDS` lockscreen/apps/facetime/none...; "" = off) carries on to later shots (`spans`, `screen_of`).
  - lock: ffmpeg split -> boxblur + `eq` darker / less saturated, overlaid on lock spans; ASS date + big `CLOCK`.
  - home: a gradient wallpaper (`wallpaper_cmd` -> `build/<name>/phone_wall.png`, a `-loop 1` input) covers her;
    ASS 4-column grid of `APPS` (12 made-up apps, rounded icons with a letter mark and name) + a `DOCK`.
  - call: no ffmpeg; dark top / bottom bands, her name, "<name> is speaking · 00:NN" ticking, red End call. Her
    captions don't drop low on a call shot (`write_captions` checks `screen_of`), else they sat on the button.
  - Every screen gets `status_bar` (time, signal, 5G, battery). `run_episode`: `phone_lines` in `write_captions`, the
    filters after the desktop ones (before the low-res chain); `phone`/`texts` are in `SHOT_SKIP` (frames reused).
- Texts: `[texts: a / b / c]` (also text/texting/messages/dms; `split_texts`: "/" or "|", quotes stripped, 12 max) ->
  shot `texts`. `text_times` spreads a shot's texts over its whole script line (the beat group), >= `TEXT_GAP`.
  On a lock span they stack as `card`s from `STACK_TOP` (newest fades in; past `STACK_MAX` the oldest scroll off),
  elsewhere a banner at the top for `BANNER_S`. Card = rounded white box, round avatar in her `text_color` with her
  initial, her profile name, "now", the message (`_fit`).
- Parsing gotchas: the `[ ... )` typo fix (`parse_directions`, `tidy_line`) skips lines that do close with "]" (a
  ":)" smiley in the texts); the writer cleanup splits bracket words with `llm_lines._bsplit` (everything from
  `texts:` on stays one part - texts have commas); `KEYED` keeps phone/texts brackets.
- Director `direct_story.phone_screens` (end of `direct`): call shots - walks become idle, cameras `PHONE_CAMS`
  closeup / medium unless the script chose one, a moving camera goes static. `show_topic` makes no demo on a line
  on a phone screen or with texts ("your little green dot" had become an imported pepper).
- Writer: `PHONE_WORDS` in the title / notes (phone, texts, left on read, ghosted, green dot, pov...) -> the phone
  mode note in `writer_system`.

## Stock props + the new prop order (2026-12-04, the user: "make a low poly prop library... consistency and quality";
`tests/test_stock_props.py`; previews checked on contact sheets + the Assets tab in the dev browser; NOT yet run in
a production render)
- **Stock props** (`pipeline/stock_props.py`, the user's name, own tab): ~123 things built BY HAND in code (no AI, no
  ComfyUI, never redesigned / look-checked / sprited / made real 3D - `can_make_real` False), one palette `PAL`,
  helpers `box/cyl/sph/cone/pyr/rock` (pos = centre, real-ish units; `main=True` parts take a colour word from the
  looks; `cut=True` = ignored when grounding), builders `b_<id>(variant)`, catalogue `STOCK` = `_e(name, words
  (phrases), height m, build, category, place, on, variants, not_words)`. `match(kind, looks)`: the head noun must be
  in a phrase and all the phrase's words in the name, NOT words exclude, longest phrase wins (+0.5 written exactly:
  "coins" -> coin_stack). `stock_def(sid, kind, looks, variant)` builds, recolours, scales to `height` (size words:
  tiny/mini/pocket/toy x0.25, small x0.55, giant/huge x1.8), grounds (`_measure` turns each part's corners like
  Blender's XYZ Euler) and centres -> `by: "stock"`, `stock`, `variant`, `exact`. `pick_variant`: a variant name in
  the looks, else an md5 of kind|looks for paintings (another painting = another design), else the first. `refresh(d)`
  rebuilds an embedded copy from today's code. CLI `stock_props.py previews [ids] | art | match <name> [looks] | list`.
- **Pictures on things**: `stock_art.py` draws 48x60 pixel-art paintings in code (8 designs ->
  `assets/stock/art/painting_<v>.png`, in the repo); a part with `image` is `blender_sets.picture_part` (a plane facing
  -y, Closest filtering). Blender builds every AI part >= 2 cm thick (half-size floor 0.01); stock parts use 1.5 mm
  (`p_custom` `floor` for `by == "stock"`) - the 2 cm floor buried the picture and made a pizza slice a block.
- **Previews**: `stock_preview.py` (inside Blender, a mini `Helpers` standing in for blender_build's H) ->
  `assets/stock/previews/<id>.png` + `<id>__<variant>.png` (in the repo), 290 in ~40 s; served at `/stockimg/`.
  `GET /api/assets/stock` (catalogue + picture URLs); Assets -> 🧱 Stock props (`assetsStock`, category chips,
  search, `showStock` = the variants). Castcards say "Stock prop: X" (source `stock`) or "nothing is shown".
- **Order** (the user: "1. imported / stock models 2. on demand props"): `propgen.design` = an imported model of the
  thing (not a stand-in) > a stock prop (`stock_for`; never for a `setgen.PROPS` built-in kind; a ✅ verified library
  prop of that exact name wins) > an imported stand-in > on demand: the library (`library_find`: exact, else
  `propwords.simple_kind`, preferring verified / passed) > not-a-thing gate > Made 3D > AI shapes. `resolve_cast`
  does the same (stock beats a stand-in). `use_imported=False` (generated: true, set bases, a set's "generate") skips
  stock too.
- **Looser matching** (the user: adjectives made brand new models): `pipeline/propwords.py` `core_words` / `head` /
  `simple_kind` drop colours, sizes, looks, materials (`DESCRIBING`) but keep `COMPOUNDS` (ice cream, hot dog, fire
  hydrant). `imported.match` no longer rejects a model for a describing word it lacks and scores over core words.
- **Not one object** (the user: "a lot of these models have been nonsense" - Birds, Orion, Rain, Review Wall, Rivet
  Strip, Steel Hull Panel): `propwords.not_a_thing` = `NOT_THINGS` (weather, light, sky, constellations, ideas),
  `is_group` (birds, flock of..., bees, crowd), a `SURFACES` head (wall, strip, panel, hull, floor, backdrop...) unless
  `SURFACE_OK` (control panel, wall clock, climbing wall), all `MATERIALS`, `direct_places.is_abstract` -> after the
  library step `propgen.nothing_def` (no parts, `nothing: True`, look_score 0 so a cutaway is dropped); setgen /
  set_bases skip it. Stock / imported still win first (a snowflake, lightning, a star are stock props).
- **Sprites phased out**: `add_sprite` does nothing unless `force` (Assets -> 🖼 Make it a sprite / redraw); the look
  check never makes a sprite (a < 3 score stays 3D, marked unchecked); no "draw missing" panel; the cards' 🖼 Draw it
  is gone (an older video's existing picture still shows).
- **Gone models** (the Made 3D pack cleared in production with the user's OK): `propgen.fix_def(kind, d, lib)` in
  `embed_set` (every custom prop) and `resolve_cast` (embedded cast defs) - stock rebuilt; a model whose file is
  missing (`model_gone`) -> the library prop's shapes (without `made`), else a stock prop, else `fallback`; crowds
  member by member. `blender_sets.p_model` draws a plain grey block for a missing file instead of crashing.
- **Assets tabs** (the user: the tab strip was cut off at the end): `.atabs` = three labelled groups (Things /
  People & motion / Sound & effects) that wrap at any width; Stock props is the first and default tab; Sprites only
  shows while there are any.

## Visual-first planner (2026-12-04, the user's pick after a Reel where every line put a new thing on screen;
`tests/test_visual_plan.py`; offline writer runs with the local model in dev; NOT yet rendered in production)
- `llm_writer.plan_script(visual=True)` (default; `generate_script(visual=)`): `SHOW_RULE` in the system prompt and
  beats as `{"say", "show", "do", "shot": her|thing|pov|top|wide}` (`visual_of`); `beats` comes right after
  `answer` in the asked JSON and is "required: n of them" - the local model left it out 2 times in 3 when it came
  last. Two asks (the second 0.15 cooler), then a plain plan (`visual=False`) rather than none. The drafts see
  "(on screen: X)" per beat and are told to name that thing in its line.
- `pipeline/visual_plan.py` `apply(lines, beats, visuals)` (end of `generate_script`, after tidy / limit_nya /
  fix_self_names): plan visuals -> bracket words PREPENDED to each line (`_beat_index`: line by line, else the beat
  sharing 2+ stems). `thing_name` = the noun phrase only (articles, `FILLER`, `DESCRIBING`, a leading participle,
  everything from a `CUT_AT` preposition / participle out; "mess of wires" -> wires via `HEAPS`; <= 24 chars).
  Never `not_a_thing` or her body (`_is_body`: `direct_places.BODY_PARTS` + paw/tail/fur). Hand-sized (`_small`:
  stock on a table <= 0.45 m, or `direct_story.HOLDABLE`) with a hold-ish `do` (or none), or `HOLD_DO` and not
  `_big` -> `[hold: x]`; else `+x appear object`, staying on stage (`MAX_ON_STAGE` 2: the oldest gets
  `+x vanish`; `@` clears it; the same head word = the one already there), `MAX_THINGS` 7. Shot -> camera (`SHOTS`;
  "thing" = medium only when something is on screen); `do` -> `DO_WORDS` / catalog anim / `do:verb`
  (`MAX_NEW_DO` 2). The line's own camera / anim / cast / cutaway / show / hold always win.
- `+name <verb> object` (or `prop`): `_take_cast` sets `ev["kind"] = "thing"` and `apply_styles` makes that cast
  entry a thing even when `cast_kind` says person (robot is a PERSON_WORD) - unless an actor plays it.
- Director `direct_story.recap_cutaways` (end of `direct` with `story_fx`, after `phone_screens`): a line whose beats
  name 2+ things already brought on gets a `cutaway` per beat naming exactly one; `_split_lists` first splits a beat
  at commas when 2+ parts name cast members. `run_episode.resolve_cutaways` reuses the cast entry whose slug is the
  whole subject (`bed_with_wheels`), not only its last word.
- Live (local mimo 9B, "Why does your phone charger never reach your bed?"): 4/4 plans with visuals after the fixes,
  13 s for a whole script; it brought on the cable, chose top / pov shots and actions (tugs, reaches -> made by
  animgen). Before the fixes: "cable stretched to its limit" names and "her giant paw" brought on.
- First production test ("Why did everyone suddenly love the forbidden taste of cheese on a banana?", fake lore with
  puppygirl): things named `bag_with_candle` / `candle_then_bag` (`thing_name` now keeps only the first thing:
  `SPLIT` on , ; / + & then / and / or / plus / next to), landed small and far behind her (`direct_story.place_objects`,
  end of `direct` after `phone_screens`: an `appear` with `kind: thing` gets cast `demo` - DEMO_H + `demo_focus` in
  blender_cast - and a `to` 1.15 m beside her `_xy`, the second thing on stage on her other side; a `point` there
  aims at it), and nearly every line was medium (the plan's "thing" shot is now medium only on the line it arrives).

## Ready places + set tabs (2026-12-05, the user: "premade sets take priority and only generate a new set when
needed", 30 to start; `tests/test_ready_sets.py`; recipes + previews checked on contact sheets; NOT yet rendered in
production)
- **Stock props x4**: 329 more hand-built props in `stock_home.py`, `stock_town.py`, `stock_nature.py`,
  `stock_fantasy.py` (sci-fi, space, underwater, pirate, castle, spooky, candy, lab, party) - 452 in all. Each file
  ends `import stock_props as _stock; _stock.add_more(MORE, __name__)` (`_merge_more` imports them; importing an extra
  file first no longer loops). A prop's own name / phrase words are never size words ("toy blocks" were shrunk).
- **Ready places** (`pipeline/ready_sets.py`, `PLACES`: 30 places `r_<name>` - 19 indoor, 11 outdoor incl. moon,
  underwater, pirate ship deck, candy land): placed by hand with `T()` floor things, `W()` wall things (`WALL_Y`),
  `on()` things on others; stock things go in `custom_props` as `st_<id>[__variant]` (`fix_def` rebuilds them from
  today's code at render). Recipes carry `ready: True`, `style: "ready"`, `words` (other names: "space station" ->
  spaceship, "dentist" -> hospital). Checked in at `assets/ready_sets/<id>.json|png` (CLI `ready_sets.py build [ids] |
  recipes | list`; `preview` sets env `STUDIO_READY_BUILD=1`, the only time anything writes there). The talk show has
  `shot_light: "stage"` (blender_build gives the first shot that light when it has none).
- `setgen.recipe_path(sid)` / `preview_path(sid)` = `sets/` first (your edited copy), then `READY_DIR`; `load_all`
  reads both (yours wins). Every edit (✏️, layout, 3D view) writes `sets/<id>.json`; a ready place can't be
  regenerated; DELETE hides it (`sets/.hidden.json`; an edited copy -> trash), `POST /api/sets/unhide` shows all again.
  `/setimg/` falls back to READY_DIR. `run_episode.set_exists` / `embed_set` use `recipe_path`.
- **Cafe / Park**: "Legacy" dropped from their names (ids `cafe` / `park` kept for old videos) and from the UI texts.
- `catalog.all_sets()` gives every set `kind` (`set_kind`: ready = cafe, park, ready recipes; map; pattern = theme
  opart; made) and `words`. `direct_places.match_set`: `FIRST_KINDS` (ready, map) are tried first with `READY_FIT`
  0.34 - also under policy "new" - then made sets (0.25 loose / 0.5); `fit_score` counts `words`, capped at 1.
  Random videos (`batch.py`) always try `match_set`; `/api/ai/script` turns a `new:<place>` into a fitting ready place
  or map; the random flow in create.js skips making a set when the answer isn't `new:`.
- Sets page tabs (`SET_TABS`, localStorage `lp_settab`): 🏛 Ready places (A-Z, unhide button), 🗺 Game maps (the map
  panel), 🌀 Pattern worlds (the pattern panel), 🎲 Made sets (newest first; picture / generate panels and
  🧹 `POST /api/sets/trash_made` = every kind "made" set (not home) -> `sets/.trash/cleared-made-<stamp>/`, refused
  while a set / render / preview job is queued or running). `list_sets` gives `kind`, `ready`, `edited`.
- **Light setup per place** (ready places only; storyboard `zz_check_place_light` at 540x960 against the same place
  without it): recipe `lights {fill: [colour, sun strength], rim: [colour, watts]}` (`ready_sets.RIG_LIGHT` by the
  place's light; a place's own `fill` / `rim` win; the indoor rim takes the room's lamp colour) ->
  `blender_lights.place_rig` (after the mood lights): the set's sun is the key, a shadowless fill sun from the other
  side (`FILL_ROT`), a SPOT rim `RIM_OFF` behind / above her tracking `aim_body`, lighting ONLY the main characters
  (light linking: `receiver_collection` of every TRACKS rig mesh - else a bright pool on the floor), both keyed to 0
  while a mood light (stage, lamp...) is in force. Her materials are emission 0.55 + diffuse and near white, so the
  rim needs ~1200-1500 W to show (hair edges, the shirt's shoulders). `contact_shadows: True` ->
  `blender_sets.contact_shadows`: under every floor thing (bottom < 8 cm, >= 25 cm tall, footprint <= 4.5 m) a
  BLENDED black disc 22 cm past its edges, dark to 2/3 of the radius then fading (`CONTACT_ALPHA` 0.45; the
  gradient's mapping is flat in z - the disc's top face is generated z = 1, which made it fully clear).
- **Background blur + gliding camera** (Settings -> Look `look.dof`, `look.glide`, default off; storyboard
  `zz_check_dof`): `run_episode` copies them from the merged look into the episode (`ep["dof"]`, `ep["glide"]` - so
  the picture key changes; the rest of the look is ffmpeg). Blender: `DOF` -> every shot camera `dof.use_dof`,
  `focus_object` = its aim (her, the pair's middle, a cutaway's target), `FSTOPS` by camera (closeup 1.2 ... wide 4,
  tiny 8: the renders are small, so wide open to show). `GLIDE` turns `static` shots (not cutaways) into move `glide`
  (also a `catalog.MOVES` word): the camera slides sideways across her, `GLIDE_SHARE` 0.14 of its distance each way,
  alternating direction per shot. Not checked against props: a glide can pass close to one (the clear-view check is
  for the static spot).
- **Code-made materials** (`pipeline/blender_detail.py`; storyboards `zz_check_detail_<place>`): tiny greyscale
  DETAIL textures drawn in Python inside Blender (`draw`: wood = two plank rows with grain + joints, tile /
  tile_small grout, metal seams + rivets, plaster, brick, stone, grass / sand / snow / asphalt / sugar speckle,
  fabric weave; `SIZES` = px and the metres each covers), packed into the .blend, Linear-filtered (GPU mipmaps =
  N64-soft; a shader pattern aliased at 1 sample). `material` = the slot's own colour x detail (stored /1.15, scaled
  back), fogged; `apply` gives every slot of an object its detail copy + world UVs. `blender_sets.detail(o, part,
  slot)` on the indoor floor (`tiles` returns its object), the back / left walls and the outdoor ground when the
  recipe has `materials {floor, wall}` and ComfyUI gave that slot no texture. Ready places: `FLOOR_DETAIL` by floor
  pattern, walls plaster; `wall_mat` / `floor_mat` per place (castle stone, bakery brick, haunted house wood,
  candy land sugar). Gotcha: set a generated image's colour space BEFORE its pixels (after = all black).
- `run_episode.picture_key` now hashes every `pipeline/blender_*.py` (PICTURE_CODE named them by hand and missed
  blender_puff and the new blender_detail - frames of a changed Blender module would have been reused).
- Not done: fabric on props (stock parts have no material word yet); made sets keep their flat look (no rig, no
  materials).

## Her room is a ready place (2026-12-05, the user: "make her room instead of generating it"; `tests/test_home.py`;
dev storyboard `zz_check_home` with 7 souvenirs; NOT yet rendered in production)
- `ready_sets.PLACES["home"]` (id `home`, not `r_`; `home: True` -> recipe `home`, `souvenirs: []`): "My Room" -
  lavender walls, pink bed + nightstand (right), her desk with monitor / keyboard / headphones + pink chair (left),
  cat tree, bean bag, rug, plushies, cat bed, guitar, string lights, and in the middle of the back wall two white
  `bookshelf_low` = her souvenir shelf (marks shelf / bed / desk). Checked in as `assets/ready_sets/home.json|png`, so
  it always exists (`home.exists()` is True; the old Make job is gone).
- Souvenirs go into YOUR copy `sets/home.json` with `souvenirs_only: True`. `home.load()`: no copy = the ready room;
  a `souvenirs_only` copy = the ready room fresh from the repo + its souvenirs placed again (so code changes to the room
  reach it); any other copy = kept as it is. The ✏️ edit and layout editor read `home.load()` (`sets_web._recipe_of`)
  and drop `souvenirs_only` (your edit is kept from then on). `run_episode.embed_set` uses `home.load()` for `home`.
- `home.place`: `SPOTS` (x, y, z) = 4 on the shelf (z `SHELF_Z` 0.95, scaled to `SHELF_H` 0.38 m, facing the camera)
  first - the newest there - then 8 floor spots all inside the wide shot (the old list had 5 of 12 outside the frame)
  scaled to `SOUVENIR_H` 0.6 m, turned towards the middle (`atan2(-x, y)`: the old `atan2(-x, -y)` turned them to the
  wall); a spot is skipped within 0.9 m of a prop that isn't a `base_` piece, up high (z > 0.5) or flat (< 0.1 m).
  "nothing" defs (propwords.not_a_thing) are never souvenirs.
- An older AI-made `sets/home.json` (no `ready`: `home.old_room()`) stays until Sets -> Ready places -> 🏠 Her room &
  souvenirs -> "Use the hand-built room" (`POST /api/home/ready`, `home.use_ready`; CLI `home.py ready`): the old
  json / png / glb / folder -> `sets/.trash/home-ai-<stamp>/`, its souvenirs move over. The 🏠 button moved from the
  Made sets panel to the Ready places panel. `GET /api/home` = `{exists, on, old, hidden, souvenirs}`.
- `direct_places.HOME_WORDS` lost a bare "bedroom" (her room always exists now - "bedroom" is the Bedroom place);
  "home" / "my room" / "at home" still pick her room. `r_bedroom` lost the words "home my room".

## Room, places and camera polish (2026-12-05, "do them all" after the ideas list; `tests/test_room_extras.py`; dev
storyboards `zz_check_home`, `zz_check_bookend`, `zz_check_var0-3`, `zz_check_made0-3`, `zz_check_glide`; NOT yet
rendered in production)
- **Seasons in her room** (`home.SEASONS`, Settings `home.seasons` default on): christmas 12/1-1/6, valentines
  2/7-2/15, spring 3/20-4/25, cat_day 8/6-8/10, halloween 10/15-11/1 (`_in` runs over New Year). `home.load(today)`
  -> `decorate`: the old `season: True` props out, this season's things in (ready_sets `T` / `W` format, placed by
  `ready_sets.place_things(rec, things, marks, tag)` - split out of `recipe()`, same output), left of the shelf and
  on the back wall, away from the souvenir spots. Only the hand-built room and edited copies of it (`ready`), never an
  old AI room. New stock props: christmas_tree, wreath, snowman_plush, flower_basket (`stock_home.py`).
- **Souvenir labels**: each souvenir gets a cream card `souvlabel_<kind>` (`label_def`, `sign` text = `label_text`:
  the video's title, <= 26 chars, two lines with " / ", trailing `LABEL_STOP` words cut) - on the shelf's front edge
  (`SHELF_FRONT`) under a shelf souvenir, 0.36 m in front of a floor one. Also `souvenir: True` (tests filter
  `souvlabel_`). Her room's picture is redrawn after a souvenir comes (`run_episode` runs set_preview.py home) or is
  taken out (Sets page ✕ -> a preview job).
- **Bookends** (`run_episode.home_bookends`, after resolve_scenes; Settings `home.bookend` "" / start / end / both,
  episode `home_bookend` wins, video editor Text tab select): a silent shot of her in her room (`bookend: True`,
  `BOOKEND_S` start 1.3 s wide push_in look_around / end 1.6 s medium wave), the next shot keeps its own set + start
  mark. Not when the video is set in her room, desktop / phone videos, her room hidden, or twice.
- **Missed places** (`pipeline/missed_places.py`, `build/missed_places.json`): `direct_places.match_set` calls
  `record(place)` when no ready place / map fits; `key_of` (filler words out, sorted), `_find` merges similar ones
  (Jaccard >= 0.5), `seed` fills it once from your made sets, `top` drops ones a ready place fits now, `hide`.
  Off under unittest unless `STUDIO_MISSES_TESTS`. Sets -> Made sets -> "📋 Places your videos wanted" (`GET
  /api/sets/missed`, `POST /api/sets/missed/hide {key}`, 🎲 Make it = /api/sets/generate).
- **Ready-place variants** (`ready_sets.vary(rec, n)`, `VARIANTS` 4, `variant_of(title, sid)` = md5; Settings
  `sets.ready_variants`, episode `set_variant` wins, 0 = as built): 1 / 3 mirrored (props, rot, marks; left / right
  swap names) + stock furniture in its next colour variant, 2 / 3 wall + trim hue turned (`WALL_HUES`). In
  `embed_set` for ready recipes only - not her room, not your copy in `sets/`.
- **Made sets / maps get the ready look** (`ready_sets.dress_made`, Settings `sets.made_look`): `lights` (RIG_LIGHT)
  for both, made sets also `contact_shadows` + `materials` (FLOOR_DETAIL, + stone / dirt); never ready / air / opart;
  a recipe's own values kept.
- **Fabric on soft things** (`stock_props.SOFT` main parts, `ALL_FABRIC` every part -> part `mat: "fabric"`;
  `blender_sets.p_custom` -> `blender_detail.apply`); the fabric pattern is stronger.
- **Cameras and props** (`blender_build`): the glide checks both ends of its slide (`glide_k` 1 / 0.5 / 0, logged
  "[cam] shot N: the glide is shorter / off"); flat things under `FLAT_H` 0.08 m (rugs) are no obstacles; `OBST_H`
  keeps heights; a prop >= `LENS_H` 0.5 m tall blocks the view when it's within r + `LENS_GAP` 0.4 m of the lens, or
  within `LENS_NEAR` 1.8 m and inside the frame's width, or (thin but tall, r < 0.35) right on the line to her
  (r + 0.2) - the guitar filled a side shot of her room.

## Cosy life-sim round (2026-12-05, from a cosy life-sim Reel the user sent; "Yes, all of them"; `tests/test_life_sim.py`;
dev storyboards `zz_check_hud`, `zz_check_magnify`, `zz_check_pickup`, `zz_check_hats`, `zz_check_cosy` at 540x960
(scratch `bigsb.py`); HUD + captions burned on storyboard stills; NOT yet rendered in production)
- **Fixes from production "What if clouds could be milked?"** (per-shot grid of its frames): Made 3D demo things were
  huge (their def's radius / height said nothing about the model) - `blender_cast.measured(root)` = the built meshes'
  bbox, demo size `want = max(DEMO_MIN 0.42, min(DEMO_H 0.9, height x DEMO_GROW 2))`; sky `puffs` filled close-ups -
  now a far layer (`blender_fx` spec `depth` (18, 30) m behind her, `floor` z 5, never hidden as `near`); snowflakes
  by the lens (`near` scales with particle size: max(near, 6 x size)); `visual_plan.thing_name` keeps whole words
  (describing words out, a one-word "with" tail kept when it fits 24 chars: "milk can with cloud shap" was cut
  mid-word) and `held_things` runs an asked `[hold:]` through it; a co-star's line never puts the thing in HER hand
  (`apply`: hold only without a `Name:` label - it comes on instead); `CAMS["high"]` (0, -2.3, 4.3) (6.7 m away = two
  specks). Not fixed: the writer's nonsense lines ("WWMPP").
- **Game captions** `CAPTION_STYLES["game"]` (one word, 0.03 H, at 0.31 H, outline 2): `vgrad` = a top-to-bottom
  yellow -> orange gradient made by `run_episode.vgrad_lines` (len(stops) copies of the Dialogue line, each
  `\clip`ped to a horizontal band of the letters - ASS has no vertical gradient); `mark_under`. Watermark corner
  `under-captions` (or `mark_under` with a bottom corner): a Mark line per shot centred just under that shot's
  caption position (close cameras' low captions too), else the old single corner line.
- **HP bars / risk dials over a head** (`overlays` kinds `hp` (hp/health/healthbar) and `gauge` (risk/gauge/dial),
  `HEAD_KINDS`; `[hp: 100]`, `[hp: ratboy 40]`, `[risk: high]` (`LEVELS`), `[gauge: fear 70]`, `off`): `events()`
  gathers `heads[(kind, who)]` -> `head_hud`: drawn every `HEAD_STEP` 0.125 s at the head's place (x 0.2-0.8 W, y
  clamped), values tween over TWEEN, a dial sits higher when that head has an HP bar; `_hp` (bar + "HP : n"),
  `_gauge` (half disc, green / yellow / red band, needle, name). Head places come from Blender:
  `timing.shots[i].head = {who: [[rel_frame, x, y]]}` (`world_to_camera_view` of aim_head + 0.24 m x cam_scale,
  every 3 frames, only when `EP["_head_track"]` - run_episode sets it when a shot's hud has a HEAD_KIND - and not for
  `_no_render`); multi-scene merges carry it; no data (storyboards, old renders) = centred near the top.
  `hud_kinds.hp/gauge` (Settings + editor ticks).
- **Magnifier** (`direct_story.magnifiers`, before `held_things`): `[magnify: germs]` (`direct_lines`: magnify /
  magnifier / zoom:) or her line with a `LENS_FOR` word (`lens_of`: germs / atoms / mites always, cells / sugar /
  crystals... only with `LENS_CUES`; `NOT_CELL` cell phone...) -> cast `<lens>_magnifier` {held, `magnifier`} (the
  LAST word picks the stock prop: `magnifier_germs` matched the germ prop), hold / vanish at the next line, first beat
  closeup + push_in (medium: the lens was too small), `MAX_MAGNIFY` 2, never the hook / others' lines. Stock
  `magnifying_glass` variants `LENSES` (plain, germs, cells, atoms, bugs, crystals) add a `pic` part with `round`
  + `glow`: `stock_art` `LENSES` (40x40 `lens_<v>.png`), `blender_sets.picture_part` round = a 24-gon disc with
  UVs, `glow` = unlit. Held size up to 42 cm (`blender_cast`, like writing).
- **Pickup rings** (`captions.hud_kinds.pickup`, default on -> run_episode `ep["pickup_rings"]` so the picture key
  changes): `blender_cast.pickup_ring` for every `demo` thing (not place signs): a glowing unlit torus + a faint
  BLENDED disc (`faint_glow`) parented to the thing (pops in / vanishes with it), a white Arial Black name
  (`pickup_name`, title case, <= 18 chars) on a dark plate, `billboard` (blender_build's per-shot LOCKED_TRACK). A
  text's dimensions are 0 before it's drawn - the plate is sized from the letter count. Editor Text tab tick when
  the cast has a demo thing (re-renders the frames).
- **Hats** (`pipeline/blender_hats.py`; shot `hat`; `[hat: propeller]` -> `direct_story.hats` carries it until
  `[hat: off]`, `hat_kind` / `HAT_WORDS`): propeller (four-colour cap by face angle, stem, spinning blades), party,
  crown, top, cowboy, wizard, chef, bow - primitives on an empty attached to the head bone at the crown (`crown_of`:
  the highest vertex within 3.5 cm of the head's middle, between the ears); `VRoidRig.write` -> `blender_hats.write`
  (shown / hidden by scale, the propeller spun). Main character only, VRoid rigs only.
- **Cameras** `dutch` ((0.9, -2.4, 1.3) head 32 mm, `CAM_ROLL` 0.3 rad, sign alternating per shot: TRACK_TO keeps the
  horizon, so a tilted camera starts turned + rolled and uses DAMPED_TRACK), `worm` ((0.35, -3.2, 0.4) head 26 mm -
  from 1.6 m / 12 cm it looked up her skirt), `top` ((0, -0.55, 3.2) body 24 mm; she looks up: `look_at_lens`).
  CAM_WORDS tilt / dutch_angle, worms_eye, top_down / birds_eye (overhead / aerial stay `high`); in CLOSE_CAMS,
  CLOSE_CAPTION_CAMS, overlays.CLOSE, FSTOPS, EMOTE_SCALE, LENS_LOOK.
- **Template `cosy_explainer`** (🎮, game captions, beat_words 2, move_every 2, pacing `cams` = its own camera cycle -
  `direct(cams=)`, a `MOOD_KEY`): hat + HP at the hook, a `[@ place]` per point, `[risk:]`, HP drops and refills,
  `[magnify:]`, camera words welcome. In `ideas.TEMPLATE_IDS`.
- **Look preset "Cosy Game"**: sharp pixels, `hd_res` [360, 640] (samples 4), saturation 1.14, contrast 1.06, bloom
  0.15, grain 2, no scanlines / vignette / tint. Never forced by the template; N64 Haze stays the default.

## Reddit ideas (2026-12-05, the user: "look at subreddits and pull ideas"; `tests/test_reddit_ideas.py`; live-checked
from dev against the user's Redlib and Arctic Shift, not yet run from production)
- `ideas.SOURCES["reddit"]` (switch `ideas.reddit`, "👽 Reddit"). Reddit's public .json / RSS answer 403 without an
  account and Reddit no longer gives out API keys (the user couldn't make one - the official-API code was removed), so:
  `reddit_sub(sub, base)` = the user's own **Redlib** (`ideas.redlib_url`, kept out of the repo: empty default) -
  `redlib_top` reads `<base>/r/<sub>/top?t=day` (cookie `show_nsfw=on`), `redlib_items` parses its HTML (`div.post`,
  "stickied" skipped, the last `/r/.../comments/` link in `h2.post_title`, `div.post_score` title = exact score, an
  `nsfw` class) - else, when Redlib fails or has nothing, **Arctic Shift** (`ARCTIC`, a free public archive, no key):
  scores stay 0/1 for ~36 h, so `arctic_top` reads posts `ARCTIC_AFTER` 5d .. `ARCTIC_BEFORE` 2d old (limit 100) and
  `arctic_items` keeps the most upvoted (removed / stickied out). Logged "Redlib r/x: ... - using Arctic Shift".
- `reddit_subs(cfg)`: Settings `ideas.reddit_subs` (a `list` row; "r/x" or a URL cleaned, duplicates out), empty =
  `REDDIT_SUBS` (hypotheticalsituation, whatif, todayilearned, interestingasfuck, explainlikeimfive, askscience,
  NoStupidQuestions, Showerthoughts, AskReddit). `_reddit_post`: "TIL that / about / ELI5:" stripped, `REDDIT_ONLY`
  AskReddit = what-if / would-you-rather titles only (its top of the day often has none -> Arctic Shift), at most
  `REDDIT_PER_SUB` 12. NSFW posts are KEPT (the user's choice) - `BLOCK` words still apply to every source. Items carry
  `where` "r/<sub>" -> the idea (`pick_ideas`, `add`) -> the Ideas card's source line; links go to the user's Redlib.
  `PER_SOURCE_OF` reddit 90 (others 30; a one-source pull isn't capped).
- **Pulling more** (production 2026-12-05: a Reddit pull of 24 posts gave 3 ideas, a full fetch lost 15 good ones):
  `name_problem(text, trend, subject=)` checks "catgirl" in the SUBJECT only (an idea's topic - its angle often says "the
  catgirl explains...", which dropped Europa Clipper, the ISS docking...; also in `weekly.pick`); times (3am, 10pm) and
  decades aren't model numbers; a sentence's first word isn't a "name from the trending item". `blocked(it)` = the
  BLOCK word, except `ADULT_OK` (sex, porn, drugs) for Reddit posts. `redlib_top` = today's top topped up from the
  week's (`REDDIT_PER_SUB` 25 a page, `REDDIT_MAX_SUB` 40 a subreddit; Arctic Shift 40 too). `PICK` tells the AI to
  keep EVERY Reddit item that could work and never to mention the catgirl in topic / angle; `pick_ideas(generous=)`
  (a one-source pull) asks for at least half; a batch whose answer fails is asked once more (cooler) unless the AI is
  off. Live in dev with the user's two subreddits: 80 posts -> 71 after the words -> 23 ideas in 26 s.
- **Post bodies** (the user, 2026-12-10: the AI only saw titles; `tests/test_reddit_ideas.py` PostBody): `_reddit_post(body=)`
  -> item `body` (`REDDIT_BODY` 300 chars, tags / markdown links / urls out) from Redlib's list page (`div.post_body
  post_preview`, no extra fetches) and Arctic Shift's `selftext`; `pick_ideas` lists it as " - post: ..." and drops to
  15 items a batch when bodies are present (30 overflowed a 4k context). Kept out of `blocked()` (a body saying
  "you die" isn't a reason to drop a hypothetical). Live: 14 of 15 r/hypotheticalsituation posts had one, angles use it.
- **Pictures** (the user, 2026-12-10; `tests/test_reddit_ideas.py` Pictures): a post with no text keeps its picture
  (`image`: Redlib's `post_media_content` - a video's `poster`, else the `<img src>`; the first src of a video post was
  the mp4 and the vision call got 400; Arctic Shift `arctic_picture` = a ~640 px preview, else an image `url`).
  `describe_pictures` (end of `gather`, after the caps) asks the vision model for one line, `REDDIT_PICS` 10 a
  subreddit, <= `PIC_MAX` 4 MB -> `body` "picture: ...". Live: 10 of 10 in 7 s (~0.7-1.7 s each).
- **🗑 Clear all** (Ideas page toolbar; `ideas.clear`, `POST /api/ideas/clear`, `ClearAll` test): the database ->
  `assets/ideas/.trash/ideas-<stamp>.json`, an empty one keeps `fetched` / `pulled` (no automatic refill); refused
  (409) while an ideas fetch is queued or running.
- **Reddit first** (the user, 2026-12-07: "it has way more unique ideas"; `tests/test_reddit_first.py`):
  `weekly.pick` (auto-make, weekly plan) uses the pool in tiers - starred, then `PREFER_SOURCES` (reddit), then the
  rest - each used up before the next, kinds mixed inside a tier; `ideas.fresh` (the 🔥 cards) sorts the same way. Random videos take their topic from the ideas too (2026-12-09, the user: "a lot of the random videos do not use the ideas from reddit"): idle auto-make gives each random item a left-over `weekly.pick` idea (`randomvid.item(idea=)` - topic, angle, id so it's marked used; the topic cards only when none is left) and the browser's 🎲 topic step deals two 🔥 idea cards of three.

## Settings page redesign + Ideas pull buttons (2026-12-05, the user: "the settings page is messy", "a maintenance
tab", "split up the AI tools tab"; `tests/test_ideas_pull.py`; browser-checked in dev, desktop + phone)
- `web/js/settings.js`: `S_TABS` (17 tabs, every row moved by key - their text unchanged), `S_NAV` (the left menu's
  groups: Your videos / Making videos / AI & services / This app), `S_INFO` (one line under each heading). The old
  "🤖 AI tools" tab is split into 🧠 AI models (which AI, Ollama, big server), ☁️ Cloud AI, 🖼 ComfyUI, 🏠 Sets, props &
  her room (incl. Made 3D), 💡 Ideas & fact check, 📊 Stats accounts; "Text & branding" -> 💬 Captions & title +
  🎮 On-screen extras; "Render & audio" -> 🔊 Sound & timing + 📼 Video file & branding. Older notes below still say
  "Settings -> AI tools" / "Text & branding" / "Render & audio" - those rows live in the tabs named here.
- 🛠 Maintenance (`maintenanceHtml` / `bindMaintenance`): Free up disk space (`drawDisk`), Restart the app, Test Ollama /
  Check ComfyUI, Reset to defaults (moved off the Save bar). The Save bar is hidden there.
- Frame (`pageSettings`): `.s-nav` (sticky; `#s-q` 🔎 Find a setting = `settingsSearch` over every tab's label / help /
  group, results grouped with a jump button to the tab; `#s-pick` = the menu as a select on <= 760 px), `#s-body`,
  `.s-savebar` (sticky; `settingsDirty` -> "● Unsaved changes"; `saveSettings` keeps the old idle.on rule;
  beforeunload warns). `S_TAB` in localStorage `lp_stab`. Rows are `.srow` (label + help left, control right; `wide`
  for list / model pickers; a "  ↳ " label = `sub`, indented), bools are small switches (`.switch.sm`). "Try it on a
  video" (`previewPanel` / `bindPreview`) sits beside Look / Captions / On-screen extras / Video file (`S_PREVIEW_TABS`).
- Ideas page: a 🔥 Trending now box - "🔄 Get everything trending" + one button per source (`data-fetch`; switched-off
  ones dashed but still pull, YouTube without a key disabled, "last pulled" per source) - beside ✍ Your own idea.
  `POST /api/ideas/fetch {source}` -> `ideas.py fetch <source>` -> `fetch(only=)` / `gather(only=)` (that source even
  when its switch is off); `db["pulled"]` {source: time} (a full fetch stamps all and `fetched`; one source doesn't
  reset the 12-hour clock). `ideas_web.start_fetch` keeps one job per source (a running full fetch covers them);
  `GET /api/ideas` adds `pulled`, `fetching_sources`, `source_state`.

## Things beside her, holds and meters (2026-12-05, production "Guess how many ideas are in one essay" and "Do you
know where earthquakes start?"; `tests/test_demo_spots.py`; dev storyboard `zz_check_essay_spots`; NOT yet rendered
in production)
- **Demo spots**: `place_objects` / `show_topic` give a demo thing a fixed `to` beside her, and `blender_cast.spot`
  used it unchecked - a talk show desk landed on her (she stood inside it for 5 shots), balls / scarecrows / a
  scoreboard stacked on the same two spots. `blender_cast.demo_spot(who, e, f0, f1, r)` (for a demo's `appear` with a
  list `to`; f1 = its next vanish / exit / hold): the asked spot if `_clash` finds nothing - a main character
  (`_people`: her every half second, co-stars at each shot's start via `_pos_at`, `PERSON_R` 0.45), the set's
  furniture (`OBST`), another demo thing on stage at the SAME time (`LIVE` spans - things that left don't count), other
  cast (`TAKEN`) - else the first free spot of a ring beside her (in a medium shot), else the roomiest of them; logged
  "[cast] x: its spot beside her was ... - moved to".
- **No furniture things**: `visual_plan.FURNITURE` (desk, table, chair, sofa, bed, counter, shelf, stage...) heads are
  never brought on by the plan, and `place_objects` drops such `appear ... object` things (events + cast) - the set has
  its own. `visual_plan.is_vague` (`VAGUE`: model, figure, thing, object, item, prop, piece...) - never a thing or a
  held thing (`held_things`).
- **Pickup rings** only in `RING_TEMPLATES` (cosy_explainer) with the Settings switch on, or when the video's editor
  tick sets episode `rings` (`run_episode.pickup_rings_on`; the episode's `captions.hud_kinds.pickup` is ignored -
  `remember_look` copies the global captions into every episode). Never on a thing she holds (`blender_cast`: `holds`).
- **No holds on close cameras** (`direct_story.no_close_holds`, after place_objects): on `NO_HOLD_CAMS` (selfie, pov,
  fisheye) her hand is at the lens - a held "model" was a giant orange figure over the first shots. Those holds and
  their put-aways go (and the cast entry when nothing's left). The talk_to_you template tells the writer not to hold
  things.
- **Meters** (`direct_story.limit_meters`): at most `MAX_METER_STEPS` 3 readings of one meter a video (first, middle,
  last; a MYSTERY meter changed on 5 of 6 lines). talk_to_you's writer rule = the first line, once in the middle, the
  last line; the overlay note = "only when something big changes - two or three times a video".
- **Switched-off overlays stay out of scripts** (the user: "the meter I don't really want"): `llm_lines.off_overlays()`
  (Settings `captions.hud` off = all, else `hud_kinds` set False) -> `generate_script` tells the writer never to use them
  and `drop_off_overlays` takes their bracket parts out (`[meter: x 90, happy]` -> `[happy]`; battery / bar = meter).
  The render already hid them (`hud_shots`); now the script doesn't carry them either.

## Fixes from 60 production checks + feature tests (2026-12-05, "do all of those"; `tests/test_fixes_1205.py`)
- **Cutaways one line off**: 103 cutaways in ~2 days of production renders were dropped as "the line doesn't talk
  about it" (the writer / plan put them on the line before or after: "Tokyo" on the New York line).
  `run_episode.relocate_cutaways` (start of `resolve_cutaways`; `_cut_words` = the subject cut, `_says`) moves one to
  the nearest beat within `CUT_REACH` 2 script lines that names it and has no cutaway, not another speaker's. Offline on
  200 production episodes: 19 moved, 40 still dropped (nothing near names them).
- **"She's missing" false alarms** (5 of 60 checks): every flagged shot was a co-star / regular speaking on their own
  camera. `review.shows_her(shot, ep)` - the picture check skips shots whose speaker isn't her (two-shots kept). The
  one real one (earth stopped spinning): a POV camera on ratboy's line - `visual_plan.apply` gives no `pov` / `high`
  to a labelled (someone else's) line.
- **Wrong facts fixed outside batches**: `factcheck.py <ep> --fix` (`main(fix=)`) also writes `fixed_script` + `fixed`
  into facts.json (the episode untouched; `fix_lines` = the batch's rewrite; its prompt lost "for kids").
  `POST /api/factcheck {id, fix: true}`. Custom Video's 🔎 Check facts asks for it and shows "✏ Use the fixed lines (N)"
  (W.script = the fixed one, back to the Script step - the shots are directed again from it). Random videos
  (create.js, `FACT_KINDS` = factcheck.TEMPLATES) check + fix before the render and direct again when lines changed.
- **Feature tests** `pipeline/feature_tests.py` (run in PRODUCTION while the studio runs; `list`, names, `--save-only`,
  `--port`): 13 hand-written scripts (show_it, headers, pov, talk_show, walk_talk, hug, couch_date, phone, desktop,
  signs, her_room, cosy_game, things_beside) directed through `/api/autodirect` (no AI cast / scene steps), saved as
  `episodes/zz_test_<name>.json` with `feature_test` = what to look for, and queued. Co-star tests use your first
  other character with a model (`{co}` in the script). Dev check: all 13 directed and saved against :8766.
  Round 2 (2026-12-09, `tests/test_feature_round2.py`): 6 more (pet, frames, places, night, furniture, holding) = 19.
  Directing them in dev found and fixed: "was made" / "you're fine." / "Fine, but..." read as angry (`ANGRY`: `mad\b`,
  "Fine." only as its own sentence); "the magma sits" made her sit (`sit` needs a person word before it or the line's
  start); "pressure" = pressing (`HANDLING`); "for a second." counted off (count_off only on a line's first beat);
  a `[sunset]` / `[night]` bracket was dropped when the time words were in a later beat (the check reads the whole
  line; "the sun is going down" counts); `[@ kitchen]` went to Restaurant Kitchen by turns (a ready place / map NAMED
  exactly wins); the desktop meme brought a demo "computer" beside her (template pacing `topic: False`, a MOOD_KEY);
  a held thing on a close-up head shot was out of frame (`direct_story.frame_holds`: closeup / dramatic / macro ->
  waist while she holds something, not a magnifier or a script camera); `settle_things` carried a demo thing into the
  next place; her cat had a stock "cat" demo beside it in her room (`pet.add_to_episode` lets her cat play it) and
  "pick my cat up" wasn't a pick-up (`PICK_RX` up to 3 words). Not changed: a demo thing the set already has (a house
  in the pink suburb).

## Instagram keyword auto-reply + trial reels (2026-12-05, from the growth Reel the user sent; `tests/test_igreply.py`;
browser-checked in dev; never run against the live API - no token in dev or production yet)
- `pipeline/igreply.py`: episode `cta {word, gift, message}` (`cta_of`, `norm_word`; gifts `GIFTS` text / facts /
  wallpaper (cover via Zipline) / gif (gif.py + Zipline)); `pick_word(title)` = the longest real word; `auto_cta` =
  Settings `instagram.cta_auto/cta_gift/cta_message`, only `cta_chance` % (30) of the time (the user, 2026-12-06:
  TikTok / YouTube don't answer keywords; Custom Video's tick starts on only at 100; `tests/test_cta_chance.py`);
  `resolve_cta(asked, title)` ("auto" or a dict); `cta_line`.
  `run_once`: `GET <uid>/media` (posts within `POST_DAYS` 45) -> `video_for` (stats `ig_id`, else "COMMENT WORD" in
  the caption, else `stats.match`) over `videos_with_cta()` (rendered episodes with a keyword) -> comments
  (`_paged`, + the replies under them: `REPLY_FIELDS` / `with_replies`; `unseen_count` = the post's `comments_count`
  minus what came back -> summary `unseen` + a red Settings line: production 2026-12-07, a MONEY comment counted but
  never returned - Meta leaves out restricted accounts' comments, and the 2026-12-05 GRAVITY test post was deleted)
  -> `says_word` (whole word, any case) -> private reply `POST <IG id>/messages {recipient: {comment_id}}` (`dm_path`: always the account id - "me" (the old address) got 400 "Object with ID 'me' ... does not support this operation" in production with the user's "EAA..." Facebook-login token; a failed DM is tried again on the next runs, `DM_TRIES` 3, without a second public reply; Settings 🔁 Retry failed DMs = `retry_failed` + `POST /api/autoreply/retry`)
  (one per comment, `DM_DAYS` 7 - older ones are recorded as not sent) + optional public `POST <cid>/replies`
  (`PUBLIC` texts), `MAX_PER_RUN` 40, `GAP` 1.2 s; every answered comment id in `assets/stats/replies.json`
  (`replied`, `runs`) so it is never answered twice; own comments skipped. `graph(token)`: "IG..." tokens ->
  graph.instagram.com (stats `_get` too), else graph.facebook.com. `counts()`, `check()`. CLI run [--dry] / check / words.
- Wiring: `/api/ai/script {cta}` appends `cta_line` as the last line and answers `cta`; random (create.js), batch,
  series send `"cta": "auto"` and store `ep.cta`; Custom Video Script step (`ctaWord`, `ctaDefault`, `#cw-cta-*`);
  video editor Text tab (`drawCta`, acts `cta-on` / `cta`); `run_episode.cta_brand` adds "COMMENT WORD" under the end
  card; `postiz.captions` puts the line in the Instagram text.
- `web/autoreply_web.py`: `loop()` (a server thread; every `instagram.reply_every` min while `instagram.autoreply`
  and a token), `run()` under `LOCK`, `GET /api/autoreply` (state, counts, last run), `/check`, `POST /run`.
  Settings tab 📸 Instagram (account + 🔄 `igcheck`, auto-reply + `igstatus`, keyword defaults, trial reels moved here
  from Postiz). `stats.summary()["keyword"]` -> a 💬 Comment keywords panel on Stats.
- Trial reels through Postiz: `postiz.settings_for` Instagram `is_trial_reel` + `graduation_strategy` from
  `postiz.trial_reels` / `graduation` (no UI rows any more - Instagram is posted with 📸 Post).
- Meta's docs are unclear on which permission private replies need on Instagram login; the README asks for both.
- **📸 Post to Instagram from the studio** (the user, 2026-12-05: "I will not post instagram reels to postiz now...
  all the posting for instagram now is done inside low poly studio"; `tests/test_igpost.py`; never run live):
  `pipeline/igpost.py` - `probe` / `spec_problems` (Meta's Reel spec: 3 s-15 min, <= 300 MB, 23-60 fps, H.264/HEVC,
  <= 1920 wide, 4:2:0), `reels_copy` -> `build/igpost/<key>.mp4` (video copied, or re-encoded <= 20M when over
  `MAX_MBPS` 24; AAC 128k 48 kHz, `-use_editlist 0`, faststart), `caption` = `postiz.captions` for one fake Instagram
  channel, `container_body` (REELS, `trial_params {graduation_strategy}`, `share_to_feed`, `cover_url` else
  `thumb_offset` ms from `postiz.cover_for`), `post`: an "IG..." token needs a PUBLIC `video_url` = `zipline.upload`
  (Meta documents resumable upload for Facebook Login only; a non-IG token uses `upload_type: resumable` +
  rupload.facebook.com `_rupload`), `wait_ready` (status_code FINISHED / ERROR / EXPIRED, `POLL` 10 s), `media_publish`,
  permalink, `<media>/comments` first comment, `output/instagram.json` (`remember` / `posted`), `stats.update(ig_id,
  posted_cover)`. Job kind `instagram` via `POST /api/instagram/post`; `POST /api/instagram/prepare` = the box's caption,
  defaults, spec problems, `ready` / `needs_zipline`. Videos page `data-igpost` box (confirm before posting), chip,
  filter; the Postiz drafts box drops Instagram channels. Settings `instagram {trial_reels (True), graduation,
  share_to_feed, first_comment, cover}` (the old `postiz.trial_reels` rows are gone from the UI). Graph API version
  `igreply.VERSION` / `stats.GRAPH` = v27.0. Checked: the dev volcano video passes the spec; its Reel copy has moov
  before mdat, no elst, 48 kHz.
- **Token renewal** (`tests/test_token_renew.py`): `igreply.token_state` (`assets/stats/token.json`: `fp` = sha1 of the
  token, `since`, `expires` estimate, `renewed`, `last_try`, `error`; a different token = a fresh state from now),
  `renew_due` (IG tokens only, `RENEW_DAYS` 7 after `since`, `RETRY_HOURS` 6 after a failure), `renew_token(force)` ->
  `GET graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token` -> `_store_token` writes ONLY
  `instagram.token` into the raw `config/settings.json` (Settings' 💾 Save sends MASK, so it keeps the file's newest).
  `autoreply_web.loop` calls it every minute (cheap; also when the auto-reply is off); `POST /api/autoreply/renew`;
  `check()` returns `expires` / `renewed` / `renewable` -> the igcheck line + 🔁 Renew now.
- **Copy without the keyword** (the user, 2026-12-07: "make 2 versions so I can post on both platforms"; they chose
  both the line and the end card; `tests/test_keyword_copy.py`; dev-checked on a copy of `zz_check_react`):
  `run_episode.keyword_copy` (after the check of every full render, also `--no-render` re-encodes) runs
  `run_episode.py <ep> --no-keyword` when `igreply.cta_of(ep)`: the episode minus `igreply.keyword_shots` (the beat
  group saying "comment" + the word) and minus `cta`, name `<name>_nokw` (`igreply.NOKW`), its own build folder;
  `keyword_frames` hard-links the main render's frames per kept shot and repeats a shot's last frame when it grew
  (the new last line's outro / end card) + writes timing.json, then the normal voice (cached) + captions + encode;
  no fact check, sheet, cover, souvenir or check. No keyword any more = an old copy -> output/.trash. Posting:
  `igreply.file_for(key, platform, out)` = the copy for every platform but Instagram (fbpost, ytpost, ttpost; Postiz
  drafts when no Instagram channel is ticked); `postiz.cover_for` finds the covers by the video's own name.
  `postiz.captions` never shows the AI the keyword line and `scrub_keyword` drops any "comment WORD" sentence from the
  AI's texts (only Instagram's text adds `cta_text`). Videos: the copy isn't its own card (`list_videos` `nokw` ->
  "💬 + copy without keyword" chip); delete takes it too.
- **Privacy** (computingcat.com/lowpoly-studio/privacy.html - the site lives outside this repo now; GDPR / Lithuania; `docs/meta-app-review.md` for Meta's App Review): it promises
  answered-comment records go after 90 days (`igreply.KEEP_DAYS`, pruned in `save`) and deletion on request
  (`igreply.forget(username)`, CLI `forget`, `POST /api/autoreply/forget`, Settings 🗑 Delete someone's data). Keep the
  policy true when changing what igreply stores or sends.

## Post calendar + feature-test fixes (2026-12-05; `tests/test_schedule.py`; browser-checked in dev; never posted live)
- The user: "the post button should read post to instagram... we do need a calendar scheduler", "keep Postiz until I add
  the other social medias... add a scheduler like Postiz for Instagram and anything else we add in the future".
- `pipeline/schedule.py`: `PLATFORMS` (instagram -> `igpost.py <key> --spec <json>`, job kind instagram; a new platform =
  one entry with its own posting script), `output/schedule.json` items {id, video, platform, at, spec, status
  waiting|posting|posted|failed|cancelled|missed, job, error, permalink}. `cfg` = Settings `schedule {times ["12:00",
  "18:00"], days ["Mon"...]}` (list rows; names or 0-6), `next_slot` (>= `LEAD` 10 min ahead, `SLOT_GAP` 30 min from
  that platform's waiting posts, local time), `add` / `move` (also brings back cancelled / missed / failed) / `update`
  (spec) / `cancel` (kept) / `delete` (off the list, into the file's `deleted` (100 kept), not while posting;
  `POST /api/schedule/<id>/delete`, 🗑 in the item dialog and on Coming up rows), 🚀 Post everywhere
  (`schedule_web.POST_ALL` instagram / facebook / youtube - NEVER tiktok, the user 2026-12-07; `post_all_plan` =
  `_not_ready` / already posted / posting per platform, `post_all` in a thread: a waiting item -> `move` to now, else
  `add` with `spec_for` + `everywhere`, then `tick` - or `post_all(key, at)` = all on the calendar at that time
  (📅 Schedule in the box, `data-pawhen` from the next slot); `GET|POST /api/schedule/postall`; Videos `data-postall`,
  `tests/test_post_all.py`), `tick(start_job, job_state)`: due -> a job (`schedule_web._start`), posting -> posted /
  failed by the job's status ("gone" = the server restarted: failed, "check Instagram before posting it again"), more
  than `LATE_HOURS` 12 late = missed. `month(y, m)` adds the studio's straight-away posts from output/instagram.json.
- `web/schedule_web.py`: `/api/schedule` (GET month + upcoming + platforms + next slot, `slot`, `video/<key>`, POST add,
  PUT {at, spec}, POST `<id>/now`, DELETE = cancel); `loop()` thread (every 30 s) started in `server.main`.
- UI: the Videos button is "📸 Instagram" (was 📸 Post); its box has 📅 When (next slot) + 📅 Schedule beside 📸 Post now;
  cards show a 📅 chip (`list_videos` `scheduled`); page 📅 Calendar (`web/js/calendar.js`: month grid Monday first, item
  dialog: caption, the platform's own options (`CAL_OPTS`: Instagram trial reel / graduation / grid / cover / first comment, Facebook as / title, YouTube title / privacy / made for kids; saved into `spec` by PUT), time, post now, cancel; Coming up list). Gotcha: `.empty` is a global class (grid-column 1/-1) - the
  calendar's blank cells are `cal-blank`.
- Production feature tests reviewed (13 renders): every game overlay was off in the user's Settings (`captions.hud`
  false, all `hud_kinds` false), so the battery, HP bar, risk dial, alert box and POV card never showed -
  `feature_tests.test_captions` now switches them all on for test episodes (+ the kind's caption style). A video opening
  on the phone's lock screen draws no title card (`run_episode.opens_on_lock`: it sat on the clock). Her round glasses
  in close-ups are her model's own (`J_Opt_C_Glasses_01`), not a bug. `blender_build` lacked `import types` (built-in
  Cafe / Park crashed: show_it, headers, signs, walk_talk) - fixed earlier the same day.
- `direct_story.SHOW_STOP` gained describing words (single, double, whole, only, same, other, last, first, next...):
  "Every single time" brought on an imported "Flower Single" (keyword test video `zz_test_keyword_gravity`).

## Token, auto-calendar, cover, learning (2026-12-05; `tests/test_token_renew.py`, `test_schedule.py`, `test_igpost.py`,
`test_learn.py`; browser-checked in dev; the renewal and learning NOT yet run live)
- **EAA token renewal** (`igreply`): Settings `instagram.app_id` / `app_secret` (secret). `fb_token_info` =
  `debug_token` with the app token (`APPID|SECRET` - the user token itself gets error 100), cached `FB_INFO_HOURS` 24
  in token.json (`real`, `never` when expires_at 0, `data_expires`); `renew_due` for EAA = real expiry under
  `FB_RENEW_LEFT` 45 days + app creds; `_renew_fb` = `oauth/access_token?grant_type=fb_exchange_token`.
  `token_warning` (< `WARN_DAYS` 10) -> igcheck line + status_web "Instagram" check.
- **Auto-made videos onto the calendar**: Settings `idle/plan.calendar` ("" / instagram) + `calendar_skip_warn`;
  the batch spec carries them -> episode `to_calendar` / `calendar_skip_warn` -> `queue_render`'s `on_done` ->
  `schedule_web.after_render` (thread): not twice, not when posted, not when `_check.json` has a warn (if skip_warn)
  -> `schedule.add(key, platform, None, spec_for(...))` = igpost defaults + the AI caption, `auto: True`.
- **Cover for every token**: `igpost.post` uploads the cover jpg to Zipline as `cover_url` for EAA tokens too (they
  used only `thumb_offset`); no Zipline = the frame + a log line.
- **Stats without insights**: the media fields add `like_count` / `comments_count`; an insights permission error
  (#10) is logged once in plain words (`stats._why`, `no_insights`) and the other posts skip the insights call.
  Production's EAA token had no `instagram_manage_insights` - the user must make a new token with it.
- **Learning** (`pipeline/learn.py`, Settings `learn {on, explore 30, min_videos 6}`): `scores` = 0.7 view rank +
  0.3 engagement rank ((likes + 2 comments + 3 shares + 3 saves) / views); `lifts` per trait (`DIMS` kind,
  hook_style, length, brainrot, keyword, guest - `stats.facts` gained keyword + guest) shrunk by `PRIOR` 3 average
  videos, clamped 0.4-2.5; `model()` cached `CACHE_S` 600 s; active = on and >= min_videos. `choose` (explore % plain,
  else weighted by lift squared), `rank` (best first, no numbers = 1.0). Used by `llm_lines.pick_hook_style`,
  `autopick.ranked_kinds` (idle batch ranks) / `pick_kind` (random videos' kind), `weekly.kind_rank`. `report()` ->
  `GET /api/stats` `learned` -> Stats panel `learnedPanel`. Never touches videos the user makes by hand.
- Instagram music: possible since Meta's Audio API (checked 2026-12-15, docs content-publishing/audio-api): `GET
  /ig_audio?audio_type=music&search_query=&user_id=` (trending without a query) -> `audio_id`, then
  `audio_configuration={"audio_id","audio_volume","video_volume"}` on the Reel container. Facebook-login (EAA) tokens only;
  only songs cleared for third-party apps, no list of your saved audio, no start time; trial reels undocumented. Built 2026-12-15 (below).
  TikTok inbox drafts take neither a caption nor music (Direct Post does both, needs `video.publish` + an audit); YouTube
  and Facebook Page Reels have no music field.

## Feature-test review fixes (2026-12-05, the 4 production renders show_it / headers / signs / walk_talk;
`tests/test_review_fixes_1205.py`; dev storyboards `zz_check_walk_end`, `zz_check_signs_paper`; NOT yet re-rendered)
- Hearts: `catalog.PARTICLE_WORDS["hearts"]` lost a bare "heart" ("a hot heart of melted rock" rained hearts).
- `show_topic`: a line where the script shows something itself sets `gap = every - 1` (it pushed the next demo two
  lines back - the horse never came); a list entry (`HEADER_LABEL` on the line's text, "Number 2: ...") ignores the gap.
  `topic_thing`: `propgen.ANIMAL_FAMILIES` words are showable (+1.5: the topic), a noun followed by another vocabulary
  noun is a modifier ("mantis shrimp"), no adjective after `RELATIVE` words or from an -s word ("that lays eggs" was a
  "lays egg" pebble). Families gained axolotl, shrimp / prawn / eel, crab / lobster / scorpion.
- `direct_story.end_headers` (in `direct` after `auto_header`): after the last header, the first line that asks
  ("?") or turns to the viewer (`TO_VIEWER`) gets `[header: off]`.
- `imported.MIN_REAL_H` 0.05: smaller stored / asked real heights are ignored (the AI said a cloud is 0.02 m - a
  flat ribbon in a cutaway); `TYPICAL_HEIGHT` cloud 2.5, rainbow 3.
- `blender_build`: a two-shot (`both`) with move `follow` aims at the pair's middle per frame (the aim stayed where
  the pair would be mid-shot, 2.5 m ahead - an empty first second), and its clear-view check runs along that path.
- `blender_cast.written_in_hand()`: shots where she holds a thing with writing (cast `label` / def `sign`) aren't
  pulled back by `demo_focus` to keep a place sign in frame (ETIQUETTE was unreadable).
- `blender_cast.demo_focus` (2026-12-06, second round): with two demo things on stage the NEWEST one is framed
  (`DEMO_ON` = shot -> its arrival frame; each thing ran demo_focus in turn and the first, a cactus, kept the shots -
  the trophy that had just come stood out of frame). Dev storyboard `zz_check_trophy`.
- `home.collect` skips episodes with `feature_test` (a test round had filled 8 of the 10 souvenir places).

## Facebook Page posting (2026-12-06, the user: "I also post to my facebook page with Postiz, let's add that"; and
"can it post facebook reels and facebook videos?" - both; `tests/test_fbpost.py`; browser-checked in dev; never run live)
- `pipeline/fbpost.py`: the Instagram section's EAA user token (`igreply.creds`) + Page permissions (`PERMS`);
  `pages` = `GET me/accounts`, `page_id` = Settings `facebook.page_id` else the only Page, `page_token` =
  `GET <page>?fields=access_token,name` (never stored). Spec `as`: "video" (default - Postiz's Facebook `post_type: post`
  was a normal video post, and the user's views came from those) = `upload_video` (multipart `source` to
  graph-video.facebook.com/<page>/videos, published) or "reel" = `video_reels` start -> `_rupload` (rupload
  .facebook.com/video-upload, `OAuth <page token>`) -> `_finish_reel` (PUBLISHED, description, title). Both:
  `igpost.reels_copy`, cover via `set_thumbnail` (multipart `<video>/thumbnails`, is_preferred), `wait_published`
  (status phases), permalink (relative -> facebook.com), first comment `<video>/comments`, `output/facebook.json`,
  `stats.update(key, {fb_id})`. `problems(info, size, kind)`: Reel 3-90 s, 9:16, >= 540x960, 23-60 fps.
- `schedule.PLATFORMS["facebook"]` (+ `store` per platform: `posted_records`, `_posted_record`, `month` read each);
  `schedule_web.spec_for` per platform, `after_render` takes `to_calendar` "instagram,facebook";
  `weekly.calendar_for` ("both" / list). `/api/facebook/check|prepare|post` (videos_web, job kind facebook).
- Stats: `fetch_facebook` (in `fetch_all` when there are studio posts) = video fields (likes/comments summaries) +
  `<video>/video_insights` -> `fb_numbers` (several metric names tried) -> `v["fb"]` with `via: "studio"`;
  `fetch_postiz` no longer overwrites that.
- UI: Videos 📘 Facebook box (`data-fbpost`: Post it as, title, text, comment, cover, When), chip / filter; Settings tab
  📘 Facebook (`fbpage` row: the token's Pages + ✓ line; `facebook.as`, `first_comment`, `cover`); Postiz box drops
  Facebook once `facebook.page_id` is set; Auto-make calendar selects gained Facebook / both; Calendar Post now
  uses the platform's icon.

## YouTube uploads + jobs after a restart (2026-12-06, the user: "add youtube... and after a reboot things rendering
can be restarted"; they chose "Ask me first"; `tests/test_ytpost_jobsave.py`; browser-checked in dev; YouTube never
run live - no client in dev)
- `pipeline/ytpost.py`: OAuth (installed-app, PKCE, loopback): Settings `youtube.client_id` / `client_secret`
  (secret) -> `auth_url(redirect)` (`SCOPES` upload, force-ssl, readonly, yt-analytics.readonly - the Stats retention
  fetch keeps working; access_type offline, prompt consent) -> `GET /api/youtube/connect` (state + verifier in
  `videos_web.YT_CONNECT`, 15 min; redirect `http://127.0.0.1:<port>/api/youtube/callback`) -> `/callback` page ->
  `finish_connect` writes ONLY `youtube.refresh_token`, `connected_as` (+ `channel_id` when empty) into the raw
  config/settings.json (`_store`). `access_token` (cached). Upload = resumable (`upload`: POST
  `upload/youtube/v3/videos?uploadType=resumable&part=snippet,status` -> PUT the mp4 from `igpost.reels_copy`),
  `video_body` (title <= 100, no < >, tags without #, `privacyStatus`, `selfDeclaredMadeForKids`, category),
  `thumbnails/set` (cover A / B; needs a verified channel - a failure is logged, not fatal), first comment
  `commentThreads`. Quota `build/youtube_quota.json` by Pacific day (`QUOTA_DAY` 10,000; upload 1,600, others 50):
  `quota()` -> `left_uploads`, `spend`. `notes(info)`: not a Short (> 180 s / not vertical). Record
  `output/youtube.json` (url youtube.com/shorts/<id>), `stats.update(key, {yt_id})` -> `v["yt"]` (`via: studio`).
  `schedule.PLATFORMS["youtube"]`, `schedule_web.spec_for` youtube, `weekly.calendar_for` ("both" = Instagram +
  Facebook, "all" = every platform). API `/api/youtube/check|connect|callback|prepare|post` (job kind youtube).
  UI: Settings tab ▶ YouTube (replaced 📊 Stats accounts: channel id, client id / secret, `ytconnect` row, upload
  defaults `youtube {privacy, made_for_kids, first_comment, cover, category}`), Videos ▶ YouTube box (+ quota line),
  chip / filter; the Postiz box drops YouTube once `youtube.connected_as` is set; Auto-make calendar choices `CAL_CHOICES`.
- **💬 YouTube link on Discord** (the user, 2026-12-06; `tests/test_yt_discord.py`; browser-checked in dev; never sent
  to a real webhook): Settings `youtube.discord` (on) + `discord_webhook` (a secret; `webhook_ok`: https, discord.com /
  discordapp.com, /api/webhooks/). `ytpost.caption` asks `postiz.captions` for a youtube AND a discord channel (one AI
  call) -> `discord`. Spec `discord` = the message ("" = none): the upload box (`data-ytdc` tick + `data-ytdctext`,
  shown when a webhook is set; `prepare` gives `discord_ready` / `discord_on`), `schedule_web.spec_for` (the AI's text
  when `discord_on`). `post` -> after the cover / first comment, `tell_discord` (POST `<webhook>?wait=true`, `content`
  = `discord_message`: text with {title} / {url}, else the link on its own line, <= 2000; `allowed_mentions` none) unless
  the video is private; a failure is logged + `rec["discord_error"]`, never fails the upload. `POST
  /api/youtube/discord_test` (+ `ytpost.py --discord-test`) = Settings' 📨 Send a test message (`ytdiscord` row).
- **Jobs after a restart** (`web/jobsave.py`): `server.save_jobs()` (on submit, move, stop, start, end) -> `save` ->
  `build/jobs_open.json` (running + each lane's line); `jobsave.recover()` in `server.main` moves the last run's open
  jobs to `build/jobs_interrupted.json` (kept until answered, across restarts; nothing is saved before recover ran:
  `_READY`). `GET /api/jobs/interrupted` (`tick` false for `ASK_FIRST`: posting, postiz, batch, series),
  `POST .../resume {ids}` (an old pid still alive as a Python -> `kill_old` first; `server.revive` = a new Job with the
  same command, "(resumed)", a render keeps its `on_done`), `POST .../dismiss {ids?}`. `boot.js askInterrupted` asks
  once a visit. Never resumed without the user.
- **Kept frames** (`run_episode`): `build/<name>/partial.key` = the picture key being rendered (written when the
  frames are cleared); a re-run with the same key keeps the frames (`ep["_resume_frames"]` -> Blender
  `r.use_overwrite = False`), drops the newest one (`_drop_last_frame`: may be half-written), and a multi-scene
  render skips scenes with `scene*/done.key` == the key. Success removes partial / done keys. Dev check: 60 of 180
  frames removed -> 119 kept (old times), the rest rendered.

- **Couch date alone** (production `your_snowflake_judge_keeps_resetting_120613481`, idle auto-make, 2026-12-06): a
  regular guest is a cast person, not a seated main character, so she sat alone and `seated()` crashed on `_side`
  None (`float(None)`). Every `_side` read uses `or 1` now; `batch.PAIR_KINDS` (couch_date, duo_vibe) take one of your
  other characters (`autopick.co_star_ids`) as the co-star - a regular only satisfies Conversation - else the classic
  kind.

## TikTok drafts (2026-12-06, the user: "posting to tiktok app as a draft and then manually posting it there";
`tests/test_ttpost.py`; browser-checked in dev (Settings tab, Videos box, callback page); never run live - no app in dev)
- `pipeline/ttpost.py`: the user's own TikTok developer app (Settings `tiktok.client_key` / `client_secret` (secret);
  Login Kit Desktop + Content Posting API, scopes user.info.basic + video.upload). 🔑 Connect TikTok: `auth_url`
  (`challenge` = HEX sha256 of the verifier - TikTok's desktop PKCE, not base64) -> `GET /api/tiktok/connect` ->
  `/api/tiktok/callback/` (`redirect_for(port)`, trailing slash; `videos_web.TT_CONNECT`; `send_page(h, inner,
  heading)`) -> `finish_connect` (refuses a token without video.upload) -> `_store` refresh_token, connected_as, open_id.
  `access_token`: 24 h tokens shared by every job process in `build/tiktok_token.json` (keyed by a fingerprint of the
  refresh token); a refresh that returns a NEW refresh token writes it back. `settings.SERVER_OWNED` has the three
  tiktok keys (a stale Settings page can't wipe the login).
- `post`: inbox upload only (never direct posting): `post/publish/inbox/video/init/` FILE_UPLOAD (`chunks`: under 5 MB
  one chunk, else 10 MB pieces, the last takes the rest) -> PUT with Content-Range -> `post/publish/status/fetch/`
  until SEND_TO_USER_INBOX (FAILED = fail_reason). `HINTS` for TikTok error codes (5 pending drafts a day:
  spam_risk_too_many_pending_share; `sent_today`). Drafts take no caption: the AI's (`caption` = `postiz.captions`
  with a tiktok channel) is kept in `output/tiktok.json` with the record, and the box reuses it once sent.
- `schedule.PLATFORMS["tiktok"]`, `schedule_web.spec_for` ({caption}), `weekly.calendar_for` "all" includes it,
  `jobsave.ASK_FIRST`, `server.AREAS` head `tiktok`, `list_videos` `tiktok`. UI: Videos 🎵 TikTok box (caption + 📋
  Copy, When, 🎵 Send now / 📅 Schedule), "🎵 in inbox" chip, filter; Settings tab 🎵 TikTok (`ttconnect` row shows the
  exact redirect URI to register); CAL_CHOICES gained TikTok / All four; the Postiz box drops TikTok once connected.
- Sandbox until TikTok's App Review approves the app: only sandbox target users can connect.
- `chunks`: up to 64 MB = ONE chunk with chunk_size = the file size (a 12 MB video sent as a 10 MB chunk was 400
  "The chunk size is invalid"); bigger = 10 MB pieces, the last takes the rest. 🔌 Disconnect (`ttpost.disconnect`,
  `POST /api/tiktok/disconnect`): `/v2/oauth/revoke/` (a failure is ignored), then refresh_token / connected_as /
  open_id cleared and the token cache emptied.

## Fewer things, real furniture (2026-12-06, the user: "too many models being summoned that don't exactly fit, also
people laying on the floor instead of bed and sitting on floor instead of a chair"; `tests/test_things_and_seats.py`;
production's 12-06 scripts directed again offline (things per video 4-9 -> 1-4); dev storyboard `zz_check_furniture`
at 540x960; NOT yet rendered in production)
- `visual_plan`: `MAX_THINGS` 4; `thing_name` drops counts (`NUMBERS`, digits), cuts at `STATE` verbs ("snowflake
  flickers off"), -ly adverbs, and returns "" for size / look words only ("tiny"); "X with Y" keeps one word of Y
  (`bed_with_wheels`). `is_junk(name, title)` (vague, `OVERLAYS` meter / hp..., `NOT_SHOWN` places / tools / contents,
  a single word outside `vocab()` - show words, holdables, papers / books / packages, animals, stock words, imported
  models' last words minus the Made 3D pack - unless in the title); `key_of` = the singular head = one thing;
  `is_furniture` (a FURNITURE head without a "with" detail).
- `propwords.without_with` / `head` / `core_words` and `imported.match` read "X with Y" as X ("bed with speaker" was
  matched as a speaker, "globe with moon" as the moon).
- `direct_story.limit_things` (before `place_objects`): things in order of arrival, junk / the same key / past
  `MAX_VIDEO_THINGS` 4 out (events, `at`, a point at them -> idle, the cast entry). `KEEP_THINGS` (vice, magnifier,
  place_sign, label, explainer, actor), styled cast, balloons and people never count. `held_things` keeps a labelled
  thing ("paper" with writing) whatever the junk check says.
- `direct_lines` sit = sit / sits / sitting / sat down / sit down / take a seat / have a seat (not rest / tired).
- `run_episode.furniture_poses` (after `resolve_animations`): sit / lie_down shots get `on` = the set's furniture
  (`set_furniture`: prop kinds' words minus `imp_` / `st_` / `souv_` / `__variant`, `NOT_SEAT` pet / toy things out;
  `BUILTIN_FURNITURE` park bench), else the floor when the beat group says `FLOOR_WORDS`, else idle. Couch-date `seat`
  shots in a set without sofa / couch / bench / bed move to `COUCH_SET` r_living_room.
- Blender: `seat_place(kind, near, only=)` (built-in park bench, stock / imported kinds, `NOT_SEAT`; None with `only`
  when nothing fits). A sit shot with `on` = `seated()` on that seat (`_seat`, `_yaw`, `_sit_at` overrides `loc` each
  frame), `SEATS[si]` turns the cameras with it. A lie_down with `on` lies along the bed's long axis facing the room's
  middle, cameras from her side.
- `postiz._tag` drops tags over 30 letters or containing "hashtag" (the local model wrote "#810specifichashtagsabout...").

## Hair video review (2026-12-06, production "What happens if you don't wash your hair for a month?", an idle
random video; `tests/test_hair_review.py`; its script directed again offline; NOT yet rendered in production)
- Place: a random batch item's 🎲 place card is drawn apart from its topic ("a busy train station" -> r_train for
  hair). `batch.py` now tries `autodirect.auto_set(title, "loose")` first; an existing set that fits wins over the card.
- "The real answer:" / "Recap:" became cast (`+the_real_answer enter`) and Made 3D rainbow blobs: `llm_lines.fix_label`
  says a <= 4-word label ending in `SPOKEN_HEADS` (answer, recap, twist, summary, truth, lesson...) with a dash
  ("Recap - oil, bugs"), so it is no "Name:" any more; `visual_plan.NOT_SHOWN` gained those headings, `VAGUE` bundle /
  bunch; `propgen.made_3d` refuses `is_junk` / `not_a_thing` names.
- Comparisons ("basically a greasy factory", "a bit like a bakery"): `visual_plan.is_metaphor(text, name)` (`SIMILE`
  words, the head within 4 words after) - skipped by `apply`, `show_topic` and `limit_things` (older scripts).
- Keyword: `igreply.pick_word` prefers a word after a/the/your (HAIR, not HAPPENS), more `STOP` words (happens,
  don't, month...); the text gift reads "a little secret" ("I'll send you it!").
- Instagram "Application does not have permission for this action" on a TRIAL reel with a cover link
  (`igpost.create_container`): tried once more without `cover_url`; a trial reel still refused -> a clear error (untick
  🧪 Trial reel), never posted as a normal Reel. The one live post that worked (2026-12-05) was not a trial.
  A normal Reel of the same video then failed on the upload itself ("Request processing failed",
  ProcessingFailedError, rupload) while the container (with the cover link) was accepted: `post` now runs container +
  upload + processing once more WITHOUT `cover_url` (the cover's `thumb_offset` frame - how the post that worked was
  made) when that fails and a cover link was sent. The link itself answers 200 image/jpeg; the cause isn't proven.
  It failed the same way without the cover link too (the earth-froze video: 17.5 MB, 53 s; the post that worked was
  6.3 MB / 21 s - same codecs, moov first, no edit list, decodes clean). So a third try: Instagram FETCHES the Reel
  copy from a Zipline link (`video_url`, no `upload_type`) instead of the rupload (Facebook-login tokens, Zipline set
  up). Cause still unproven (Meta's error says nothing more). That worked live (2026-12-06), so now EVERY token sends
  `video_url` from Zipline when Zipline is set up (the user: "do it the proper way"); the rupload (+ the cover-link
  retry) is only for a Facebook-login token without Zipline.
- Not fixed: the requested regular (business_man) never appeared - the writer ignored the note.

## Props, hugs and guests (2026-12-07, review of 7 production videos; `tests/test_props_hugs_1207.py`; dev storyboards
`zz_check_hugwalk`, `zz_check_holdsize` at 540x960; NOT yet rendered in production)
The user: "props spawn too much and disappear too quickly", the hug in "What if a whole school vanished overnight?"
repeats, "catgirl should not hold large objects ever... maybe 0.5 m, tested and selected", guests walked through
puppygirl.
- **Fewer things, longer stays**: `direct_story.MAX_VIDEO_THINGS` and `visual_plan.MAX_THINGS` 3 (were 4).
  `direct_story.settle_things` (in `direct` after `no_close_holds`): an arrival and a leave of one thing on one shot =
  it stays (the plan's `+watch appear` after a `[hold: watch]` line was appear + the hold's put-away on one shot - a
  one-frame flash; 4 of 7 videos had one); a leave followed by the same thing again within `REGAP_LINES` 2 lines =
  it just stays (a dog on lines 2-3 and 5-6); a demo thing (`demo`, `appear`) stays `MIN_STAY_LINES` 2 lines at least
  (past the last line = to the end). People, `KEEP_THINGS` (signs, drinks, labels...), cutaway subjects and the
  script's own verbs (crash_in, enter) are left alone.
- Places aren't props: `visual_plan.NOT_SHOWN` gained rooms / places (hallway, classroom, library, station...:
  "school hallway" stood beside her); cutaways of `propwords.not_a_thing` (wall, high wall, ceiling - the pet door
  Top 5) are dropped in `run_episode.resolve_cutaways`.
- **Hugs**: the visual plan's `do` "hugs her friend" became `[hug]` on "Every hallway memory gone..." -
  `visual_plan.SOCIAL` actions (hug, kiss, cuddle, pat, poke...) only when the line says so (`SOCIAL_SAID`).
  Blender `carry_on(segs)` (end of `build_track`): neighbouring segments with the same action (not idle / moves,
  same `at`, same `beat_group`, not a cutaway) share one clock (`_t0` + `_T`, used by the frame loop's `ANIMS` call) -
  each beat's shot restarted the hug (arms open and closed 3 times on one line) and a point over 4 beats pointed 4
  times. Storyboard: one hug held over medium / side / wide.
- **Held size** (`blender_cast`): the real bug was `attach_to_hand` keying scale 1.0 while held, so the held size
  never showed (and a thing both held and `demo` got the 0.9 m demo size) - a 1.2 m "school building model" in her
  hand. Now a thing with any hold (`held_ever`) is sized on its BIGGEST side (max(height, 2 x radius)) to
  `HOLD_MIN` 0.12 .. `HOLD_MAX` 0.3 m (`HOLD_MAX_WRITING` 0.42 for signs / papers / a magnifier), never the demo
  size, and `attach_to_hand(..., size)` keeps that scale; balloons keep full size (strings). Picked from storyboards
  at caps 0.25 / 0.3 / 0.4 / 0.5 (0.3 = about her head; 0.4 and up read as carrying a box). Logged
  "[cast] x: held - N m on its biggest side, shown at M m".
- **Guests round co-stars**: `blender_cast.spot` counts the co-stars (`_people`) as "someone is there" (also
  `_gap` / `_roomiest`), and `split_walks` -> `detour(p0, p1, f0, n)` cuts a cast person's walk into legs round any
  main character in the way (her or a co-star; someone at either end - a hug - doesn't count), behind them when
  they're right on the line (`_mid` legs don't turn to her). Logged "[cast] a walk goes round someone...".
  Storyboard: Mom from the right to the left of a hugging pair walks behind them. A walk too short in frames to
  split (2 fps storyboards) stays straight.

## Waist-up shots, framed pictures, her cat (2026-12-07, from a reference Reel the user sent - "Do 1, 2, and 4" + "Make
sure I can edit the pet, it'll be a cat and make it only show inside her bedroom and make sure it's interactable";
`tests/test_pet_frames.py`; dev storyboards `zz_check_waist`, `zz_check_pet` at 540x960; NOT yet rendered in production)
- **Waist-up talking shot**: camera `waist` (`CAMS` (0, -2.15, 1.5), aim `chest` = rig empty `aim_chest` at 0.66 of
  hips -> head (placeholder rig 1.3 m), 35 mm, FSTOPS 1.6; `catalog.CAMERAS`). `steady_cameras`: a talking beat's
  camera defaults to waist, medium becomes waist unless the action is `ROOMY` (a wave / clap needs medium), `PUNCH` =
  waist / closeup / dramatic, far angles at line starts become waist.
- **Framed pictures** (`direct_story.framed_pictures`, in `direct` before `show_topic`; `MAX_FRAMES` 3, `FRAME_GAP`
  2 lines): `[frame: the printing press / 1440]` (also framed / portrait / painting; `direct_lines`, `llm_lines.KEYED`)
  or - with story_fx - a line that says a year (`YEAR_RX`) and shows nothing else, never the hook / others' lines /
  phone. Cast `frame_<topic>` {thing, `frame {picture, plate}`} (picture = `picture_words(line)`: the line minus
  brackets and "in 1477"; plate = the year), the beat saying the year gets `cutaway` "frame <topic>", medium + push_in.
  `autodirect` keeps frame cast entries that a cutaway names (they have no events until render). Render:
  `run_episode.resolve_cutaways` uses a `frame` / `pet` cast entry as it is (no "the line doesn't name it" check);
  `frame_def` = a gilded frame + dark backing + picture part (`image`) on an easel + a brass plate with `sign` text;
  `frame_picture` = Z-Image (`FRAME_PROMPT`) once per subject -> `assets/frames/<md5>.png` (gitignored) shrunk to
  `FRAME_PX` 60x76 (area), offline / previews = a stock painting (`FRAME_FALLBACK`).
- **More full-screen things**: `show_topic` makes 2 of every 3 of its things cutaways (only every third stands beside
  her as a demo) - the Reel cut to the thing itself on most cuts.
- **Her cat** (`pipeline/pet.py`; Settings `pet {on, name, pattern plain|tabby|tuxedo|calico|siamese|socks, fur,
  patch, eyes, collar, size 0.6-1.6, chatty quiet|normal|lots}`; Settings -> 🏠 Sets, props & her room -> 🐱 Her cat
  with a live front view `petpreview` (`drawPet`: `POST /api/home/pet` = `cat_def` parts drawn as SVG)):
  `cat_def` = a sitting cat built from parts (no AI), `by: "pet"`, ~0.48 m x size. `add_to_episode(ep, cfg)` in
  run_episode after `home_bookends` (episode `"pet": false` / desktop = none): only shots whose set (carried on) is
  `home`; cast `pet_<name>` {thing, `pet`, scale 1.0}; `appear` on each stretch's first shot (other sets' Blender
  passes don't build it); her line naming it (name / my cat / kitty, not "catgirl") = a cutaway + `meow` (the next
  home shot brings it back), + `PICK_RX` (pick up / hold / cuddle / snuggle) = `hold` for that line (pointing etc.
  -> idle, close cameras -> waist) and `appear` (set down) on the next, + `PAT_RX` (pet / pat / scratch / good kitty)
  = `bounce` + meow; surprised / scared / angry lines = bounce, laugh / celebrate = spin (`MAX_REACTS` 3); `chatty`
  adds 0 / 1 / 2 cutaways of it on middle lines with nothing else. `resolve_cast` builds the def; `home.collect`
  never makes it a souvenir. Blender: `attach_to_hand(sink=)` holds the cat round its middle (COPY_LOCATION
  use_offset + a keyed local offset) at `PET_HELD` 0.8 of its size.
- Storyboards: the frame + "1477" plate reads in its cutaway, the cat sits beside her, gets its own shot, sits in
  her arms, and isn't in the park. Not done: the cat never blinks or moves its tail (it's one rigid thing).

## Cameras and fixes from 5 production videos (2026-12-07; `tests/test_cameras_1207.py`; dev storyboard
`zz_check_sauce_cams` (the sauce script, `twin` as puppygirl) in r_kitchen; NOT yet rendered in production)
The user: "the camera angles should be adjusted" on "Why does her sauce taste better than mine?" (brain rot, 42 shots
in 41 s, a new angle every 2 words: wide, shake, dramatic, close-up, side in 3 s).
- `direct_story.steady_cameras` (end of `direct`, not with a template camera, `cams`, vibe or montage): one camera a
  script line. The line's first beat keeps its camera but far / odd ones (`LINE_START_ONLY`: side, high, low, tiny,
  wide, back...) not on two lines in a row (and never line 1 from the cycle); later beats keep the same camera until
  `HOLD_WORDS` 4 words have passed (static - an unseen cut), then punch in / out among `PUNCH` medium / closeup /
  dramatic; no orbit / pull_out restarting mid-line; `ROOMY` gestures stay medium. `_special_cam` shots keep theirs
  (brackets, cutaways, shows, events, walks, two-shots, hugs, seats, wink / blush / eye-roll, selfie / pov / fisheye).
- The visual plan gives line 1 (the hook) no camera or action (`visual_plan.apply` `hook`): "high, point" opened a
  video from the ceiling and skipped the close-up push-in.
- The "wall slab": the dollhouse RIGHT wall was 9 m tall, plain, a darker shade - over the back wall's 5 m top it read
  as a bare block in every shot looking that way. `blender_sets.dollhouse_walls(side=, trim=)`: 5 m, the left wall's
  shade, a trim strip. Indoor cameras also stay `SIDE_PAD` 1.6 m in from the side walls (`ROOM_HW`, logged "[cam] too
  near a side wall"); the back / left walls are tagged `room_wall` and join the map-wall check (`MAP_BVH`).
- A co-star's camera counts Lavender "in the way" when she's nearer the lens and within ~0.36 rad of the sight line
  (was 0.55 m off the line: her back filled half of puppygirl's medium shots); it swings up to 1.7 rad round.
- Bugs: "watch" was Kenney's 15 m `tower-watch` (`imported.BIG_NOUNS`: a model named with a building / vehicle word
  the thing lacks is that big thing); the POV card text "you are curious" became a Made 3D model (`visual_plan.OVERLAYS`
  + pov, header, battery, popup, caption...); a speaking regular brought on by the plan was a demo thing, 0.9 m tall
  far back (`place_objects` skips anyone who speaks; `blender_cast` never demo-sizes a person def or an actor).
- Not fixed (writer): the business man narrating facts, "The next line is always the one where..." repeated, a
  franchise ("Big Bang Theory set") cutaway.

## Reel-factory ideas: one game, cold read, pace, sound cues (2026-12-08, from a reel-making guide the user sent -
"Parts 1-3" of the plan; `tests/test_reel_factory.py`; writer run live on the local model in dev; NOT yet rendered)
- **Writer** (`llm_writer`): `plan_script(game=)` adds `game_rule(n)`: the game in one sentence, the story as so / but
  sentences, the ending written FIRST, and an over-the-top middle in `middle_beats(n)` (40-60 %; plant it earlier,
  bring it back pushed too far, she answers in ~3 words). The JSON asks `game` and `ending` BEFORE `beats` and
  `story` / `middle` after (the local model drops `beats` when it comes late); `_plain` flattens lists / objects.
  `loop_rule(n, game)`. The drafts get "THE GAME / The story / The ending / The over-the-top middle". Off for
  `templates.LIST_KINDS` (`wants_game`; `/api/ai/script` passes it). The example uses placeholders (the whale lesson).
- `llm_lines.SPEECH_RULE` in `writer_system` (contractions, react first, questions as statements, no names /
  explaining, punch word last, specific beats general). `STIFF` / `stiff_lines` (textbook phrases, > 16 words):
  -0.6 each in `score_script`.
- **Cold read** (`cold_read`, steps only, before `review_script`): a fresh call with only the title + what's said ->
  retell, joke, lost / stiff / off line numbers, surprise. `cold_notes` (+ code-found stiff lines) -> review_script
  `notes=` and `game=` (it also fixes stiff lines and lines that aren't a step of the game; still at most 5 fixes).
  Live: 18 s (local) for a 7-line script incl. plan + cold read.
- **Pace** (`review.pace` / `pace_issues`, kind "pace", level info, `res["pace"]` in `_check.json`): first word
  (`FIRST_WORD` 0.5), gaps between lines (`LINE_GAP` 0.4), talk share (0.5), median words a second (< 2 = slow),
  cuts vs `real_cuts` (camera / set / speaker / cutaway / move change - one camera over a line's beats isn't a cut),
  `quiet` stretches > 5 s without a real cut, sound, cast event or reaction (up to the last word), pictures held
  > 4 s (the closing one only past 2x + outro). Default `audio.tail_pad` 0.25 (was 0.6 = ~0.75 s gaps, a pause note on
  every video; `load_settings` moves a saved 0.6 to 0.25 unless the file has `audio.pause_v` 2) = ~0.4 s gaps; Videos cards don't count pace notes ("✓ checked · ⏱ pace").
- **Sound cues** (`run_episode.cue_events`, appended by `sfx_events`; `speech_spans(ep, timing)` = one span per
  script line, beats joined): `cue_open` at 0.02 s when the first word is >= 0.4 s in, `riser` (`RISER_S` 1 s) ending
  at the `turn_line` (`TURN_RX` in the first 4 words, from 35 % on, never the last line), `cue_boom` after the last
  line that isn't the keyword line (`igreply.keyword_shots`), `whoosh` 0.3 s before a set change (`MAX_PLACE_CUES`
  3); never within `CUE_GAP` 0.35 s of another sound. Settings `sfx.cues {hook, place, turn, punch}` (Sound & timing
  -> Story sound cues), episode `cues: false`. New built-in slots in `sfx.SLOTS` (no trigger words); `run_episode`
  synthesises any missing built-in at the start of a render (it only checked boom.wav).

## Her back to the camera after a chair (2026-12-08, production "What if your coming out was a homemade meal?"; dev storyboard `zz_check_chair`; NOT yet re-rendered)
- A `sit on chair` shot in her room put her on the desk chair (rot pi, facing the wall): the dramatic camera stood in her hair / the wall, and her yaw stayed the chair's for the REST of the video (`build_track` kept `yaw = y1`) - every camera after shot 4 saw her back. Now a one-shot turn (`_yaw`: seat, lie-down, hug) ends with its shot (`yaw_start`), `fix_faces` snaps the next shot's start to the new facing at the cut (`snap`), and a sit picks a seat facing the room (`seat_place(facing=True)`: cos(rot) >= `SEAT_AWAY` 0.35) - the asked kind, then any seat word - before a turned-away one, on which she then sits facing the room.

## Gradient sky + lamps at night (2026-12-08, from a low-poly lighting tutorial Reel the user sent - "Do 1 and 2";
`tests/test_night_lights.py`; dev storyboard `zz_check_night_lights` (park day -> sunset -> night, living room at
night); NOT yet rendered in production)
- **Sky**: `blender_build.setup_world(top=)` - the camera's sky is a gradient (view direction's height 0 -> `SKY_SPAN`
  0.55) from the fog colour at the horizon (far things still melt into it) up to `top` (None = the fog x `SKY_TOP_DIM`
  0.72). `WORLD_NODES` = (ambient, horizon socket, top socket). A shot's `light` keys both: `LIGHT_KEYS` horizon +
  `SKY_TOP` (day / sunset deep blue-violet / night / dawn; mood lights stay flat). Night / sunset recipes pass a deep
  top (`blender_sets`). The fog follows: `add_fog` keeps every fog colour socket in `FOG_COLOURS` and a light
  change keys them all to its horizon colour (the day's pale fog under a night sky was a bright band).
- **Lamps at night** (`blender_lights.night_lamps`, after `place_rig`): `lamp_levels` = night 1, sunset 0.45, dawn
  0.3 per shot (the light in force, else the recipe's), `lamp_spots` = glowing (emission-only material) meshes named
  with `LAMP_WORDS` (not `NOT_LAMPS`: moon, lighter, traffic...), merged within 0.8 m, the `MAX_LAMPS` 8 nearest her
  start -> a warm shadowless POINT light each, `LAMP_W` 60 W x level, keyed per shot. Logged "[build] lamps on at
  night: N". Built-in lit windows (night recipes only) are not lamps.

## Fixes from six production videos (2026-12-08, "All five"; `tests/test_camera_variety.py`; dev storyboards
`zz_check_lamps_frame` (library: waist / closeup / wide + a speaking imported person), `zz_check_night_lights`,
`zz_check_woods` (a copy of the woods video with stand-ins); NOT yet rendered in production)
- **Ceiling lamps** (`base_lamps_*`, the cafe's `lamp0-2` / `cord0-2`) hang 1.2 m behind her at 4-5 m: blender_build
  keys `hide_render` per shot - shown only on `LAMP_CAMS` (wide, tiny, high, top), never in cutaways (a black
  chandelier topped nearly every shot of a library video). Their night lights stay on.
- **Speaking imported models** get an `aim_chest` empty (0.72 of their height, `blender_cast`): the default waist
  shot aims at "chest" and fell back to the head - centred, half the frame empty sky above a construction worker.
- **Demo things vs co-stars**: `blender_cast._people` counts every co-star segment's start AND end in the span (only
  shot starts were counted: puppygirl walked into a 1.1 m basket and stood in it for the rest of a video).
- **Camera variety** (`direct_story.steady_cameras`): waist / closeup / medium / dramatic are all straight-on, so
  every `ANGLE_EVERY` 3 lines opens on `ANGLES` (wide, then low) and a line opening on the same framing as the line
  before takes the first other `LINE_CYCLE` one.
- **Captions**: the small styles' sizes raised to ~0.042-0.044 of the height (boxed 0.044, gradient 0.042, game
  0.044; were 0.038 / 0.032 / 0.03 - unreadable on a phone).
- **Indoor skies are flat** (`setup_world(flat=)`, `SKY_FLAT`; indoor recipes and the cafe): the gradient's deep top
  showed as a dark band over the walls in close shots looking up.
- **Holder models** (`imported._held_by`, `HOLDERS`; `tests/test_holder_models.py`): a model named with a holder /
  container word BEFORE the thing ("shelf small candles", "crate apples") is that holder unless the asked kind has
  the word - the Dungeon pack's candle shelf played a hand-held candle (a shelf of bottles across her chest in a
  ritual video's hook). "Gold Coin Stack" (holder after the thing) still plays a coin.

## Self-check, night windows, places taking turns, 12 new places (2026-12-08, the user: "2 and 5" + "generate some
new props and also sets"; `tests/test_places_1208.py`; previews checked on contact sheets; NOT yet rendered in production)
- **The check after every render** (`review.py`): `held_issues` (warn, kind "held") = Blender's "[cast] x: held - N m
  on its biggest side" over `HELD_BIG` 0.6 m (the wrong model: a candle shelf for a candle); `sameness_issues` (info,
  kind "sameness") = `SAME_RUN` 10+ `STRAIGHT` cameras in a row in one place without a cutaway; the picture model is
  also asked "more than half plain empty background?" (`EMPTY`; not for wide / tiny / high / top / silhouette) and a
  frame is only reported when the second, full-size look says so too (warn, kind "empty").
- **Night windows** (`blender_lights.night_windows`, after `night_lamps`): on night shots (level 1) each glowing
  window prop's biggest glowing part is swapped (`hide_render` per shot) for a dark-blue copy (`NIGHT_GLASS`) - a
  daylight window at night. Not for recipes built as night (`night`: their windows are already lit for it).
- **Places take turns** (`direct_places.match_set` `best_of`): of the fits within `CLOSE_FIT` 0.12 of the best, the one
  used least in the newest `RECENT_SETS` 30 episodes (`recent_sets()`, cached 60 s, [] under unittest unless
  `STUDIO_RECENT_TESTS`) wins - production's home / cafe / park / kitchen carried most videos.
- **31 stock props** in `pipeline/stock_more.py` (theatre, ruins, greenhouse, rooftop, gaming, airplane, fast food,
  apartment hallway, football, antique study): 487 in all. "gaming chair" moved from office_chair to gaming_chair; no
  bare "goal" / "net" / "door" words (a "goal" is usually not a thing).
- **12 ready places** (43 with her room) for places videos asked for (`missed_places`): r_study, r_backstage, r_ruins,
  r_greenhouse, r_lighthouse, r_rooftop (night, metal floor), r_laundromat, r_gaming_room, r_airplane, r_fast_food,
  r_hallway, r_football_pitch. Previews go through `vary` like videos (mirrored / next colour), so a preview's colours
  can differ from the recipe's.

## 1,000 stock props, 100 ready places (2026-12-08, the user: "a total of 100 prebuilt sets and 1,000 prebuilt props.
Build the props first... go through the sets to see if any of the new props can be used there"; `tests/test_places_1208.py`
`ThousandAndHundred`; every new prop and place checked on contact sheets; NOT yet rendered in production)
- **513 more stock props** in seven new files, each ending with `add_more` and listed in `stock_props._merge_more`:
  `stock_food.py` (107: fruit, veg, bakery, dishes, sweets, kitchen tools, bottles, drinks), `stock_house.py` (85:
  furniture, decor, bathroom, clothes, cleaning, pets, kids, plushies), `stock_work.py` (93: office, school, tech,
  art, shop, bank, salon, medical, police, post, court, newsroom, airport), `stock_street.py` (60: vehicles,
  buildings, street furniture, building site, rail, harbour), `stock_wild.py` (58: trees, flowers, rocks, caves,
  volcano, mountain, Japanese garden, garden tools, beach, winter, camping), `stock_play.py` (55: sports, fitness,
  games, music, cinema, fairground, party, holidays; `_ring` = an open hoop of boxes - a cylinder is always a filled
  disc, which drew hoops, wheels and the Ferris wheel as dark plates), `stock_myth.py` (55: magic, medieval, sci-fi,
  spooky, sea / pirates, candy, ancient Egypt, toy workshop). 1,000 in all, 1,789 preview pictures.
- Same-phrase clashes were settled by taking the phrase from one side (the more fitting prop keeps it: "ukulele" left
  guitar, "potion" left flask, "spyglass" left telescope, "sleigh" left sled, "maple tree" left oak_tree...). Two new
  props that duplicated older ones were dropped (theatre_seats, gift_pile exist). Hyphenated phrases never match.
- **57 more ready places** (100 with her room), `PLACES.update({...})` after the first 43: food (pizzeria, sushi bar,
  ice cream parlour, pub, restaurant kitchen), going out (nightclub, cinema, bowling alley, amusement park, circus),
  sport (gym, skate park), making (music studio, art studio, garage workshop), shops (toy shop, flower shop,
  boutique, bookshop, pet shop, salon), work and town (vet, police station, post office, bank, courtroom, news
  studio, school hallway, airport, control room), home (hotel room, attic, dining room, spa, ski lodge, toy
  workshop), magic / history (wizard's tower, dungeon, witch's cottage, pharaoh's tomb, crystal cave), outside
  (alien planet, graveyard, jungle, mountain top, forest clearing, flower meadow, zen garden, night market, building
  site, backyard, swimming pool, harbour, train platform, medieval village, tropical island, volcano). Lights are
  mixed (day / sunset / night), so the rig, contact shadows, code-made materials, night lamps and night windows of
  today all apply through `recipe()`. No basketball court (no hoop prop) - a skate park instead.
- **New props in the first places**: `ready_sets.EXTRA` adds 1-3 fitting new props to 30 of the first 43 (dishwasher in
  the kitchen, sarcophagus + amphora in the museum, trampoline in the playground, submarine under the sea...).
- Four wrong variant names found by a check of every place's things (armchair "purple", rug_round "red", planet
  "pink"): fixed. "Medieval Market" is called "Medieval Village" so "night market" finds the night market.
- **r_parade_ground** (101st, the user's yes): the one place videos still asked for (`missed_places`: "Grand / Muddy
  Parade Ground") - flagpoles, bleachers, a horse statue, cannons, a drum, a clock tower behind.

## Dreamcore places + suburbs (2026-12-08, from three dreamcore Reels the user sent - "Build all 10" + "3 more that
are just suburb styled"; `tests/test_places_1208.py` `DreamcoreAndSuburbs`; previews checked on contact sheets; NOT yet
rendered in production)
- 7 stock props in `pipeline/stock_dream.py` (1,007 in all): `house_two` (a two-storey house, white / pink / blue /
  yellow / mint; a bare "house" is still `house_small`), `monolith`, `stairs` (a flight with railings, going up away
  from the camera), `cloud_puff` ("cloud"), `tile_block` (a tiled cube with round holes - dark discs, no real holes),
  `round_door` (with a porthole), `city_skyline` (day / night with lit windows).
- 13 ready places (114 in all): dreamcore `r_endless_hills`, `r_concrete_overlook` (pillars + a far skyline; no
  overhang), `r_vending_hall`, `r_pink_suburb`, `r_tiled_stairwell`, `r_cloud_road` (pale snow-detail ground, cloud
  puffs round it; the car's door is shut), `r_pastel_poolrooms`, `r_night_poolrooms`, `r_white_stairwell` (fog 3-13 m),
  `r_porthole_corridor` (the 10 x 8 room, round doors on three walls - not a long corridor); suburbs `r_suburb_street`,
  `r_cul_de_sac` (sunset), `r_suburb_night`. Water floors = the built-in `water` sheet at (0, 0) with the palette's
  `water` colour (her feet stand in it). No rainbow light spots (no glowing floor patch prop).
- Place `fixed_colours=True` -> recipe `fixed_colours` -> `vary` mirrors but never recolours the stock things or turns
  the wall hue (the pink suburb's houses went blue, the mint stairs pink). Set on the 8 places whose colours are the
  point.

## Review of 20 auto-made videos (2026-12-08 evening, "Fix all"; `tests/test_review_fixes_1208.py`; dev storyboard
`zz_check_hold_bed` in r_hospital; NOT yet rendered in production)
- **Post everywhere**: a "🧪 Instagram as a trial reel" tick in the box, unticked by default (the user) ->
  `POST /api/schedule/postall {trial}` -> `schedule_web.post_all(trial=)` sets the new Instagram entry's spec `trial`
  (Settings' default no longer applies there). `copyText` (core.js): the Copy buttons fell over on the phone
  (plain http on the LAN has no `navigator.clipboard`) - a textarea + execCommand fallback.
- **Held things in front of her face** (pizza box, badge, pay stub): `secondary`'s talk gestures still moved the
  holding arm, and `think` (RIGHT_ARM_ANIMS) took the hand + thing to her chin. `holding_pose` now runs for
  `FACE_ANIMS` (think, facepalm, sneeze, blow_kiss) too and sets `gesture_side` L + `phone_arm` (the frame loop uses
  `setdefault` for the side).
- **Lying inside a bed**: seats / beds of made and stock props get their real height (`blender_build.seat_top`: the
  highest top under 1.1 m of the def's unrotated parts over its middle - a hospital bed is 0.77 m, she lay at 0.6 m,
  inside the mattress, out of sight); built-in props and models without parts keep `SEAT_H`.
- **A 3 m "tiny apartment"**: a demo thing's size floor 0.2 -> 0.03 (`blender_cast`), so a 15 m building model shown
  beside her really comes down to `DEMO_H`.
- **Repeated cutaways**: `llm_lines.limit_cutaways` (end of `generate_script`) keeps one cutaway subject on 2 lines
  at most ("[cutaway: tiny rubber duck]" was on 7).
- **ChickenCoop played a roast chicken**: `imported.match` splits camelCase model names ("ChickenCoop" = chicken coop)
  and coop / hutch / kennel / shed / hive / henhouse are `BIG_NOUNS`.
- **The Big Bang checked against the sitcom**: `factcheck.NOT_A_SUBJECT_PAGE` (moved from llm_writer, + sitcom /
  television / tv / game / talk / reality show) - `article` tries the next hit when a page is about a work.
- **Pace note on every video**: `review.aims(cfg)` - the first-word and line-gap aims are never stricter than the
  intro / lead / tail_pad settings allow (0.7 s intro = "first word at 0.8 s (aim 0.5 s)" on all 20).

## Videos page: Edit · Post · More, the editor's timeline, no inline logs (2026-12-08, the user: "fixing videos'
mistakes... almost like a video editor" (they chose timeline + the video playing), "make all the buttons simplified...
a pop up will show up with options on where to post", "always utilize pop ups", "terminal popups logs in the whole
project should be removed... only inside the processes menu"; `tests/test_post_all.py`; browser-checked in dev,
desktop + phone; never posted live)
- **Cards** (`drawVideos`): ✏️ Edit · 📤 Post (`data-post`) · More (`data-more`); every per-card handler is in
  `bindVideoActs(root)`, bound on the page and again inside the popups that now hold the buttons. The card's
  `.pz-box` is gone: `vidBox(video, title)` opens a platform's box (📸 / 📘 / ▶ / 🎵 / 📤 Postiz) in its own popup and
  closes it when the handler empties the box (Cancel). 🎞 Shots opens in a popup.
- **📤 Post popup** (replaces 🚀 Post everywhere): `GET /api/schedule/postall?all=1` = `post_all_plan(key, POST_TO)`
  (POST_ALL + tiktok; `_not_ready` knows TikTok), a tick per platform (TikTok starts unticked), "✏️ Caption & options"
  per platform, the trial tick, When; `POST /api/schedule/postall {platforms}` -> `post_all(platforms=)` (only those;
  none = POST_ALL as before). The keyword copy goes to the others by itself (`igreply.file_for`, since 2026-12-07).
- **▶ Timeline** (the editor's first tab when the video was rendered): `GET /api/episodes/<id>/timeline`
  (`videos_web.timeline`: video + sheet URLs, `tiles`, per rendered shot `{shot (the episode index; None for 🏠
  bookends), tile, start, end}` from timing.json + resolved.json, the check's non-pace issues, `stale`). Thumbnails
  are the shot sheet cut by CSS background-position; the video highlights the shot playing; a tap seeks + opens
  `openShotFix(i)` (shotRow + face, camera move, cutaway, the shot's events with 🗑, delete) - edits go through the
  shared `shotChange(el)` (finds its shot by `[data-i]`).
- `openModal`: Escape / Enter only act on the popup on top (a shot popup over the editor closed both).
- **The timeline became a video editor** (2026-12-13, the user: "more like a traditional video editor", phases 1 + 2 of
  the proposal; `tests/test_timeline.py`; browser-checked in dev, desktop + phone; playback itself not watched - the
  pane was hidden, so the page's timers didn't run): `web/js/vtimeline.js` `veTimeline(c)` (one per editor; `mount(m,
  box)` on each draw of the tab) = monitor (`.vt-video`, or `.vt-img` with the storyboard picture of the shot under the
  playhead) + inspector `.vt-insp` (videos.js `fixBody(i)` / `bindFix(root, i, after)` - the same fields as the phone's
  `openShotFix` popup) + toolbar + tracks Shots / Voice / Text (`hud`) / Cast (`events`) / Sound (`sfx`, else the
  render's auto one faded; ambience per scene run) on a seconds axis (`T.z` px a second) under one playhead. Each shot
  gets `_tl` = its row of the timeline data (`tag()`; `save` strips it): length = the render's, else `max(duration,
  lead + talk + 0.25)` with 0.38 s a word (dashed = estimated); `edited` / `trimmed` mark changed timing. Edits push
  JSON snapshots (`T.undo`, 60): drag a shot (mouse / pen; `touch-action: pan-x`, so touch uses the inspector's ←
  Earlier / Later →) - a shot left without its beat-group neighbours loses `beat_group` (`unpair`); drag `.vt-trim` =
  `s.duration` (never under the line's own length); ✂ split at the playhead (the line cut at the word by `word_t`, both
  halves share a `beat_group` = still one take; a silent shot splits its duration; events / sfx / cutaway / hud stay on
  the first); 🔗 merge with the next (same speaker; lines, events, hud joined); 🗑 delete; ↩ / Ctrl+Z; Space, S, Delete
  keys. The video plays in RENDER order, so after a reorder the playhead jumps; scrubbing seeks the shot's own render
  time. 👀 Storyboard / 🎞 Rough preview save, run `/api/preview` and reload the timeline from it.
  `timeline(p, src)`: `?src=preview` (or no render) = build/<name>__preview + the newer of `output/previews/<name>_rough.mp4`
  (video) and `<name>/storyboard.json` (`pics` per tile); rows add `lead`, `talk`, `word_t`, `sfx`; `rendered`; issues
  only for the render. `#ve-cost` under the editor (`showCost`): "Quick re-render" when `vtPicture(ep)` (the episode
  minus `VT_SKIP_TOP` / `VT_SKIP_SHOT` = run_episode `PICTURE_SKIP` / `SHOT_SKIP` - keep them in step) is unchanged
  since the editor opened and the render isn't stale, else "Full re-render". The editor opens on the timeline whenever
  the video has shots; `.modal.wide:has(.ve-body)` is 1240 px wide. Icon `✂` -> scissors added.
- **One screen, no tabs** (2026-12-13, the user: "make all the other tabs on the edit popup fit with the traditional
  video editor"): the tab row is gone - the editor is the timeline (`draw(m)` = `VT.refresh()` after the first mount).
  `VE_PANELS` = a column beside the player (`.vt-rail`, `T.panel`): ✏ Clip (the picked shot, `fixBody`), then
  `DRAW[key]()` = the old tabs' html in the inspector (scenes, look, text, brand, sound, cast = `drawThings`); their
  fields still work through `#ve-body`'s delegated listeners (the inspector is inside it; `inspect()` clears
  `bindFix`'s handlers on other panels; the root `.vt` has `data-open`, NOT `data-panel` - that is the panel
  buttons' attribute and `closest("[data-panel]")` would match everything). The Text / Cast / Sound / Shots track
  names and the ambience band open their panel. The Shots tab (the long list) is gone - ➕ Shot (toolbar, `add()`)
  inserts after the shot under the playhead; shotRow lost its ↑ ↓ ✕. Look = picture cards (`/static/looks/<slug>.jpg`,
  `data-act="look-card"`). The title is an input in the popup's header (`.ve-title`). Phone: `.vt-top` is `display:
  contents`, the rail is a row under the player, a non-clip panel sits under the tracks (`.vt[data-open="clip"]`
  hides it; a clip opens in `openShotFix`).
- **No inline logs**: `watchJob` draws one line (status · title · `jobLine(j)`) + **Details** (opens the job panel at
  that job, `stopPropagation` - a click outside closes the panel); the log `<pre>` under buttons is gone everywhere
  (49 callers). The job panel and the 🔎 Logs page are the only places with logs.

## The web app's look (2026-12-08, an "unslop" redesign the user ran on the whole app; browser-checked in dev, desktop
+ phone; the user chose: tone the Create page's magic down, replace ALL emoji, dark only)
- **Colours** (`web/style.css` `:root`): graphite surfaces `--deep / --bg / --panel / --panel2 / --raised`, hairlines
  `--line` (text at 8 %) / `--line-strong`, three text roles `--text / --text2 / --muted`, ONE accent `--accent`
  lavender (her colour; `--accent-ink` for text, `--on-accent` on it, `--accent-soft` for selections), `--accent2`
  amber = warnings only, `--good` / `--bad`. No hue gradients, glows or coloured shadows; the colour belongs to the
  videos, set pictures and models. `--ease` is the one easing curve.
- **Type**: Inter (UI), JetBrains Mono (numbers, times, logs: `.mono`, `.val`, `tabular-nums`), VT323 for page titles
  only (`main > h2:first-child`, `.assets-head h2`, `.s-head h2`, `.page-title`) - the studio's one signature. Fonts are
  in `web/fonts/` (OFL licences beside them, served from `/static/fonts/`, public for the login page; `.woff2` type
  in server.py) so the app works offline on the LAN. Weights 400 / 500 only; no uppercase tracked labels.
- **Icons**: the page code still writes emoji in its labels ("🎲 Make..."). `web/js/icons.js` (loaded before core.js)
  watches the DOM (MutationObserver) and swaps each emoji in a text node for a lucide line icon
  (`web/js/icons_data.js`: `EMOJI_ICON` emoji -> name, `ICON_SVG` the paths, ISC licence `icons.LICENSE`); unknown
  emoji are dropped, `<option>` text / title / placeholder / aria-label only lose them, arrows (→ ← ↳...) stay as
  text, colour dots (🟢🟡🔴) become dots in the semantic colour. A new emoji = an entry in both maps (paths from
  lucide.dev). Gotcha found on the way: writing an attribute that didn't change woke the observer forever (a tooltip
  with "→" froze the page) - `_iconAttrs` only writes on a real change. Server-side emoji (job titles, log lines) are
  swapped too when shown.
- **Create page**: a "Create" title, one line saying what the studio does, Brain rot mode on the right, four quiet
  cards (Random first, with an accent edge) each with a 12 x 12 pixel-art picture (`create.js` `PIXEL_ART` /
  `pixelIcon`) - the page's one bit of colour. `sparkle()` does nothing now (callers kept), `mwMagic` = a small ring
  + its text for 0.6 s; no card dealing with rotation, no shimmer / pulse / bob, no 3D button shadows.
- **Motion**: only a slow pulse on things that are running (the queue dot, a running job in Logs, the 🌙 pill while
  making), a sliding bar for a job without a percentage, short fades / rises for dialogs and popup steps.

## Gestures settle, lines vary (2026-12-09, the user: "a lot of animations repeat and look a bit poor";
`tests/test_anim_variety.py`; dev motion check `zz_check_anims` (one 4 s shot per gesture); NOT yet rendered in production)
- **Gestures play, then settle** (`blender_build.settle(t, dur, fade)` x the envelope, `rest()` = `a_idle` under it and
  `calm` (talking hands) once settled): nod / shake_head 2-3 times, wave 3-4 swings then the arm comes down, clap 4-6,
  laugh a 1.1-1.8 s burst, celebrate 1.6-2.4 s, blow_kiss one (30 %: two), bow / sneeze once, angry stomps ~1-1.6 s
  then holds its fists. They ran their rhythm for the whole shot before (a 3 s shot = 12 nods). Timed on the
  `carry_on` clock, so a gesture over one line's beats plays once. Dance, shiver, scared, look_around keep going.
- **Per line, not per beat** (`vary(seg)` = 6 numbers seeded by the shot's `beat_group` + where the character
  stands; cached on the segment): the counts above, their size, `line_hands` = which hand talks (`gesture_side`; it
  used to swap at every beat's cut by shot parity), `gesture_scale` 0.75-1.2 and `gesture_ph` (the talk rhythm's
  phase in `secondary`) - also for cast people (`blender_cast`). Holding / selfie still override the side / size.
- `a_idle` runs on the video's clock (no jump at every cut), its phase from where the character stands.
- Blinks: `blinking(tg)` = uneven gaps 1.8-5.2 s, 20 % a double blink (was every 3.3 s / 7.9 s).
- Data animations (`animlib.sample(seed=)`, `_cycle`): looped ones vary every cycle after the first - length
  0.87-1.13x, about half after a pause of up to 0.3x, head / body / shake 0.85-1.15x; arm poses unchanged; the first
  cycle is the animation as made and checked. `_anim_player` passes a per-line seed.

## 10 lifelike gestures + polish of the old ones (2026-12-09, the user: "10 more life like animations... GIFs...
till we have about 50"; `tests/test_anim_variety.py`; dev renders `zz_check_new10`, `zz_check_pol`, `zz_check_old`, GIFs in
`output/anim_previews/`; NOT yet rendered in production)
- New code animations in `blender_build` (after the `keyed` / `arm` / `put` helpers: a few timed key poses on top of
  `rest()`, arm poses from `animlib.ARM` or tuples picked from renders at 540x960): `shrug`, `giggle`, `hands_on_hips`
  (held), `impatient` (held: arms crossed, foot tap), `scratch_head`, `phew`, `fist_pump`, `beckon`, `shy` (held, blush),
  `rub_hands` (held). In `catalog.ANIMS`, `ANIM_EXPR`, `RIGHT_ARM_ANIMS`; `direct_story.GESTURE_CUES` picks each from
  words (before the head shake: "I don't know" = shrug). Code anims win over a same-named file in assets/anims.
- Polish: `bend(e)` (elbow weight = sqrt) on the old hands-to-face / crossed gestures and in `put`, and
  `animlib.joint_u` in data animations and `keyed` - the elbow bends first and straightens last (blending all joints
  at once swung the arm out straight: a poke in sneeze / blow kiss, a T-pose in hug_you). `hug_open` pose moved
  forward. Data one-shot animations settle after `length` + 0.6 s unless `"hold": True` (hug, hug_you; passed through
  `validate`). `surprised` lowers its hands 40 % after the flinch.

## Hands out of her body (2026-12-10, the user: "her hands phase through her body... the next 10 should also not have that")
- `pipeline/clipcheck.py anim1 anim2...` (dev tool, needs Blender + her model): one 3 s shot per animation built with
  `_no_render`, then per sampled frame each hand / forearm vertex is tested against the nearest surface of the rest of
  her (BVH + normal; `part_of` sorts vertex groups; Body head-bone vertices = hair; the Face mesh = head) -> "clean" or
  "N cm deep (R hand into <bone>) in k/18 frames". Tolerances `DEPTH` 1.2 cm hands, `DEPTH_FORE` 3.5 cm (baggy sleeves),
  `DEPTH_CLOTH` 2.5 cm against the skirt / hips. Every new gesture must come out clean (a 1-2 frame touch while the arm
  passes is accepted), AND be looked at - clean poses often stop reading as the gesture (the hand above the head).
- Fixed with it (each picked from swept variants, measured + rendered): facepalm = palm on the forehead, elbow out
  (the forearm across the face was 6 cm in; `ARM hand_over_eyes` too); sneeze = into the arm with the head turned
  away, the arm leads (elbow-first swept the hand through her face); celebrate arms up and a little forward (through
  her ears); `arms_crossed` folded low (impatient); `hand_on_hip`, `hand_at_mouth`, `hand_to_forehead`,
  `behind_back` (shy), giggle, fist pump, rub hands, scratch head, bow (hands clear of the thighs), blow kiss.
  Left: 1-2 frame touches in giggle, phew, fist_pump, think, hug / hug_you, show_small, stretch.

## 10 more gestures (2026-12-10, the user: "next 10", toward ~50; `tests/test_anim_variety.py` MoreGestures; each
clipcheck-clean (beg: her own hands pressed together) and checked in renders at 540x960, GIFs `output/anim_previews/`)
- `blender_build`: `fan_self` (a hand fanning fast beside her face), `hand_on_heart`, `giddy` (fists under her chin,
  bouncing), `curtsy` (skirt held out, a foot behind, the dip), `cup_ear` (out to the side, then folded to the ear -
  and back the same way: straight down dropped the bent arm onto her chest), `hold_up` (both palms up: whoa),
  `heart_hands` (arms over her head), `ta_da` (a hand swept out, the other on her hip), `beg` (prayer hands, a
  pleading crouch), `check_watch` (the LEFT wrist up, head down to it). Catalog, ANIM_EXPR, RIGHT_ARM_ANIMS,
  `direct_story.GESTURE_CUES` (beg only on "pretty please" / "please please" / "I beg" - a bare "please" is everywhere),
  ROOMY (heart_hands, ta_da, curtsy, hold_up keep a medium camera).
- Learned on the rig: no finger bones (no fist, thumbs up, peace sign - a "flex" read as hands up and was dropped);
  with the upper arm forward, `rot` bends the forearm SIDEWAYS (rot ~0.4 brings it up in front); lowering prayer hands
  crosses the wrists into an "X". clipcheck now reports when the worst frame is (`at`, seconds into the shot).

## Built-in animations first + 10 more (2026-12-10, the user: "Prebuilt built in Animations take priority, Random
Generated on-demand animations only when nothing fits", like picking a 3D model; then "make 150 of them";
`tests/test_anim_variety.py` ThirdTen + BuiltinFirst)
- `catalog.BUILTIN_ANIMS` (the hand-built ones + animlib's built-in data ones), `ANIM_SYNONYMS` (other words per
  built-in), `builtin_for(word)` (stems: cheering/waving/clapping/startled; then the synonyms), `prefer_builtin(name)`.
  Order everywhere: a built-in by name or by another word > an animation made earlier > made on demand now. Director
  (`direct_lines`: an ANIMS word, `[do:x]`, unknown bracket words), `animgen.ensure` (never asks the AI when a built-in
  fits), `run_episode.resolve_animations` (older videos: a made one a built-in covers plays the built-in; one that's
  gone - trashed - becomes `want` and idle until remade, since Blender stops on an unknown animation; `listen` and
  multi-actions fall back to a built-in or idle).
- Assets -> Animations: ⭐ Built-in tab (default; `GET /api/anims/builtin`: name, description, other words, GIF) and
  🤖 Made on demand (the old list + "🗑 Move all N to the trash" = `POST /api/anims/trash_made`, every non-built-in
  library animation -> `assets/anims/.trash`). Built-in GIFs show HER model, so they're per install, not in the repo:
  `animgen.make_builtin_gifs` (one Blender run, raw frames, 180x320, `animgen.py builtin-gifs [--redo]`,
  `POST /api/anims/builtin_gifs`) -> `assets/anims/builtin/<name>.gif` (gitignored with assets/anims); `NO_GIF` = moves,
  air-only and partner gestures. `/animimg/builtin/<name>.gif`.
- 10 more (each clipcheck-clean or a one-frame passing touch, checked in renders): `wave_big`, `overwhelmed` (the only
  clean hands-on-head pose; hands arrive before the head bows, the head rises before they leave), `look_far` (scans by
  turning her chest one way only - the other way / the head alone put the hand in her brow; up and down by the side),
  `sigh`, `groove`, `neck_rub`, `jazz_hands`, `bored`, `air_guitar`, `swoon`. GESTURE_CUES, ROOMY, ANIM_EXPR.
  `ANIM_WORDS` "shrugging" -> shrug, "giggling" -> giggle now that those are built in.
- Shell gotcha: Python heredocs sent through the Bash tool lose a level of backslashes (a regex's backslash-b became a backspace byte, and a backslash-backtick broke a string) - write patches containing regexes or backslashes to a file with the Write tool and run that (a scratch fixbs.py repaired direct_story.py once).

## Fourth 10 gestures (2026-12-10, toward the user's 150; ideas from production's made-on-demand list;
`tests/test_anim_variety.py` FourthTen)
- `salute` (up and down by the side), `yawn` (in and out by the giggle pose, head back; face `yawn` = eyes shut, mouth
  open), `peek`, `duck_down` (hands up, then the crouch; out of it the hands go up and WIDE while the head is still
  bowed - every other way out swept a forearm through her head), `dodge`, `kick` (a knee-up kick, raw legs), `shoo`
  (the back of the hand flicks out twice), `push` (held), `reach_up` (arm high, on her toes, straining), `tantrum`
  (fists stiff down, stomping, head shaking). GESTURE_CUES (kick not "kicked off", push not "push notifications"),
  ROOMY, ANIM_EXPR, ANIM_SYNONYMS.
- Dropped: a knock - from the front camera the rap goes toward the lens and it reads as a raised hand.
- clipcheck gotcha: the FIRST shot of a run starts from the T-pose springs and reports a deep clip that isn't there -
  put `idle` first (`clipcheck.py idle <anims>`). The scratch `tunekeys.py` sweeps whole key sequences (entry / exit
  routes) the same way `tune.py` sweeps held poses.

## Fifth 10 gestures (2026-12-10, `tests/test_anim_variety.py` FifthTen)
- `nom` (three bites by the giggle pose), `stir`, `march` (knees high, the OPPOSITE arm forward - same-side swung the
  forearm into the thigh), `knee_slap` (bent over laughing, the slap from up high - a small bend doesn't show from the
  front), `boxing` (clean guard + jabs with a shoulder turn), `swim` (breaststroke: the wide sweep is what reads),
  `flap`, `zombie` (arms at chest height with the chest twisted - straight at the lens they shortened to two hands
  beside her face), `airplane` (wings + whole-body `roll` banking, a foot back), `shake_fist` (up by the side).
- Dropped after renders: cat paws (open hands - no finger bones - read as "hi"), brushing a shoulder (read as
  thinking). Rule of thumb: a gesture must read in silhouette from the front; motion toward the lens doesn't show.

## Arms through her head: duck fixed, clipcheck sees hair (2026-12-10, the user: "one of the animations her arm
went through her head")
- `duck_down`'s way out crossed her forearms in an X over her face (lifting the hands off the top of a bowed head
  drags them through it, whatever the route). Now: stand up with the head still bowed, raise the head with the hands
  on it, then the hands out and down (overwhelmed's way out).
- clipcheck missed it twice over: her hair is a shell with no inside (head-bone vertices on Body = "hair", neither a
  tester nor an obstacle) and it sampled every second frame at 12 fps. Now `STEP` 1 and a head volume: an ellipsoid
  fitted to the hair + face near her face, shrunk to `HEAD_SHELL` 0.85, a hand / forearm `HEAD_DEPTH` 2 cm inside =
  "into her head / hair". It also flags hands resting on her hair or held just in front of her face (overwhelmed,
  scratch head, nom), so head flags are checked by eye on rendered frames. Check each gesture after `idle`
  (`clipcheck.py idle a idle b ...`): back to back, a gesture springs out of the previous gesture's pose.

## Sixth 10 gestures (2026-12-10, `tests/test_anim_variety.py` SixthTen)
- `disco`, `robot` (snaps of 0.1 s between held right angles), `yoga_tree` (praying hands + the knee bent out:
  `knees_in` -0.7), `doze` (head droops, jerks awake; face `sleepy`), `air_drums`, `dj` (cup ear's way up),
  `golf` (the swing stays below her shoulders - a raised forearm crossed her face), `hula`, `rock_baby`, `sob`
  (hand_over_eyes both, by the sides; "sob/weep/bawl" moved from sad's other words - "cry" is still sad).
- Dropped: conduct (two raised hands read as "hands up"). Strips for checking are now 4 frames a second: the duck's
  X over her face fell between the old 2.4 a second.

## Seventh 10 gestures (2026-12-10, `tests/test_anim_variety.py` SeventhTen)
- `lasso` (high and out like reach up, circling by arm / raise - turning the forearm and going straight overhead hit
  her ears; it stops twirling before coming down by the side), `jump_rope`, `wipe` (wax on), `rawr`, `kayak` (each hand
  stays on its side of the paddle; the high hand at chest height - at her face it read as eating), `climb` (between
  reaches BOTH arms swing out wide - passing in front, the falling forearm hit her head), `surf`, `tug`, `brush_teeth`
  (in and out like nom, scrubbing by raise), `texting` (hands meet at her chest - more turned in, they crossed in an X).
- Dropped: mime wall (two palms up read as "hands up"; rawr took its place).

## Eighth 10 gestures (2026-12-10, `tests/test_anim_variety.py` EighthTen)
- `surrender` (hands up by her head, up by the side), `side_stretch` (arm over, hand on hip, `roll` the other way,
  then the other side), `squat` (arms out front, 2-3 reps), `penguin` (arms stiff, hands flicked out, rocking by
  `roll`), `sweep` (both hands LOW to one side - a bent left arm brought the hand to her chin and read as thinking),
  `cast_spell` (hands swirl at her chest, then one arm flung out), `pat_belly` (hands low on her tummy - higher they
  sat on her chest), `jumping_jacks` (arms to a V above the shoulders, never over her head; knees out by `knees_in`:
  there is no leg-spread channel), `dizzy`, `karate_chop`. Cue words kept narrow: no bare "spell" / "wizard" /
  "workout". Hands touching each other (not her body) in cast_spell's swirl are accepted.

## The last 34 gestures (2026-12-10, the user: "34 more animations" - 160 built-ins; `tests/test_anim_variety.py`
LastThirtyFour; each clipcheck-clean or a hand-to-hand / one-frame touch, and checked in renders at 540x960)
- hammer, throw, bow_arrow, fishing, sprinkler, drive, ride_horse, arm_circles, bunny_hop, peekaboo, high_five, huff,
  point_self, shimmy, lift_weights, shoot_hoop, air_violin, dab, headbang, gorilla, stinky, jog, hula_hoop, shush,
  tightrope, ballet, macarena, dig, itchy, air_piano, raise_roof, superhero, pom_poms, tennis. Cues in
  `GESTURE_CUES` (air_violin first: "world's smallest" was show_small; count_off moved to the top: "First, you dig." is
  a count; `hula` skips "hula hoop", `peek` skips "peekaboo"); old synonyms (sulk, pirouette, rock_out, balance, hop)
  keep their old gestures.
- Dropped after renders (they didn't read from the front): toe touch (bending toward the lens = a nod), juggle (= "stop"
  hands), self-hug / holler / binoculars / drink (any pose with both hands at her chest or face reads as crossed arms
  or sinks in), and "who, me?" with both hands on her chest (crossed arms again: one hand + an open palm now).
- Hands at her mouth (stinky, shush, like nom / brush_teeth) always get head flags from clipcheck - checked by eye on
  close-ups: in and out by `(-1.3, 0.3, -0.7, 1.8)`, the head keeping its pose until the hand is away.

## Review of the feature tests + the day's auto-made videos (2026-12-10; `tests/test_review_fixes_1210.py`; the
director re-run in dev on the tests' scripts; NOT yet re-rendered)
- Cameras: a shot only keeps its camera for an event that brings something ON (`direct_story._arrives` - a "vanish"
  kept the cycle's `high` / pull-out on two lines running: she was a speck), and an arrival's far camera follows the
  "not two far lines in a row" rule (-> medium); `macro` (her eyes) is one beat, the line's later beats are closeup.
- "Bye!" keeps its wave (`autodirect.GREETING`: the happy-line rotation and the last-line nod replaced it).
- `parse_directions`: "[cutaway: a, cutaway: b]" (the writer lists the line before's and this one's) keeps the one the
  line names, else the last - the other became a `want` ("gav", "trophy") and all 6 cutaways of a Top 5 were lost.
- `llm_lines.fix_label`: "Pip: Lavender: That's real" - the second name was read aloud (not after a list label).
- `visual_plan.thing_name`: accents off ("résumés" was "r_sum_s"), "taller than ..." / "side by side" out, "with
  catgirl" out; `VAGUE` row / collection / kind / type (a Made 3D "pilots row" played "a whole row" in 2 videos).
  `resolve_cutaways` names its cast entry with `thing_name` and skips vague subjects ("a tiny thing").
- `package_of` stops at punctuation / with / and ("a bag of sugar, with a very serious label" was "SUGAR WITH").
- `NOT_SMOKING`: "the pack gets lighter per watt" lit a cigarette in a battery video.
- A regular (actor) brought on as "+dragon appear object" isn't a demo thing (`resolve_cast` drops `demo` and the
  close spot): the user's 3 m Silly Dragon stood on her, with co-star Pip inside it, for 40 shots.
- Your characters named in a script ("[+rosie enter] Rosie: ..." - puppygirl's profile name) become co-stars
  (`autodirect.characters_named`, in `/api/autodirect`, which drops them from the cast and returns `co_stars`; Custom
  Video, the random flow and batch keep them) - "rosie" was a thing to design.
- Second round (the user: "do all of those"): cloud AI was on since 19:47 only (7 of 9 writing calls went there);
  `openrouter_payload` sends `reasoning: {enabled: false}` (like Ollama's think false - an empty "length" answer
  marked the model down and sent 5 minutes of writing to local AI); `llm_writer.drop_repeats` (60 % of a line's words
  in an earlier line = gone; the last line may echo the first) replaces the exact-duplicate drop and runs on every
  script; the cat's chatty cutaways skip lines pointing at something (`pet.POINTS`: this / that / my / look...); a
  sit asks for its own kind even turned away (she sits facing the room) before another seat, and `sit` lasts its
  line (`LINE_LONG`); `FRAME_GAP` 0 (each year of a list framed, `MAX_FRAMES` 3) and a frame's subject comes from its
  line (`thing_name(picture_words)`, cut at is / was / could...); software names (git, vim, grep, linux, code...) are
  `propwords.NOT_THINGS`; the last-line nod never cuts a line-long action (sit, hug, pat) short. The spiky axolotl /
  platypus / mantis shrimp were Made 3D models (TRELLIS), not stand-ins: delete one to have it made again. Not done: writer nonsense from trending
  items (cloud AI should help).

## Focus, cold open, sillier (2026-12-10, the user: videos "feel a bit all over the place... a bit boring and not
engaging, we need to hook the audience more... a bit more silly"; they picked fixes 1-3; `tests/test_hook_and_focus.py`;
30 production scripts directed again offline (teaser on 17, deadpan on 12); dev storyboard `zz_check_teaser`; NOT yet
rendered in production)
- **Two extras a kind** (`templates.EXTRAS`, `extras(tid)`, `HUD_EXTRAS`; `pacing()` adds `extras`, a MOOD_KEY):
  extras = HUD kinds + emotes (automatic) / stickers (sound words) / things (show_topic) / frames (automatic framed
  pictures) / signs (automatic place signs). `direct(extras=)` skips the others (auto_header, place_signs auto,
  framed_pictures auto, show_topic, emotes) and strips other HUD kinds from every shot - the script's too;
  `generate_script(extras=)` (make_web passes `templates.extras(template)`) adds the others to the writer's "never
  write" list; `run_episode` shows sound words only when the episode's template has `stickers`. `extras=None` (no
  template: old callers, tests) = no gating.
- **Cold open** (`direct_story.teaser`, `direct(teaser=)`, on in `pacing` unless the template's direct says
  `teaser: False` - Desktop meme): the most absurd moment 35-90 % in, in the opening's place (a cutaway = 3, a
  `BIG_ACTS` reaction = 2, surprised / scared / angry +1, close camera +0.5; needs 2) copied to the front as a silent
  `TEASER_S` 1.1 s shot (`teaser`, `teaser_of` = its line for the render's cutaway check; the opening's set / light),
  then an `aside` line from `ASIDES` ("Okay. Let me explain.", by the title's md5), then the hook. Not with calm /
  vibe / stroll / couch / a template camera / phone / desktop. Render: `relocate_cutaways` skips teasers,
  `resolve_cutaways` reads `teaser_of`, the caption hook pop and `cold_open_at` skip the aside, no home bookend at the
  start, `review` doesn't flag the late first word.
- **Deadpan** (`direct_story.deadpan`, `direct(deadpan=)`, on in `pacing`): after her last line with "!" 40-80 % in,
  a silent `DEADPAN_S` 0.7 s neutral close-up (`deadpan`); no loud line = none.
- **Writer**: `game_rule` - beats climb normal -> weird -> completely unhinged; `llm_writer.bits_note(character)` =
  her running bits (`HER_BITS`: knocks things off tables, distracted mid-sentence, overreacts, deadpan "...nya.",
  grudge against Mondays; a profile's own `bits` list wins; only cat characters get the default) in the plan and
  draft prompts, one at most a video.
- Found on the way: a cutaway person whose name holds an animation word ("the lost robot" -> the robot dance) stood
  beside her from frame 1 - `resolve_cutaways` no longer takes the subject's own words as its action.

## Auto kind + home places (2026-12-10, fixes 4-5 of the "focus" plan; `tests/test_auto_kind.py`; browser-checked
in dev (Auto -> Top 5 from the title, Change -> Deep theory sticks); NOT yet run in production)
- Custom Video's kind step: a "✨ Auto" card (default, `W.autoKind`) with the 20 kinds under "Pick it myself"
  (`details`). Leaving the step with Auto calls `POST /api/ai/kind {title, co_stars}` -> `autopick.kind_for_title`
  (`KIND_RULES` regexes on the title, first match: top_five, myth_or_fact, pov, this_or_that, guess_what, then the
  co-star kinds (couch_date / duo_vibe by words, else conversation) only with a co-star, how_it_works, what_if,
  deep_theory, mini_story, quick_facts; none -> the AI picks 2 of `GENERAL_KINDS`, `learn.rank` orders them; AI down
  -> `pick_kind` least used lately). Again only when the title / co-star changed (`W.kindFor`). The script step
  shows "Kind of video: X (✨ picked - why) Change" (= back to step 1). Titles asked while on Auto get no kind starts.
  Not in the 🎲 random flow, batch or idle (they pick kinds themselves).
- `templates.HOMES` = 1-3 ready place ids per kind (quick_facts lab / classroom / museum, top_five museum / library,
  deep_theory home / study / attic, talk_show r_talk_show, conversation cafe / living room, walk_talk park / street...;
  what_if, mini_story, cosy_explainer and the rest have none). `direct_places.auto_set(template=)` returns the
  least used one lately (`recent_sets`) before the template's `place` text or the AI - every set-"auto" caller (the
  script route, autodirect, run_episode, batch - random items now pass `template=`).

## Review against a reference Reel (2026-12-11, the user: "Fix all 9" after the 5 newest production renders were
compared with a flowing low-poly Reel - the charger / bed-on-wheels one; tests updated + `test_anim_variety`
CameraPace, `test_hook_and_focus`, `test_caption_styles`, `test_reel_styles`; NOT yet rendered in production)
- **Settings once** (`settings.load_settings`, `review_v` < 1 in the saved file): caption style pixel -> `phrase`, no
  `look.line_flash`, `branding.end_seconds` <= 2. Saving Settings writes `review_v: 1` (DEFAULTS), so later picks stay.
  New defaults: `captions.style` "phrase", `look.line_flash` False.
- **Captions**: `CAPTION_STYLES["phrase"]` (white, sentence case, up to 5 words, 0.05 H at 0.28); every style's groups
  come from `run_episode.phrase_chunks` - a group ends where the line pauses (, . ! ? ; : dash) and a longer run is
  cut into even parts (no lonely last word).
- **Cameras** (`direct_story.steady_cameras`): `FAR` (wide, tiny, high, top) open a line for one beat, then it cuts in
  to her (a wide held 3 beats = a speck for 3 s); a pull-out at a line start goes static. The POV template camera
  locks only every other script line (`autodirect.direct`), the rest go through `steady_cameras` (40 s of one locked
  POV shot in the puppy-eyes video).
- **Cold open** (`teaser`): only a cutaway moment counts (a reaction teaser was her celebrating in confetti, far).
- **Effects** (`story_weather`): no automatic rain on sad lines or confetti on celebrate / dance - only the script's
  words bring weather / particles.
- **Props**: a Made 3D model only plays a name whose words cover all of its own (`imported.match`: "figurines cat dog
  melt" played a cat, "ink dot" a dot, "desktop screenshot" a yellow block); `visual_plan.TECH_SENSES` + terminal,
  desktop, icon, cursor, screenshot ("terminal window" was a medieval window), `NUMBERS` + multiple / several / many /
  few; `direct_story.labelled` writes only on papers, books and packages (a phone / suitcase / plane "PACKED" was a
  cardboard sign over her face) - else a plain held thing.
- **Writer** (`llm_writer.game_rule`, `SHOW_RULE`): the chain - a real problem, each fix you can see causes the next
  bigger one, the fixes pile up, a recap of them, a 2-5 word sign-off; `do` = she lives the problem (lies in bed, sits
  at the desk), standing and talking last.
- Not done: invented gadgets ("Wallpaper Whisperer 3000") are still whatever Made 3D draws.
- **Soft light** (the user: "rework the lighting like the example video"; Settings -> Look `look.soft_light`, default
  on, copied into the episode like dof / glide so the picture key changes; dev storyboard `zz_light_final` vs
  `zz_light_before`, her room / living room / park at 540x960): `blender_build` (before the render settings) gives the
  set's sun soft shadows (`SUN_ANGLE`), turns it to `SUN_SIDE` (right-front, picked from 4 rendered angles) and warms
  it (`SUN_WARM`; a video with light changes keeps its keyed colours), tones prepare_character's 0.55 emission down to
  `HER_GLOW` 0.25 (her, VRoid actors), dims / cools the ambient light (`AMBIENT_TINT`, its colour - the strength is
  keyed), hides the blob shadows (real ones now) and turns on AO where EEVEE has it. Off = the old flat look.
- **Classic + look pictures + random looks** (the user: "add the old style as a classic filter... previews showing
  each look... the generator can auto select a random filter"; `tests/test_looks.py`; browser-checked in dev, desktop +
  phone): `settings.LOOK_PRESETS["Classic"]` = N64 Haze + `soft_light: False`; every other preset gets `soft_light:
  True` (picking one after Classic turns it back on). `pipeline/look_previews.py` runs `assets/looks/soft.png` /
  `flat.png` (dev storyboard frames of her in the living room, 540x960) through each preset's picture chain (a copy of
  run_episode's final encode without captions / wipes / fades - keep both in step) -> `web/looks/<slug>.jpg` (in the
  repo; run it again after changing a preset). Settings -> Look's Presets panel = picture cards (Use + a 🎲 Random
  tick) -> settings `looks_random` (list of preset names). `server.remember_look`: a video's first render with no look
  of its own and a non-empty pool gets `look_preset` = one of them by chance; Custom Video's "My usual look" sets
  `look_usual` so it keeps Settings' look.

## Overnight writing fixes (2026-12-11, the user after 112 auto-made videos: titles don't make sense, Lavender talks
in the third person, dialogue doesn't make sense; "Fix 1-4"; `tests/test_overnight_writing.py`; one local writer run
in dev; NOT yet run in production. Cloud AI was tried by the user too - "wasn't any better")
- **An idea keeps its kind** (`randomvid.item`): idle's random items took a Reddit idea's topic but a random kind
  (44 of 112) - "Top 5 countries" became Fake lore "The Forbidden History of Country Borders". Now the idea's own
  template wins (not a co-star kind).
- **First person**: `llm_writer.third_person_lines` (her own, unlabelled lines with she / she's / herself / the
  catgirl) costs a draft 2 points each (`score_script`), is named in the review's notes, and `first_person` rewrites
  what's left after the review: she / the catgirl as a sentence's subject (line start, after . ! ?, or after so / then /
  but / because...) -> I + the verb without its -s (`IRREGULAR` is/has/does/goes, 's -> 'm), then her / herself ->
  my / myself. "Mom says she is fine" and co-stars' lines stay. The plan's "say" asks for I, never she.
- **The fix chain only for stories**: `templates.wants_game` = "chain" for `CHAIN_KINDS` (what_if, gadget_story,
  mini_story), True for the rest, False for list kinds; `game_rule(n, chain=)` adds `CHAIN` only then. SHOW_RULE lost
  its chain sentence. (The chain's "So naturally..." beats came out as narration: "So she invented the Grip-O-Matic".)
- **Placeholders**: `tidy_writer_lines` drops a line with a `<...>` placeholder; the chain's recap example has none
  now ("<fix 1> and <fix 2>, and now the edge is inside her head" was said in 5 videos).

- **"Who Wins in an Identity Tie?"** (production, `tests/test_identity_tie.py`): `[+meow enter] Meow: RAWR XD` -
  "meow" isn't a person word, so it was a thing, never a speaker, and she read "Meow: ..." aloud. `autodirect.direct`
  now treats anyone brought on with `+name` who also has `Name:` lines as a person who speaks (`talkers`, seeded in
  the cast) - at render a speaking person gets an actor. Its body came from an imported "wall": `crowd_def` took
  `match("meow")`, which hit a model in the assorted pack's folder called "meow" (folders are tags) - a group/person
  model must now have the noun in its NAME (or be a stand-in). A bare "pack" (the plan's "the whole pack" = stickers)
  was a crowd of 5 people: with no thing named and no people word (`PEOPLE_GROUPS`, `PERSON_NOUNS`) there's no crowd.
- **Hate slogans**: the same script had "The 'You will not replace us' masterpiece!" (the local model, identity topic).
  `llm_lines.HATE` / `is_hate` (replacement chants, 14 words / 1488, white power / genocide, heil / sieg heil, blood
  and soil...) - `tidy_writer_lines` drops such a line (every writer path). Hand-written scripts aren't checked.

## Things grow, big events, room round big things (2026-12-11, production "Why is he called a femboy?": "the shadow
has grown" and nothing grew, a 2.2 m dragon stood through Pip; the user: "a giant wave (tsunami) engulfed the city"
should happen - "All three"; `tests/test_big_events.py`; dev storyboard `zz_check_big` in r_suburb_street; NOT yet
rendered in production)
- **Spacing**: a director-chosen spot (`to` [x, y]) goes through `blender_cast.demo_spot` for every appear / enter /
  crash_in / fall, not only demo things (the user's regular dragon - an actor, so not a demo - took its spot 1.15 m
  from her unchecked). `room_for(r)` = PERSON_R + min(1, 0.4 r) clear of a character (`_clash`, `spot`, the beside-her
  offsets grow with it); `_people` samples co-stars along each walk (5 points), not only its ends.
- **Grow / shrink**: cast verbs `grow` / `shrink` (`catalog.CAST_VERBS`, `VERB_FORMS` grows / shrinks...). Director
  `direct_story.grow_shrink` (after `limit_meters`): `GROW_RX` / `SHRINK_RX` on a line ("grew up" no) with a cast
  member on stage named by a word of its name (else "it" with one on stage) -> event `{do, factor}` (x1.8, x3 for
  `GROW_BIG` fills the ... / giant; x0.5, x0.3 tiny), `MAX_GROWS` 3; a grow line goes wide + pull_out. Blender
  `growth` / `grow_mult`: things (`sc`, shadow too) and people (root scale) scale smoothly and stay that size.
- **Big events** (`direct_story.big_events`, after `steady_cameras`; shot `big`; `BIG_EVENTS` regexes, `NOT_YET`
  could / might / not before the word = none, "explosion of" / "flood of" no): wave, quake (move shake + dust), meteor,
  blast (move shake), blackout (light `blackout` to the line's end, the next line `lights_on`); `BIG_SFX` when the
  beat has no sound; `MAX_BIG` 3 of the `BUILT` ones; a cutaway / demo thing named like the event goes (a stand-in rock
  cutaway hid the meteor); wave -> wide, meteor / blast -> medium unless the script set the camera.
  `pipeline/blender_events.py` (after blender_puff): `spans` = the beat's start + lead to its line's end; wave = a
  curling 24 m mesh (`WAVE_PROFILE`) + white crest from `WAVE_FROM` 9 m behind her past the camera in `WAVE_S`, then a
  40 m water plane at `WATER_Z` 0.55 m to the line's end, `DRAIN_S`; blast = an unlit fireball + core (`BLAST_R`), a
  point-light flash, `CHUNKS` 10 flying debris cubes, at `BLAST_SPOT` beside / behind her; meteor = a glowing rock with
  a tail from the sky to that spot in `METEOR_S`, then a blast. `LIGHT_KEYS` `blackout` (sun 0) and `lights_on` (None
  = the set's own light again: `_own` in the light loop; `blender_lights.current_lights` maps it to None, so lamps /
  the place rig follow the set). The writer isn't told: the words do it.

## Fewer things, the right sense (2026-12-10, the user: "too many props and props that do not fit... the linux ones
said shell but spawned sea shells"; `tests/test_review_fixes_1210.py`; the day's tech scripts directed again offline)
- `visual_plan.wrong_sense(name, context)`: in computer talk (`TECH_RX`: linux, ubuntu, code, git, server, boot,
  cyber...) a thing named only with `TECH_SENSES` words (shell, loop, script, cover, text line, command, bug, tree,
  window...) isn't a prop - "sea shell" / "computer mouse" still are. Used by `is_junk` (title), `show_topic` (title +
  script), `limit_things` (cutaways) and `run_episode.resolve_cutaways` (title + the line).
- One budget: `show_topic` counts the things the script / plan already brings on (`MAX_TOPIC` 3 in all, was 6 on
  top of them); `limit_things` keeps `MAX_CUTAWAYS` 5 different cutaway subjects a video (the writer gave 8) and drops
  cast things `propwords.not_a_thing` names whatever their verb ("+git enter"); `is_junk` includes `not_a_thing`.

## Calmer cameras (2026-12-10, the user: "camera angles change too fast and things are out of frame";
`tests/test_anim_variety.py` CameraPace; measured on 7 production videos; dev storyboard `zz_check_walk_office`)
- The newest production videos changed camera every ~1.3 s, mostly INSIDE one spoken line (walk-and-talk / brain rot:
  0.3-1 s). `steady_cameras`: `HOLD_WORDS` 4 -> 8 and at most ONE re-framing inside a line (`reframed`). Re-run on
  those 7 videos' shots: changes roughly halved, average hold 0.9-2.1 s -> 2.3-3.4 s.
- `walk_and_talk`: the camera cycle advances per script line (was per beat), `STROLL_CAMS` lost `lead` (it filmed
  them from behind), and the stroll pauses from a cast person's arrival until they leave (`people` = the cast's
  persons, passed by `autodirect.direct`): guests don't stroll, so she walked back behind the guest every shot.
- A speaking cast GUEST was filmed from behind / against a wall on their own lines: they turned fully to her, so
  their front camera had her in its sight line and swung up to 1.7 rad round. Now guests turn `B.TALK_TURN` 0.65 of
  the way (`blender_cast`, like co-stars), a far camera (wide / tiny / high / top) only avoids her COVERING them
  (0.12 rad, not 0.36), and the speaker's camera follows their facing at the shot's END.
- Guests (2026-12-10, the user: "fix the guest walking... more animations like the main character"; dev storyboard
  `zz_check_guest_walk`): `blender_cast.first_word` - an enter / walk still going at their first word sets off
  earlier (from the previous segment's end), then hurries (`WALK_MAX` 4 m/s, a run past 2.4) so they stand
  `ARRIVE_EARLY` 0.25 s before speaking. `line_acts`: on their own lines a guest plays the shot's action and face
  (laugh, think, any gesture; `GUEST_SKIP` seat / partner / target ones), `carry_on` per line - they only moved on
  events before. `direct_story.gestures` now cues guests' and co-stars' lines too. `_clear_view(front=)`: swinging
  round a tree keeps the camera on the GUEST's front (it used the world's -y: a side shot of Mom ended at her back).

## Summary of the 2026-11-26 work (newest first; each has its own section or bullet further down)
- **Actors and people**: VRoid upload for actors (`POST /api/actors/<id>/model` → `assets/actors/rigs/`, no
  procedural tail on actor rigs); speaking people are always Actors - role match, else a generic actor in new colours
  (`side_character`), imported people only for non-speakers; generic actors grouped first on the Actors page;
  animated imported actors play their own clips (`play_clips`); imported people are turned to face the camera, lose
  their T-pose and get her flat cartoon light (`face_front`, `relax_tpose`, `brighten_person`); a speaking imported
  model is framed on its lines (`CAST_TRACKS` for things); `cast_kind` knows actor names and job words.
- **Cameras and placement**: the built-in park's trees block cameras by the frame's width (`PARK_TREES`); a crowded
  arrival stays within ~3.5 m of her (`_roomiest`); "I'm not mad" isn't angry (`NEGATION`).
- **Ideas round** (13 ideas): story weather, holding things, wink/blush/eye-roll close-ups, regulars' catchphrase /
  gag / history, Conversation template, her room + souvenirs, her reaction sounds, Variation, Remix + Compare,
  weekly plan, A/B covers, 📊 Stats, the big text server's time limit.
- **Making videos**: 🎬 Make a Batch on the Create page and Batch from Ideas (`batch.py`); 5 new templates (Top 5,
  Myth or fact, This or that, Guess what, Conversation); storyboard / rough previews; "who and what appears" cards;
  stronger hook opening (close-up push-in, hook word pop); cover pictures; the check after every render
  (`review.py`); recurring cast (regulars, Guests).
- **Fixes from production renders**: the look check judged HER instead of the prop (`_is_cutaway`, `CHECK_V` 2);
  weak cutaways are only dropped below 3/10; storyboard springs blew up at 2 fps; short cutaway beats merged;
  whales copied from the writer's example; invisible Quaternius people; "Raw Hot Dog" as a dog; savanna as a beach.
- **Status dot** in the top bar (`web/status_web.py`) and unit tests for the director, script cleanup, cutaways,
  ideas filter and every new module (73, `python -m unittest discover tests`).

## Features and fixes from the 2026-11-24 review

- **New features** (tested in renders):
  - Per-shot lighting: Light picker on every shot (Create page + video editor) and `[day]/[sunset]/[night]/[dawn]`
    (aliases dusk, evening, sunrise...: `catalog.LIGHTS` / `LIGHT_ALIASES`) in scripts. Fixed on the way: the
    lighting keys took the FIRST change's light from frame 1; now the set's own light holds until the first change.
  - The AI script writer gives co-stars lines (`generate_script(..., others=[{name, about, aliases}])`, the server
    passes `co_stars`). `_clean_lines(text, keep)` keeps `Name:` prefixes of co-stars and `+name` people, splits a
    script the model put on one line, and handles `**Name:**`. `settings.speaker_names(prof)` = id, name and a
    `Name: …` line in the about text (e.g. a profile whose about text says "Name: Ethan") -
    used for directing and to rewrite the AI's prefix to the profile name.
  - Videos page: 🎞 Shots shows the shot sheet.
  - Settings → Free up disk space (`web/storage_web.py`, `/api/storage`): render frames/scenes in `build/` (deleted
    for good), earlier versions (moved to `output/.trash`), every `.trash` folder (emptied for good, listed per
    folder). The voice cache is never cleaned (old videos would get new
    takes). Refused while any job is queued or running.
  - "Says it" on every shot when there's more than one possible speaker (her, co-stars, cast people) - Create page
    and video editor; with co-stars also "The others while this is said" (`listen`, non-moving anims) and
    "Everyone in the frame" (`both`).
  - Fixed while testing: co-stars stood at a fixed spot in the room (out of every shot once she walked off) - now
    beside where she is when they first speak (`_primary_pos_at`); `both` aimed between everyone at a fixed
    distance (an empty middle) - now a side-on two-shot pulled back to fit the span (28 mm).
- **Output language (2026-11-24, tested: `output/zz_test_lithuanian.mp4`)**: scripts/titles are written in
  English; the finished video is in `ep["language"]` or `settings.language` (`catalog.LANGUAGES`: en, lt). At render
  `run_episode.translate_episode` translates the spoken lines (a beat group as one sentence, its words shared out
  over the beats by English word count), the title and the end card (`translation_units`, `translations_for`:
  the episode's own `translations[lang]` first, then `build/translations.json`, then `llm.translate_lines`).
  English stays in `shot["line_src"]` (sound-effect trigger words). `voice_for()` → `language_voice()`: other
  languages use the language's Edge voice (female/male from the character's `gender`, else guessed from the
  English Edge voice name, `MALE_VOICE_WORDS`) - Chatterbox only speaks English (its multilingual model has no
  Lithuanian). Without Ollama a non-English render stops with a clear message. UI: Create → Look → Video
  language + 🌐 Check translation (`/api/translate`, editable, saved to `ep.translations`), video editor Text tab,
  Settings → Render & audio. The local model's Lithuanian needs checking (it wrote "Laukinis" for a plane).
  Add a language: one entry in `catalog.LANGUAGES` with its two Edge voices (`python -m edge_tts --list-voices`).

### Bugs fixed in that review (offline tests + browser checks)
- Props stacked on one spot: `setgen._place_zone` "center" always returned (0, 0.3), so a theme's 2-3 tables
  (cafe) landed on top of each other. It now tries a few spots round the middle and skips taken ones.
- Script lost on redraw: the Create page rebuilt the script box from the directed shots (beats without their
  `[directions]`, `+cast`, `@ scenes`, `Name:`), so directing again dropped them. The typed text is kept in
  `CS.scriptDraft`, and a directed episode stores the script it came from in `ep["script"]`.
- `Mom: …` lines: people brought in with `+name` in the same script are now speakers (`autodirect.direct`
  pre-scans the brackets), so they say their lines with their actor's voice.
- `autodirect.direct` returned a start mark from the LAST scene's set; it is now from the first set (`front`
  when the given one doesn't exist).
- Uploads with accents / non-Latin file names failed in the browser (headers must be ISO-8859-1): every upload
  sends `encodeURIComponent(name)` and the server `unquote`s `X-Filename`.
- Picking a look preset (Create page or video editor) did nothing on a rendered video: `remember_look` had saved
  a full `look`, which wins over the preset. Choosing a preset now drops the saved `look`.
- Videos page Rename/Delete toasted "✓" after a failure. Settings → Reset kept wiping the Postiz key, channels
  and the PIN (now kept). Several outdated UI texts (Audio page, port 8188, "only she speaks").
- Voice cache: a failed ffmpeg run could leave a broken wav in `build/tts_cache` (now written to `.part.wav`
  then renamed); the Windows fallback voice was cached under the Edge voice's key.
- `--no-render` without an earlier render crashed; with a different number of shots it silently mis-timed. Both
  now stop with a clear message.
- Sound generation moved the old sound to the trash before the new one was made (a failure left the slot empty).
- `llm.chat_json` returned lists/strings that callers used as dicts; `make_theme` crashed on odd counts;
  "Generated theme" failed the whole set when Ollama was off (now falls back to auto).
- A new set could silently overwrite another with the same id (name slug + seed % 10000): `make_set` now adds
  `_2`, `_3`... Deleting a set also moves its `.glb` and texture folder to `sets/.trash`.
- `comfy.colour_word` crashed on non-hex colours; ComfyUI jobs that finished without a picture waited 5 minutes.
- Earlier versions of a video now have their shot sheet (one stamp for the mp4 and the png copy).
- Optimisations: `setgen.load_all` caches parsed recipes by mtime (all_sets() runs many times per request);
  `comfy.status` is cached 30 s inside a process (the server's `/api/comfy/status` always asks fresh) and the Sets
  page no longer waits for it; job logs keep their file open while the job runs; old finished jobs are dropped
  from memory (50 kept); Postiz uploads stream the mp4 instead of loading it twice into memory; the map editor
  scans the prop library once; settings and character files are written atomically (`settings.write_json`).
- `web/server.py` `StudioServer` asks Windows for the port exclusively (current Python already refuses a second
  bind - this keeps it that way). PIN checks use `hmac.compare_digest`.


## Test render review (2026-11-24, `episodes/zz_test_cafe_day.json`, dev copy)
A 22-shot cafe → park test render was checked frame by frame. Fixed and checked in re-renders
(`output/zz_test_cafe_day_v2.mp4` … `_v4.mp4`, `output/zz_test_mom_scene.mp4`, pose grid `output/zz_test_pose.mp4`):
- No `tools/voice-venv`: a `local` voice now falls back to the Edge voice with a warning (`_normalize_voice`)
  instead of stopping the render.
- `autodirect.direct`: the opening walk goes TOWARD the camera (`_opening_walk`: to a nearer mark, or in from a
  mark further back to the start, so the episode's `start` can change) - before, she walked away showing her back.
  Walks with no `to` pick the least-visited mark, never `door`/`far` (`_pick_dest`, `EXITS`) - before, every
  auto-walk went to the set's first mark (the cafe door), so she left mid-line. No auto-walk on beats of 1-2 words.
  A walk never keeps a closeup/macro/dramatic camera (`CLOSE_CAMS` → medium follow; the macro camera ended up in
  her hair). A new place opens on a wide shot. A mood-less beat keeps the previous beat's emotion in the same line.
- Sounds: trigger words match endings and stretched letters (`sfx.word_rx`: hissing, Hsssss, popping);
  `sfx.trigger()` = words only. The action's sound (`ACTION_SFX`) only on a line's first beat, and never the same
  sound twice in a row in one line (`"sfx": ""` written so the render doesn't add it back).
- Cast people: an actor with the default voice gets one from their name/looks (`actors.role_voice`: mom → a
  female Edge voice, grandma → elderly, little girl → child; a voice set on the actor wins) - mom used to speak
  with the male `ACTOR_VOICE`. The studio body's head is about twice hers: `CAST_TRACKS` carry `cam_scale` = their
  height and `head_dist` 1.6, so head shots (closeup/dramatic/macro) pull back - mom's close-up filled the frame.
  `autodirect.direct` moves a speaker's arrival (enter/walk_to/run_to/crash_in) to the shot BEFORE their line (and
  makes that shot medium if it was a close one) - mom said her line walking in, filmed from behind because she
  stood in the way. Arrival shots (`blender_cast.FOCUS`) pull back until both fit the frame (an angle test
  per person) - the old fixed push-back left the arrival outside it.
- Gestures at the viewer (`SHOW_ANIMS`: wave, blow_kiss, clap, celebrate, point) get a front medium shot when the
  camera came from the cycle (closeups cut the hand off; the side camera showed the wave in profile).
- `a_facepalm`: upper arm well forward and twisted in (`rotR` -1.6), elbow folded, head down (`nod` > 0 = down) -
  the old arm-out-to-the-side pose read as a salute. Picked from rendered variants; use the same approach (a few
  temporary `ANIMS` entries in one closeup episode, removed afterwards) for other poses.
- "turn on / press / push the / button / grab / pick up" lines → `point` (`ACTION_WORDS`).
- Cutaways: a `fly_by` subject makes a short pass (±2.2 m, 1.7 m up) and the camera follows it from ~3 m (was a
  14 m pass filmed from 6 m: a speck); a cutaway thing with a drawn sprite shows the sprite even when it has parts.
- An episode-level `voice` is the main character's only: co-stars and cast people keep theirs (`speaker_voice`).
- Animals (`propgen.animal_family` by the prop's NAME - "cat bed"/"bird feeder" are not animals, `THING_WORDS`):
  built from a body template (`animal_parts`: bird / beast (four legs) / fish - head, eyes, beak or snout, ears,
  legs, wings/fins, tail), coloured from colour words in the looks, else `ANIMAL_COLORS`, else the AI design's main
  colour; sized by `real_size`; `"animal": fam` and `complex: true` (a ComfyUI sprite still wins when one can be
  drawn). Library animals without `"animal"` are rebuilt once when next used (old file → `assets/props/.trash/
  <kind>-blocks-<stamp>.json`); Assets edits (looks/height/on) are kept. The AI's own animals were a few blocks.
- `point` aims: shot `"at"` (mark name or [x, y]). Director: `[point counter]` (point is the exception to "action
  + mark = walk there"), else a non-plain mark named anywhere in the script line, else - for handling words
  (`HANDLING`: turn on, press...) - the thing she stands at. Blender `point_target()`: hand-built sets'
  `BUILTIN_THINGS` (the machine is behind its mark), a generated set's nearest prop of that kind, else the mark.
  `a_point`: body turns a third of the way (≤ 0.95 rad), the arm on that side covers the rest (behind her: back
  and up over the shoulder). From the front camera a target straight behind her still reads as "off to the side".
- Arrivals (enter/appear, not cutaways) get a camera that can frame both (`ARRIVAL_CAMS`), also when the director
  moves a speaker's entrance - a side shot lost the dog.
Checking poses: renders at `"render_res": [540, 960]` - at the default 216×384 the facing was misread twice.

## Second test round (2026-11-25, "What if cats ran the post office?", made through the dev API like the Create page)
`output/zz_test_post_office.mp4` (before) / `_v2.mp4` (after). Fixed:
- **Imported models first, with stand-ins** (`imported.match`): the name's LAST word is the thing itself; a model
  named after it, or a stand-in from `NEAREST` (van → ambulance/SUV/bus, truck → ambulance/bus, police → Cop,
  dog → Pug, goldfish → fish, dinosaur → Trex...), wins over a model that only shares the other words ("ice cream
  truck" was the IceCream Cone). Synonym hits score less than real ones; `stand_in: true` is logged. Never one
  animal species for another. The dev copy has the user's packs copied from production for testing.
- **Vehicle templates** (`propgen.vehicle_family/vehicle_parts/make_vehicle`, when no imported model fits): car /
  van / truck / bus, coloured from colour words, `VEHICLE_COLORS` (mail = blue, taxi = yellow...) or the AI design;
  real lengths (`VEHICLE_SIZE`), "toy/mini" ones tiny. Built nose-first along -y (moving things turn -y to their
  travel direction). `template_for()`/`apply_template()` cover animals + vehicles; old library ones are rebuilt once.
  The AI's van was four overlapping tilted 4 m slabs.
- Big arrivals (radius ≥ 1.2 m) never land straight behind her unless nothing else fits (`blender_cast.spot`): the
  van filled the background of every later shot.
- Director: happy lines without greeting words rotate `HAPPY_ANIMS` (nod, laugh, clap, idle, celebrate) instead of
  waving (4 waves in 25 s); a walk away from the camera gets `side` + `follow` (her back for a whole line);
  `+mail van crash_in` = one cast member `mail_van` (`_known_word`, also in the speaker pre-scan: "Old lady: ...");
  the AI's own words map onto the vocabulary (`MOOD_WORDS` excited → happy..., `ANIM_WORDS` floating → float_up,
  only when no real action is named).
- Blender: a still camera on a walk frames from the end nearest the camera (walking toward it she ended up almost
  in the lens). `a_sneeze` = forearm across the mouth then the head drops into it; `a_blow_kiss` = hand at the lips
  then thrown forward (both read as waves/points before; same forward + twisted-in arm as the facepalm).
- Sounds: everyday trigger words removed (boing had "what"/"wait", ding "got", tada "did/finally/win", coin
  "point", stomp "fall", fail "wrong/sad/nobody", sparkle "wow", whoosh "fast/fly").
- Title: its own dark outline (`captions.title_outline`, default 1) - over a pale sky it was hard to read.
- Prompts: `place_for_title` starts IN a place the title names (post office → not "busy city street corner");
  `generate_script` asks for family-friendly lines (no swearing) and one-word cast names (`+mail_van`).
- Music is a per-video choice (about half the user's videos have none) - `audio.default_music` left alone.

Round 2b (v2 → `_v3`/`_v4`, same script directed again):
- Weather never comes from an indoor set's defaults: `llm.make_coherent` drops snow/rain/droplets/leaves/petals
  for inside plans, `blender_fx.WEATHER` filters an indoor recipe's default at render (a shot may still ask).
- The AI cast step never casts the main characters (`add_cast_plan(..., skip=names)`, server passes the character's
  and co-stars' `speaker_names`; `run_episode.resolve_cast` also drops them from older episodes) - "catgirl" was a
  generic-human double in every shot. AI arrivals are skipped when the script brings that person in itself.
- `SCARED` no longer matches a bare "run" ("I run the place"): only run!/run away/run for it.
- People given things' verbs (crash_in/fall/fly_by) run in instead (`resolve_cast`).
- Close shots (closeup/dramatic/macro) put captions lower (MarginV 15% of height) - they covered her face.
- Cameras check for blockers (`_view_blocked`/`_clear_view`: floor props from OBST, cast tracks, `blender_cast.TAKEN`)
  at the shot's start/middle/end (along the path for `follow`) and swing round her to the nearest clear angle,
  preferring the camera's side of her.
- Imported models: real heights (`imported.TYPICAL_HEIGHT` by name, else `ask_height` → Ollama, cached in the index
  as `real_height`; `match_model` scales width with it) - files use any units (Pug 2.65, Cow 5.1, Bicycle 3.1).
  `blender_models.recolour_grey`: materials left at Blender's default grey (0.64) get colours from their names
  (`NAME_COLOURS`: Red, Windows, Lights, Wheel...) or the vehicle's body colour (`BODY_COLOURS`) - the Public
  Transport pack had 48/48 grey materials (no texture files exist; previews redrawn in dev only).
- Assets → Imported: models grouped by `imported.categorised()` (the fixed, hand-sorted `CATEGORIES` since
  2026-12-15 - see "Model categories by hand"), search + category chips, 🗑 per card, ☑ Select +
  "Delete N picked" (`delete_models`: same-stem files + preview → `packs/.trash/models-<stamp>/`), packs listed
  under a collapsed "Packs" with Remove pack. API: `GET /api/imported/all`, `DELETE /api/imported/model/<id>`,
  `POST /api/imported/delete {ids}`.
- Category-aware matching (`imported.match`): every model's stored category (`category_map`), the thing's own
  categories (`kind_category`) rank first, then the setting's (`SETTING_CATS`: kitchen → Food, aquarium → Animals,
  street → Vehicles...); indoors (`INDOOR_WORDS`) a Vehicles/Street/Buildings/Trees/Dinosaurs model is only used when
  the thing asked for is one; words that disagree reject (plant pot ≠ CookingPot; `SYNONYMS` street~traffic); no
  match by the old half-the-words rule (table lamp ≠ Table) - the studio generates instead.
- Duplicates: every model has a SHA-1 `hash` (computed for older ones by `known_hashes`); import skips a file
  already imported or twice in the zip, and one model in several formats (same file name: OBJ kept, then FBX,
  BLEND - `FORMAT_PREF`), moving the copies to the pack's `_duplicates/`. 🧹 Remove duplicates (`find_duplicates`
  / `remove_duplicates`, `GET /api/imported/duplicates`, `POST /api/imported/dedupe`): byte-identical copies and
  same-name-other-format copies → trash (the user's Posed Background Humans pack: 28 models × 3 formats).
  `delete_models` moves only the model's own file (+ an OBJ's .mtl) - not every file with that name.
- Names: ✏️ keeps the file's name as `original_name`, the new name's words join the tags (matching). The AI's
  "Name & describe" is gone (2026-12-15); the names and descriptions it gave stay.

## Look check for made props (2026-11-25)
Every prop the studio makes (AI shapes or a body template: duck, van, ant) gets `propgen.look_checked`: a check
render (`check_render`: blender_build straight, the prop as a one-shot cutaway, 270x480) scored by the vision model
(`look_score`, 1-10, `PROP_PASS` = 5 - was 6, too slow); a fail → the AI redesigns it once from the critique (keeping the real size);
a second fail scoring under 3 → `complex: true` → a drawn sprite (since the 3D-first change, see Prop priority) (ComfyUI + sprite_cut, so only where voice-venv exists - in dev
it keeps the best shape, marked `checked: false`). Library props made before are checked once on their next use.
Templates no longer force `complex` (they're checked like anything else). Mailbox: 4/10 twice → sprite (54 s);
rubber duck via the bird template: 8/10 (19 s). `run_episode.drop_weak_cutaways`: a cutaway only shows a person,
an imported model, a built-in prop, a sprite or a prop that didn't fail the check - "a feline army marching" (four
boxes) filled the screen. The AI cast step skips groups (`autodirect.GROUP_WORDS`: army, crowd, team...). Insects
have a body template (`bug`: ant, beetle, ladybug...); animals/vehicles are decided by the name's LAST word
("ant farm" isn't an ant). An automatic walk is never added to a line whose brackets chose a close camera.
Popup test round ("How big is the space for all your pasts?", haunted library): the wizard now writes the script
for `new:<picked place>` (it said "Welcome to Legacy Cafe"); a `+name` the AI put mid-line is spoken as the name and
is that person's entrance (it said "+tiny_dragon"); smile/frown/wink/glare... are expressions (`MOOD_WORDS`) and
`animgen.IS_ACTION` excludes face-only things; animations that failed the check (< 5/10) aren't used or listed in
`catalog.ANIMS`; size words scale imported models (tiny/baby 0.25, small 0.55, giant 1.8 - a "tiny dragon" was the
3 m Dragon); cast members always count as blocking the camera (the "she stands at it" exception is only for
furniture) - the dragon filled 14 shots; length cards: short 4-5 lines, medium 6-8, long 10-13 (12 lines ran 60 s).

## Look check for sets (2026-11-25)
`make_set.create_set` (AI sets from an idea, with a preview): after the layout the set is saved and previewed
untextured and judged BLIND (`judge_picture`: the vision model says what place it sees + the things in it, NOT
told the target; the text model compares that with the idea → score 1-10, `SET_PASS` = 5 (was 6), + what to add/remove).
Told the target, qwen3.5:4b scored two near-identical empty rooms 4 and 8; blind it called the post office "a cozy
living room (piano)" and a library set "a classroom (blackboard, easel)". A fail → `fix_plan` turns the critique into concrete changes (Ollama: add
[{kind, count, looks}] placed in `showcase` - in the wide shot -, remove [kinds], also from wall_pictures/new_props;
the retry uses theme "random" so a theme can't put them back) and the designer is asked again with the critique
(`llm.design_set(feedback=)`); things it asks to add carry `"generate": True` (setgen skips the imported
stand-in - the user's imported bookshelf is an empty frame - and propgen designs + look-checks one); up to `SET_TRIES` = 2 (was 3: a stomach set took 20+ min; `fix_plan` adds at most 2 kinds), the best-scoring try is kept, then textures + the final
preview. Re-asking with the critique alone repeated the same set 3 times (a "haunted library" with a chalkboard
and no bookshelves, 4/10 each, 12 min). Military parade ground: 4/10 (a park) → 8/10.
- `propgen.squeeze_to_width`: a made prop far wider than the real thing (real width from `real_size`, allowing
  25 % of its height for bits that stick out) is squeezed sideways - a 6 m "flagpole" was 8 m wide and filled a
  set's preview; 8 of 20 library props in dev were too wide (fixed on their next use, also in production).
- Cost: each try can design new props, and each new prop gets its own look check (~50 s) - a set can take
  5-12 min when it needs retries. Settings → AI tools has two switches (both on by default): `sets.look_check`
  (the set check) and `sets.prop_check` (`propgen._prop_check_on`, the prop check + sprite fallback).

## Animations as data (phase 1 done 2026-11-25; plan: generator → vision check → director hookup)
- `pipeline/animlib.py`: pose vocabulary - `ARM` (one arm: arm/raise/rot/elbow; rest, slump, hand_to_chin,
  hand_at_mouth, hand_over_eyes (+0.2 nod), arm_forward, reach_forward, point_side, wave_up, arm_up_high,
  hand_by_face, fist_up, across_body, palm_up_out, hand_on_hip, behind_back), `HEAD`, `BODY` (added). Each arm
  pose was rendered and checked (`hand_by_face` needed rot 1.1 - the surprised values only read with both arms
  plus the hop). Format: `{name, description, length, loop, keys: [{t, R/L/both, head, body}], shake}`;
  `validate()`, `library()` (BUILTIN `x_` examples + `assets/anims/*.json`, gitignored), `sample()`.
- `blender_build` registers every library animation in `ANIMS` (`_anim_player`: arms go to the pose, head/body
  are added, `env` ramp); `catalog.ANIMS` lists them (not `x_`), so `[shrug]` works in scripts and the UI.
  `x_facepalm/x_sneeze/x_blow_kiss` render the same as the hand-coded ones.
- Phases 2-4 (done): `pipeline/animgen.py` - `write()` (Ollama, GUIDE = the pose list + the x_ examples, format
  errors fed back), `check_render()` (blender_build straight, 270x480 @ 12 fps, closeup + medium, candidate passed
  with env `ANIMLIB_EXTRA`, the REAL character via `run_episode.resolve_character` - the stand-in body made every
  pose look wrong), `vision_check()` (qwen3.5 scores 1-10, `PASS` = 5 (was 6); yes/no turned down everything), best try kept,
  up to 2 tries (was 3), saved with its check picture `assets/anims/<name>.png`. `ensure(word, line)`: exists → reuse; else
  `is_action()` (Ollama) → make; non-actions are remembered in `assets/anims/.not_actions.json`. Salute: 61 s, 9/10.
  `hand_to_forehead` pose added (checked: reads as a salute). The user chose automatic making (~30-100 s each).
- Director: unknown bracket words (`[yawn]`) and `[do:salute]` set shot `"want"` (the shot keeps its mood action as
  the fallback); `run_episode.resolve_animations` makes/reuses them before Blender and moves `needs_room`
  animations (arms out) out of close cameras. The script writer is told it may write `[do:<verb>]`.
- Assets → Animations tab (`web/anims_web.py`: `GET /api/anims`, `POST /api/anims/make` job, `DELETE` → .trash,
  pictures at `/animimg/`). Two-arm poses added 2026-11-25 (use with `both`): hands_on_head, praying_hands,
  arms_crossed, cover_ears, hug_self - each picked from rendered variants (scratch tool: temporary ARM entries +
  `animgen.check_render`, 2-3 candidates per pose). Note: `arm` > 0 does NOT swing the arm behind her - this rig's
  arm only goes out sideways/forward and the elbow only bends forward (no thumb-over-the-shoulder pose).

## Third round (2026-11-25): fuller sets, crowds, less walking, word-timed captions
- **Fuller sets** (`setgen.fill_view`, after all props are placed): counts the things the wide shot sees
  (`in_view`: |x| < 0.36·(y+6), `view_count` ignores rugs/fences/hills/wall pictures) and copies the set's own
  small things (`DRESSING` words or kinds it already has 2+ of; never `ONE_OFF` doors/flags/counters, never
  `INDOOR_BIG`) into the `showcase` / new `view` zone (the whole camera cone, keeping the spot just behind her open)
  until `FILL_IN` 9 / `FILL_OUT` 11. Indoor props without a zone favour `showcase` (the left wall and most of a
  14x12 room's floor are outside the wide shot). Fixed: `showcase` put props behind a small room's back wall
  (y up to 4.8 in a 6 m deep room). Existing sets went from 4-7 to 7-11 things in view (offline simulation).
- **Dollhouse walls** (`blender_sets.dollhouse_walls`): indoor rooms also get a front (camera side) and right wall
  with back faces culled and no shadow - invisible from outside, a wall from inside (9 m tall: a lead camera
  looking back saw sky over a 5 m wall).
- **Lead camera** (`CAMS["lead"]`, catalog "lead"): ahead of her walk, looking back, turned along the walk's
  direction in the camera loop. The director uses it for walks away from the usual camera (was `side`, which
  still showed her three-quarters from behind). `_clear_view` keeps a camera on its own side of her.
- **Pointing behind her**: no arm pose reads as "back there" from the front (tried a thumb over the shoulder, a
  straight arm up-and-back, turning side-on - all read as sideways/waving or hid the arm). The director gives a
  point at something behind her (`at` more behind than beside) the `side` camera, and Blender puts the side camera
  on the target's side (else her body hides the pointing arm; dead behind = her right, matching `a_point`).
- **Less walking**: `walk_every` 3 → 8 and never within `WALK_GAP` 5 shots of another walk; new `move_every` 3 =
  a "camera beat" (`CAMERA_BEATS`: side+orbit, low+push_in, high+pull_out...) on static shots; `high` added to
  `CAM_CYCLE`; the script writer is told to walk at most once or twice (change camera, action, place instead).
- **Crowds** (`imported.crowd_def`, `is_group`, `GROUP_WORDS`): "crowd", "audience", "soldiers", "herd of cows",
  "army of dinosaurs" = several imported models in two loose rows (`{"crowd": [defs], "offsets": [[x, y, turn]]}`,
  built by `p_custom`). The group's noun comes from the NAME or "of X" in the description (not every word: "people
  at the beach"); a thing (cow, Trex) is repeated (3 when big); else People-category models (hair-only models
  skipped, one per name in the preferred format), posed by the words (`CROWD_POSES`: cheering → waving, marching →
  walking, running, scared → covering eyes); sitting models only with seat words. One scale per pack from its
  standing people (1.72 m). A named non-person noun with no model ("feline army", no cat) = None (nothing on
  screen rather than people or boxes). Used by `resolve_cast` (before actors), `propgen.imported_def` (set props
  like "marching_soldier_group"), `add_cast_plan` (groups are kept when a crowd can be built), cutaways.
- **Word-timed captions and beat cuts**: Edge TTS is asked for `WordBoundary` events (edge-tts 7 defaults to
  sentences), the local voice keeps Whisper's word times for the take it keeps (`word_timestamps=True`); both are
  saved as `<wav>.words.json` next to the cached take (times from the first word: the start silence is cut).
  `run_episode.word_starts(text, wav, total)` matches them to the line's words (difflib, by spelling; gaps filled by
  word length) → shot `word_t`; captions show each group from its first word to the next group's; a beat group's
  cuts land where each beat's first word is said. Edge lines cached before this have no word times and are redone
  once (quick); local-voice lines keep the old even spread until re-voiced (🎙 fresh voice).
- **Script editor pass** (`llm.polish_script`, on by default in `generate_script(polish=True)`): lists problems
  (made-up facts, broken English, lines that don't follow, repeated jokes, a weak ending) then rewrites only the
  spoken words - each line keeps its own `[directions]` / `Name:` (the model's copies are dropped), a line that loses
  a `+name` or grows past 22 words keeps the original, wrong line count = the script as it was. Asking it to
  "change as little as needed" changed nothing. Titles: `rank_titles` scores them (curiosity, clarity, real
  question) and fixes small grammar slips, best first. Label junk the model copies into brackets (`[cameras:
  macro]`, `[action: shrug]`) is stripped.
- Blender 6: `use_nodes` is only set when a new material/world has no node tree (5.x always has one).

## Explainer objects (2026-11-25, step 1 of the "explainer" plan)
The user compared the studio with a faceless explainer channel (a narrated toilet cross-section) and chose: the
catgirl stays on screen as the presenter, the LOOK never changes (memory: keep-video-look), order = moving
cut-open objects first, then style templates (pacing/content only) + series, later a storyboard step and a gliding
camera.
- Script: `[show: toilet]` brings the object on beside her (it stays until another is shown or `[show: off]`),
  `[show: toilet open]` takes its cover off, `[show: toilet flap]` = a close-up of that part. Director
  (`autodirect.direct`, `shown`): an `appear` event with `to: [x, y]` = 1.5 m beside where she ends that shot, on
  the side towards the middle; every later shot carries `show: {who, open[, part]}`; the show line gets a medium
  two-shot and she points at it (an opening walk-in stays a walk); a part shot gets closeup + push_in; cameras
  that would lose it (side/back/silhouette/tiny/macro) become medium; no automatic walks while it's on stage.
  `blender_cast.spot` takes a `[x, y]` `to`. The script writer is told about `[show:]`.
- Design (`propgen.design_explainer`, at render from `resolve_cast` for cast entries with `"explainer": True`,
  saved as `assets/props/explain_<kind>.json` and reused): first a plain-text "anatomy" answer (sections, real
  sizes, what's inside, what moves), then `EXPLAIN_GUIDE` JSON: SECTIONS placed against each other
  (first/behind/in_front/on_top/left/right + z fraction) and PARTS at FRACTIONS inside them, moves with a hinge
  EDGE and a direction word. `_layout_explainer` turns that into metres: box sections = hollow (back/sides/bottom/
  top walls, `WALL` 3.5 cm) + a front panel `cover: true`; other shapes = the shape as cover + a dark back panel;
  liquids fill their section wall to wall (the AI only sets the level); inner parts are clamped inside the walls.
  Asked for positions in metres, the local model stacked every part on one spot or made a flat slab.
  `_clean_moves`: turn (degrees about x/y/z round a pivot), slide (dir metres, capped at 0.35 x height), spin
  (turns/s), fill/drain (level 0-1), pulse, shake; each with a `word`. Look-checked once more on a fail, never
  made a sprite (the moving parts are the point).
- Blender: `blender_sets.p_explainer` hangs each named group under an empty at its pivot (a turn's pivot, the
  bottom middle for fill/drain, else the middle) and the covers under their own empty (`EXPLAIN[root.name]`).
  `blender_cast.explain_moves`: each move starts when its word is said (`word_frames`: shot `word_t`, else spread
  over the talk; translated videos use `line_src` spread) while it's on stage (moves whose word never comes play
  one after another in its first shot), keyframes every frame, parts stay where moved; the cover slides forward and
  shrinks away at the first `open` shot; show shots without a part go to `FOCUS` (two-shot), part shots to `CUT`
  (target = the part's middle, `z` = its height; `blender_build` uses `cut["z"]` and a 0.8 m minimum distance).
  Size: about 1.5 m tall (a demonstration model), whatever the real size.
- Quality limit: the local model's objects read as diagrams ("a green cabinet" with a tank of water, a gold chain
  and a red flapper inside), not as the real thing - toilet, volcano and heart all score 3-4/10 in the look check.
  The mechanics (open, moves on words, framing, her pointing) work in renders (`episodes/zz_check_explain.json`).
  Tried a bigger local model (qwen3:14b, 2026-11-25): no better (all 4/10 or less) and 2-3x slower - removed at
  the user's request. `ollama.design_model` (Settings -> AI tools, "" = `ollama.model`, `propgen.design_model()`)
  stays: it's used by the prop maker and the explainer maker. Code-set shapes (`ROUND_SHAPES`: volcano -> cone,
  heart -> sphere, tank -> cylinder for the biggest section) didn't save it either: the model put the cone on a box
  column, and for the heart it ignored the sections format.
- **Closed = a drawn picture, open = the cut-away** (the fix for recognisability): with ComfyUI on,
  `design_explainer(comfy_cfg=)` also gets a sprite (`add_sprite`, as other props); `p_explainer` puts the sprite
  under a `__closed` empty and the model under `__diagram`; `explain_moves` swaps them (0.35 s) at the first
  `open` shot (a part close-up counts as open). Never opened = the picture only. Dev has no voice-venv, so no
  sprites here: tested with a stand-in picture (`episodes/zz_check_volcano_pic.json`).
- **Round sections** (`blender_sets._half`): a cone/cylinder/sphere section is bisected down its middle (bmesh
  `bisect_plane` + `holes_fill`, the cut capped in a darker colour): the back half stays, the front half is the
  cover - a cross-section. Box sections stay hollow boxes. Parts carry `"half": "back"|"front"` through `clean()`.

## Templates and series (2026-11-25, step 2 of the explainer plan)
- **Templates** (`pipeline/templates.py`: `TEMPLATES`, `get`, `pacing`, `as_list`; in `catalog.as_dict()["templates"]`)
  = the KIND of video, never the look: `what_if` (default, the classic), `how_it_works` (`[show:]` explainer
  objects, no walks), `quick_facts` (3-5 true facts each with a `[cutaway:]`, faster cuts: beat_words 3,
  move_every 2, wipe_every 3), `mini_story` (`[@ place]` + `+name`, a twist), and since 2026-11-26 `top_five`
  (countdown, `[cutaway:]` per entry), `myth_or_fact` (claim + "Myth or fact?", then the reveal), `this_or_that`
  (two things, a cutaway each per round), `guess_what` (clues hard to easy, the reveal's cutaway last). Lines like
  "Number 5: ..." / "Clue 2: ..." / "Myth: ..." are spoken (`llm.SPOKEN_LABEL`, scripts only - title lists still
  strip labels) and directions written after the label are moved in front of it. `ideas.TEMPLATE_IDS` lists them
  for the Ideas picker. Writer examples use placeholders (`<the entry>`), never a real thing (the whale lesson). Each has title starts + a hint
  (`llm.generate_titles(starts=, hint=)`), extra writer rules + a default tone and line range, and director
  pacing (`beat_words/walk_every/move_every/wipe_every` for `autodirect.direct`). Server: `/api/ai/titles`,
  `/api/ai/script`, `/api/autodirect` take `template`; the episode keeps `"template"`. UI: Create → 1 Idea →
  "Kind of video" (`CS.ep.template`, sets tone + lines), and the random-video popup's first card step (`kind`;
  `MW_STEPS` is built per open from `MW_STEPS_BASE`).
- **Series** (`pipeline/series.py`, job kind `series` in the `other` lane, `POST /api/series {idea, count 1-4,
  template, length short|medium|long, note, character, model}` writes a spec to `build/series/` and runs it): the
  job plans the episode titles (`llm.series_titles`: one question each, different angles, no "Part 1"), then for
  each episode calls the studio's OWN API on localhost - `/api/ai/script` (set "auto", the other titles in the
  notes so they don't repeat, a hook to the next one), `/api/autodirect` (AI cast + scenes), `PUT /api/episodes`,
  `/api/render` - so it gets everything the Create page does, and the renders wait in the render queue. Episodes
  carry `"series": {id, idea, part, of}`; the Videos page shows a 📺 idea part/of pill (`list_videos`). UI: Create →
  📺 Make a series (`openSeriesDialog`).
- **Design server** (the big server's Ollama, the address in Settings, online since 2026-11-25 with ONE model,
  `qwen3-coder-next:latest` (80B, 52 GB) - use only that; dev's `config/settings.json` points 3D design at it): `ollama.design_url` +
  `ollama.design_model` (Settings → AI tools, free text: the model must already be on that server - never pull
  there). 3D object design always uses it (`propgen.design_call` for `GUIDE` redesigns, explainer anatomy + plan;
  unreachable → the main Ollama for the rest of the run, `_DESIGN_DOWN`). `ollama.design_scope` "text" (Settings:
  "Use the big server for: all the AI's writing too") also sends every TEXT chat there: `llm._chat` →
  `_remote_for(url, has_images)` reroutes calls aimed at the main `ollama.url` with no images to `design_url` +
  `design_model`; on any failure (unreachable, model missing = 404, bad answer) it falls back to the main url with
  the caller's own model and skips the big server for `REMOTE_RETRY` 300 s (`_REMOTE_DOWN`). Vision checks,
  ComfyUI and voices always stay local (the user: "only things using the LLM purely").
  Test (toilet/volcano/heart): 52-89 s each (local 8B: 80-215 s), 5-8 moves (local 0-4), real cone/ball shapes -
  but still 4/10 in the look check: every designer from 8B to 80B scores 3-4, so the 4B vision judge is now the
  limit, not the designer. A section `on_top` of a cone/pyramid/sphere sinks into it (the crater floated).
  Settings → AI tools: the default model and the big server's model are pickers (`ollamapick`, `GET /api/ollama/models[/big]?url=`
  = the typed address), each with a ✓ Connected / ✗ why
  line, 🔄); `settings.load_settings` strips spaces and trailing slashes from the Ollama fields - production had
  `" qwen3-coder-next:latest"` typed in, the server answered 404 (no such model) and the log said "not reachable"
  (`propgen.design_call` now says which).

## Ideas: trending topics -> video titles (2026-11-25, the user's idea)
- `pipeline/ideas.py`: `gather()` = Google Trends daily RSS for `REGIONS` US/GB/LT (the user chose all three),
  Wikipedia most-read (en + lt) and featured/"on this day" (Wikimedia feed API), and `CALENDAR` (holidays and
  seasons in the next 45 days, offline). Reddit refuses requests without an account (403 on JSON and RSS) - since
  2026-12-05 it's read through the user's own Redlib, Arctic Shift as the backup (see Reddit ideas). Generic User-Agent, nothing about the user is sent. `BLOCK` words (tragedies, politics, crime, weapons,
  betting...) drop items before the AI; `pick_ideas` (Ollama, `PICK`) keeps family-friendly ones as {topic, angle,
  template}, in English, never a named person/brand/film/game franchise (original content), and a topic that's just
  the trending proper name ("Grand Theft Auto VI") is dropped. DB `assets/ideas/ideas.json` (gitignored): ideas are
  only hidden/starred, `used` = episode ids (`mark_used` when an episode with `"idea"` is saved). Stale after 12 h:
  the Ideas page / `fresh` cards start a fetch job (kind `ideas`, other lane) by themselves.
- `web/ideas_web.py`: `GET /api/ideas`, `GET /api/ideas/fresh?n=`, `POST /api/ideas/fetch`, `POST /api/ideas` (own),
  `PUT /api/ideas/<id>` (starred/hidden), `POST /api/ideas/<id>/titles` (`llm.generate_titles` with the idea as
  theme + its template's title starts).
- UI: 💡 Ideas page (`pageIdeas`: filters New/Starred/Used/Yours/Hidden/All, regions, add your own, 🔄 fetch,
  per card ✨ Titles / 🪄 Custom Video / 📺 Series / ☆ / 🙈; a title chip -> `customFromIdea` -> `CS.wizPreset` ->
  the Custom Video popup with title, kind and `idea`). Custom Video's Idea step has a 🔥 trending row (tap = topic +
  kind + ✨ Give me ideas); the random video's topic step deals one 🔥 trending card of three (its idea is marked
  used); the series popup shows trending chips and passes `idea_id` (`series.py` puts it on every episode).
  First dev test: 134 trending items -> 22 ideas in ~35 s (moon phases, why blood is red, solstice, lemurs...).
- More sources (the user, 2026-11-25: "I like to have options"): `ideas.SOURCES` = source -> (Settings switch,
  label): Google News science/technology/health RSS per country (`NEWS_LOCALE`), Wikipedia "Did you know"
  (Template:Did_you_know via the parse API), NASA Image of the Day RSS (the APOD API timed out / gave 500 -
  it is the backup, `ideas.nasa_key` or DEMO_KEY), On this day = the full onthisday/events list sorted by `CURIOUS`
  words (the featured pick was all wars and deaths), the AI keeps the best 1-2 per source, batches shuffled; public holidays
  (Nager.Date, per country) + the offline calendar, Bluesky trending topics (public API), Hacker News front page
  (Algolia API), YouTube mostPopular per country in categories 28/27/15/20 (`ideas.youtube_key`; skipped without).
  Settings -> AI tools -> Ideas: a switch per source + the two keys (`settings.SECRETS`: masked like the Postiz key,
  an API key is also blanked from logged errors). `PER_SOURCE` 30 items per source per fetch (news alone gave 118).
  Region `WW` = worldwide sources. Ideas page: a Source chip row with counts (`ideaSrc`: old "calendar" ->
  holidays). Dev test: 346 items -> 303 after the word filter -> +40 ideas from every source.

## Whales and invisible people (2026-11-25, 6 videos rendered in production)
- Invisible people: the Quaternius "Posed Background Characters" FBX materials import with Principled Alpha 0
  (HASHED) - cast people / crowds / cutaways rendered as only a blob shadow, and their Assets pictures were blank
  white. `blender_models.fix_invisible` (in `load_model`) makes an unlinked alpha < 0.05 solid.
  `imported.previews_all` redraws blank pictures (`_blank_png`: a flat PNG decompresses to a few byte values - the
  blank files were not byte-identical) - also the Quaternius animals, guns and village houses (same cause)
  (`imported.py previews`; 126 blank in production).
- Whales: the Quick facts template's own example was "[cutaway: a blue whale swimming]" and the writer copied it
  into a sleep series as a comparison. The example is gone; the writer and `find_scenes` are told a cutaway shows
  exactly the thing its line names; `resolve_cutaways` drops a cutaway whose subject shares no word with its line
  (beat group). Subject = the words before the first "-ing", last two kept ("an elephant bouncing high" ->
  elephant, was elephant_high; "a stretched rubber band" -> rubber_band).
- Wrong models: "Raw Hot Dog" was categorised Animals and played a dog - `imported.COMPOUNDS` (hot dog, dog house,
  teddy bear...) reject a model whose name has the compound when the thing asked for doesn't. The AI cast step
  skips body parts (`autodirect.BODY_PARTS`: a "head" was played by an imported celebrity head).

## Set styles (2026-11-25): A hand-built bases, B palette, C judged, classic
The user asked why the Legacy Cafe/Park (hand-written in `blender_build.set_cafe/set_park`) still beat AI sets:
one primitive style, a small palette with matching fog/sun, a layout made for the 9:16 wide shot (signature piece at
the back, furniture groups, lamps in the top of the frame, corner framing) and a dressed back wall. Every way of
making a set is now a style (`catalog.SET_STYLES`, `make_set.create_set(style=)`, `--style`, Settings
`sets.style` default "base"):
- **A `base`** (`pipeline/set_bases.py`): 12 hand-built bases (`BASES`: shop, kitchen, bedroom, living_room,
  classroom, office, scifi, hall, street, park, beach, forest), each with 2-3 palettes, fixed pieces built from
  parts in the palette (`WALL` back-wall pieces: window, board, whiteboard, shelf, pictures, clock, neon, porthole,
  banners, torches; `lamps()`; outdoor backdrops `o_buildings`/`o_sea`/tree rows; `HANDMADE` pieces like the
  throne) and SLOTS (`IN_SLOTS`/`OUT_SLOTS`: hero, side, group_a, group_b, corner) with built-in defaults. `dress()`
  = one AI call (base, palette, light, what fills each slot, the two wall pieces); `_Picker` resolves slot things:
  built-in prop > imported (ONE pack per set) > made 3D prop told the palette colours. A table gets seats
  (`GROUPS`). Pieces are custom props with `"exact": True` (no colour wobble in `p_custom`) and `source: "base"`.
  No ComfyUI textures (flat colours, like the Legacy sets), no look check. Not for air sets or picture sets
  (those fall back to classic). `pick_base()` = words, else the AI's pick.
- **B `palette`**: the free AI layout + `set_bases.palette_pass` (made props' colours pulled 35% toward the
  palette, no textures, inside: two wall pieces replace the poster/window wall props + hanging lamps) and one
  imported pack per set (`imported.PACK_LOCK` / `PACK_PREFER`: the first match picks the pack).
- **C `judged`**: the free AI layout + `make_set.legacy_judge` (the vision model compares the preview with
  `sets/_cafe.png` / `_park.png`; the lower of the two scores and its fix drive the redesign; one extra try).
- **classic**: the free AI layout as before.
Who picks: the Sets page and Regenerate popup (`#g-style`, `#rg-style`), the Custom Video Scenes step (cards when a
place is new; `ep.set_style` for places made at render - `run_episode` passes it to `create_set`), random videos
pick one of A/B/C by chance, series always `base` (`series.py` sets `set_style`). Set cards show 🏛/🎨/⚖️.
Tested in production (2026-11-25, one set per base, `Test base ...` / `Test base v2 ...` previews): outdoor bases read
as well as Legacy Park first time; indoor ones needed: a set id (`None.json` was saved), a 10 x 8 room (12 x 10 left
things small and the floor bare), a second group + back-right corner + a centre rug, the hero NOT hidden behind
group_c, a bright plant as the half-in-frame front piece (dark lamps/slabs read as holes), wall pieces only from the
base's `wall_options`, and the AI's slot picks limited: a variant of the default ("cloud_bed", "throne") stays the
hand-built piece, only the hero may be newly designed and only when the idea names it (its "teacher_desk" was a
blue-green slab), other slots = built-in or imported. Known: an outdoor ground patch can look like a dark hole.
- Also fixed: the random video threw "Cannot set properties of null" at the end when you had left the Create page
  (its status line was gone); `watchJob` accepts a missing box and the random flow works from `CS` state.

## Series review (2026-11-25, "What if cats ruled the world?", 4 mini-story episodes rendered in production)
- Walking: no automatic walks in any template (`walk_every` 0) and `autodirect.MAX_WALKS` 2 per video, the opening
  walk-in included (later walks become standing shots, `follow` -> `push_in`); the writer may walk ONCE.
- End card: the last shot's hold is at least `branding.end_seconds` + 0.3 s, so the end card comes after her last
  word (it covered the last caption in all 4 videos).
- Stage directions after the brackets ("[medium] +mom enter from_left Mom! ...") are taken as directions (they were
  spoken and captioned "from left mom"). `[@ kitchen jump]` / `[@library enter]`: direction words glued to a place go
  back to the directions. Light changes only on a line with time words (`TIME_WORDS`: "[night] Wait..." went dark at
  noon). The AI's own words: `CAM_WORDS` (mid -> medium...), `MOVE_WORDS` (zoom_in -> push_in), `JUNK_WORDS` and
  cast verbs / made-up `x_to`/`x_by` are ignored - they used to reach the animation maker (it made "zoom_in",
  "angle", "sidewalk_to", "swim_by" poses). `NOT_PEOPLE`: the sun was cast as a person.
- Others speak for themselves (the user): the writer gives anyone brought in their own `Name:` lines and never has
  her report them ("Mom says..."); `_clean_lines(main=)` keeps another person's `Name:` label (it was stripped, so
  she read Mom's line) and adds `[+name enter]` on their first line; only labels for her (`main`, `NOT_SPEAKERS`)
  go. "nya" at most twice; `*emphasis*` stars removed; `[show:]` only taught for how_it_works (`explain=`);
  `polish_script` checks these too. Series: titles must keep the idea's subject (the "no cat words" rule made
  cats-ruled-the-world titles about gravity and naps); the series note is a MUST.
- Cast people without an actor of your own are played by one of your imported people (`imported.person_def`: a
  woman for mom - `FEMALE_WORDS`/`MALE_WORDS`/`CHILD_WORDS`, the plainest pose), as a thing with a voice (no mouth
  moves); the studio body is the fallback (its hair now always contrasts with the skin - Mom was a brown block).
  Set props named after people ("pedestrian", `PERSON_NOUNS` + `ROLE_WORDS`) also use imported people, never blocks.
- Imported matching: a renamed model (`original_name`) matches by its new name (the file "building-structure" is a
  "Wooden Farm Fence" and was a city's buildings; "Single Bed with Pillow" is a bed, not a pillow).
- Fill the view: at most 2 of each tall thing (`TALL_SINGLES`: lamps, shelves...), 4 indoors / 6 outdoors of others.
- `animlib.library()` skips dotfiles (`.not_actions.json` was read as an animation every render).
- Checked fine in these renders: word-timed captions (every shot had `word_t`), lead camera used, no `use_nodes`
  warnings. The brown blurs are the wipes (`wipe_every`), copied from the reference video on purpose.
- New: Settings -> Free up disk space -> "Everything the AI made" (`storage_web._generated`: sets' recipes, previews,
  .glb, texture folders + the whole prop library) -> `sets/.trash/cleared-<stamp>/`, `assets/props/.trash/...`.
  Assets -> Imported: ✏️ / click a card = your own name, description, category (`imported.edit_model`,
  `PUT /api/imported/model/<id>`; the category is one of the fixed list).

## Create page = three buttons + the Custom Video popup (2026-11-25, the user's mock-up) - REPLACED 2026-12-13 by the editor page (see "Create = the editor")
- The page shows only 🎲 Make a Random Video, 📺 Make a Series and 🪄 Custom Video (`.hero-btn`, star bursts from
  `sparkle()`), the progress (`#make-status`, `#job`) and the finished video (`#result`). The old step-by-step page
  was removed on 2026-12-04 (the random flow and the popup's Save / Render call `saveEpisode` / `renderEpisode` /
  `directEpisode` in `web/js/create.js`). The user wants everything in the popup - don't bring the old page back.
- `openCustomWizard()` (state in `CS.wiz`, kept when the popup closes; `cwFromEpisode(ep, id)` fills it from a saved
  video for the Videos page's ✏️ → "🪄 Open in Custom Video", which keeps the file via `editId`): steps `CW_STEPS`
  idea → look & language → music & ambience → captions → script → scenes → shots → summary. The user asked for
  script before scenes; shots come after scenes (their choice was open, Claude's call) so walks/pointing use the real
  sets' marks. Cards = `cwCards()` (`.cw-card`, `.on` = picked), the step trail jumps back to any visited step.
- Script: `/api/ai/script` takes `scenes` = `stay|move|auto` → `llm.generate_script(scenes=)`; the writer is now told
  about `[@ place]` (before, only `find_scenes` at directing added scene changes).
- Scenes: `POST /api/scenes/plan {script, set, title}` → `autodirect.plan_scenes` (the start - "auto" asks
  `auto_set` - and every `[@ place]` line with up to 3 fitting sets). Picks are written back into the script as
  `[@ <set id>]` / `[@ new:<place>]` (`match_set` passes `new:` through unchanged); "Make it now" runs
  `/api/sets/generate`. Shots: `/api/autodirect` with `scene_ai: false` (the scenes are already decided); the
  🔧 Fine-tune panel reuses `drawShots`/`drawCast` on a temporary episode sharing `W.shots`. Unchanged inputs
  (`cwKey`) keep the shots and any hand edits.
- `.mw-card` animations use fill-mode `backwards` (`both` held `transform: none` and killed the hover lift).

## Quick previews (2026-11-26)
`run_episode --preview storyboard|rough` (Custom Video's last step: 👀 Storyboard / 🎞 Rough preview,
`POST /api/preview {id, kind}` → job kind `preview` in the render lane, files at `/media/previews/`). Nothing new is
made: env `STUDIO_PREVIEW=1` makes `propgen` return stand-ins (`fallback`, no look check, no sprite, no real-size
ask, explainers too), `preview_sets` swaps `auto` / `new:` / missing sets for the closest existing one (never written
back - `resolve_scenes` gets no episode path), shot `want` is dropped. Build dir `build/<name>__preview`.
Storyboard: no voice (estimated timing), 216x384 at 2 fps, `write_storyboard` copies each shot's middle frame to
`output/previews/<name>/shot_NN.png` + `storyboard.json`, no ffmpeg. Rough: real voice, 270x480 at 12 fps, the look
minus blur/fringe/bloom/scanlines/grain/vignette, x264 veryfast → `output/previews/<name>_rough.mp4`, no sheet.
The popup saves the episode first (`W.previewId`), and the real render then uses that same file.

## Stronger opening (2026-11-26)
- Writer (`llm.generate_script`): the FIRST line is a hook (<= 8 words, surprising claim / bold question, no
  greeting, name or "Today we..."); `polish_script` lists a weak first line as a problem.
- Director: `autodirect.direct(opening="hook")` (default) - the first line is a `closeup` + `push_in` on her (medium started ~5 m out: a tiny figure in the first test) with the
  line's own action (a move becomes idle), not the walk-in; `opening="walk"` = the old `_opening_walk`. A `[show:]`
  opening or an action in the brackets still wins.
- Captions: `captions.hook_pop` (default on; Settings → Text & branding): in the first line (its whole beat group),
  `run_episode.hook_word` picks the longest word not in `HOOK_SKIP`, up to 8 letters (longer ones can barely grow inside the frame), the earlier on a tie; its caption group pops in from 40 % to 125 %
  and the word is drawn at up to 2x size (`\fs`, capped so it fits the frame width: 0.92 * width / (0.68 * letters)),
  in its cycle colour. Drawn at render resolution like every caption, so it stays pixelated.

## Cover pictures (2026-11-26)
`pipeline/cover.py`, step 5 of every full render (never fails the video; not for previews): `candidates` = the middle
frame of shots whose camera shows her (`GOOD_CAMS`, no cutaways), scored (close cameras, an expression, early in
the video, her own lines), at most `MAX_CANDIDATES` 8 spread over the video; `grid` tiles them (ffmpeg `tile`,
216x384 each) for ONE vision call (`pick`: "best": n; no Ollama / bad answer = best heuristic score); `render`
puts the frame through `low_res_chain` + the title ASS (`title_ass`: caption font, title colours, second half in
`title_color2`, as big as fits, top third) at render res, then the neighbor upscale and grade ->
`output/<name>_cover.jpg`, `build/<name>/cover.json` {shot, why}. CLI `cover.py episodes/<id>.json [--shot N]` =
`POST /api/videos/<key>/cover {episode, shot?}` (job kind `cover`, other lane; needs `build/<name>/frames`).
`list_videos` gives `cover` (with an mtime `?v=`), the card uses it as the `<video poster>`; earlier versions /
delete / trash carry the cover like the shot sheet. `/media/` serves jpg.

## Recurring cast (2026-11-26)
- Actors (`pipeline/actors.py`) gained `personality`, `regular` (⭐, offered in Custom Video) and `from_video`; an
  edit that doesn't send a voice keeps the actor's old one (a regular always sounds the same). `regulars()`,
  `writer_note(ids)` (what the writer is told: "Name (+id) - role, personality ... bring each in with [+id enter]
  ... their own 'Name:' lines"), `from_cast(who, info)` = an actor from a rendered video's cast entry
  (`build/<name>/resolved.json`): an actor that already played them is copied, an imported person stays that model
  (`def.model.id`), else the studio body with its resolved `look` + `height`; voice = `role_voice`.
- API (`web/actors_web.py`): `POST /api/actors/guests {episode}` (the people in that render), `POST /api/actors/keep
  {episode, who, name}`. `/api/ai/script` takes `regulars` (ids) → `writer_note` in the writer's extra rules.
- Actor dialog → Imported model: every model (the picker stopped at 200; production has ~3000), category chips from
  `imported.category_map` (People first), search across all, "Show more" by 120 (`model_choices` sends `category`).
- UI: Videos → 🎭 Guests (`openGuests`); Custom Video Idea step → ⭐ Regulars chips (`W.regulars`); after directing,
  a regular's cast entry gets `actor: <id>` (`type: person`). Assets → Actors dialog: Personality + ⭐ Regular.
- Script cleanup (`llm._clean_lines`): a bare direction line ("+mom enter, angry", no brackets) goes into the next
  line's brackets - it was half spoken (", angry") and Mom's next line wasn't recognised as hers; "+ name" (space)
  = "+name"; "+name: words" = that person's line, brought in if they weren't yet.

## Batch from Ideas (2026-11-26)
`pipeline/batch.py` (job kind `batch`, other lane; `POST /api/batch {ideas: [ids] (<= 10), length, note, regulars,
model}` writes a spec to `build/series/<stamp>-batch.json`): for each idea `title_for` (its first saved title,
else `generate_titles` with its template's starts) → `/api/ai/script` (its own template, its angle + the note,
`regulars`) → `/api/autodirect` → `PUT /api/episodes` (`idea` = its id, so it's marked used; `set_style` "base";
regulars' cast entries get `actor`) → `/api/render`, reusing `series.call/slug/LENGTHS`. An idea that fails is
logged and skipped. UI: Ideas page ☑ Pick several (`IDEA_PICK`, a Set; card tick boxes, `.picked`) → 🎬 Make the
videos → `openBatchDialog`.

## Production test videos (2026-11-26: `zz_test_hook_goldfish`, `zz_test_guess_animal`)
- Storyboards at 2 fps lost her: `Smoother` took 4 steps per frame, so 1/8 s steps blew the 7 Hz springs up to
  ~1e254 (only the blob shadow stayed). Now `ceil(96 / FPS)` steps (<= 1/96 s; 24 fps unchanged).
- Hook: `closeup` push-in (a `medium` push-in starts at 1.3 x 4 m = a tiny figure); `hook_word` <= 8 letters.
- Myth or fact: the local model put "Myth!" inside the brackets and cast "+second_claim" - `_clean_lines` moves
  `SAID_IN_BRACKETS` words out and drops `LABEL_CAST`. It still writes wrong facts (believes the myths) - a model
  limit; the user checks those scripts before rendering.
- Guess what: a "kudu" had no body template (4 blocks, 3-4/10) - `ANIMAL_FAMILIES` grew (antelopes, deer kin,
  reptiles, more birds/fish/bugs) and `BODY_HINTS` (antlers, hooves, fur, feathers, fins) name unknown animals
  unless the name/looks are a made thing (`MADE_THINGS`: a wing chair). Its spot: no free spot beside her, and
  `blender_cast._roomiest` chose 2.8 m IN FRONT of her (it counts as "in shot") - spots in front now score -2 - depth.
  `sfx_events`: a cast arrival's sound replaces any sound within 0.35 s (boing + pop played at once).
- Top 5 (`zz_test_top5_fast`): a script cutaway landed on the 2-word beat "Number 5:" (half a second) - `_merge_cutaway_beats`
  joins the line's next beats until `CUTAWAY_MIN_WORDS` 4 (in `direct` and after `add_scene_plan`); the AI scene step
  adds no cutaway to a line (beat group) that has one ("faster than a speeding car" got a car); the hook keeps its
  close-up push-in when the writer asked a far camera (`[wide, excited]` on line 1).
- Fine in both: word-timed captions, cover pick (a close-up of her face), stream lengths, a new base set made at
  render (Grassy Field, 19 props). Whole-video loudness ~-16 LUFS (voice -14; the quiet intro/outro lowers it).

## The look check judged HER (fixed 2026-11-26)
`propgen.check_render` puts the prop in a one-shot cutaway, but `blender_build` hid her only when the SHOT had
`cutaway` - the check's shot only had a cutaway EVENT, so she stood in front of every prop and the vision model scored
her legs/skirt/ears ("a human character wearing a skirt", "cat ears, not cheetah ears"). That is why nearly every
made prop scored 3-4/10 since the look check began, why many became flat sprites, and why the Top 5 test video's 7
animal cutaways were all dropped (`drop_weak_cutaways`) after 10 minutes of designing them. Fixed both ways:
`blender_build._is_cutaway(shot)` (shot `cutaway` or any cutaway event) and the check's shot sets `cutaway`.
`propgen.CHECK_V` 2: `look_checked` stamps `check_v`; library props with an older check (or none) are checked again
on their next use - also ones a bad check had made a sprite (not ones the user made a sprite: `form: "sprite"`);
a pass sets `complex: False`. The PROP_PASS/SPRITE_BELOW thresholds were lowered while the judge was wrong - worth
revisiting once props are judged on themselves. Also from that video: a cutaway's subject skips describing "-ing"
words ("a speeding car zooming by" was `car_by`; `ING_NOUNS` keep "building", "ring"...), a cast entry named like
the subject is reused (`key`), more dog/antelope words. A "sandy savanna" was built as the beach base ("sandy" half-matched
"sand"): the park base now has savanna, safari, grassland, prairie, plains.
Cutaways (the user, 2026-11-26): `drop_weak_cutaways` drops a made prop only below `SPRITE_BELOW` (3/10, "not the
thing" - and those get a sprite where ComfyUI runs); a "bit off" 3-4/10 one is shown (the re-rendered Top 5 lost 4 of
5 animals at 4/10 under the old rule; the greyhound passed at 8/10 once the check judged the prop).

## "Who and what appears" cards (2026-11-26)
`pipeline/castcards.py` `cards(ep)` (`POST /api/castcards {episode}`): runs `resolve_cutaways` on a COPY (so
cutaway subjects are cast members, named as at render), then per cast member `card_for` follows resolve_cast's
order without making anything or asking the AI: a `model_id` pick > an imported `def` > a person's actor > an
imported person (`imported.person_def`) > the studio body; things: imported (`imported.match` / `crowd_def`, no
height ask) > built-in prop > the prop library (picture `/propimg/<kind>.3d.png` or the sprite, `look_score`) >
"will be designed". Swaps go into the episode's cast entry and `run_episode.resolve_cast` reads them: `model_id`
(an imported model plays it, people too - they move as a whole; a missing id falls back), `form: "sprite"`
(a drawing in this video only), `generated: true` (its own 3D design). `resolve_cutaways` reuses a cast entry named
like the subject (`key`), so a swap on a cutaway sticks. UI: Custom Video's last step `#cw-cards` (`drawCards`,
`W.castPick {who: {looks, set}}` merged into `build()`'s cast), `pickImportedModel(startCat, query)` = a standalone
model picker (category chips, search, Show more; the name is only the first search when it finds something).

## The check after every render (2026-11-26)
`pipeline/review.py` `check(ep, timing, build, mp4, cfg, requested, ffmpeg)`, step 6 of every full render (never
fails it) -> `output/<name>_check.json {time, issues: [{level warn|info, what, shots (1-based), fix?}]}`:
`cutaway_issues` (shorter than `SHORT_CUTAWAY` 1 s; asked for in the episode FILE - `requested_cutaways` - but not
shown), `cast_issues` (made props with `checked: False` and no sprite, Blender's "no free spot" warnings),
`sound_issues` (`sfx_events` closer than `SOUND_GAP`), `stream_issues` (video/audio lengths, > 90 s),
`picture_issues` (the vision model: shots that should show her, 8 per grid, yes/no per frame "visible?" /
"blocked?" - asked for a list of problems it flagged every far-away shot; each flagged frame is asked again alone at
full size and only kept when it says the same - a small top-down shot was a false alarm). Tested on the broken
2 fps storyboard (caught) and the fixed one + three real videos (nothing after the second look). `list_videos`
gives `check`; the card shows ⚠️ N / ✓ checked (`.check-chip`, popup with 🎞 Show the shots); delete moves the json
too. CLI `python pipeline/review.py episodes/<id>.json` (needs the build folder).

## Ideas round (2026-11-26): story weather, holding, faces, regulars' jokes, conversations, her room, reaction sounds, remixes, weekly plan, covers, stats
- **Story weather** (`autodirect.story_weather`, end of `direct(title=, story_fx=True)`; the server passes the
  title): a sad line outdoors gets `rain` (built-in `park` is outdoor, `cafe` indoor, a `new:` place unknown = none),
  a sad line loses festive particles a word gave it (`FESTIVE_FX`: "nobody came to my party" got confetti),
  celebrate/dance get `confetti`; `DAY_ARC` words in the title/script ("a day in the life", "from morning to night")
  set the light day -> sunset (45 %) -> night (80 %) over the lines when no shot sets a light.
- **Holding** (`autodirect.held_things`, after `story_weather`): a `HOLDABLE` noun (cup, book, coin, plush...) with a
  `HOLD_CUES` word up to 4 words before it ("look at this cup", "my lucky coin", "holding a cookie") -> cast
  `{type: thing, looks: "a small hand-held X", held: True}`, a `hold` event on that line's first shot and `vanish`
  on the next line's; at most `MAX_HOLDS` 3, never on cutaway/show lines, someone else's line, or a thing the script
  brings in; a `point` on that line becomes idle (she pointed with the cup hand). Blender: `_held_shots()` -> `HELD`,
  `holding_pose` blends her right arm to (-0.9, 0.15, 0.3, 0.45) = held up in front at chest height (picked from
  storyboards: palm_up_out stuck the arm out sideways, arm_forward / elbow 1.0 brought it to her face) unless the
  shot's move uses that arm (`RIGHT_ARM_ANIMS`); `blender_cast` keeps a held thing hand-sized (`HOLD_MIN` 0.12 -
  `HOLD_MAX` 0.3 m on its biggest side since 2026-12-07; the "show tiny things bigger" rule made the cup 5.5x).
- **Close-up reactions**: expressions `wink` (`Fcl_EYE_Close_R` + MTH/BRW Fun), `blush` (shy smile + two pink discs
  on her cheeks: `VRoidRig.blush`, placed from the `J_Adj_?_FaceEye` bones - 1.25 x eye distance out, 1.75 forward,
  1.15 down - parented to the head bone, scaled in by `face_extras`), `eyeroll` (half lids + the eye bones turned up
  and across over 0.9 s, `eye_up`/`eye_side`, a small head tilt). Eye bones are added outside `BONES` (other
  models: no eye-roll, no warning). In `catalog.EXPRESSIONS` (writer, pickers), `MOOD_WORDS` (wink, blushing, shy,
  unimpressed...). Director `face_closeups`: `FACE_CUES` ("just kidding" -> wink, "aww / stop it" -> blush, "ugh /
  seriously / whatever" -> eyeroll) set the line's expression and a static close-up on the beat with the cue,
  unless the brackets set expression or camera (`_set_expr`/`_set_cam`, removed before returning); never line 1,
  another speaker or a cutaway; `MAX_FACES` 3. Checked in a 540x960 close-up render (`episodes/zz_check_faces.json`).
- **Regulars' jokes**: actors gained `catchphrase`, `gag` (running gag) and `history` (kept by the render:
  `actors.remember(ep)` after the cover - a regular's own speaker lines, last `HISTORY_KEEP` 4 videos, an edit keeps
  it). `writer_note` adds "their catchphrase, said once", "running gag: ..." and "last time (<title>) they said: ...
  a short callback is welcome". Actor dialog: Catchphrase + Running gag fields and a "What they said last" list.
- **Conversations**: template `conversation` (needs a co-star; the writer has them talk TO EACH OTHER, only the
  hook and the last line to the viewer; beat_words 6). Director `conversations(shots, mains)` (mains = "main" +
  the co-star ids from `speakers`; not with one main character): each line of a back-and-forth gets `talk_to`
  (who it answers, else who answers it) - never line 1 or a `TO_VIEWER` line ("comment...", "let me know") - and
  every other line of the run is a two-shot (`both`, unless the brackets chose the camera). Blender `fix_faces(segs,
  who)`: a speaker with `talk_to` turns `TALK_TURN` 0.65 of the way towards them (`_pos_at`). Checked with a
  dev-only copy of her profile as a co-star (`assets/characters/twin.json`, `episodes/zz_check_talk.json`).
- **Her room** (`pipeline/home.py`, set id `home`, "My Room"; hand-built since 2026-12-05 - see "Her room is a ready
  place" below; before that `make()` ran `make_set.create_set(keep_id="home", style="base")`). After every render
  `home.collect(ep)` (Settings `home.souvenirs`, default on) keeps one thing from the video - a cutaway subject
  first, then something she held, then another thing; never people, crowds or explainers - in the recipe's
  `souvenirs` (newest `MAX_SOUVENIRS` 10) and `place()` lays them out at `SPOTS` along the walls inside the wide
  shot, clear of the room's own props (0.9 m), as `souv_<kind>` custom props scaled to ~`SOUVENIR_H` 0.6 m,
  `souvenir: True`. `GET /api/home`, `DELETE /api/home/souvenir/<kind>`. `autodirect.match_set`: `HOME_WORDS`
  ("her room", "home", "bedroom") pick it when it exists. Not made in dev (needs the AI dresser): try it in production.
- **Her reaction sounds**: director `reactions(shots)` (with `story_fx`) puts `react` on the first beat of her own
  lines - surprised -> gasp, laugh -> giggle, think -> hmm, celebrate -> yay, blush -> aww, wave -> nya
  (`REACTION_FOR`), at most `MAX_REACTIONS` 3, `REACTION_GAP` 2 lines apart, no cutaways or other speakers.
  `run_episode`: `REACT_TEXT` is said with `tts()` in her own voice (cached; the cloned voice in production),
  timed by `sound_length` (silencedetect to the first silence: a "Huh?!" take was 0.26 s of voice + 1.4 s of
  silence); the line's `lead` and the shot grow by that + `REACT_GAP`, `react_at` = the old lead, and the clip
  joins the voice mix as `("r<shot>", wav)`. Settings `audio.reactions` (default on). Checked in a dev render
  (`zz_check_react`): the gasp at 0.85-1.09 s, the line from 1.24 s.
- **Variations** (`POST /api/variation {episode, mode part2|kind, template, length}`): a one-idea batch spec
  (`idea.id` None, topic = the title, the template's own or the chosen one, a note with what part 1 said) with
  `variation_of {id, title, mode}` -> `batch.py` writes, directs, saves (`variation_of` instead of `batch`/`idea`)
  and queues the render. Videos: 🔁 Variation (`openVariation`), pill 🔁 Part 2 / Variation.
- **Remixes** (`POST /api/remix {episode, variants: [{set?, look_preset?, language?}] <= 3}`): copies of the
  episode (`<id>_rmxN_<stamp>`), a new set = the script directed again there (`autodirect.direct` with the
  template's pacing; cast merged), a look preset drops the saved `look`, a language drops the translations; all
  carry `remix {group, of, what}` (the original joins the group as "original") and are queued with
  `queue_render` (the render route's job, shared). ⚖️ Compare (`openCompare`): the group's videos side by side,
  ⭐ Keep this one = `POST /api/remix/pick` (`remix.picked`). Tested in dev (Game Boy + Legacy Park remixes).
- **Big text server time limit** (found while testing): a call to it waited the full 5-minute chat timeout when the
  80B model was slow, and it was tried again every 5 minutes - a script hung 10+ minutes. Now `REMOTE_TIMEOUT`
  120 s, then this PC's Ollama, and a too-slow server is skipped `REMOTE_SLOW_SKIP` 30 min; `_remote_alive` (a
  4-second `/api/tags` check, kept 60 s) skips an unreachable server or one without the model at once.
- **Weekly plan** (`pipeline/weekly.py`, Settings `plan {on, day, hour, count, length, drafts}`, default off):
  `server.plan_loop` (a thread started in `main`) checks every 5 min; `weekly.due` = on, that weekday, at/after
  the hour, not yet this ISO week (`build/weekly_plan.json`). Old ideas (> 12 h) are fetched first, then
  `run_weekly_plan` submits a batch: `weekly.pick` = never used / hidden, starred first, newest, one of each kind
  before a second. With Postiz set up and `plan.drafts`, the spec has `drafts: true` and `batch.drafts` waits for
  each render job (`/api/jobs/<id>`, up to 4 h) and calls `/api/postiz/draft {video}` for the done ones (drafts
  only). `GET /api/plan`, `POST /api/plan/run` (Ideas page → 📅 Weekly plan → ▶ Run it now).
- **A/B covers**: `cover.pick` asks the picture model for "best" and "second" (a different frame; else
  `runner_up` = the next score, further away on a tie) and `make` also renders `output/<name>_cover_b.jpg`
  (`cover.json` `b_shot`; an old B is removed when none). `list_videos` gives `cover_b`; 🖼 Cover shows A and B side
  by side (wide) with "📤 I posted A/B" -> `PUT /api/stats/<key> {posted_cover}`. Delete takes the B too.
- **Stats** (`pipeline/stats.py`, `assets/stats/stats.json`, gitignored; 📊 Stats page `pageStats`, nav "Stats"):
  `fetch` (job `stats.py fetch`, `POST /api/stats/fetch`) = Instagram Graph API v21 with Settings `instagram.token`
  (a secret) + `instagram.user_id`: the last 50 media + insights (views, likes, comments, shares, saved, reach),
  each matched to a video by its title's words in the caption (`match`) or linked by hand (`ig_id`); typed views
  (`manual`) work without a token. `summary()` = rows (+ `facts`: kind, seconds from timing.json, set, hook) and
  averages by kind / length bucket / posted cover / set. The Instagram fetch is untested (no token in dev); Postiz
  isn't used for numbers (no analytics in its public API that we use).
- **Production test** (`zz_test_new_features`, 2026-11-26): hold (imported "Gold Coin Stack"), gasp, regular's
  lines remembered, blush, rain at sunset, eye-roll, wink, confetti, night at the end, cover A + B, check clean.
  Fixed after it: a cast person played by an IMPORTED model (an actor of kind imported, `imported.person_def`, a
  card's `model_id`) is a thing in Blender, and the camera only knew speakers with a body track - on her lines it
  stayed on the catgirl and cut her off. `blender_cast` now records a speaking thing's position/facing per frame
  (`seen_at`/`seen_yaw`) and registers `CAST_TRACKS[who]` with `aim_head`/`aim_body` empties on it. Not used for the
  test: the `pokemon` co-star profile (a franchise character - original content only).
- **Who plays people** (the user, 2026-11-26): imported people (the Quaternius "Posed Background Characters":
  static, no animation) are for people who DON'T speak - background, crowds, walk-ons. A speaking cast person is
  always one of your Actors: `resolve_cast` -> `AC.pick` by role, else `actors.side_character(who, looks)` (one of
  your actors, the same one for the same name, a woman for "mom" from `FEMALE/MALE/CHILD_WORDS`), else the studio
  body; `imported.person_def` only when they don't speak; a card's `model_id` is ignored for a speaker. Cards
  (`castcards`, `speaks`): a speaking person shows their actor and a 🧍 One of my actors picker (`pickActor`,
  sets `actor`) instead of 📦 One of my models.
- **T-posed / sideways person models** (the "100 Avatars" Candycane Lady: one mesh, no skeleton, arms straight
  out, facing +X): `p_model` for a person def (`person: True` - imported actors via `actors.imported_def`,
  `imported.person_def`) runs `blender_models.face_front` (shoulder line = the wider horizontal axis at chest
  height; toes = the front; turned to face -Y) and `relax_tpose` (arms out at shoulder height, span >= 0.3 h and
  > 2.2 x the body: each arm turned 1.2 rad down round a pivot just outside the body - the body width measured just
  below the arms, the body itself never moves, the arm root eases over 0.35 x the shoulder distance; shape keys are
  bent too, they hold the real positions). Checked on the Candycane Lady and a posed Quaternius woman (untouched).
- **No role fits a speaker** (the user, 2026-11-26): `actors.side_character` picks only GENERIC actors (kind
  generic: the studio body), and `resolve_cast` plays them with `look={}` so `person_look` gives new colours from
  the name/looks (the same name = the same colours); no generic actor of yours = the built-in generic human.
  Assets → Actors: generic actors in their own group above "Your models" (rigged / imported).
- **Animated imported actors** (the user's Animated Women Pack / Ultimate Modular Men: an armature + clips like
  Female_Idle, Female_Walk, Wave, Interact): `p_model` records the clips that came in with the model
  (`holder["clips"]`); `blender_cast.play_clips` (after a thing's movement is keyed) picks per frame - Idle (or
  Standing), Walk / Run while it moves or on enter/exit/walk/run verbs (`MOVING`), the verb's clip (`CLIPS`: wave,
  clap, jump, sit, angry -> punch, point -> interact...), a "talk" clip (Interact) on its lines when it has one - and
  lays them out as NLA strips (`repeat` = run length / clip length; the last holds). Before, Blender showed the
  file's first clip all video (Mom clapping, the worker's "Death"). Checked in a dev storyboard with the production
  Mom model: a real walk in, idle while talking. Also: `resolve_co_stars` kept dropping the lines of a speaker that
  is a thing - a thing with a person model (`def.person`) keeps them now.
- **Imported people's light**: next to her they rendered dark and muddy (plain Principled colours lit by the sun
  alone; her own materials are flat, cartoon-lit). `blender_models.brighten_person` (in `p_model` for person defs,
  after `face_front` / `relax_tpose`): base colour x1.25, an emission of the same colour at 0.45 (a textured base
  colour feeds the emission), specular 0.15, roughness 0.9. Checked on the production Mom (Female_Dress.fbx).
- `autodirect.cast_kind`: a name one of your actors has (name or role, `actors.pick`) or a `ROLE_PEOPLE` word
  (worker, teacher, neighbour, vampire...) is a person - "+construction_worker ... Construction Worker: ..." was a
  thing, so the catgirl read "Construction Worker: Careful..." aloud.
- Production test with the user's new actors (`zz_test_new_actors`): Mom + Construction Worker play their own clips
  (walk in, Idle, Interact while talking), bright, framed on their lines; a neighbour got the generic Customer in
  new colours. Fixed: with two people already beside her the neighbour went 9.7 m back (`_roomiest` scored
  unlimited clearance) - clearance now counts up to 1.5 m and spots past 3.5 m lose 0.8 per metre (dev build
  check: 3 m, behind and to the side).
- **VRoid actors** (the user, 2026-11-26): Assets → Actors → an actor → Kind "Rigged model" → 📤 Upload a VRoid
  model (.vrm) (`POST /api/actors/<id>/model`, `actors_web._import_vrm_job`): the same `prepare_character.py` as a
  main character into `assets/actors/rigs/<id>.blend` (an older .vrm/.blend is copied to `rigs/.trash` first), the
  actor becomes kind `rigged`, then `character_preview.py --actor <id>` draws `rigs/<id>.preview.png` (served at
  `/actorimg/`). A new actor is saved (as a body) before the upload. Rigged actors were already animated like a
  character (`blender_cast.animate_person` → `VRoidRig`) and speak with the actor's voice; dev build check fine.
- Director moods: a mood word right after a negation (`autodirect.NEGATION`: not / n't / never / no longer, up to
  2 words between) doesn't count (`_says`) - "Just kidding, I'm not mad" got the angry pose in the VRoid Mom test.
- VRoid Mom test (`zz_test_vroid_mom`, production): the rigged actor walks in, talks (mouth, palm-up gesture) and
  is framed on her lines. Fixed: actor rigs got the procedural tail (`VRoidRig(..., {"tail": False})`); the
  park's 45 random trees weren't camera blockers (`PARK_TREES` join `_obstacles`; a tree counts even beside the
  speaker, by the frame's width (~0.25 x distance) not the sight line, and when the lens is within r + 0.6 m) - a
  side shot was half a tree. Create page: 🎬 Make a Batch (`openBatchPicker`: tick fresh ideas and/or type
  topics, then the Ideas page's batch dialog).

## How an episode becomes a video (`pipeline/run_episode.py`)
1. Resolve the **character** profile (`settings.active_character` or episode `"character"`), **co-stars**
   (`resolve_co_stars`), **cast** (`resolve_cast`), **scenes** (`resolve_scenes`: `new:<place>` sets are made now and
   written back), **cutaways** (`resolve_cutaways`), the **set** (built-in code or `sets/<id>.json` recipe embedded as
   `set_recipe`, `embed_set`), render size/fps and voice layers (global < character < episode < shot; a layer with a
   different `engine` replaces the previous ones; `speaker_voice` picks the speaker's own voice).
2. **Voice** per line (`tts()`; engines `local` Chatterbox clone / `edge` / `elevenlabs` / `windows`), cached in
   `build/tts_cache` by hash of text+voice. Local lines are batched (`prefetch_local`) so the model loads once, and
   each take is Whisper-checked and regenerated if words are missing. Emotional shots raise `exaggeration`. Beats
   of one script line (`beat_group`) are voiced once as one take and split by word weight. Voice is loudness-
   normalised to -14 LUFS.
3. Shot durations = max(given, lead + speech + tail_pad); first shot gets `audio.intro`, last gets `audio.outro`
   (per-shot `lead` is used by Blender lip-sync, captions and audio delays - keep them consistent). `talk` = speech
   length, written into each shot.
4. **Blender** (`blender_build.py`, headless) builds set + characters + cast + procedural animation (one keyframe
   per frame) + cameras + particles, renders PNG frames to `build/<episode>/frames`, writes `timing.json`.
   Consecutive shots in the same set = one Blender pass in `build/<ep>/scene<N>/`, frames renumbered into `frames/`.
5. **ffmpeg**: low-res chain (tint, dither/colour-depth, captions via ASS at render resolution so text is pixelated
   too) → nearest-neighbour upscale → blur/fringe/grade/bloom → scanline multiply → grain/vignette/fades → blurred
   foreground wipes at shots marked `wipe`; audio mix = voice + music (5 %, fades) + sound effects (timed to trigger
   words) + ambience loop (switches per scene). Output `output/<episode>.mp4` + `_shots.png` contact sheet (taken
   from the finished mp4). The previous mp4 is kept in `output/previous/` on re-render.

## File map

**Core pipeline**
| Path | What |
|---|---|
| `pipeline/run_episode.py` | The whole render (above). `resolve_*` steps, `tts`, timing, ASS captions, ffmpeg chain, `segments`/`segment_episode` for multi-scene videos. |
| `pipeline/catalog.py` | Shared vocabulary: `ANIMS`, `EXPRESSIONS`, `CAMERAS`, `MOVES`, `CAST_VERBS`, `PERSON_WORDS`, built-in `SETS` (cafe, park) + `all_sets()` (merges ready places and `sets/*.json`, hides `sets/.hidden.json`, gives each a `kind`). Used by Blender, server, director, LLM. |
| `pipeline/settings.py` | `DEFAULTS` (render, look, captions, branding, voice, audio, sfx, ollama, comfy, sets, server, postiz), `LOOK_PRESETS`, character profiles, `layered_voice`, `public_settings` (masks secrets), `write_json` (atomic JSON write - use it for files the app and the user both touch). Saved to `config/settings.json` (deep-merged over defaults). |
| `pipeline/autodirect.py` | The auto-director: `direct()` (script -> shots: beats, walks, cameras, the post passes in order) + the opening walk. Every name of its three modules is re-exported, so `autodirect.X` works for all of them (code and tests use that - keep importing `autodirect`, not the parts). |
| `pipeline/direct_lines.py` | Director part 1, one line: bracket words (`parse_directions`), moods / poses / actions from words, `+name verb` cast (`_take_cast`, `cast_kind`, styles), speakers and labels (`label_speaker`, `bring_labelled`, `fix_labels`), `tidy_line`, beats (`expand_beats_grouped`). |
| `pipeline/direct_places.py` | Director part 2: sets for place names (`match_set`, `auto_set`, `plan_scenes`), the AI scene / cast plans merged in (`add_scene_plan`, `add_cast_plan`), `tidy_events`. |
| `pipeline/direct_story.py` | Director part 3, passes over the finished shots: story weather, poses, fire, mood, held things, `show_topic`, gestures, eye contact, face close-ups, hugs, walk and talk, emotes, reactions, conversations, `auto_header`. |
| `pipeline/blender_build.py` | Blender scene builder. Placeholder rig + `VRoidRig` (maps world-axis pose channels to VRoid bones; ears auto-detected), procedural anims `a_*`, expressions → VRoid `Fcl_*` shape keys, one track per main character (`CO_STARS`, `SPEAKER_POS`, `fix_faces`), cameras `CAMS`, per-shot lighting `LIGHT_KEYS`, built-in sets, walking obstacles (`OBST`, `_route`), `_still` preview mode, `_export_glb`. |
| `pipeline/progress.py` | Job progress: `report(frac, stage)` prints `PROGRESS 0.42 Stage` (the server turns it into `job.progress`/`job.stage` and keeps it out of the log), `FrameWatcher(folders, total, lo, hi)` counts rendered PNGs while Blender runs, `quiet()` mutes nested steps. The web app's top-right bar (`updateQueue`/`drawQueue`/`drawJobPanel`) shows it; click = panel with live logs. |
| `pipeline/fonts.py` | Font lookup for libass (legacy family names). |

**Sets and props**
| Path | What |
|---|---|
| `pipeline/setgen.py` | Set recipes: `generate_random()`, `generate_from_plan()` (Ollama plan → validated layout; unknown props → `propgen`, `liquid` → pool/river/sea `kind: "liquid"`), `generate_air()`, placement zones `_place()` (`showcase` = in the wide shot; sides `far@left`), `_marks_for()`, `place_on_surfaces`, `set_room()`. `THEMES` (cafe, park, bedroom, classroom, arcade, kitchen, living_room, forest, beach, snow, city, desert, space_station, graveyard, candyland) + saved themes in `sets/themes/*.json`; `THEME_WORDS`, `theme_for(plan, choice)`, `theme_list()`. |
| `pipeline/blender_sets.py` | Builds set recipes from ~40 primitive props (`p_<kind>`, front faces −Y), `p_custom` (propgen defs), `p_sprite` (billboard cut-out), `p_model` (imported), `p_balloons`, floors/walls/sky (`_room()`), ComfyUI textures (`textured_panel`, `texture_world_uv`, `sky_backdrop`), `make_thing` for cast. |
| `pipeline/make_set.py`, `set_preview.py` | `create_set()` (also called by run_episode for scene changes): theme → Ollama design (text or picture) → `llm.make_coherent` → new props → layout → optional new ambience slot (`new_ambience`) → ComfyUI textures → preview `sets/<id>.png`. `apply_picture_colours`, `--replace`. |
| `pipeline/opart_set.py`, `blender_opart.py` | Trippy pattern worlds: the recipe (theme "opart") and its animated op-art floor + dome in Blender. |
| `pipeline/wall_pictures.py` | Wall pictures: panel shapes, the crop, the drawing prompts, the look check, where a neon sign belongs. |
| `pipeline/bsp_convert.py`, `bsp_set.py` | Source engine maps (.bsp, Garry's Mod) -> a region as a flat-coloured OBJ + marks + wall obstacles -> a set recipe with `map` (built by `blender_sets.map_geometry`). |
| `pipeline/set_export.py` | Exports a set to `sets/<id>.glb` (+ refreshes its preview) for the 3D view. |
| `pipeline/starter_sets.py` | "Generate 3 Starter Sets": picks ideas from `STARTER_IDEAS` and builds them with make_set. |
| `pipeline/propgen.py` | AI-made props: Ollama designs an object as primitive parts (box/cylinder/cone/pyramid/sphere/rock, pos/size/rot/color/glow) → `clean()` (ground, recentre, gravity `_settle`, size caps) → `assets/props/<kind>.json`, reused by later sets. Recipes embed the defs they use (`custom_props`). `needs_picture(d)` (complex or no parts) → `add_sprite()` (ComfyUI `object_sprite` + `sprite_cut`). `real_size()` asks the real height/width and floor/table/wall. `redraw` CLI for the Assets page. |
| `pipeline/ready_sets.py` | The 114 ready places (hand-placed recipes with stock props; `EXTRA` = props added to the first ones later) -> `assets/ready_sets/`. |
| `pipeline/stock_props.py`, `stock_home/town/nature/fantasy/more/food/house/work/street/wild/play/myth/dream.py`, `stock_art.py`, `stock_preview.py` | Stock props: 1,007 hand-built low-poly things with variants (catalogue, matching, defs; the thirteen extra files add 880), the paintings' pictures drawn in code, their Assets pictures (inside Blender). `assets/stock/` is in the repo. |
| `pipeline/propwords.py` | What a prop name is about: `core_words` / `head` / `simple_kind` (describing words out), `not_a_thing` (weather, sky, surfaces, materials, groups, ideas). |
| `pipeline/sprite_cut.py` | voice-venv (Pillow): cuts a Z-Image object drawn on flat magenta out to an RGBA sprite (edge flood fill, hole cleanup, fringe erosion, crop, ≤128 px). |
| `pipeline/picture_colors.py` | voice-venv (Pillow): sky/middle/ground colours and palette of a picture (scene from a picture). |
| `pipeline/blender_lights.py` | The mood lights' lights (stage spotlight, desk lamp, backstage, sun shafts for `rays`), following her, on while their light is current. |
| `pipeline/blender_puff.py` | Cartoon smoke puffs (shot `puff`) blown from her mouth. |
| `pipeline/blender_events.py` | Big events a line talks about (shot `big`): a wave + flood, a blast, a meteor (quake / blackout are the camera and the lights). |
| `pipeline/blender_hats.py` | Silly hats on her head (shot `hat`): built on the head bone, shown per shot, the propeller spun. |
| `pipeline/blender_fire.py` | Fire: flames on cast things / set props / the ground (shot `fire`, fire-named cast things). |
| `pipeline/blender_fx.py` | Particle effects `FX` (rain, snow, droplets, bubbles, dust, specks, sparkles, embers, petals, leaves, confetti, beams, stars, speed_lines, fireflies, hearts, music_notes, coins, candy, puffs, sprinkles, pixels, bolts, bats, paws). Shared mesh per shape, per-object colour, world-space motion wrapped in a box between each shot's camera (`CAM_POS`) and her. Shot `particles` or the set's default. Runs after the cameras. `effective()` applies `assets/fx_overrides.json`. |
| `pipeline/fx_preview.py` | Looping preview clips of the effects → `assets/fx_previews/<fx>.mp4/.jpg` (stars/fireflies on a night set). |

**Characters, cast, imports**
| Path | What |
|---|---|
| `pipeline/prepare_character.py` | VRM → `.blend` (decimate, 128 px textures, hard alpha cut-out, fog-ready materials with `fog_in`/`fog_out` nodes) + `.report.json`. |
| `pipeline/character_preview.py` | Still preview `assets/characters/<id>.preview.png`; runs after a model import and from the Characters page. `--actor <id>` draws a rigged actor (`assets/actors/rigs/<id>.preview.png`). |
| `pipeline/blender_cast.py` | The rest of the cast, on the global timeline after the main characters: people = `build_catgirl(look, cat=False)` driven by the same ANIMS (they can talk: mouth from `talk`); things = `blender_sets.make_thing` keyframed by verb (enter, crash_in + debris, fall, fly_by, appear, vanish, exit, bounce, spin, shake, hold). `spot()` (beside her, in the marks area, in view, not `hidden()`) → `_roomiest()` fallback (`_gap()` clearance, warns). `attach_to_hand`, `CUT[si]` for cutaways. Warns when a thing has lines. |
| `pipeline/actors.py` | Actor store (`assets/actors/<id>.json`, deleted → `.trash`): extra people, kinds `generic` (studio body dressed with `look`), `rigged` (a .blend - an uploaded VRoid lives in `assets/actors/rigs/`), `imported` (`imported_def`, `person: True`). Matched to cast names by role (`pick`); a speaker no role fits gets a generic actor in new colours (`side_character`). Speaks with its actor's voice (default: picked from the role by `role_voice`). Regulars: `regulars`, `writer_note`, `remember`, `from_cast`. The generic human (`GENERIC_ID`) is built in. Not the main characters (those are in `assets/characters`). |
| `pipeline/imported.py` | Imported asset packs: zip import (safe extraction, nested folders), MDL conversion, Blender measuring, pictures (`make_previews`), `match(kind, looks, setting)`. Index `assets/imported/index.json`. CLI `imported.py import <zip> --pack NAME --license TEXT --source ORIGINAL.zip`, `imported.py previews`. |
| `pipeline/imported_probe.py`, `imported_preview.py` | Inside Blender: measure each model; render a still of each for the Imported tab. |
| `pipeline/blender_models.py` | Loads OBJ/FBX/BLEND models inside Blender (`load_model`, `bounds`, `clear_scene`). |
| `pipeline/mdl_convert.py` | Pure-Python converters: Quake 1 (IDPO v6), Half-Life (IDST v10), Source (IDST + .vvd/.vtx) → OBJ + MTL + PNG. Only tested on self-made files. |

**Audio, AI clients, other tools**
| Path | What |
|---|---|
| `pipeline/local_tts.py` | voice-venv: Chatterbox batch + Whisper QA. |
| `pipeline/sfx.py` | Sound slots (built-in synth recipes, custom slots, trigger words, theme→ambience), `generate_sound()` (Ollama → parametric synth `build_sound`), `suggest()` (custom slots win over built-ins), `list_library()`. |
| `pipeline/openverse.py` | Real CC0 recordings from Openverse for new sound effects / ambience (sfx.generate_sound tries it first). |
| `pipeline/music_gen.py` | ACE-Step via ComfyUI, or ffmpeg chiptune synth fallback → `assets/music/gen-*.mp3`. |
| `pipeline/llm.py` | The AI routing core: `chat` / `chat_json` / `_chat` (cloud OpenRouter, the big server, this PC; limits, spend, traces). Re-exports every name of `llm_lines` / `llm_sets` / `llm_writer`, which call the core as `llm.chat_json` at call time (tests patch it there) - keep the routing in llm.py. |
| `pipeline/llm_lines.py` | What the writer is told (`writer_system`, hook styles, brain rot) and the cleanup of what it writes (`_clean_lines`, `fix_label`, `tidy_writer_lines`, `limit_nya`, `fix_self_names`). |
| `pipeline/llm_sets.py` | Set / scene plans: `design_set` (text or picture), `make_coherent`, `make_theme`, `find_cast`, `find_scenes`, `place_for_title`. |
| `pipeline/llm_writer.py` | The script writer (`generate_script`: research, plan, drafts, score, review), `polish_script`, `translate_lines`, titles, series titles, `social_copy`. |
| `pipeline/visual_plan.py` | Visual-first planning: the plan's show / do / shot per beat written into the script as director words (`apply`, `thing_name`). |
| `pipeline/comfy.py` | ComfyUI client: status/models, `find_server`, Z-Image + checkpoint txt2img, `texture_set(mode=required|auto)`, `object_sprite`, `floor_prompt`, `colour_word`. |
| `pipeline/postiz.py` | Postiz client: `channels()`, `upload()`, `captions()` (`llm.social_copy` + `TRENDY` tags), `draft()` (POST /posts type "draft", one per ticked channel, `settings_for()` per provider; discord needs a channel ID). Since 2026-11-30: `max_tags` (Settings `postiz.max_hashtags` 5: extra, topic, trendy), `first_comment` -> value[1] for `COMMENT_PLATFORMS` (text only; YouTube/TikTok/Pinterest take no extra parts), `cover_for` (Settings `postiz.cover` a/b/frame/off) -> the cover jpg uploaded, media `thumbnail` (Instagram cover_url, YouTube) + `thumbnailTimestamp` ms (TikTok), YouTube settings `thumbnail`; a 400 about thumbnails resends without them; records `stats` posted_cover. When: `next_slot` = `GET /find-slot/<integration>` per ticked channel (the latest of them; Postiz's per-channel Time Slots), stepped a day while `build/postiz_slots.json` (dates this studio already gave drafts - find-slot may not count drafts) has it; none -> tomorrow. `GET /api/postiz/slot` fills the drafts box's datetime-local (sent as UTC ISO `date` -> `--date`); empty = next slot. Facebook: `settings_for` `{post_type: post, title}`. Stats: `draft` -> `stats.remember_postiz` (POST /posts answers `[{postId, integration}]`; the id is kept when the draft is scheduled) -> `stats.fetch_postiz` (in `fetch_all` when Postiz is set up): `GET /posts?startDate&endDate` (state, releaseURL), then `GET /analytics/post/<id>?date=7|30|90` for PUBLISHED ones, at most `PZ_MAX_CALLS` 20 per fetch, oldest first, not within `PZ_FRESH` 6 h (Postiz's hourly limit); labels -> `PZ_LABELS` (`pz_numbers`); fills Instagram's top-level numbers / `yt` only when no token/key of the user's own did, Facebook -> `fb`; `{missing: true}` = Postiz has no releaseId. Discord: `pipeline/zipline.py` (Settings `zipline {url, token (secret), expires, folder}`; v4 `POST /api/upload` header `authorization`, multipart `file`, chunked `/api/upload/partial` over 90 MB; links kept in `output/zipline.json` by name/size/mtime); `folder` may be a NAME (`folder_id` looks it up in `GET /api/user/folders`; an unknown one lists yours - the user typed a name and got E4001 Folder not found); Zipline drops the connection when it refuses an upload, so Windows only says 10053/10054 (`CutOff`): `upload` checks the token first (`check`), retries a cut-off upload in 4 MB pieces, then `why_cut` sends the file's first 32 KB with the same options to get Zipline's own error (an accepted test piece is deleted again: `DELETE /api/user/files/<id>`) or concludes it's the size - `postiz.discord_link` puts the link in a Discord draft instead of attaching; `POST /api/zipline/link {video}` = the Videos page's 🔗 Link, `GET /api/zipline/check`. Videos page filters (`VID_FILTERS`, localStorage `lp_vidfilter`): `list_videos` gives `postiz` {platform: state} from stats' `pz` (DRAFT until a Stats fetch sees QUEUE/PUBLISHED) and `zipline` (the link when `output/zipline.json` has that file at the same size). Untested against a live Postiz (no key in dev): `tests/test_postiz.py` mocks it. Base `<url>/api/public/v1`, header `Authorization: <key>` (no Bearer). **Drafts only - never schedule/publish.** |
| `pipeline/review.py` | The check after every render: missing/hidden her, short or lost cutaways, weak props, sounds, streams, the fact check's findings. |
| `pipeline/factcheck.py` | Fact check before the render (Quick facts, Myth or fact): claims -> Wikipedia -> local judge -> `build/<name>/facts.json`. |
| `pipeline/randomvid.py` | The 🎲 random-video cards for the server (idle auto-make), as batch items with a `"random"` part. |
| `pipeline/autopick.py` | Choices for videos made without you: a regular guest by topic, the least used kind, reuse a set or make one. |
| `pipeline/castcards.py` | "Who and what appears" cards (`POST /api/castcards`; was Custom Video's, no UI uses it since 2026-12-13): what plays each cast member / cutaway, no AI. |
| `pipeline/batch.py` | Batch from Ideas: several ideas -> one video each through the studio's own API. |
| `pipeline/sentence_text.py` | Big sentence text (captions style `build`): word roles, placing, timing, ASS lines, when the sparkle plays. |
| `pipeline/transitions.py` | The silent transitions after each script line in `build` videos (smear filters, falling blocks). |
| `pipeline/desktop.py` | Desktop meme videos: her picture in a window on a made-up desktop (PurrOS), drags, dialog boxes. |
| `pipeline/phone.py` | Phone mode: lock / home / call screens of a made-up phone round her picture, and her texts as notifications. |
| `pipeline/hyperphone.py` | The lock screen + her texts as a HyperFrames page rendered to see-through frames (falls back to phone.py's drawing). |
| `pipeline/cover.py` | The Reel's cover picture: best frame (vision pick from a grid) + title in the video's look. |
| `pipeline/gif.py` | Video → GIF: palette from all frames, Sierra dithering; keeps under 10 MB by stepping down fps, then size, then colours. |
| `pipeline/templates.py` | Kinds of video (`TEMPLATES`: what_if, how_it_works, quick_facts, mini_story, top_five, myth_or_fact, this_or_that, guess_what, conversation): title starts, writer rules, tone, line range, director `pacing()`. Never the look. |
| `pipeline/ideas.py` | Trending sources → family-friendly ideas (`gather`, `BLOCK`, `pick_ideas`), the ideas DB `assets/ideas/ideas.json`, `mark_used`. |
| `pipeline/weekly.py` | Weekly plan: `due()`, `pick()` (fresh ideas, starred first, mixed kinds); `server.plan_loop` submits the batch (+ Postiz drafts). |
| `pipeline/ytpost.py` | ▶ YouTube uploads: OAuth connect, resumable upload, thumbnail, first comment, daily quota. |
| `pipeline/ttpost.py` | 🎵 TikTok drafts: OAuth connect (PKCE, rotating refresh token), chunked inbox upload, status. |
| `pipeline/igaudio.py` | 🎵 Songs from Instagram's library: search, your list, which one a Reel gets. |
| `pipeline/story_editor.py`, `script_fix.py` | The plan (one problem, one object), the cold read + rewrite, best-of-several for auto-made videos; 🪄 Make it better. |
| `pipeline/fbpost.py` | 📘 Posting to the Facebook Page (a video post or a Reel) with the Instagram section's EAA token. |
| `pipeline/schedule.py`, `web/schedule_web.py`, `web/js/calendar.js` | 📅 The post calendar: scheduled posts per platform (Instagram now), the clock thread, the Calendar page. |
| `pipeline/stats.py` | 📊 Stats: Instagram Graph API fetch (token from Settings), title matching to videos, typed views, `summary()` averages. |
| `pipeline/missed_places.py` | Places videos asked for that no ready place / map fitted (counted, merged, shown on Sets -> Made sets). |
| `pipeline/pet.py` | Her cat: built from parts from Settings `pet`, brought into the shots set in her room (appears, own shots, held, patted, reacts). |
| `pipeline/home.py` | Her room (set `home`, a hand-built ready place): `load` (the room + souvenirs), `collect` (a souvenir after each render), `place` (shelf, then floor), `use_ready` (an old AI-made room -> the hand-built one). |
| `pipeline/animlib.py`, `animgen.py` | Animations as data (pose vocabulary `ARM`/`HEAD`/`BODY`, `library()`), and the maker: Ollama writes one, `check_render` + vision score, `ensure(word)` for unknown bracket words. |
| `pipeline/set_bases.py` | Set style A: 12 hand-built bases with palettes, wall pieces and slots; `dress()` (one AI call), `_Picker`, `palette_pass` (style B). |

**Web app**
| Path | What |
|---|---|
| `web/server.py` | Stdlib HTTP server + job queue, REST API, Range-capable media, optional PIN (cookie; localhost exempt). Queue `LANES` = `render` (videos) / `scene` (set jobs: make_set, previews, 3D views, starter sets) / `other` (props, fx, music, sfx, imports, character previews, Postiz, GIF, voice tests); one job at a time per lane, `lane_of()` picks it from the job kind. `remember_look`, `AREAS` / `ROUTES` (most `/api/<head>` areas live in `web/*_web.py`), `POST /api/jobs/<id>/retry`, `POST /api/server/restart` (starts a detached copy that waits for the port). |
| `web/js/icons.js`, `icons_data.js`, `web/fonts/` | Emoji in labels -> lucide line icons at run time; the three fonts (Inter, JetBrains Mono, VT323) with their licences. See "The web app's look". |
| `web/js/*.js`, `style.css`, `index.html` | Vanilla SPA (no build), one file per page (see Code split: load order matters only for load-time code). Pages: Create (the video editor: `create.js` pageCreate / scriptPanel + `videos.js` editorPage + `vtimeline.js`), Ideas, Sets, Assets (tabs Props / Sprites / Imported / Actors / Animations / Effects / Music / Sounds; `#audio` still routes to Music/Sounds), Videos, Stats, Characters, GIF, Settings. Dialogs: `openModal({title, body, buttons, wide, onOpen})`, `uiConfirm()`, `uiPrompt()` - use these, never `prompt()`/`confirm()`. Mobile layout ≤760 px; PWA manifest + icons (`web/make_icons.py`). Create-page state is `CS`. |
| `web/js/vtimeline.js` | The video editor (one screen): player, panel column + inspector, tracks in seconds, playhead, drag / trim / split / merge / add / undo, previews. |
| `web/js/actors.js`, `actors_web.py` | Assets → Actors tab UI (loaded after the page files; generic actors grouped first) and `/api/actors` (+ `guests`/`keep`, `POST /api/actors/<id>/model` = VRoid upload → `assets/actors/rigs/`, previews at `/actorimg/`). |
| `web/make_web.py` | `/api/ai` (titles, script), `series`, `batch`, `scenes`, `autodirect`, `variation`, `remix`, `factcheck`, `castcards`, `preview`, `translate`. |
| `web/videos_web.py` | `/api/episodes` (+ the editor's `apply`), `render`, `videos` (list, rename, delete, cover), `stats`, `zipline`, `postiz`. |
| `web/sets_web.py` | `/api/sets` (list, generate, regenerate, picture / pattern / map sets, layout editor, 3D), `themes`, `comfy`, `home`. |
| `web/assets_web.py` | `/api/assets` (props, fx; `assets_api`), `props`, `music`, `sfx`, `voices/edge`. |
| `web/characters_web.py`, `web/settings_web.py` | `/api/characters` (profiles, VRM import, previews, voices); `/api/settings`, `ollama`, `fonts`. |
| `web/ideas_web.py` | `/api/ideas` (list, fresh, fetch job, own ideas, star/hide, titles). |
| `web/anims_web.py` | Assets → Animations: `/api/anims` (list, make job, delete → .trash), pictures at `/animimg/`. |
| `web/cloud_web.py` | Cloud AI (OpenRouter) for Settings: `/api/cloud/models` (picker list, cached), `/api/cloud/check` (key + credit). The calls themselves: `llm._chat` → `openrouter_chat`. |
| `web/trace_web.py`, `web/js/logs.js`, `pipeline/studiotrace.py` | The 🔎 Logs page: every AI prompt / answer, picture prompt, voice line, Blender / ffmpeg run, step and log line per job (and the app's own AI calls). |
| `web/status_web.py` | The status dot in the top bar: `GET /api/status` = parallel checks (Ollama, big server, ComfyUI, Blender, ffmpeg, cloned voice tools, disk, job queue, ideas DB, page errors), each ok/warn/bad with a fix. |
| `web/jobsave.py` | 🔁 Open jobs saved while the studio runs; after a restart offered again (resume / dismiss). |
| `web/proctree.py` | A job's process tree: `tree`, `suspend` / `resume` (pause), `kill` (stop) - the job panel's ⏸ / ⏹. |
| `web/make_icons.py` | Makes the PWA icons (voice-venv / Pillow). |
| `web/imported_web.py` | `/api/imported` (upload, models list, delete). |
| `web/episode_edit.py` | Video editor save (`POST /api/episodes/<id>/apply`): cast model choices, camera marks fixed per scene. |
| `web/gif_web.py` | `/api/gif`; uploads → `output/gifs/uploads/`, results → `output/gifs/`. |
| `web/storage_web.py` | `/api/storage` (GET sizes, POST `clean` frames/previous/trash) for Settings → Free up disk space. |
| `web/viewer.html` | 3D view (three.js from unpkg, orbit by drag, zoom by wheel); loads `/api/sets/<id>/model.glb`. |
| `web/logs.py` | Terminal + `logs/server-YYYY-MM-DD.log` (IP, browser, method, path, status, ms, changed fields with secrets masked) + `logs/jobs/<id>.log`. Routine polling/static files stay out of the terminal but are in the daily log. |
| Other API | Assets: `/api/assets/props` (GET list + usage, PUT edit, POST `<kind>/redraw`), `/api/assets/fx` (GET, PUT/DELETE overrides, POST preview job); images at `/propimg/`, `/fxprev/`, `/charimg/`. Postiz: `/api/postiz/channels`, `/captions`, `/draft` (job). Set layout: `GET/PUT /api/sets/<id>/layout`. |

## Data formats
- **Episode** (`episodes/<id>.json`): `title`, `set`, `start` (mark), optional `character`, `co_stars`, `cast`,
  `look_preset`, `look`, `captions`, `branding`, `music` (path or `""` = none), `ambience` (`auto`/slot/`""`),
  `voice`, `language` (output language, default `settings.language`), `translations` (`{lang: {english: text}}`,
  checked by hand), `script` (the text it was directed from - kept so directing again doesn't lose the `[directions]`),
  `shots[]`. The web app gives every new video a unique id (title slug + stamp). The first render stores
  the look/captions/branding into the file (`server.remember_look`) so later global changes don't alter old videos.
- **Shot**: `line`, `camera` (+`zoom`), `move`, `action` (+`to` mark or `[x, y]` for `*_to`, `face`, `times`,
  `height`, `turns`), `expression`, `duration`, `voice` (e.g. `{"exaggeration": .9}`), `sfx` (name, list, or `""`;
  missing = auto), `sfx_at`, `sfx_volume`, `actions[]` (multi-action), `particles`, `set`, `events`, `cutaway`,
  `speaker`, `beat_group`, `wipe`, `light` (day/sunset/night/dawn - the sun and world colour change from that shot
  on), `listen` (anim for non-speakers), `both` (a two-shot of everyone). `talk`/`lead` are written by run_episode.
- Vocabulary (`catalog.py`): anims idle, turn, walk_to, run_to, sneak_to, jump, wave, surprised, sad, angry, think,
  laugh, dance, spin, celebrate, nod, shake_head, point, stretch, sit, look_around, scared, blow_kiss, clap, bow,
  sneeze, facepalm, shiver, float_up, land, fall, float. Cameras wide, medium, closeup, side, low, high, dramatic,
  back, macro (eyes), tiny (small figure, big scene), silhouette. Moves static, push_in, pull_out, orbit, follow,
  shake. Expressions neutral, happy, surprised, angry, sad, smug, scared.
- **Main characters / speakers**: episode `co_stars` = character ids (or `{"id", "start"}`); `resolve_co_stars`
  loads full profiles. A script line `Ethan: …` (character name or id, or a cast person's name) sets shot
  `speaker`; no speaker = the episode's character. Each main character is its own track in Blender; non-speakers
  idle (or `listen`) and turn to the speaker. Cast people can speak too, with their actor's voice: anyone in the
  episode's cast or brought in with `+name` in the script's brackets (if `cast_kind` says person). Things can't.
- **Beats**: Create → "Cut to a new shot every few words" (`beat_words` 4, default on) splits long lines into
  shots of ~4 words (cut at punctuation), so the camera cuts every 2-3 s like the reference videos. Every 3rd beat
  she walks (`walk_every`), every 4th cut gets a blurred wipe (`wipe_every`). Picking two or more places on the
  Create page (`beat_sets`, can include `new:<place>`) rotates the set per script line.
- **Cast**: episode `cast` = `{name: {type: person|thing, looks, look?, height?, prop?, def?, start?, actor?}}`,
  shot `events` = `[{who, do, from?, to?, at?, duration?, sfx?}]`. Verbs in `catalog.CAST_VERBS` (+ any anim for
  people). `resolve_cast()` fills `look`/`height` from the description, designs things via `propgen`, and turns a
  `thing` whose looks say "human" into a person.
- **Scenes**: shot `set` (another set id, or `"new:<place>"` = made at render, ids written back). Script syntax
  `[@ place]` (lasts until the next `@`); `match_set` reuses sets by name/description words (generic words
  ignored); `add_scene_plan` merges `llm.find_scenes` (AI picks are verified; needs a move verb).
- **Set "auto"** (Create → Set → ✨ Auto from the title): `auto_set(title)` → `llm.place_for_title` → `match_set`
  or `"new:<place>"`. Resolved by the script/autodirect endpoints (response `set`, the UI switches the dropdown) or
  at render by `resolve_scenes`.
- **Cutaways**: shot `"cutaway": "<what to show>"` (script `[cutaway: …]` / `[cut: …]`, the 📷 field, or
  `llm.find_scenes` "cutaways"). `resolve_cutaways` makes a cast member (reused by name) + an event with
  `cutaway: true` and a verb from the words (flying → fly_by, falling → fall, marching → enter, else appear).
  In Blender she's scaled to ~0 for that shot (voice-over), the subject stands where she was, `CUT[si]` frames it by
  the sprite's drawn size, and it vanishes after the shot.
- **Floating / holding**: `float_up` raises a persistent altitude (`alt0/alt1` on segments, `start_alt`;
  `airborne()` adds height + dangling legs + right hand up), `land` ends it. Cast verb `hold`: the thing follows her
  right hand (COPY_LOCATION, `attach_to_hand`, `RIG.hand`) until its next event. Built-in prop `balloons`.
  autodirect: balloon lines → `+balloons hold`, `FLOAT_UP` (about her) → float_up, `LANDING` → land ("pop" vanishes
  the balloons); ground-only actions become idle while airborne.
- **Air sets** (`"air": sky|space|underwater|core`, `"motion": fall|float`): no ground, props float in a 3D column
  and (falling) stream upward, wrapped; shadows hidden; shots become `fall`/`float`. Plans with `where: "air"` +
  `air_kind`.
- **Set recipe** (`sets/<id>.json`): `indoor`, `light` (day/sunset/night), `palette`, `floor`, `fog`, `room`,
  `props[]` (`kind`, `pos`, `rot`, `z`, `scale`), `custom_props`, `marks` (walkable places → "Starts at"/"To"),
  `ambience`, `particles`, `texture_prompts`, `textures` (slot → `sets/<id>/<slot>.png`), optional `air`/`motion`.
  Positions in metres, rotation in radians.
- **Character** (`assets/characters/<id>.json`): `name`, `about` (fed to the script AI), `model` (.blend), `voice`,
  `tail*`, `camera_scale`, optional `ear_bones`. Import one on the Characters page (VRM → `<id>.blend`); a reference voice goes to `assets/voices/<id>.wav`.
- **Sounds**: `assets/sfx/builtin/*.wav` (synthesised), `assets/sfx/custom/<slot>.<ext>` (+ `.json` if generated),
  `assets/sfx/custom_slots.json`. **Music**: `assets/music/`.
- **Videos**: `output/<id>.mp4` + `_shots.png`; `output/labels.json` (display names from Rename);
  `output/previous/` (earlier versions, listed with an "Earlier version" tag, can go to Postiz as drafts);
  `output/.trash/` (deleted). Re-rendering a changed script from the Create page makes a NEW video
  (`CS.rendered`/`CS.keepId`); ✏️ Edit on the Videos page (`openVideoEditor`) keeps the file.

## How the bigger systems fit together

**Prop priority (since 2026-12-04): imported model > stock prop > imported stand-in > on demand (library, Made 3D, AI shapes); no new sprites.** The notes below predate stock props.
- `imported.match()` is checked first wherever a prop is needed (`propgen.design`, `setgen.generate_from_plan` -
  imported kinds get the key `imp_<kind>` so the built-in of the same name isn't used - and `resolve_cast`).
  Matching: at least half of the kind's words must be in the model's file or folder name. Imported props render
  through `p_model` (normalised to their height, on the ground).
- Generated props are a 3D model OR a 2D sprite, never both (the user, 2026-11-25): `propgen.shown_as_sprite` /
  `needs_picture` = no parts, or `complex` (= sprite form). `complex` is set ONLY by a clear look-check fail
  (`look_checked`: best score after the redesign < `SPRITE_BELOW` 3 - a 3-4 "bit off" stays 3D; the 4B judge gives
  most fine props 3-4, which had made 45 of 60 dev props flat) or the Assets page (🖼 Make it a sprite = `redraw`
  sets `complex` + `form: "sprite"`; 🧊 Use the 3D model = PUT `form: "3d"`). The AI's own "complex" guess is
  ignored (`clean()`), and `library()` turns old guessed / 3-4-score ones back into 3D on load. Only sprite-form
  props get a ComfyUI drawing (cast things, old set props and cutaways no longer get one; cutaways no longer swap a
  3D model for its drawing). Explainers: a closed drawing only when its look score < 3. `p_custom` uses the parts;
  the sprite (billboarded per shot camera with LOCKED_TRACK) only for sprite form. Library form changes reach sets
  (`embed_set`) and older episodes' cast copies (`resolve_cast`). The look check's render is kept as the 3D prop's
  picture (`assets/props/<kind>.3d.png`, `/propimg/`). Assets has two tabs: 🧊 Props (3D) / 🖼 Sprites (2D)
  (`prop_info["form"]`). Small "table" things go on tables/counters.
- Library edits (Assets → Props) win over the copies embedded in sets (`run_episode.embed_set`).
- Imported packs: `assets/imported/packs/<pack>/` (originals), `_converted/` (MDL → OBJ), `previews/<id>.png`.
  Deleting a pack moves its folder to `packs/.trash`.

**Making a set** (`make_set.create_set`):
1. Theme: `setgen.theme_for(plan, choice)` - `auto` (THEME_WORDS in the idea), `random` (free AI layout, can be
   odd), `generated` (`llm.make_theme` writes one and saves it to `sets/themes/`), or a theme id. A theme's props
   replace the AI's prop list, and its `floor` and `room` apply. Picture scenes always use `random` (or the
   picture's own objects get swapped out).
2. Plan: `llm.design_set` (text) or `design_set(image=...)` (vision model). Every plan goes through
   `llm.make_coherent`: climate-matched ground/colour and weather particles (no snow in a desert).
3. Room size: `set_room("small"|"medium"|"large")` = 7×6, 10×9, 14×12 m, stored as `recipe["room"]`.
4. Picture input: `apply_picture_colours` (Pillow colours → sky/walls/ground and `_floor_for`). `"side":
   left|centre|right` becomes a zone `place@left` (`_place_hint`); `_place` keeps only spots on that side.
5. Textures (ComfyUI mode Required / Only when needed / Off): `comfy.floor_prompt(recipe)` = ground type + colour
   name + the scene's description.
6. Ids: name slug + `seed % 10000`; a new set never overwrites an existing file (`_2`, `_3`... is added).
   Regenerate: `--replace <id>` backs the old files up to `sets/.trash/replaced-<id>-<stamp>/`, then builds under
   the same id. The popup sends idea, name, theme, room, ground, light, AI, textures, seed.
7. Map editor (Sets page): drag/turn/resize/add/remove props via the layout API; the old recipe goes to
   `sets/.trash/layout-...`.
8. 3D view: `set_export.py` runs `blender_build` with `_export_glb` and `_still`; shown in `web/viewer.html`.
- Built-in Cafe / Park (`catalog.SETS`, hand-placed in `blender_build.set_cafe/set_park`) can't be
  regenerated; they keep their ids because old videos use them.

**Create page "Make a whole video"** (🎲 Make a random video): `openMakeWizard()` - a popup with a little magic
animation (`mwMagic`) between steps and three random cards per step (🎲 Three more, ← Back): place, topic, vibe
(the script tone), guest, time ("day turning into night" asks for [sunset]/[night] changes), length (lines), then an
optional typed note. `MW_STEPS` holds the card lists, `MW_LIGHT` maps the time to the set's light. Then: titles
(theme = topic) → script (tone + extra = place/guest/time/note) → a new set (idea = place + title) → direct →
render. CSS `.mw-*` in style.css (respects prefers-reduced-motion).

## Gotchas learned the hard way
**Tooling / Windows**
- Don't patch files through bash heredocs that contain `\n` / `\b`: escapes turned into real newlines/backspaces
  (broke app.js and a regex), and exact-match patches silently stop matching. Write patch scripts with the Write
  tool, or use Edit. Most files use CRLF (Python's `write_text` on Windows writes CRLF); a few are LF. Both
  work - Git Bash `grep $'\r'` did not detect them reliably, so check line endings from Python.
- PowerShell `Out-File`/pipes add a UTF-8 BOM - read JSON with `utf-8-sig`; prefer temp Python scripts over long
  `python -c` one-liners (quoting breaks).
- Windows Application Control can block DLLs in `tools/voice-venv` (a sklearn `.pyd` broke a render). That's a
  security policy - report it, don't work around it.
- `Stop-Process` on the user's processes was refused by the auto-mode classifier until the user said so. Ask first.
- Each set build runs in its own process, so a batch picks up code changes made mid-batch.
- Console windows popping up on the desktop: a server with NO console (the old `restart_app` used DETACHED_PROCESS)
  makes every console child (job scripts, Blender, ffmpeg) open its own window. Jobs now start with
  `server.NO_WINDOW` (CREATE_NO_WINDOW) and a restart gets a hidden console instead of none.

**ffmpeg**
- `blend` multiply must run on `gbrp` inputs (YUV turned everything green); `bandpass` needs `width_type=h`
  (default unit is Q → near silence); escape commas in expressions or wrap in quotes.
- libass matches the **legacy** font family name (nameID 1, e.g. "Arial Black"), see `fonts.py`.
- Never end an audio mix with a bare `apad` (an endless stream): ffmpeg 9 makes audio far ahead of slow video
  filters until "Cannot allocate memory", and `-t` doesn't stop it (a reel came out as 1.6 s of video + 704 s of
  audio). Use `apad=whole_dur=<length>`. Spot broken videos by comparing stream durations with ffprobe.
- Never run two ffmpeg processes writing the same output (a corrupt 98 MB mp4 with invalid NAL units). A `timeout`
  around a foreground ffmpeg kills the shell, not always ffmpeg - check `tasklist` for orphans.

**Blender**
- Blender 5.x: `Material.use_nodes` is deprecated (wrapped in try); `action.fcurves` is gone - don't touch fcurves.
  VRoid rig is T-pose; arms are rotated down via `arm_down`. Bone-parenting helpers need `matrix_parent_inverse`.
- Soft alpha on 128 px textures + 1-sample EEVEE dithering = sparkling edges → hard alpha cut-out (GREATER_THAN 0.5).
- Constraint influence keys: always key BOTH ends of an on/off span (f0-1, f0, f1, f1+1) - Blender eases between
  keys, so a lone 1 … 0 pair fades over the whole video (balloons drifted to the floor, sprites half-turned).
- A flat mesh built with `bmesh` has no material slot - add `me.materials.append(None)`. Check stderr as well as
  stdout for tracebacks.
- Blob shadows are NOT parented to the character (it rose on jumps): `make_shadow`/`write_shadow` keep it on the
  ground and shrink it with height. Cast uses the same helpers.

**Animation** (`blender_build`)
- Anims `a_*` set pose channels, then `secondary()` (breathing, blinks, talk gestures when `p["calm"]`), then
  `Smoother` springs every joint channel (`SPRINGS`: follow-through, and it blends one action into the next - `env()`
  only ramps at the very start/end). Locomotion sets `raw_legs` so feet don't slide; steps are driven by distance
  (`stride`). `leg_ik()` bends knees whenever `bob < 0` (`no_ik` for sit). The VRoid elbow only bends forward: use
  `rot` (upper-arm rotation) to raise a forearm (wave, celebrate) - a straight arm raised sideways reads as a T-pose.
  `shift` = weight shift. Showcase every anim with a wide/medium grid before claiming animation changes look right.
- Walking: `OBST` = floor-prop footprints of the generated set (radius from `custom_props` or `setgen.PROPS`; props
  above 1 m skipped). `resolve_pos` pushes marks out of props (`_clear_of`, `WALK_MARGIN` 0.55 m); a move is split
  into legs round obstacles (`_route`, `_pieces`) with the frame count unchanged.

**Framing / layout**
- The 9:16 wide shot only sees about |x| < 0.36·(y+6) - props in the `ring` zone are mostly off-frame, which is why
  signature props go to `showcase` first. A vertical medium shot sees only ~±1.5 m beside her, so cast land close to
  her or further back, never behind someone (`hidden`). Big AI props (cars ~2.5 m) only partly in frame - accepted.
- `CAMS` offsets are world-space (camera on the -y side): right for her (she talks to the camera), wrong for
  anyone else - a speaking co-star/cast member's offset is turned by their facing (`TRACKS`/`CAST_TRACKS` `"yaw"`)
  and swung round when she stands in the way. `blender_cast.spot()` reserves a place (`TAKEN`) - peeks must use
  `claim=False` or the real call collides with its own reservation. Placement and the walking routes both use
  `OBST` (generated sets' props, or `BUILTIN_OBST` for Legacy Cafe/Park).
- Side zones use `@`: `far@left`. Not `_left`/`_right`: `wall_left` and `hang_left` are real zones.

**AI models**
- Ollama models invent prop names and write `walk_to_center` as one token - both handled; keep validation. Unknown
  props are designed as new props (max 4 per set); before that, a plan with <2 known props silently fell back to a
  random set ("lava pit" became a beach). The deepseek model's spatial sense is weak - `propgen.clean()` repairs it.
- The vision model and Ollama plans sometimes return objects where strings are expected - check types before using a
  value as a dict key (`llm.make_coherent`).
- Z-Image draws fake lettering unless the prompt says "no text". ComfyUI ignores hex colours - use colour names
  (`comfy.colour_word`). A ground prompt built only from the description lost the ground type (snow came out sand).

## Working with this user
- Windows + PowerShell; give commands as PowerShell. They use the web app (often from their phone) while you work,
  so settings/profile files may change under you - treat on-disk state as theirs (e.g. their global look preset
  may be a custom one on purpose; the Game Boy preset was removed on 2026-12-11 - the "gameboy" tint is still in Look).
- **No test renders or long encodes unless they ask.** They check videos themselves in the UI. Code-only changes
  are fine; say what was not run. When they do ask for verification: render, inspect frames/contact sheets
  (`output/*_shots.png`), measure audio (`volumedetect`/`astats`), drive the web app in the browser pane (also at
  mobile size), and say plainly what wasn't tested.
- **Never hard-delete user assets.** Removals go to `.trash/` folders (episodes, sets, music, sfx, props, actors, characters (`DELETE
  /api/characters/<id>` → `assets/characters/.trash/<id>-<stamp>/` with its voice; never the active one),
  packs, videos) or `sets/.hidden.json` for code-built sets; replaced models/voices get timestamped backups.
- Stopping processes, restarting the live app and deleting anything need an explicit go-ahead.
- Keep manual paths alongside AI ones (they write scripts by hand too). AI helpers must degrade gracefully when
  Ollama/ComfyUI are offline (except ComfyUI "Required" mode, which should fail loudly).
- Original content only: their own character, sets and royalty-free/generated audio; no copyrighted characters.
- The audience is adults (2026-12-03, no switch): swearing, drinks, smoking, dark humour, innuendo and crude meme
  humour OK (loosened the same day).
- Decisions they made (keep): music 5 %; voice -14 LUFS; intro/outro breathing room with fades; pixel captions
  2 words at a time, colour-cycled; no sound effects on transitions/wipes; "N64 Haze" look matched to their
  reference video; no procedural tail on the catgirl; every video = new episode; Postiz = drafts only.

## Reference videos (the style target)
- `Miori miorixox … (2).mp4` (68.6 s, 720×1280, ~-14 LUFS): fast cuts every 2–3 s, 1–3-word captions, coloured
  words, title card, atmospheric backdrops, eye close-ups, flashes.
- `… (3).mp4` (44 s, 716×1274, -14.1 LUFS): one town street throughout, single white words with outline, tracking
  shots, blurred brown wipes, day → dusk → night → dawn lighting.
These drove the beats, `macro` camera, wipes and per-shot `light`.

## Plans that stay on topic (2026-12-12, production "What if John Lennon never existed?" - a Fake lore script about a
jar of his nose; the user: "All four"; `tests/test_plan_on_topic.py`; NOT yet run with the real model)
- `llm_writer.topic_share(plan, title, facts)` = the share of plan beats sharing a word with the title or a name in
  the facts, or pointing back at it (he / it / they); under `OFF_TOPIC` 0.5 -> `plan_script` once more with "your last
  plan left the topic: only N of M steps..." in its notes, kept when it scores higher (the Lennon plan: 0.4).
- `names_someone(title)` (capitalised words after the first; in a Title Case title a run of 2+): made-up kinds look
  the title up too. `research` accepts a singer / band / film page when its name is in the title (`named_in_title`) -
  `NOT_A_SUBJECT_PAGE` refused "John Lennon was an English singer".
- `game_rule(what_if=)` (a title starting "What if"): the game is the most interesting REAL consequence pushed a step
  further each beat, not "everyone treats <a small problem> like <something huge>" (it made the Lennon one "a missing
  body part").
- Fake lore: `[hold: bag of X]` only when the subject is a thing to hold; a person / band / place / event opens on the
  legend's boldest claim, never a person or body part in a jar.
- **Step names said out loud** (Haiku's one script, 2026-12-12: "Pip: So what's the big question here?" - a better
  model follows the plan too literally): `llm_writer.NO_ROLES` in the plan and draft prompts (never say hook / stakes /
  big question / head fake / re-hook / punchline - do the step), `role_lines` (`ROLE_SAID`) costs a draft 2 points a
  line and names the lines in the review's notes. The traces showed the user's "cloud test" was mostly
  `deepseek/deepseek-v4.1-flash` (19 scripts) = the same model as local; Haiku 5.5 wrote one script.
- **Jealous-thoughts review** (production `why_do_jealous_thoughts_feel_so_intense_k3a32`, written by Haiku 5.5 -
  clear script, poor extras; the user: "all three"): `direct_story.SHOW_STOP` gained verbs that look like plurals
  (does, goes, has...: "So why does a thought" brought on a Made 3D doe, kept as a souvenir); `SHOW_RULE` = show only
  an object the line NAMES, never a symbol for a feeling (cracked cup, lock), most beats of a feelings / ideas topic
  show nothing; `visual_plan.apply` drops a planned thing its line doesn't name (`direct_story.named_in`) and, when a
  planned thing isn't brought on, its `do` too ("clips the papers" became a made-up "clips" pose); template
  `scenes: "stay"` (Deep theory) wins over the request's scenes and `llm_writer.stay_put` strips "[@ ...]" from the
  finished script (a draft's "[@ a quiet room with an empty chair]" became the Vending Hall).

## Overnight review fixes (2026-12-12, 123 auto-made videos; `tests/test_overnight_1212.py`; NOT yet rendered)
- `llm_lines.tidy_writer_lines` drops the plan's "(on screen: X)" notes copied onto lines (read aloud in 5 videos) and
  lines left as only "Pip:"; `fix_label`: a label starting with `SAID_STARTS` (think, enter, imagine...) or holding
  it / this / that / me / us is said with a comma ("Think about it:" was cast `+think_about_it`).
- `llm_writer.SHOW_RULE` has no example objects (binder clip / phone charger / bed with wheels were copied into 14 lines).
- `direct_story.vice_of`: "smoke" alone needs a cigarette / vape word or her smoking (`SMOKE_THING`, `HER_SMOKE`) -
  "my card is smoking?!" gave her a cigarette (kept as a souvenir).
- `actors.pick`: the cast name's last word must be in the actor's name / role ("beach_towel" was the Beach Dude).
- Known, not fixed: blank green / grey shots in two videos (graphics cards in r_lab, a Duo vibe in the zebra world).
- After `git pull` in production, restart the studio: script writing runs in the server process (overnight 12-12 used
  the writer from before the 01:20 pull).

## Story mode (2026-12-12, the user: "too many checks and issues now that has degraded the output", after the old
`zz_test_fire_ghost` video - "this is how the flow should be"; `tests/test_overnight_1212.py` StoryMode; the writer
tried live with the local model in dev; NOT yet rendered)
- Settings `story.simple` (default ON; Settings -> AI models -> "How videos are made"). Off = the full pipeline as before.
- Writer: `llm_writer.generate_script(story=True)` (make_web passes it) -> `story_script` = ONE call with `STORY_RULES`
  (one small first-person story, a hook, a turn, a payoff; brackets only for mood / one action / one camera, at most one
  big moment: fire, a ghost, someone entering, a held thing), one Wikipedia lookup for fact kinds / named people, then
  only the cleanup (`_draft` tidy, first_person, limit_nya, fix_self_names, drop_repeats, limit_cutaways, every HUD
  kind dropped, `stay_put` unless scenes "move"). No plan, second draft, cold read, review or visual plan.
- Director: `autodirect.direct(simple=True)` (make_web `/api/autodirect` adds `simple`, no teaser / deadpan,
  `move_every` 0; remixes use the episode's `simple`): `auto_fx` = story_fx and not simple turns off story weather,
  vices, magnifiers, automatic holds, place signs, face close-ups, framed pictures, show_topic, gestures, reactions,
  emotes, recap cutaways, auto headers, teaser, deadpan. Beats, moods, cameras (steady_cameras, eye_contact), the
  script's own brackets, fire and big events stay.
- Render: `run_episode` sets `ep["simple"]` from Settings when the episode has none -> no sound cues (`cue_events`),
  no cat shots of its own (`pet.add_to_episode`; the cat still sits in her room).
- `direct_lines.bring_labelled` counts people the script brings on itself: "[+past_self appear ghost] Past Lavender:"
  no longer adds a second person `past_lavender`.

## Party chaos + no music in Custom Video (2026-12-13, from an eggnog Reel the user sent - "making errors and issues
chaotic and fun"; they dropped the sung-song idea and music: "I like using the built in ones from tiktok or youtube,
just mainly use ambience"; `tests/test_party.py`; dev storyboard `zz_check_party` in her room; NOT yet rendered)
- Template `party` ("🎉 Party chaos", lines 10-14, `teaser` off): a get-together that spirals while the real facts
  land as `[header: RAW EGGS + SUGAR]` (no commas: a comma ends a bracket part), `[search: ...]` on line 2, guests
  (`[+aunt enter]`), chaos on ANYTHING the line names (the user: "it could be chickens or fish... not theme exclusive").
  `hud_always` ("header", "search") = shown even with Settings' on-screen extras off (`write_captions`);
  `story_tools` = the bracket words Story mode's writer may use for this kind (`story_script(tools=)`).
- Chaos verbs (`catalog.CAST_VERBS`, `VERB_FORMS` flung / yeeted / tips_over / topples...): `fling` (things: a high
  tumbling arc past her and out; people: segment anim `fall` with `fling`, arc + spin + roll, gone after) and
  `tip_over` (things: `roll` to `TIP_DOWN` 1.45 rad with a bounce, stays down - `rotation_euler` y).
- Director `direct_story.party` (`direct(party=True)`, a MOOD_KEY): every shot `party`, `listen` = `PARTY_DANCES` in
  turn, two of three of her idle beats dance (never the hook), a fling / tip-over shot goes wide (`_set_cam`). Blender
  `line_acts.wait`: cast people dance a shot at a time between their lines (each their own moves). `resolve_cast`:
  at a party a non-speaking person is a body (not a posed imported figure) so they can dance.
- `overlays._search`: a white pill with a magnifier near the top, the question typed in, `SEARCH_SECONDS` 3.
- Custom Video's Sound step: no Music cards any more (ambience only); its episodes save `music: ""`.
- `catalog.PERSON_WORDS` += aunt, auntie, niece, nephew, stepmom, stepdad, godmother, godfather, relative(s).
- Not done: a sung song (ACE-Step lyrics) - the user asked for no music; "chicken" may match a roast-chicken prop.
- Seated close-ups (2026-12-13, the shortest-day video): `run_episode.furniture_poses` turns a `macro` camera on a
  sit / lie / kneel / seat shot into `closeup` (macro sits at standing eye height and filmed her hand).

## Batch review fixes (2026-12-13, "Does your face give away your nationality?" / "Who wins in the dark?";
`tests/test_batch_review_1213.py`; NOT yet rendered)
- `llm_lines.tidy_writer_lines`: a mid-sentence `+Name verb` keeps the name as a word ("I need a Mooch to fix this",
  was "I need a to fix this"), a mid-line `[label: X]` keeps X in the sentence, a label repeated after the directions
  ("Beach Dude: [+beach_dude enter] Beach Dude: ...") is read once, and a line whose words are only its speaker's
  name is dropped (its brackets go to the next line).
- Story mode (`/api/autodirect` with `story.simple`): no AI scene / cast steps (`scene_ai`, `cast_ai` off - batch.py
  asked for both: a "tv flies by", a move to Cloud Road); `STORY_RULES`: the title and the angle are the subject of
  every line, the kind / guest / extras only shape how it's told.
- `ideas.LOOKS_ORIGIN` (nationality, ethnicity, "european looks"...): `blocked` drops such trending items and
  `name_problem` such titles / topics - guessing origin from looks = stereotypes.

## Create = the editor (2026-12-13, the user: "instead of buttons it's just the time line editor... remove the make a
series button... remove the make a batch... custom video button should just be transformed to be the time line
editor"; they picked "Editor is the page" and "Remove series everywhere"; browser-checked in dev, desktop + phone)
- `#create/<id>` = that video in the editor, `#create/new` = a new one (`CS.preset` {title, template, idea, topic, set,
  start} from the Ideas page's 🪄 / title chips and a set's Use button), `#create` = the last one opened (localStorage
  `lp_edit`) else new. `videos.js` `editorPage(id, root, preset)` (was the `openVideoEditor` popup; `openVideoEditor(id)`
  now just goes to `#create/<id>`): a page head (title input, state "not saved yet / saved, not rendered / rendered",
  ＋ New, 📂 Open = `openEpisodePicker` (GET /api/episodes, search, All / Drafts / Rendered), 💾 Save, 🎬 Render - when
  it's done the player reloads the render), then the editor as before. A new video gets `episodeId(title)` on its first
  save (PUT, so its idea is marked used; `history.replaceState` to `#create/<id>`), later saves go through `/apply`.
  `veTimeline` options gained `panel` (the one open first: script with no shots), `panelBind(key, box)`, and `c.id` is a
  getter; it returns `push`, `reload`, `panel` too.
- **✍ Script panel** (`create.js` `scriptPanel(o)`, first in `VE_PANELS`): kind (✨ Auto = `/api/ai/kind` before writing
  or directing), topic + ✨ Ideas (`/api/ai/titles`), 🔥 trending (`/api/ideas/fresh?n=6`: topic, kind, `ep.idea`, then
  ideas), starring, co-stars, ⭐ regulars, length (medium = the kind's own lines), places, vibe, note, 🧠 brain rot,
  ✨ Write the script (`/api/ai/script`, as Custom Video sent it), the script box (`ep.script`), 🎬 Direct it
  (`/api/autodirect` with the AI scene / cast steps; an undo point first; the old render's times are dropped - `TL`
  emptied and the editor remounted), 🔎 Check facts for `FACT_KINDS` (saves, `/api/factcheck {fix}`, ✏ Use the fixed lines).
- Gone: `web/js/custom.js` (the Custom Video popup; `ctaWord` / `ctaDefault` / `CTA_GIFTS` moved to create.js), the
  random-video flow (`MW_STEPS_BASE`; `randomvid.py` keeps the cards for auto-make, its browser-match test went),
  `openBatchPicker` (Ideas' ☑ Pick several batch stays), the pixel-art buttons, and series everywhere:
  `pipeline/series.py` (`call` / `slug` / `LENGTHS` moved into `batch.py`; feature_tests imports `call` from there),
  `llm_writer.series_titles`, `/api/series`, the Ideas card's 📺. Old series videos keep their 📺 pill.
- Not carried over from Custom Video: the "who and what appears" cards (the 👥 Cast panel does the swaps), the
  set-style cards (Settings' default is used), "record the voice again", the caption-style cards (🔤 Text panel).
- **🎲 by the title** (the user, same day): a random `/api/ideas/fresh?n=30` idea -> one of its titles, else
  `POST /api/ideas/<id>/titles`, else (no AI) its topic; `scriptPanel(...).useIdea(it)` sets the topic, its kind (when
  on Auto) and `ep.idea`. **✨ Generate ideas** (Ideas page, under Your own idea): `POST /api/ideas/generate {theme,
  count}` -> `ideas.invent` (`INVENT` prompt, the optional "Guide the AI" box `#id-guide` as the theme, the newest 60 topics as "don't repeat",
  `blocked` + `name_problem` like trending ones) -> source `ai` ("✨ Made up by the AI"; never a fetch button / pulled
  time); Ollama off = 503 with a plain message. `tests/test_ideas_generate.py`.
- **Title area reworked + the writer follows the idea** (the user, 2026-12-13: "the script was writing nonsense till I
  put the title into 'anything the AI should know'"; "the title and 'need a title' is confusing"): the Script panel's
  topic box + ✨ Ideas are gone; ✨ Titles sits beside the title (`SP.suggest` -> chips in `#ve-sugg` under the head:
  theme = the idea's topic, else the title box). An idea (🎲 or the Ideas page; the Script panel's trending chips were removed the same day) shows as "💡 From the
  idea: ..." (✕ = `noidea`) and goes to the writer as `extra` "The video's angle: ..." (like batch.py) - it was never
  sent before. The real cause of that video's nonsense: `research` took "Trompe-l'oeil" for "Airport Mystery - A
  surreal encounter with a man" because the intro shared one word ("surreal"); now a model-named article needs a word
  of its NAME in the title or two in its intro (`_stems4`: 3+ letter words cut to 4, so sky / purr count), and the
  cache key has "v2" (old cached lookups are redone). `tests/test_research_guard.py`.

## Generic people: their own voice and a man's look (2026-12-14, the user: "each one of the generic characters needs a
randomly generated voice, they all have the same voice and some of them look more feminine"; `tests/test_generic_people.py`;
dev storyboard `zz_check_generic_people` in the park)
- `actors.person_gender(name, looks, look)`: gender words (`FEMALE_WORDS` / `MALE_WORDS`, + dude / lad / fella /
  mister), else the hand-set look (trousers = a man), else a fixed coin toss by name (md5). `run_episode.person_look`
  uses it (a `PANTS_WORDS` name counts as trousers): a man gets `pants` and `hair_style: "short"`; `blender_build`
  `build_catgirl` draws a short cut (smaller back, no side locks) and no pink cheek blush for `short`.
- `actors.role_voice(name, looks, voice, look)`: with `look` (the studio body: `speaker_voice` passes the cast's
  resolved look when its actor is kind generic) a speaker gets a voice from `ROLE_VOICES` (now 11 female / 11 male
  Edge voices) by that same gender, picked by name, plus its own pitch (-6..+6 Hz) and rate (-6..+6 %). Before, every
  generic person without a gender word spoke with the default `ACTOR_VOICE` (Eric). Imported / rigged actors without
  gender words keep their voice (their model's gender isn't known); an actor's own voice always wins.
- Bug found on the way: a speaking stand-in (`side_character`) brought its actor's ROLE into the person's words - in dev
  the generic actor "Mom" dressed every stand-in as a woman. The stand-in copy now has `role: ""`.
- **Your models only for their role** (the user, same day: "Harry the construction worker should ONLY be used in videos
  relating to construction... if there are no models I have set in 'your models' it will always use a generic
  character"): `autopick.pick_guest` no longer falls back to a random regular when none fits the topic (None = just her);
  `GUEST_TOPICS` lost loose words (office, work, shop, moon / space for the explorer, fire / volcano / dinosaur for the
  dragon). `actors.pick` (cast name -> actor): `PLAIN_PEOPLE` words (man, woman, guy, worker, stranger...) never cast a
  model ("+old_man" was Paul via "man"), and an actor's tags gain its role's group words from `GUEST_TOPICS`
  ("Construction" -> worker / builder: "+construction_worker" and "+builder" are Harry). Checked against production's
  actor files (read only).
- **Actor voices on Assets -> Actors** (the user, same day): the actor dialog has a 🎙 Voice part - "Choose their voice
  myself" (the shared `voiceEditor`; unticked = automatic, saved as `ACTOR_VOICE`, so `role_voice` picks one) and
  🔊 Test voice = `POST /api/actors/say {text, voice, name, role, kind, look}` -> `run_episode.py --say --voice <json>`
  (automatic = the voice a video would give them). A generic actor standing in for someone (`info.stand_in`) never
  brings its own voice along - each stand-in keeps their own.
  Reference voices for actors: `POST /api/actors/<id>/voice-ref` -> `assets/voices/actor_<id>.wav` (the old one kept with
  a stamp), voice = local clone; `voiceEditor(box, v, onChange, {charId | uploadUrl, noUpload})`. The Microsoft voice is
  a dropdown everywhere (`[data-edge]` select grouped by language from `/api/voices/edge`, English first).
- **Generic male / female** (the user, same day: "change Generic Human to Generic Male and Female ... randomize how they
  look"): `actors.BUILTINS` = `generic_male` (role "man") and `generic_female` (role "woman"), no look of their own
  (`card_look` is only the Actors page picture); `generic_human` (`GENERIC_ID`, older videos) resolves to the male one.
  `side_character(who, looks)` = one of the two by `person_gender` (words, -man / -woman inside a word: mailman,
  policewoman; `NOT_MAN` human / german...; else the coin toss) - your own generic actors (Customer, Store clerk) only
  play their role now. `run_episode.resolve_cast`: every person with no actor of yours gets one of them with `look={}`
  = random colours by name; `speaker_voice` adds the built-in's role to the words so voice and body agree.

## Kokoro voices (2026-12-14, the user: "are there any cheaper voices that can run locally?" -> "Yes, add Kokoro";
`tests/test_kokoro.py`; installed and tried in dev - a line, word times, -14.6 LUFS, the actor dialog's Test voice;
NOT yet in a render)
- Engine `kokoro` (`{name, speed}`): `pipeline/kokoro_tts.py` runs in its OWN venv `tools/kokoro-venv` (so it can never
  break Chatterbox's `tools/voice-venv`): a batch of `{text, out, name, speed}` -> 24 kHz wav + `.words.json` from
  Kokoro's token times. `VOICES` = 28 English ids (a/b = American / British, f/m), plain data the server imports.
- `pipeline/kokoro_setup.py`: a Python 3.10-3.12 (the voice-venv's base, else `py -3.12/-3.11/-3.10`) -> the venv,
  CPU torch (download.pytorch.org/whl/cpu), `kokoro>=0.9` + soundfile, one test line (downloads the model from Hugging
  Face hexgrad/Kokoro-82M and spaCy's en_core_web_sm). ~1.2 GB. `POST /api/voices/kokoro/install` (job), `GET
  /api/voices/kokoro` = {installed, voices}; the voice picker (`voiceEditor`) shows the list and an ⬇ Install button.
- `run_episode`: `BATCHED` = local + kokoro (the venv's python, the batch function, a name); `prefetch_local` makes one
  batch per engine; `_normalize_voice` falls back to Edge when that venv is missing; `language_voice` reads am_/bm_ as
  male. One line ~14 s with the model load (dev CPU); a video's lines share one load.

## Titles from the finished script (2026-12-15, review of the overnight auto-made videos; `tests/test_title_from_script.py`)
The user: "What If Every Character Was a Puppy?" - "the title doesn't make sense to the script but I do like the
scripts". `batch.title_for` picks the title from the IDEA before writing, and the writer follows the idea / the kind
(that one: idea "wholesome animation", a fake-lore script about a jar of pickled gnomes). Now, right after the script,
`batch.title_fits(title, script)` (the script says >= 3/5 of the title's real word stems, at least 2) keeps it, else
`llm_writer.title_from_script` = 4 titles from the spoken words (the kind's title starts / hint), only ones sharing a
word with the script, `rank_titles`, the best -> `title` (logged "title from the script"); AI down / nothing fits = the
old title. Auto-made videos only (batch: idle auto-make, weekly plan, Ideas batches); a title you type is never
changed. Tried on 6 overnight scripts with the local model: "The Ancient Lore of Pickled Gnomes", "What If Your Charm
Was Just Filler?"; Paris / dinner / seats titles kept.
- Script slips from the same night (`tests/test_overnight_1215.py`): `llm_lines.tidy_glitches` (start of
  `tidy_writer_lines`) drops a chat "> " before the words, a round-bracket stage note at the start ("(that dumb
  dog)" - an empty line then gives its +cast to the next), a placeholder line ("+name" / "Name:"), splits glued
  "nya" ("doornya" -> "door, nya"), and reads "Barnaby bark One, two!" (a +cast name, a verb, capitalised words) as
  "Barnaby: One, two!"; `LABEL_VERBS` gained animal verbs and past tenses ("Pip gasped:"). `llm_writer.named_in_title`
  only lets a film / album page through when the title writes its name as a name (capitals; one word only in a Title
  Case title): "Retro (2025 film)" was the facts for "Why do screens change to match retro moods?".
- **Others' actions and lines in her mouth** (the user: "she is speaking actions when it should be other characters or
  actors interacting with her" - the headpat walk-and-talk, "5 Cloud Services Holding Your Password"):
  `tidy_glitches(lines, her)` - an unlabelled line whose subject is a +cast name ("Then Tiny with a snicker and pokes
  my nose", "Mailman hands over a USB"), or he / she / they with me / my / our, and a `DONE_TO_HER` verb (pokes, pats,
  presses, hugs, hands, gives, laughs...) becomes `[+tiny poke]` on the next line, not spoken; an unlabelled line
  talking to her by name ("Lavender, did you just...?") is the last person brought on's (else the next one's, whose
  entrance moves there); with nobody else the vocative goes. Tiny had been a "nothing" thing (no person word, no
  lines of his own) - with his line labelled he's a speaking person (`direct`'s talkers) and gets a generic actor.
- **The floor glitch** (same video): a cast thing with a `nothing` def got `make_thing`'s 1 m stand-in cube and,
  with a 0 m height, size x55 - a purple and green 55 m slab over the park from his entrance on.
  `blender_cast.animate_thing` now builds nothing for it ("[cast] x: nothing to show").

## Hair, skirt and chest bounce (2026-12-15, the user's pick from the animation ideas; checked live in Blender through
Blender MCP on a spin / jump / head-shake / dance build; NOT yet rendered in production)
- Her VRoid model has 144 `J_Sec_*` bones (19 hair strands, skirt + leg hems, bust, sleeves) that were never moved.
  `pipeline/blender_springs.py` `Springs` (made in `VRoidRig.__init__`, stepped at the end of `VRoidRig.write`, so
  VRoid actors get it too): each chain (from its first J_Sec bone down) is a damped spring in her own frame, pushed
  by its anchor's acceleration + turning (`al x r`) + spin (`w x (w x r)`: a skirt flares, hair flies out);
  `GROUPS` hair / skirt / bust = (anchor, Hz, damping, push, the most the WHOLE chain bends); the bend is shared
  out along the chain (tips most - clamping each bone curled a 6-bone strand into a ring); `MAX_PUSH` 25 m/s² caps
  a jolt, `RESET_SPEED` 8 m/s = a cut (the springs restart). Sleeves are left alone. Measured on the test: spin
  hair ~10°+, jump hair/skirt up to the caps, idle 0.
- Blender MCP (installed 2026-12-14, `claude mcp add -s user blender ... uvx mcp-for-blender`, telemetry off): open a
  build's `build/<name>/scene.blend` in the live Blender to scrub / look at animation (`_no_render` builds save it).
- Her rig DOES have finger bones (`J_Bip_L_Index1`...): older notes saying "no finger bones" are wrong.
- **Real hands** (same day): `VRoidRig.fingers` = the 15 finger bones a side, each curling about (rest direction x
  down) - palms face down in the T-pose - so one formula serves both hands; `HAND_SHAPES` relax / fist / grip /
  point (radians per finger bone), eased like the face. `hand_shapes(p, anim, holding)` in the frame loop:
  `FIST_ANIMS` (angry, boxing, fist_pump...), `GRIP_ANIMS` (mimed handles: hammer, golf, kayak, drums...),
  `POINT_ANIMS` (point, count_off, shush... - the index on the higher arm), her right hand grips a held thing,
  else relaxed. Checked live in Blender: a real pointing finger, one finger up for count_off, fists, grip.
  Not done: new hand-only gestures (thumbs up, peace sign).
- **Lip sync** (same day): the mouth was a 13 Hz sine that flapped through pauses. `word_spans(shot)` = the shot's
  `word_t` + `line` words as (start, end, word) (a word lasts until the next, at most 0.12 s + 0.075 s a letter, so
  a pause closes the mouth); `mouth_at` picks the letter at that point of the word: a vowel opens in its VRoid shape
  (`VOWEL_SHAPE` -> `Fcl_MTH_A/I/U/E/O`), m / b / p close, other consonants half-open in the next vowel's shape.
  `secondary(p, tg, talk_t, words)` sets `talk_amt` + `viseme`; `VRoidRig.write` keys that shape. No word times
  (old caches, cast people in blender_cast) = the old sine. Checked on an Edge line in Blender: shapes follow the
  words and the mouth rests in the pause.
- **🧊 Open in Blender** (same day): the editor's clip panel button -> `POST /api/preview {id, kind: "blender", shot}`
  -> `run_episode.py <ep> --preview blender --shot N` (540x960 @ 24 fps, stand-ins like other previews, voice kept for
  the lip sync, `_no_render`: every pass saves its scene.blend in `build/<name>__preview/`, `scene<gi>/` for a video
  in several places; merged timing shots carry `scene` + `lf0`) -> `pipeline/blender_live.py` `open_shot` asks the MCP
  for Blender add-on (localhost:9876, Start MCP Server) to open that file at the shot's first frame. Blender closed =
  the job fails with "open Blender and click Start MCP Server". Not done: saving changes made in Blender back into
  the episode (ask Claude to carry them over). Checked: one-place and two-place videos open at the right shot.
- **Real physics for flings and tip-overs** (same day, the user: "with blenders own physics YES PLEASE"):
  `pipeline/blender_physics.py`. `blender_cast.animate_thing` queues each `fling` / `tip_over` of a THING (`add`:
  from its event to its next one, simulated `MAX_SECONDS` 5 at most, then held where it landed); `blender_cast.build`
  runs them in ONE rigid-body world at the end (`run`): a floor plane, the room's walls (`room_wall` + wall_front /
  wall_right) and set props within `NEAR` 6 m (st_ / base_ / imp_... meshes, convex hull) are passive; each thing gets a
  hidden convex-hull proxy whose ORIGIN is the middle of its shape (at a prop's bottom origin Bullet rolled a toppled
  box back up like a weighted toy), keyed kinematic for `LAUNCH` 3 frames along the hand-made motion (lifted so no
  corner is under the floor), then let go - it keeps that speed and spin; the frames are stepped one by one and
  copied back onto the thing's root keys (+ its blob shadow), then the proxies / world go. A fling now starts beside
  her (it started off-screen outside the room's wall) and a tip-over is let go at 62 % of its roll (at 30° a box
  rocked back up). Logged `[physics] x: simulated frames ..., lands at ...`. Checked in Blender: a cake tumbles across
  the living room and lands by the sofa, a box falls onto its side. People flung keep the old arc.
- **Pixel-art explosions** (same day, the user's pick after the pixelfx trial; `tests/test_hyperphone.py`
  ExplosionSheet; checked in Blender on a kitchen blast): `assets/fx_sprites/big_explosion.png` = pixelfx's (MIT,
  `LICENSE-pixelfx.txt` beside it) big-explosion sheet, every other frame, halved to 180 x 150, 14 x 8 (109 frames) -
  made with `node tools/render.mjs explosions/big-explosion --sheet --no-actor` in a pixelfx checkout, then ffmpeg
  `untile=14x16,trim=end_frame=217,select='not(mod(n,2))',scale=180:150:flags=neighbor,tile=14x8`.
  `blender_events.sprite_blast` (a blast, also a meteor's landing): an upright plane `SPRITE_W` 4.6 m wide on the
  sheet's ground line, a Mapping node's location keyed every frame to the cell (`SPRITE_FPS` 15, ~7 s: flash, fire
  burst, mushroom cloud, smoke), unlit, hard alpha, a LOCKED_TRACK per shot camera; the point-light flash stays, the
  fireball and chunks go. `blast_spot` = `SPRITE_SPOT` 1 m beside and 1.2 m behind her (1.7 m level with her was off a medium
  frame in production; 3 m back it hid behind a kitchen island); a blast / meteor line is a wide shot. No sheet = the old fireball.
- **Lock screens by HyperFrames** (same day, the user's pick after the trial; `tests/test_hyperphone.py`; checked on
  a rough preview of `zz_check_phone`): `pipeline/hyperphone.py` - per lock-screen stretch (`phone.spans`) one HTML
  page (`page`: status bar, date, clock, her texts as see-through cards sliding in newest on top, older ones pushed
  down, the oldest fading past the stack; GSAP 3.15 from a CDN) -> `npx -y hyperframes@0.10.44 render --format
  png-sequence` (RGBA 1080x1920 at the video's fps, ~10-15 s) cached by the page's hash in `build/phone_hf/`.
  `run_episode.phone_overlays` (before `write_captions`) -> `ep["_phone_hf"]`; `phone_lines` then leaves those
  stretches and their texts out of the ASS; the encode adds each as an input (`hyperphone.inputs`) scaled to the
  render size with area (pixelated like the rest) and overlaid on its stretch after phone.filters' dimmed picture
  (`hyperphone.filters`). No Node, no network, a failure or a timeout (`TIMEOUT` 900 s: the first run downloads
  HyperFrames + a headless browser, ~1 GB) = logged and the old ASS drawing. Home / call screens and banners are
  still ASS.
- **Production test of both** (`zz_test_phone`, `zz_test_blast`, queued through a scratch wrapper around
  `feature_tests.main`): the HyperFrames lock screen rendered (3 texts stacking, 0-2.7 s). The blast was off the right
  edge of a medium shot - fixed above (spot + wide).
- **Sitting on things** (the user, same day: "when sitting [they] clip inside what they are sitting [on] like in couch
  scenes", and she sat backwards in a desk chair in "Tiny pokes my nose"; `tests/test_seats_1215.py`; checked in
  Blender with a two-on-a-couch scene, an armchair, her desk chair and her bed, by eye and by measuring her mesh inside
  each part):
  - `seat_top` also samples a quarter of the width to each side: a couch's two cushions leave a gap at the middle,
    the base under it (0.36 m) was taken for the seat (0.49 m) and everyone sat 13 cm down inside the cushions (the
    futon too). `SEAT_HIP` 0.09 -> 0.12 (her thighs sank 3.5 cm).
  - `seat_edge` = the furthest front of the seat and the parts within 15 cm under its top (not a throne's platform);
    `seat_fwd(st)` = hips `max(SEAT_FRONT, edge - KNEE_PAST 0.24)` in front of the middle, so the knees reach past a
    deep seat's front and the shins hang free (an armchair's front went through her shins; on a bed she sat in the
    middle with her legs through the mattress - now on its foot edge). Seat tuples carry the edge as a 5th item
    (`seat_place`; built-in / imported seats: None = SEAT_FRONT).
  - A sit on a seat turned away from the room (her desk chair at the desk): the seat SWIVELS (`SWIVEL`, `seat_root` =
    the prop's root object kind + index, `swivel_seats` keys its yaw over the sit shots, its own yaw outside them) by
    half a turn (same footprint - nothing new to bump into; a sideways seat goes to yaw 0) and she sits facing the
    room with its back behind her. Before, she faced the room on a chair still facing the desk: its backrest through
    her. Logged `[build] shot N: the <prop> turned round to face the room for her to sit on`.
  - Seated shots' cameras never go behind the seat (`_clear_view` / `_wall_clear` `seat_front`, `_behind_seat`): a
    side shot of two on a couch swung round behind the backrest and filmed their backs.
  - Left as is: the back of her skirt (~6 cm) and 2 cm of her bottom are inside a cushion (out of sight); on a tall
    sofa her feet dangle a little (her shins are shorter than the seat is high).
- Second production check (after the user's reboot; `zz_test_others_act`, `zz_test_couch_date`, `zz_test_blast`):
  the desk chair turned round and she sits on it facing the room; she and Rosie sit on the couch's cushions, knees
  over its front; the blast is filmed wide with the pixel explosion beside her, in frame.

## Real sounds from Openverse (2026-12-15, the user: "can openverse help with the studio?" -> "Yes, build it";
`tests/test_openverse.py`; tried live in dev: rain on a window, a cat purr, a door creak, a cheering crowd; the Assets
card checked in the browser; NOT yet in a production render)
- `pipeline/openverse.py`: api.openverse.org audio search (no key, generic User-Agent, nothing about the user sent),
  `license=cc0` only (no credit needed, commercial use fine - CC-BY / NC never taken, mature ones skipped). `find` =
  the result whose title shares the most words (4-letter stems: purr ~ purring) with what was asked, then the length
  that fits (an effect 0.2-6 s best, an ambience 15 s+); nothing about it = None. `fetch` downloads (<= 15 MB) and
  makes the studio's wav with ffmpeg: an effect = silence off the start, `SFX_MAX` 3 s, faded, ~-14 LUFS (the
  built-ins' level); an ambience = `AMB_SECONDS` 20 s, faded in / out, -26 LUFS. Returns the credit (title, creator,
  CC0 version, provider, source page).
- `sfx.generate_sound` tries `fetch_real` first (Settings `sfx.openverse`, default on, "🎧 Real recorded sounds from
  Openverse" in Sound & timing; never in previews), else synthesises as before - so the set maker's new ambience
  (`make_set.make_ambience`), Assets -> Sounds ✨ Generate and a new slot made with "Generate it" all get recordings.
  `_install` = the old sound to `.trash`, the record in `<slot>.json` (`source: "openverse"`).
- `run_episode.real_sounds` (after `resolve_scenes`): a shot's `sfx` naming no slot (`[sfx: cat purr]`) -> slot
  `cat_purr` with a recording, made once and kept (only added when one was found; not found = skipped at the mix as
  before; never stops a render).
- `sfx.list_library` gives `credit`; the Assets card shows "recorded · CC0" and "“title” by creator · CC0 1.0 ·
  <provider link>".

- First production test (`zz_test_openverse`, three `[sfx: ...]` lines): no sound was fetched - the director split
  bracket words on spaces, so `[sfx: cat purr]` was an empty sound + stray words (even `[sfx: boom]` lost its sound
  with a space after the colon, an old bug). `parse_directions` now reads the whole `sfx:` name first (spaces -> `_`),
  and `llm_lines.KEYED` keeps `sfx` brackets in the writer's cleanup.

## Eyes, word beats, listening, wind-up (2026-12-15, the user: "build 1, 2, 3, and 4" from the animation ideas;
"5 wouldn't work since it needs credit" - motion capture libraries needing credit are out; `tests/test_anim_life.py`;
checked in a dev build `zz_check_anim4` in Blender (her, co-star twin, a speaking mom); NOT yet rendered in production)
- **Eyes** (`blender_build.glances`, every main character and cast person): the eye bones jump to a new spot about
  every 1.15 s (seeded by who + time slot) and hold; small jumps, now and then a bigger glance away (fewer while
  talking); never during an eye-roll. `look_at_lens`: what the head doesn't turn to the lens, the eyes do
  (`EYE_MAX` 0.3 rad). `look_toward(p, rel)` / `rel_angle`: a listener's head and eyes go to the speaker (main
  characters already turn their body there in `fix_faces`; it matters most for cast people).
- **Talking with beats** (`stress_beats(words)`: the line's longest word + words of 6+ letters, numbers, CAPITALS,
  >= 0.6 s apart; `beat_at` = a 0.3 s pulse just before each): on those words the head nods, the brows lift
  (`brow_lift` -> `Fcl_BRW_Surprised` in `VRoidRig.write`) and the talking hand moves more. No word times = the old
  steady rhythm.
- **Others** (`blender_cast`): `line_at(fr)` / `spans_of(shot)` - cast people's mouths follow their word times too,
  and while someone else talks they look at a main-character speaker and nod on some of their stressed words
  (`listening`); main characters listening do the same.
- **Wind-up and follow-through** (`windup(p, t, s)` after every ANIMS call, both loops): the first `WINDUP_S` 0.22 s
  of a line's gesture pull 22 % the other way (the gesture's pose at 0.4 s minus rest; only when its arms move >= 0.35
  rad; not jump - it crouches by itself -, idle, listen, moves). Arm springs' damping 0.72 -> 0.62, elbows 0.7 ->
  0.6: a little more overshoot when an arm stops.

## Room sound, smoother edges, the check fixes shots (2026-12-15, the user: "2, 3, 4, 5" of the output-quality ideas;
`tests/test_check_fix.py`, `tests/test_animals_sounds.py`; dev renders `zz_check_redo`, `zz_check_samples1/4`; NOT yet
rendered in production)
- Voices are always DRY: the room echo (`aecho` by set size) added here was removed the same day (the user: "I dont like
  it, voices should sound studio crisp"). No reverb / echo on voices.
- **Ducking** (`duck_mix`): voices ([aN], bleeps) are mixed, split, and side-chain the music + ambience bed
  (`sidechaincompress` threshold 0.06 ratio 2: the bed dips ~4-7 dB under lines - 0.02 / 4 dipped 12-17 dB, the
  ambience vanished); sound effects aren't ducked. The loudness pass measures the ducked mix.
- **4 samples** (`run_episode`, where the look reaches the episode): every look renders with 4 EEVEE samples (edges,
  hair and soft shadows crawled at 1); looks with `sharp_pixels` (Toy Box) keep 1 - crunchy on purpose; HD looks
  keep theirs. Costs ~nothing at 216x384 (18 s -> 19 s for a 2 s shot).
- **The check fixes what it finds** (`review.fix_plan` -> `run_episode.py <ep> --redo-shots k:camera,...`): after
  the check, shots the picture model flagged (kind `hidden`: she's missing / covered; `empty`: mostly bare
  background) get a straight-on camera (`FIX_CAMS`: hidden -> medium else waist, empty -> waist else closeup,
  static) and the render runs once more: only those shots' frames are deleted and Blender redraws the missing ones
  (the interrupted-render resume path), then sound / captions / cover / check again. Once (the redo pass never
  fixes again), single-place videos only (a multi-scene video's frames are split by scene). Dev: shot 2 of 4 redone
  in 64 s (137 frames + the safety frame) vs 110 s in full.
- **Sounds of your own win** (`sfx_events`): a shot's sound that isn't a built-in (recorded / uploaded) is kept when
  a cast arrival's sound lands on it (her cat's "pop" had replaced "[sfx: cat purr]"); built-in ones still give way.
- Tried and dropped: a 512 px texture copy of the characters for the HD looks - side by side the face looked the
  same (her eyes were already 256 px; the face is ~150 px wide at 540x960).
- Production animation test (`zz_test_anim_life`): Mom talks with gestures and Lavender turns to listen; the test
  script lacked `co_star: True`, so "{co}:" was read aloud (test bug).

## Example scripts, 4 drafts judged, local models compared (2026-12-15, the user: "all 3", and "show me what scripts
to add for the local model to use as examples before, or let them be edited"; no cloud / big server: "I don't want to
rely on cloud too much", the big server is down; `tests/test_examples.py`; writer runs live in dev)
- `pipeline/examples.py`: `assets/examples/starters.json` (polished from production's past scripts - in the repo
  once the user approves them) and `assets/examples/examples.json` (gitignored: the user's own list once saved on
  Settings - it replaces the starters). `pick(kind, title, n=2, co_star)` = same kind first, then shared title words;
  an example with `{co}` (a co-star's lines) only for videos with a co-star and the other way round. `note()` = the
  block the writer gets ("match their voice, line length, rhythm... never reuse their topic"), `{co}` -> the co-star.
- `llm_writer.examples_note` in Story mode's prompt and the steps path's draft prompt; `generate_script(kind=)`
  (make_web passes the template).
- **4 drafts judged** (Story mode, Settings `story.drafts` default 4, "↳ Drafts to choose from"): temperatures around
  the asked one; `best_draft` = a knock-out of `judge_pair` calls (the model: "which is the better short video",
  JSON `better` + `why`, logged), the code `score_script` when it can't say; drafts under 60 % of the lines never
  win. Live: gemma3:12b, 4 drafts + 3 judgings = 89 s.
- **Settings -> ✍ Example scripts** (`examplesEditor`, `GET/PUT /api/examples` in settings_web): title, kind,
  script, from, 🗑, ➕, 💾 (its own save; the Save bar is hidden there).
- **Local models compared** (same 4 titles, one draft, examples on): production's writer
  `deepseek-v4.1-flash-1017` was the weakest (made-up facts: glowing axolotls, a glowworm eating its own
  tail; a toaster script that didn't follow); `mimo-v2.6:9b` and `gemma3:12b` (pulled 2026-12-15 with the user's OK,
  8.1 GB) both wrote coherent, funny scripts with mostly true facts - gemma's facts best (dinoflagellates,
  lanternfish), ~20 s a draft vs mimo's ~4 s. The model is the user's choice (Settings -> AI models).

## Guests hidden on their own lines (2026-12-15, production `zz_test_anim_life`: Rosie stood in front of Mom on Mom's
lines; `tests/test_speaker_view.py`; dev build `zz_check_speaker_view` measured + two frames rendered; NOT yet re-rendered)
- A speaker's camera (not her) checked only whether SHE stood in the way; now everyone on stage does (`in_way`: nearer
  the lens and inside the frame's width) - TRACKS and CAST_TRACKS, off-stage ones skipped.
- A two-shot (`both`) on a guest's line framed only the main characters: the speaking guest joins `mids`. With three or
  more, the camera turns (up to +-1.2 rad, a small cost per turn) to where the closest two are furthest apart, logged
  "[cam] shot N: turned ... round the group". `IN_SHOT` = the group's people, never "in the way" for `_clear_view`
  (Mom counted as a blocker and swung the camera back to where Rosie covered her).

## Overnight review (2026-12-15, 47 auto-made videos; `tests/test_overnight_1215b.py`; dev frames of `zz_check_framing`;
NOT yet rendered in production)
- **Wrong Wikipedia pages** were the main cause of nonsense (replayed: 269 of 653 cached lookups refused now): "hatched"
  -> Orrin Hatch, "acts like a wife" -> The Good Wife, "fake gold" -> Fake nude photography. `llm_writer.about_title`:
  EVERY word of the page's name is in the title (or, for a page the model names, 2+ title words in its intro); pages
  ending "(… film / episode / ship…)" never. No page = no facts. Cache key v3.
- `llm_lines.EXPLICIT` / `is_explicit` (nudes, porn...): such lines and pages are dropped; innuendo stays.
- `tidy_writer_lines`: " / " isn't read aloud, "Rusty: Rusty rustles..." / "Twist - Lavender pulls..." / "Aunt enters and..."
  aren't said, '"Blast!" he yelled...' keeps the quote, "Exactly 12 lines..." goes.
- `actors.remember` joins beats into whole lines; `writer_note` names only the last video (the quote was copied).
- `[show: x]`: `propgen.show_def` = an explainer that passed its check > an exact imported / stock model > a new explainer;
  a failed one = nothing (53 of 55 had scored <= 4/10). `run_episode.plain_show` takes the `show` off the shots then.
- `direct_lines.enter_before_talking`: a guest comes on at their first spoken line, not a later one.
- Captions: `run_episode.fit_chunks` splits a group that would be drawn under `FIT` 0.8 of its size.
- Cameras: `JUMP_CAM_Z` 2.2 for close cameras while she's `OFF_GROUND` and a jump is 0.4 m high (was 0.9): they looked
  up her skirt. `HEADROOM` = a lens shift on close cameras (her head began at 40 % under bare wall).
- `settings.write_json`: temp name per thread + retries; `ideas.save` uses it (two threads: "Access is denied" lost a video).
- The picture check logs Ollama's reason when it fails (14 batches said only "HTTPError"; cause unknown).

- Production check of the fixes above (`zz_test_overnight`, 2026-12-15): jumps, captions, no empty stage, an imported
  clock for `[show: clock]`, the neighbour on screen at their first line - all fine.

## One story, read before it's rendered (2026-12-15, the user: "videos I ask you, claude ends up making better videos
than the auto maker or myself"; "Yes, build both" + "Do 3 and 4 too"; `tests/test_story_editor.py`, `tests/test_script_fix.py`;
writer run live with gemma3:12b in dev; NOT yet rendered in production)
Their last 14 auto scripts jumped from topic to topic (all by deepseek-v4.1-flash-1017, with 4 drafts + examples on; the
user switched to `gemma3:12b` that day). `pipeline/story_editor.py`, used by `llm_writer.story_script` (Story mode):
- `plan`: one call before the drafts - problem / worse / turn / ending and ONE object. `ONE_OBJECT` kinds only; the object
  must be in the plan's own words and exist (`in_library` = `castcards.card_for` says stock / imported / builtin; no
  furniture). List kinds (`templates.wants_game` False) get no plan. `note` = the writer's brief.
- `stage` after the drafts: `visual_plan.apply` brings the object on (or into her hand) where a line names it, not on the hook;
  the writer's own holds and its own `+object` go.
- `read` / `edit`: the script read cold, one 1 / 0 per line; more than `WEAK` 25 % zeros = rewritten with the notes
  (`ROUNDS` 2), the version with fewer zeros stays. Measured on 13 of their scripts: 6 of 7 bad ones over the line, 1 of 6
  good ones too (the chaotic catnip one). Gemma's "no clear ending" hit good and bad alike, so it doesn't count.
- `generate_script(report=)` -> `/api/ai/script` answers `weak` + `why` when it's still weak.
- **Best of three**: weekly / idle specs carry `best` = the videos wanted and `CANDIDATES` 3 x ideas; `batch.main` is split
  into `write` / `make`, `choose` drops weak ones (idea -> hidden unless starred; all weak = nothing rendered that round) and
  `best_of` knocks out the rest. Batches you pick yourself (no `best`) render every idea.
- **🪄 Make it better** (Script panel): `POST /api/ai/fix` -> `script_fix.improve` (your note, else the editor's findings;
  your own brackets and the keyword line kept), then the shots are directed again. `VT.push(true)` also keeps the script, so
  one undo brings both back.
- `llm_lines.PREAMBLE`: every line starting with "here" / "sure" used to be dropped ("Here comes the goose").

- First production test (`zz_test_story_editor`, the toaster): a connected story, but no toaster - Story mode skipped
  `held_things` whole. Now `held_things(auto=)`: the script's own `[hold: x]` always, holds from a line's words only with
  `auto_fx`. Then the toaster slid out of her hand between two `[hold:]`s: `blender_cast.attach_to_hand` ignores a hold of
  what's still in her hand (measured in a dev build; NOT yet re-rendered in production).

## Songs from Instagram's library on Reels (2026-12-15, the user: "auto set the audio for instagram using the built in
music system... I have some songs on there I want to use"; `tests/test_igaudio.py`; browser-checked in dev with made-up
songs; never run live)
- `pipeline/igaudio.py`: `search` (`GET ig_audio`, answers under "audio"), `details(id)` (`GET /<audio id>?user_id=`, flat;
  preview links last ~1.5 days, so a saved song's is asked again), your list `assets/stats/ig_songs.json` (`add` / `remove`),
  `choose("auto" | id | "", posts)` = the one used longest ago by `output/instagram.json`'s `song`, `configuration` =
  `audio_configuration` (Settings `instagram.music_volume` 15, the video's own sound 100). `default()` = "auto" when
  `instagram.music_auto` and the list isn't empty -> `igpost.defaults()["music"]` -> the 📸 box, the calendar (`CAL_OPTS`
  kind "song", `igSongOptions` in core.js), `schedule_web.spec_for` (so 📤 Post and auto-made posts too).
- `igpost.post`: spec `music` -> spec `song`. Instagram refusing it (container or processing): an automatic song is left
  out and the Reel posted without; one picked by hand stops the post with a message. "IG..." tokens get no music.
- API `/api/instagram/songs` (GET, POST), `/songs/search?q=`, `/songs/<id>` (GET, DELETE). Settings -> 📸 Instagram ->
  Posting: `igsongs` row (`igSongList`).

## Invented gadgets get a machine (2026-12-15, the Mr. Fusion video: "Fusion-O-Matic" was "not a real thing", so she
talked about an empty floor; the user: "Yes, do it"; `tests/test_gadgets.py`; dev storyboard `zz_check_gadgets`; NOT
yet rendered in production)
- `stock_props.gadget(kind)` (the last step of `match`, so a real stock / exact imported model still wins):
  `GADGET_RX` names (..-o-matic, ..inator, gadget / gizmo / device, <x> machine / reactor / generator / siphon, <x>
  3000 / 3k; not automatic, year, count, sign) -> one of 8 stock machines by `GADGET_BY_WORD` (fusion -> energy_core,
  sauce -> fuel_tank...), else by the name's md5: the same name = the same machine.
- `direct_story.gadgets` (before `limit_things`): a gadget the script brings on, or one that only got its
  `[label: MOO-3000]` sign, appears beside her as a demo thing; the next one replaces it. Cast `gadget: True` is in
  `KEEP_THINGS` (the "its line doesn't name it" rule skips it). Names without such a word ("Glaze-Gunner") get nothing.
- `blender_springs`: substeps `ceil(48 / fps)` (min 2) - two fixed steps blew up at a storyboard's 2 fps and her
  skirt and shirt were gone in storyboard pictures; 24 fps renders are unchanged.

## Whole ideas from a statement (2026-12-15, the user: "generate whole video ideas based off a statement like Mr fusion
... is possible in real life"; `tests/test_ideas_generate.py`; browser-checked in dev; NOT yet rendered)
- Ideas page -> Your own idea -> textarea `#id-state` + "✨ Make video ideas" = `POST /api/ideas/generate {statement,
  count}` -> `ideas.from_statement`: a Wikipedia lookup, then one call (`STATEMENT`: what the named things are, what's
  true, 5 ideas with title / kind / hook / steps / ending). Source `mine`, `where` = the statement, `titles` filled; the
  outline + "Keep it honest: <truth>" is the idea's `angle`, which the editor, batch and auto-make already give the
  writer. Answers `truth`, shown as "Is it true?" under the box. No trend filter on the user's own words.

## Wall pictures fit, are checked, and belong (2026-12-15, the user: "The stock images should not be stretched", "they need
to be checked if they make sense and fit before being used"; `tests/test_wall_pictures.py`; drawn and previewed in dev on
`zz_check_round2_post` / `_cafe`; NOT yet used in a production video)
- `pipeline/wall_pictures.py` (no bpy): `PANELS` = each picture slot's panel size + drawing size; `crop` / `panel_uv` =
  the picture cropped round its middle (`blender_sets.textured_panel`, so old sets are repaired too); `drawing` = the
  prompt (one picture, shown once; never the word "subject": it drew a person), and after a failed try `FIXES` = what to
  do instead, never the flaw (Z-Image has no negative prompt). `wants_words` -> `comfy._graph(words=)` drops "no text".
- `check`: the vision model says blind what it sees (`copies` - not for a window's view -, `writing`, `broken`, `white_box`); code decides on those (a
  white box only with `white_edge`, the real edge pixels: the 4B model says "white box" for a street scene), then the text
  model compares the subject and the place. "" = used, a text = drawn once more, then left out, None = a useless answer
  (that slot only), OSError = nobody there / over `CHECK_SECONDS` 120 (`llm.limit`; 44-50 s is normal right after a drawing): no more picture slots are drawn.
- `neon_fits` (name, idea, theme; `NEON_NEVER` wins: post office, school, church...) decides about neon signs in code:
  the random filler, AI plans (recipe `neon`), `comfy.texture_set`, and the hand-built bases' "neon" wall piece (not `scifi`).
- A set has one poster picture, so it hangs one poster. The text model is told that what was seen is a drawing ("real food
  instead of drawings") and that a poster only clashes in a place from before posters: 23 of 26 test verdicts right (19
  of 24 before). A good picture is still turned down now and then.

## The Void's five moves (2026-12-15, plan `docs/superpowers/specs/2026-12-15-one-method-design.md`; 165 built-in
animations now; `tests/test_void_moves.py`; each looked at in 540x960 dev renders + `clipcheck`; NOT yet in production)
- `finger_poke` (held, blush), `belly_laugh`, `loser_l` (held, smug), `trip`, `dust_off`, in `blender_build` before
  `ANIMS`. Arm numbers were solved for a hand position (hand on sleeve, fingertips touching), not guessed.
- New pose channels: `pitch` (the whole body tipped forwards about her toes; `root_at` lifts her by `FRONT` so she lies on
  the floor, not in it; not sprung), `wristL/R` (the hand bent in the palm's plane). Hand shape `ell` swings the thumb out.
- `trip`: `set_falls` picks the way once per script line (`fall_path`: across the frame, always towards the camera's side;
  free of furniture, people, things beside her and the side walls; a shorter fall, else only a stumble), stays down to
  the line's end (`LINE_LONG`). There's no getting up: the next line cuts to her on her feet (the springs restart,
  `was_down`). Guests too: `+mom trip` and `Mom: [trip] ...`. What she holds drops beside her (`_drop_held`).
- Filming a fall: `direct_story.trips` runs last in `direct` (wide or medium, still, no two-shot, over brackets, selfie and
  POV); cameras don't turn with the fall (`cam_yaw`) and never stand at the feet end (`tr["fall"]` as `seat_front`).
  `run_episode.hold_falls`: a line with a fall lasts `TRIP_S` 1.6 s at least. None in the air (air sets, floating).
- The cues need "I" as the one who fell / laughs, and a trip needs the whole script line to fit, not one beat. The moves
  keep their own face (`MOVE_FACES`) unless the brackets name one. `llm_lines.MOVES_NOTE` tells both writers when each fits.
- `direct_story.FRAMED`: the four hand moves have one camera they read in (waist; `loser_l` a close-up), unless the
  script chose one.
- clipcheck still reports: `loser_l` (forearm in front of her bangs), fingertips / hands touching each other, a brush of
  the skirt. Checked by eye from the front, the side and above.

## Model categories by hand (2026-12-15, the user: "remove the auto name and auto categoriser. It's not smart enough";
`tests/test_model_categories.py`; old and new matching compared on the dev packs; page checked in a dev browser)
- `imported.CATEGORIES` = one fixed list of 24 names. A model's category is what's stored on it; none stored, or a name
  that isn't on the list (the AI used to invent some) = **Unknown**. No word lists, no pack majority, no AI:
  `ai_categorize`, `describe_models`, their CLI commands, routes and buttons are gone.
- `NOT_PICKED` (Building parts, Unknown) is never picked by the studio: `match` (props, cast, cutaways, set slots,
  castcards, `story_editor.in_library`), `crowd_def` / `person_def` (People only), `direct_story._imported_words` (->
  `visual_plan.vocab`; reads the list again when its file changes, so sorting counts without a restart). By hand
  (`model_def` by id: ✏️ picks, actors, the map editor, older videos and sets) they work as before. So a NEW import does
  nothing for videos until it's sorted.
- `KIND_WORDS` / `kind_category(kind)` = the SET of categories a thing ASKED FOR may be in (a sink: Furniture,
  Appliances, Household), never a model's own; checked word by word against the owner's sorting of production's 3,408
  models (a rug is Furniture there, a pot Utensils). What it is ranks before where it is: with the place first, a
  carrot in a dungeon was a carrot-headed avatar. A food animal is the living one except in food places.
  `match` puts a model with every word of a longer name first ("teddy bear" is in Household, "bear" an animal).
  `BIG_NOUNS` no longer rejects a `NEAREST` stand-in (the bus for a van, the train for a tram).
- Made 3D models start Unknown too: `propgen.made_3d` uses the Unknown one made for that very name again (also with
  an old AI-made category like "Wheels") instead of making it twice.
- Sorting: Assets -> Imported, Unknown is the first chip; ☑ Select -> "Move N to:" + Move = `POST
  /api/imported/category {ids, category}`; ✏️ has a select (sent only when changed). `imported.py set-categories FILE.json [--dry]` (`set_categories`): all rows are checked
  first, anything wrong = nothing saved. `merge` goes field by field now, so a job that was drawing pictures while you
  sorted can't put the old category back; `rebuild_index` saves through it too (it measures for minutes).

## Update and restart button (2026-12-15; `tests/test_update_button.py`; the tab browser-checked in dev; a live update +
restart worked in the review)
- Settings -> 🛠 Maintenance -> "Update the app": `GET /api/server/update` -> `web/update_web.py` `check` (`git fetch`, branch,
  commit, `behind`, 15 subjects, `reason` = why it can't), `POST /api/server/update {force}` -> `update` (`git pull
  --ff-only origin main`) then the normal `restart_app`; a 409 = jobs running, as with Restart. Refused (no restart) with
  changed tracked files, another branch, own commits, a file of the user's (ignored too: git pull overwrites those
  silently) at a path the update adds, no git / no checkout, or a failed pull. Never add a reset, stash, clean or checkout
  there: it runs on the user's production folder. Only the user presses it.
- A pull that stopped halfway (Windows can't replace an open file; the 120 s limit) = `_mixed` files that weren't there
  before -> the note `build/update_halfway`, a message with the repair steps, the same on every later check until the files
  are whole again. `send_file` reads files up to 4 MB whole and closes them before sending, so a slow phone holds none open.
- Jobs are checked after the fetch, right before the pull (`JobsOpen` -> 409). `RUNNING` = HEAD at the app's start
  (`restart`: pulled by hand, not loaded yet); `PULLED` = a second click only answers `restarting`.

## Big sentence text (2026-12-15, part 1 "Text and rhythm" of `docs/superpowers/specs/2026-12-15-one-method-design.md`;
`tests/test_sentence_text.py`, `test_transitions.py`, `test_status_tags.py`; stills on real frames + one dev encode; NOT
yet rendered in production)
- **One switch**: `captions.style == "build"` (`sentence_text.is_on`), per video: the editor's Text panel tick
  (`drawBuild`; the old style is kept in sessionStorage), not in Settings' list. Every other style's ASS is byte for byte
  as before (checked over all dev builds). Captions aren't in the picture key: a quick re-render.
- `pipeline/sentence_text.py`: `plan` = timed, placed words (roles small / plain / key / big / stamp; text at `TOP`, or
  `LOW_TOP` where `run_episode.low_text_shots` says: close cameras but not macro, phone, desktop), `ass_lines` (layers
  20-29), `sparkles` (one a script line, Settings `sfx.sparkle` all / big / off). `run_episode.sentence_words` is the one
  source of the words for captions and sounds.
- `pipeline/transitions.py`: `cuts` (one after each script line, inside the pause, never over speech or a reaction),
  `smear_filters`, `block_lines` (a place change). Silent: no place whoosh, line flash or wipes in these videos.
- **What gives way**: title card, sound words, every overlay not in `sentence_text.HUD_OK`, name signs on low-text shots.
- **Status tags** (`overlays` kind `status`, `_status`; only drawn with `build`): `[status: NIGHT 1 ok / KISS 77 / 168]` (a
  "/" between two numbers doesn't split) -> up to 3 rows spread over the whole script line (its shots share a
  `beat_group`). It takes the place the sentence doesn't (`STATUS_Y`: 0.62 H, or 0.06 H while the text is low; `events(
  text_low=)`), moves when the text moves, isn't drawn on a macro shot (all face) and leaves with the end card. Text
  0.032 H (the other HUD text's 0.024 was too small). `parse_directions` takes it out first ("status: hug 3 / 9" hugged).
  Not in `templates.HUD_EXTRAS` (a script's own tag stays in every kind); the writer isn't told about it yet (part 4).
  `captions.hud` (Game overlays) off doesn't hide it: only `hud_kinds.status` or another caption style does (`hud_shots`,
  `llm_lines.off_overlays`). Several on one line = one tag, 3 rows at most. Not drawn on phone screens, shots with a dialog box
  or a text banner (`no_tag`). The count takes `STATUS_COUNT` or half the time left, so the real number is always held.
- **Watermark on call screens** (every caption style): centred at `CALL_MARK_Y`, between "is speaking" and the End call
  button, which covered it in the corner.

## A toaster is not a toaster oven (2026-12-15; `tests/test_toaster.py`; NOT yet rendered in production)
- `imported._main_noun(m, head, kw, cat)` in `match`: 0 = the word is only part of another thing's name -> the model is
  skipped, so a stock or built-in prop wins ("toaster oven", "bookcaseClosedDoors" for a door, "lampWall", "Pipe Wrench",
  avatars in a "Milk Character" folder); 1 = "X with / of Y" or only its folder says so; 2 = it is that thing. In the
  sort key before the categories (after "every word of a longer name"). `_things()` = the last words of the stock props' names; `PART_WORDS` (door, wall,
  rail, ramp, hat...) after another thing belong to it. Odd names go in `COMPOUNDS` (baseball bat, tissue box) or `HOLDERS`.
- Merged with the hand-made categories and checked on production's list by picture: an asked person is only played by
  People / Fantasy & creatures (a chef was the chef knife), an asked animal never by Food unless the whole name fits (a
  puppy was a hot dog), one thing comes before a row or stack of it ("Rock 4" before "Rocks") unless several were asked
  for, a flower / plant pot isn't a cooking pot. Tried and dropped: "the plainest name first" (it chose the odd-coloured
  food of one pack). A chicken is the bird unless the place or the words say food (stock has only roast chicken and a
  drumstick, so elsewhere nothing imported is used). Bare "glasses" are eyewear unless the place or words say drink.
- `words()` knows -es / -ves plurals (`_single`: boxes, knives, shelves, glasses; axe, stove, cloche stay). Tags stored
  before that ("boxe") go through `_single` in `match`, so the index needs no change.
- The speckled oven window wasn't z-fighting: glass (alpha 0.25) is drawn as random dots by Blender's default, at 1-4
  samples. `blender_models.smooth_glass` (every load) blends it. 32 of production's 3,408 models have such glass; 29
  have overlapping faces of two materials - three of the worst looked clean when rendered, so nothing is done there.

## Blocky Made 3D models that are checked and can move (2026-12-15, the user: the made models looked like blurry blobs
next to the stock props; `tests/test_blocky_models.py`; 12 things really made in dev + the episode `zz_check_models`;
NOT yet rendered in production)
- `model3d.make` = draw -> TRELLIS 2 (`PAINTED` 30,000 faces) -> `blocky` (Blender, `pipeline/blocky_model.py`, ~5 s)
  -> `judge`. Returns `{motion, checked}`, not a path. Settings `model3d.faces` = the FINAL count, default 500; a saved
  3000 (the old default, `faces_v` < 2) counts as 500.
- `blocky_model.py`: `like_drawing` (TRELLIS paints without the drawing's light, so models came out too dark / too
  strong: one brightness curve + one colour strength, black stays black) -> `palette` (at most 8 colours) -> `clean`
  (no specks or crease lines, eyes stay) -> decimate, flat faces -> a 128 px nearest-filtered texture, material "blocky"
  (`blender_models.vertex_colour_materials` knows it by that name). If it fails,
  TRELLIS makes a plain 3,000-face one and its record is marked `plain` (worth making again).
- `judge`: the vision model says blind what it sees; the text model gets ONLY the two names (with the description in
  the question it forgot what was asked for: "a pyramid" passed as a garage door opener). Not recognised = drawn once
  more (another seed, what to show); twice = nothing added. Nobody could look = not used, except the Make it real 3D
  button (`made.unchecked`, the card says "not checked"). 23 of 29 test pairs right; a cake still passes as a volcano.
  `readable: shapeless` (a lump, a plain box) is refused whatever it's called; the "or" guesses only count when clear.
  An answer that names nothing ("a toy or game piece", `NAMES_NOTHING`) is refused too.
- `motion(kind)` by name: flyer (birds, bats, dragons, flying bugs), swimmer (fish), else "". A flyer only gets wings
  that beat in its own record `flying_<kind>` (`propgen.flying_def`, asked by `resolve_cast` when `flies()`: fly_by or
  "flying" in its looks), drawn from the front, wings out. `wings` measures the drawn wing angle and levels it first;
  a butterfly (drawn flat, facing us) is laid on its belly and flies half upright. Under 1.3x the body's width = no
  flap, not used. The def's `motion` -> `blender_cast.body_motion` keys the shape keys per frame.
- It stands, flies by and lands (round 1 of the review): `run_episode.flying_copy` gives the fly_bys a cast member of
  their own (`<who>_flying`) and the standing one a `vanish` there when it's on
  stage already (as its first event a `vanish` put it beside her from frame 1); one model for all of it flapped on the ground. Not
  when she ever holds it, and only after `not_a_thing` / `is_real` (a flock became one blob).
- **A render never ends or drags on over a model**: `propgen._make_model` catches everything (`imported._probe` raises
  SystemExit). `MAKING` (per process = per render): no more new ones after 2 refusals, 10 minutes spent on ones that came
  to nothing, one ComfyUI timeout, or when no picture model answers (`model3d.can_look`, asked before drawing).
  `--redo-shots` and `--no-keyword` are processes of their own and make none: they repeat the finished render's picture.
  `assets/imported/refused.json` remembers refused names; Assets -> Props lists them (and plain ones) with a tap to try
  again (`GET /api/assets/retry`, `POST /api/assets/retry/<name>` -> `propgen.py retry <name>`); Make it real 3D too.
- Colours: the palette keeps the hue, TRELLIS turns it (a blue butterfly 18 degrees towards teal), so `like_drawing`
  turns a one-hue thing back, last (its brightness curve shifts the hue too). `bake` smooths ragged borders (5 of 8 neighbours, twice; small patches are left alone).
- Nearly black models (a hedgehog) are lifted further, and "black" is measured against the model itself: eyes stay.
- glTF shape keys arrive switched on unless their value is 0 when exported (all three poses looked the same).
- `imported.add_made` stores a `category` (Animals / its word's / Household) and only the NAME's words as tags: the
  looks' words kept `match` from ever finding a made model again, so every render made it anew.

## Rooms furnished all the way round (2026-12-15, production `zz_test_story_editor` shots 17-19: the side camera saw a bare
wall; the user: "make sure the set behind the main camera is filled out so we don't have to worry about camera placement";
`tests/test_full_rooms.py`; stills of 10 places in dev, before and after; NOT yet in a production render)
- `full_rooms.furnish(recipe)` (end of `run_episode.embed_set`, after `vary`): `ROOMS` = a hand-written list per kind of
  place for the left, right and front wall ("floor things / wall things", `kind:variant`), `KIND` = which list a ready
  place or a `base:` set uses. Answers `recipe["surround"] {defs, props}` - never in `props`, so no obstacle, seat, mark,
  souvenir spot or pointing target. No randomness; a one-off thing (door, fridge, piano) the place has is left out
  (`REPEAT` = what may come twice). A new indoor ready place needs a `KIND` entry (a test says so).
- `blender_rooms.build` (right after the set, so `blender_physics` has them to bounce off): each kind built once, its parts
  joined into one mesh that the copies share (a window's glowing panes stay apart for `night_windows`), no shadow of
  their own (only the soft contact shadow); closes the gap between the left and front wall. `blender_rooms.hide` (after
  the cameras): per shot scales to 0 what reaches nearer the camera than the one filmed - not in the 3D view's .glb.
  Wide and waist pictures stay as they were.
- `kind_of(recipe)` = the list a set gets. A set the AI dressed: the ready place its NAME ends in ("Holiday Dining Room" on
  the bedroom base -> the dining room's), else its base's when its name / description has one of the base's own words
  (`LOOSE` ones don't count, `ALSO` adds some); none when the name has a `NO_ROOM` word ("Inside A Stomach" only borrowed
  the kitchen). Of 64 production base sets 46 are furnished.
- Who may find an `around_*` object in the scene: `night_windows` (the glass goes dark) and `blender_physics` (to bounce
  off) yes; `blender_fire._props_named` NO - "[fire: window]" burned two side windows off camera. Lamps never match (the
  name doesn't say what it is); seats, pointing, obstacles, her cat and souvenirs read the recipe's `props`.
- Twins: the second round only repeats `ROW` kinds (counters, bookcases, lockers...) and other pictures, and two of any
  other kind never stand next to each other.
- **`prim()` is fast** (`blender_build`): a shape is made by Blender's operator once, then its mesh is copied - every
  operator call updates the whole scene (library build 8 -> 4 s without, 58 -> 6 s with the furniture). So a new object's
  `matrix_world` is only right after `view_layer.update()`. Checked: 9 scenes the same object for object, 1,811 stock
  pictures the same (5 by 1/255).
- **The rim light stays behind her** (`blender_lights.rim_turn` / `rim_turns`): filmed from behind (lead, back, an orbit)
  it hit her head-on and her hair was white. Up to 80 degrees round it stays put (front and side shots are
  pixel-identical), by 130 it has turned all the way with the camera.
- The `side` camera: its place was fine in shots 17-19 (only the wall was bare). Near the wall it stands at (right mark) it
  was squeezed round to her front: with under 2.5 m there it films from the other side now.
- Stock `window_curtains` and `bookshelf_low` had two surfaces in one plane (half a window, missing books): moved apart.
- Not covered: free AI layouts (theme `ai`), the built-in Cafe, game maps, pattern worlds, outdoor and air sets. The
  dreamcore places only get a few portholes (empty on purpose).

## Big text keeps off faces (2026-12-15, the user: "fix the text so it never covers her face but is closer to the centre";
`tests/test_sentence_text.py` `Faces` + `Boxes`; dev renders with every camera and a guest, every frame measured; NOT yet
rendered in production). Replaces `TOP` / `LOW_TOP` of the section "Big sentence text".
- `pipeline/blender_faces.py` (end of every Blender build, ~4 s a video): each visible face -> `timing.json`
  `shots[i].face = {who: [[rel frame, left, ear top, forehead top, right, chin]]}` in shares of the frame, 12 times a second. Her,
  co-stars, guests, imported people; not crowds. The scene merge carries it like `head`.
- `run_episode.text_boxes` = those faces plus what has its own place: name signs, arrows, dialogs, phone screens, the desktop
  window, an HP bar's room, a text message banner, a cutaway's middle; only overlays that are switched on (`hud_shots`). An
  older render without `face` goes by its camera (`FACE_AT`, full width): made for her, so a co-star or guest who stands
  higher or lower in an old render can still get words on the face.
- An imported person's head (`_imported`): all that hangs on its head bone, else its head mesh, else the top `_neck` share of
  the model (36-70 %, more for a wide crown), hats, horns and snouts included - too much on purpose. The first version took the
  top fifth: words over the Silly Dragon's eyes and a hat avatar's face. 56 of the user's People / Fantasy & creatures models
  checked by eye. `tests/test_blender_faces.py` (one test starts Blender).
- `sentence_text._place`: the spot nearest the middle where no word touches a box while it's shown; a script line keeps one place.
  No room -> smaller (`SIZES`, floor 0.042 H), then each block its own place, then a move only at a camera cut (`still` = the same
  word again, no landing), then fewer rows, then one plain row above the watermark. Nothing fits = those words aren't drawn until
  the next cut (logged). A head under `SMALL_HEAD` gets the words over it, not across her body.
- Status tags take the side the words leave free, keep off faces too (the right side, a little higher, else none for that shot)
  and never show on a macro shot.
- Not covered: the sparkle's flying specks can cross a face for a few frames. The falling blocks of a place change cover everything.

## POV stays in your eyes, the pat is on your head (2026-12-16, the user: "should be in pov style but has the camera changing,
like pov style being patted on the head"; `tests/test_reel_styles.py`, `tests/test_pov_camera.py`; the user's own script directed and rendered in dev, NOT
yet in production). Replaces "POV only every other line" of 2026-12-11.
- Template `pov`: every shot is the `pov` camera. `autodirect.direct` locks it like selfie and once more after `trips` (a fall
  too: you look down at her on the floor, checked in stills); only the script's own `[cutaway:]` / `[show:]` / `[frame:]` leave it. No recap
  cutaways, no AI scene / cast guesses (make_web), no cat shots of its own (pet), no bookends, and `review.fix_plan` never swaps a
  POV shot's camera. Jumps become celebrate (Blender lifts the camera to 2.2 m for a jump). Holding things works in POV (mug, cat:
  stills), so `NO_HOLD_CAMS` lost it.
- A second person: the lock drops `both` / `pair` / `stroll` / `talk_to` (a two-shot stood 4 m away, talking to the guest was her
  profile). The camera always stands in front of HER and turns to whoever speaks; they face you (`pov_eyes`,
  also what their eyes look at). A new speaker = your head turns in `POV_TURN` 0.35 s (a second TRACK_TO fades out; too few frames, a
  cutaway before it or another spot = a cut). Someone right beside her (after a hug): the aim is the middle of the two.
- `blender_build`, the `pov` branch of the camera loop (also for a quake's shake; `glide` is ignored): `pov_near` eases her
  closer (`POV_NEAR` for a pat, `POV_SOFT` on sad / blush / heart lines) and carries on over the cuts; the view breathes (lens
  shift 0.4 %), looks up 10 % while she is near and dips 6 % with each pat (`TRACKS[..]["pat"]` = how far down the arm really is, so
  it follows any spring). `pov_up`: she hops or floats = the camera goes up with her, a moment ahead; the camera itself is 0.3
  higher (its old height was her skirt's hem).
- `[pat]` on a POV shot plays `animlib.POV_PAT`: her palm comes down and grows at the top of the frame, rests, goes up, about one
  a second. From any other camera that arm crosses her eyes, so there it's the old `pat`. The first try kept the hand above the frame:
  only a forearm was seen. 32 held poses rendered; the arm further back (-1.9), or her head further down (`head_down`), put the
  forearm 7-10 cm into her head. `python pipeline/clipcheck.py idle pat@pov` checks this one.
- No "Dark flash between lines" (`flash_times`) in a POV video: the camera doesn't change there.
- `[sad]` with happy words: `[sad]`, `[angry]`, `[scared]`, `[surprised]` are an action AND a face, `parse_directions` only set the
  action, the face came from the words ("nya" = happy). Every kind of video. Now the bracket sets both; a second word still wins.
- End card, every video: `run_episode.end_card_y` = the middle, else the nearest height clear of every face (`text_boxes`).
  An eye close-up has no room: it stays in the middle.

## Make it better keeps the brackets (2026-12-16, the user: "when I did the fix script at the bottom, the brackets got
removed"; `tests/test_script_fix.py` `Brackets`, with their two real cases; run live with gemma3:12b in dev; NOT yet used in
production)
- gemma3:12b gave all 11 lines back word for word without one bracket; `improve` only asked it to keep them. Now
  `script_fix.keep_brackets` acts ONLY when the answer lost them wholesale (the script had directions on 3+ lines, the answer on
  under a third as many); any other answer is left exactly as the model wrote it. The first version restored line by line and
  guessed what the note meant: texts, fire and hats the note had taken out came back.
- Then: the same line (`SAME`, words in order: "nest" -> "pile") gets its directions back; a really rewritten one a mood / action /
  camera at most, and only with equal line counts. Never what the note takes out (`_unwanted`: the kind by its everyday names,
  `CALLED`, or the thing), nor someone / something the new words don't name any more. "Mom:" only when she's still in the rest.
- "It's missing brackets" couldn't work (the prompt said "No new kinds of brackets"). A note about brackets, expressions, actions,
  cameras... or a script without any: the prompt offers `llm_writer.STORY_WORDS` (the story writer's own list). Still none =
  `_directions` asks for {line number: one word} as JSON; still none = a plain message, the script unchanged (a rewrite that
  also followed another wish in the note is kept).
- Looked at and left alone: `review_script`, `polish_script`, `factcheck.fix_lines` keep each line's brackets in code; the story
  editor's rewrite (`story_editor.edit`) kept 11 of 11 both times it ran in production.
- Known: "take the mom out" of a short script can still end in "only gave 3 usable lines back" (under 60 % of the lines).

## One pigeon, in pigeon colours (2026-12-15, the first production run of the flying models, `zz_test_pigeon`: a golden
pigeon flew past a grey block one, and from a script it never came back; `tests/test_blocky_models.py` OneBird, Drawing,
FromAScript; dev render `zz_check_three`)
- `model3d.draw`: "in the most typical, instantly recognisable real-life colors of a <name>" ("natural colors" made a
  fire hydrant sand-coloured), or "in exactly the colors named" when the name or looks have
  a `propwords.COLOURS` word (not the thing's own name: an orange). "Solid bright color" alone drew a golden pigeon.
- `resolve_cast` makes the standing one first; `flying_def(like=its def)` gives the flying one `colours_of` (the standing
  model's file). `blender_models.recolour_like` swaps its texture colours while loading (`model3d.like_colours`: small
  colours such as a beak go to their nearest, the rest becomes the big colour of the same brightness), so a flying model
  made earlier in other colours fits too. The standing one isn't a blocky made model = no flying copy: one look for both.
- `tidy_events`: a thing is gone after `fly_by` / `fling`, so it may appear again. People (they run in) unchanged.
- The "ComfyUI too slow" drawing took 421 s (normal 16-45): 305 s on its text step, until about when Ollama's 5-minute
  keep-alive ended for gemma3:12b (8 GB), with other Blender renders on the card; gemma alone only makes it 26 s instead
  of 16. `model3d.free_card` lets go of this PC's Ollama models before a drawing; a job nobody waits for any more is
  cancelled (`comfy.cancel`: it drew on for two more minutes). One slow drawing no longer ends 3D models for the render,
  a second one or a TRELLIS timeout does. The 300 s stayed.
- `--no-render` makes no new models either (`MAKING["off"]`).
- Round 4: a colour named for a part ("a rooster with a red comb", the judge's "orange beak") leaves the rest in its
  real-life colours; a made-up one for the thing itself ("a purple pigeon", `UNREAL`) is for all of it, legs
  and feet said too, or they came out red on some seeds (`model3d.colours_asked`). "A white rooster" keeps its red comb.
- `+pigeon` and `+flying_pigeon` in one script are one bird: the flying name is resolved last, `like` the other one's def.
- Shapes saved because 3D couldn't be made just then get two more tries: two later renders ask `made_3d` again
  (`propgen.made_after_all`), linked like Make it real 3D. Nothing is used up by previews, passes over a finished render,
  a reached cap, a second use in one render, or ComfyUI being off. A refusal, ✅ and "Use the shapes again" end it.
  Props saved before this have no tries, and a prop already inside a saved set isn't asked for (only `design` asks).
- Round 5: the tries left are in `assets/imported/want_3d.json` (beside `refused.json`, same helpers `_notes` / `_note`), not
  in the prop: there they were in the picture's key, and a text-only re-render made every frame again. A prop with ✅, a
  `form` or a `made` is the user's choice and is never asked for ("Use the shapes again" sets `form: "3d"` when there was none).
  After the minutes a model takes, the prop is read from disk again and only `made` changes (`made_after_all`, `make_real`):
  a ✅ or height set meanwhile was lost. No picture model answering (`_can_check`) uses up no try either.
- `model3d.SPECIES`: a "blue whale", "red panda", "black widow" is a kind of animal, not a colour somebody asked for. A list,
  since nothing else tells them from "a white rooster". "Legs and feet" only for animals that have them.
- Round 6: the model stays in the Made 3D pack, so `imported.match` brought it back for a ✅ / `form` prop before the library was
  looked at. `imported_def`, `flying_def` and `castcards` now ask `shapes_chosen` (by the model's name and the asked one; a
  later Make it real 3D = `made` wins again). Not changed: a video or set that has the model saved in it, as it may be a pick
  made on that video's cards. A note that can't be written is logged, and the prop is saved before it.
- Round 7: where only the model counted before, the prop you chose counts now: `[show: x]` (before an explainer is designed),
  `story_editor.in_library`, a set's small things (`set_bases._Picker`, `design=False`).

## Soft arms, a thud when she falls (2026-12-15, the user: "slower arms", "a soft thud when she falls"; `tests/test_soft_arms.py`;
dev builds of production's `zz_test_rooms` / `zz_test_moves` and 33 gestures back to back; NOT yet rendered in production)
- **Why arms snapped**: at a cut (and where her talking hands start or stop) the asked-for arm pose changes in one frame, and
  the 3.2 Hz springs, pulled at full force from the first moment, covered about a quarter of the way in that frame.
  Softer springs would have blunted claps, chops and word beats too.
- `Smoother.ease_arms(p, s)`: where the action changes (the beats of one line are one action; calm hands that start or stop
  talking count too) and the arms' target jumps more than 0.1 rad, the arms crossfade from where they are to the new action:
  `lerp(old, target, u)` over `ARM_BLEND_S` 0.5 s, for a gesture a third of its time at most (at 0.4 s it's still held 8 frames).
  Never outside the two poses; the first frame is one frame on, so a 2 fps storyboard shows the new pose. No fade when she's more
  than 0.3 m away at the cut (a chair: the springs start in the pose) or gets up from lying. `wristL/R` are sprung now (the loser
  L's hand jumped round in one frame).
- `blow_kiss` waits 0.2 s before the flick (its lips pose came and went during the fade). A silent shot (`talk` 0) counted as
  talking for its first frame: no more.
- Numbers (the hand's change of speed from one frame to the next): rooms 7.1 -> 1.6 m/s, moves 6.2 -> 1.6 (but the cut after a
  fall, which starts clean on purpose); rise 0.11-0.17 -> 0.19-0.32 s. Boxing, chop, shush keep their top speed.
- **Tried and dropped**: the jump taken out and given back on top of the new gesture (the old pose's leftover came on top of a
  gesture that rises by itself: elbows at 2.9 rad, a hand 7 cm in her chest from one gesture to the next - clipcheck with `idle`
  in between never showed it); the elbow first and a swing outwards on the way out (hardly better once it's a crossfade).
- Left: after `think` her thumb takes 4-6 frames to leave her cheek (main: 0-1), hands pass each other on some changes.
- **Thud**: sound slot `thud` (no trigger words). `note_landings` writes the frame each real fall (hers, a co-star's, a guest's)
  hits the floor into timing.json's shot as `land`; `sfx_events` plays it there at `THUD_VOLUME` 0.5 of the effects' volume.
  Not for a stumble, a cutaway, with automatic effects off, or when you or the script chose the
  line's sound by then (`""` too). A sound the director added by itself ("Oops" = fail) is marked `sfx_auto` and doesn't stop it.
  Dev encode: 0.13 frames after the landing frame, hers and a guest's. The app's start makes any missing built-in sound.

## Small leftovers of part 1 (2026-12-16, `tests/test_leftovers_1216.py`; dev scenes built and single frames looked at, no
production render)
- Job titles: `videos_web.video_title` (the name in labels.json, else the episode's title); the user saw "zz_test_pov" in the
  queue. `feature_tests.make` takes a free name (`_2`, `_3`): they had turned a test episode into a video of their own.
- `studiotrace.prune` runs once when the server starts; it only touches `logs/trace/`. A picture shown again is touched, so a
  recent trace keeps it.
- `llm_writer.first_person` made "Mom's on the phone. She wants my car" into "I want my car". "she" now stays with I / me / my in
  her own clause, or after somebody else in this line or the last (`_whose`). The first version took every capitalised word for a
  person ("So she moved to Paris" stayed she): now only speakers, guests, your characters / actors, common first names and
  person verbs count. "the chef" or a guest who spoke may be a man: "so she" after it is herself. Compared on all
  production scripts (read only): no line worse than before.
- A ✅ library prop of exactly that name beats the stock prop, as What wins says. `full_rooms.kind_of`: one word of a place's name
  counts only when it isn't another base's word ("Memory Bank" on sci-fi). "dress" never matches the model "Female Dress".
- `direct_story.point_at_things`: `[point]` with no target aims at the thing brought on beside her (not in POV videos).
- Orbits are checked against the set's props at 13 points on the way: shorter, else a push in, else still. Seen in the library, the
  office and the medieval market; most orbits stay as they were.
- Sky sets: the drift used `hash()`, different every run; now seeded by the object's name.
- A guest who falls while she sits: the camera is neither behind her seat nor at the faller's feet.
- Text: low caption styles stay over the call screen's bottom 15 %; `sentence_text.same_line` joins a beat group across a silent
  shot (captions and `speech_spans`); a last big word takes the word before it along; word times that aren't numbers = by length.
  A line mixing macro and close-up needed nothing any more: words are placed by the measured faces.
- `comfy._too_slow`: within one set a dead picture check already stopped the rest; now a timeout also counts for the job's next set.

## The POV and pigeon test videos (2026-12-16, `tests/test_pigeon_1216.py`; stills looked at in dev, no production render)
- **Captions over each other** ("See?" under "Already better."): Whisper never heard "See?" and gave "already" its time (0.0), so
  both groups started together and the 0.12 s floor drew them over each other. `run_episode.chunk_starts` (every style but `build`):
  a group with no time of its own gets its share by word length, one said faster than 0.12 s holds the next one back, one after the
  shot's end comes earlier; other starts are untouched. Compared on 1,697 production videos in every style: overlaps only where the
  clock rounds (0.01 s), `build` byte for byte the same; the starts that moved, moved by 0.02 s (median).
- **Taking off**: a `fly_by` always crossed from off stage. On stage it now rises from its spot (`blender_cast.take_off`), on its own
  side of her, round people and the lens; the flying copy starts at the standing one's place, turn and size (`takes_off`,
  `STOOD`). With nothing standing the keys are the same as before. The cameras stop framing the empty spot after it.
- The stiff bird in production was the standing one: `flying pigeon` is in the library, but the standing pigeon is made of shapes,
  and `flying_def` never mixes a shape bird with a made one (the made one is golden, the other grey). Left as it is.
- **Size**: demo things are doubled (0.42-0.9 m), so a 0.3 m pigeon stood 0.6 m tall. Real animals: x1.1, 0.3-0.9 m
  (pigeon 0.33). Not for rubber ducks, hot dogs, "box with cat" or stock props.
- **Pointing**: `mid_height` gives the middle of the thing at the spot she points at; `a_point` lowers or lifts the arm to it. Shoulder
  to fingertip is 6-9 degrees off a pigeon; clipcheck clean on both sides, in front, with a tall and a far thing.
- After a review: a bird that comes back keeps its spot (`f_end` counts `fly_by`); with `appear` and `fly_by` in one shot the flying
  copy waits until the standing one is gone; a grown one takes off as big as it stood and is pointed at higher up.
- **Big sentence text** crashed on 24 old videos ("min() iterable argument is empty"): Whisper heard "Number 2:" as "2.", both words
  got one time, and where the faces left no room for the whole line a block was over before it began. Real: the cached word times
  give the same on a re-encode. `sentence_text._timed` gives such blocks a moment of their own, only there.



## An even mix of auto-made videos (2026-12-16, `tests/test_even_mix.py`; no production render)
The user: "make sure that there is an even spread of video types", the new captions "were not used at all", and explainers with 3D
models must stay. (By styles they mean the kinds of video; looks were left alone.)
- **Measured in production** (51 auto-made rounds that day, 50 videos): Mini story 10, Quick facts 8, How it works 5, Talk show 0, the
  rest 1-3. Big sentence text 0 of 50. Over 7 days (792 videos, mostly one script a video) it was far more even: 21-63 a kind.
- **Why**: (1) half of the items kept the kind their idea was stamped with, and free ideas are mostly How it works (55), Quick
  facts (44) and Mini story (23) of 179; (2) the other half got the least used kind whatever the topic; (3) since three scripts are
  written for one video, the judge picked the winner on the story alone: Talk show was written 26 times, weak 17 times, and its 9
  good ones never won, so it stayed "least used" and took a place in every second round.
- **Now**: `autopick.fitting_kinds` (plain rules: the idea's own kind, kinds that work for any true / made-up topic, picky ones by
  the topic's words, serious topics without jokes, company needed) -> `spread_kinds` takes the least used, in the idle round and
  the weekly plan; `batch.choose` renders the good script whose kind came up least, the judge only decides between equals.
- **Captions**: `batch.make` writes ALL the caption settings with `style` "build" into the episode (`remember_look` leaves captions
  that are there alone; only the style would have left the rest following Settings). At most half of the last 10; kinds with their
  own caption style take turns with it. Never in brain rot mode, nor for `NO_SENTENCES` (their POV card, meter, facts or
  counter would disappear: `sentence_text.HUD_OK`).
- **3D explainers**: How it works always asked for a model, but all 5 of that day wrote "[show: thing]", word for word the prompt's
  placeholder, and "thing" is junk, so nothing was shown (11-27 to 12-15: the scripts named real objects). The prompt now says
  `[show: <that object's name>]`: 5 of 5 drafts with gemma3:12b named a real thing (spirit_level, espresso_machine). "One plain
  word" gave vaguer names (machine, wing). Left: 54 of production's 57 AI-designed explainers fail their look check, so an object without an imported or stock
  model still shows nothing.
- **Simulated** (40 videos x 30 runs, production's free ideas, that day's weak and win rates, no AI): most of one kind 4.1 -> 3.1,
  Talk show 0.6 -> 2.0, Conversation 1.0 -> 2.2, How it works 3.6 -> 2.4; Big sentence text 0 -> 17.5 of 40. Rarer by nature:
  Couch date 0.5, Party 0.6, Duo vibe 0.8, Cosy explainer 1.2, Talk to you 1.3.
- **After a review (same day; replaces what it says above)**. About 20 % of the matched kinds were silly or tasteless (Chernobyl as a
  Talk show, an auction that "works" as Walk and talk, the Boston Tea Party as Party chaos), and the judge was overruled in 29 %.
  - Kinds match the topic only, never the angle; `ai`, `work`, `guilt`, bare `tea` / `party` are gone; Talk show only for light everyday
    topics, Top 5 only for a plural topic or the idea's own kind; more disaster and crime words in `SERIOUS` (that one reads the angle
    too), which leaves quick_facts, how_it_works and deep_theory. The ideas AI's own Cosy explainer / Talk to you needs its words.
    Unsure = what_if, quick_facts, myth_or_fact, guess_what (true) or what_if, mini_story, pov (made up), + conversation with company.
  - `weekly.pick(fits=)`: each kind in turn gets the newest idea that suits it, or rare kinds would wait for a topic to come by.
  - `batch.choose`: the judge is asked about each pair both ways round; when it changes its mind they're equal and the kind made
    least wins (18 real pairs with gemma3:12b: 9 ties; Talk show would win 5 of 8). No verdict from the editor = the judge alone.
  - Newest = the stamp in the episode's name, not the file's date; ideas you picked don't count in the caption half (`batch.auto`).
    Cosy explainer and Desktop meme may have Big sentence text.
  - `show_def`: an exact stock / ✅ name first (Brain, Heart, Battery were rejected as body parts / junk), only a model that really is
    the thing (`_really`: a graphics card was playing cards, a processor a food processor, an ice cream machine a centrifuge), and a
    failed design becomes a Made 3D model. 101 names from production's How it works videos, AI off: 30 right, 3 doubtful (photo =
    painting, bill = cash, machine), 0 clearly wrong, 26 would try Made 3D, 42 nothing (mostly words like "next"; but cog, prism, lockpick
    and neuron are junk words too).
  - 60 random production topics: 3 silly (a painter's "chocolate" paint as Party chaos, two cyclones and station lights as Top 5).
    Simulated again (40 runs): most of one kind 4.2 -> 3.5, Talk show 0.6 -> 0.9, Conversation 0.9 -> 2.4, Big sentence text 19; but
    17.6 different kinds instead of 20.2: the price of only using a kind that fits.
- **Kind first, topic second (same day; replaces topic first)**. Few news ideas suit a sofa, so the light kinds had almost vanished
  (Duo vibe 0.1, Talk to you 0.2 in 40). `weekly.pick` now takes the kind made least lately, then the newest unused idea that suits it
  (Reddit's first), else a topic from `randomvid.KIND_TOPICS` (14 for each picky kind). Only the kind's title hint and no topic gave
  science questions (gemma3:12b: "How stressed are you? How do stars die?"). The ideas AI's own picky kind counts only when its words are in
  the idea. The 🎲 cards only add a place, mood and time now. `spread_kinds`, `ranked_kinds` and `kind_rank` are gone (`pick_kind` still
  asks learn.py).
  - Idle rounds used the default guest / co-star chances first and the user's after that, so both counted; now only the user's. Kinds
    that need company get a co-star, and are left out when there is none or the switch is at 0.
  - Simulated (40 runs): 21 different kinds, most of one kind 2.0, least Talk show 1.6, Big sentence text 17. 75 % from an idea (was 100 %).
    60 items: 3 silly (two cyclones as Top 5; a wolf and a game's frustration as Gadget story).
  - `show_def`: a lone word the studio has no model for (cog, prism, lockpick, neuron) is asked of the AI instead of refused. gemma3:12b: yes
    to those and binder, no to neural, ideal, promise, csv. Words like "next" and "words" are refused without asking.
- **After the second review (same day)**: `batch.topic` is kept in the episode; a kind's own topic comes back only when all 14 are used
  (then `ideas.invent` with the kind's title hint gives a new one, without AI the one used longest ago). Without ideas or AI, at 50
  videos a day: about 6 days (at random it was a median of 1.4). The random place is drawn before the guests again, who may suit
  it, and GUEST_TOPICS knows more of the home: guests in 11 % of the scripts again (8.3 % before this, 13 % on the old code). An
  explainer design the picture model didn't look at counts as failed and isn't saved. The weekly plan waits for disk space too.

## Her mouth opens with the sound again (2026-12-16)
The user: "the mouth movement isn't as good as it was before the giant overhaul". Cause: the word-time lip sync of 12-15 00:32
(`9b69f6c`), nothing later (the same test episode rendered 12-15 22:27 and 12-16 11:55 has identical mouth keys). Two faults:
- The I and E shapes of her face part the lips by 1.4 and 5.8 mm at full (A 18.5, O 23, U 10), consonants were set at 40 % of that,
  and most English vowels are written e or i.
- Word times are too rough to open a mouth by ("People" and the word before it both at 1.5 s; a word's end is a guess).
Lip gap from the shape keys against the loudness of 3 videos' takes (middle row = their finished scenes; the others = the code run on
the same takes; a finished 12-14 scene gave 4.4 openings / s, 91 % apart):

| | openings / s | lips > 5 mm apart | while the voice is loud | shut while it's silent |
|---|---|---|---|---|
| 13 Hz sine (before 12-15) | 4.2 | 82 % | 82 % | 4 % |
| word times (12-15 to 12-16) | 2.0 | 46 % | 48 % | 49 % |
| loudness + word shapes (now) | 3.5 (about 4.5 while she speaks) | 63 % | 92 % | 84 % |

- `run_episode.mouth_track(wav)` = 0-100 at every 1/30 s: loudness stretched between the quietest and loudest moment of the
  neighbouring syllables, shut in silence. Cut over the beats of a line into shot `mouth`. Works for every voice and language and for
  guests; no 16-bit wav or no voice (storyboard) = the old steady flap.
- `mouth_at` takes the opening from that; the word times give the vowel's shape and shut the lips on m / b / p. Accents are stripped.
- `talk_mouth` / `VOWEL_KEYS`: every vowel brings the jaw (A) down, so each parts the lips 17-22 mm. Open smiles (Joy, Sorrow, Surprised)
  shrink and grow with the words while she talks: a held smile kept the lips 16 mm apart, so she never closed them.
- Pure word humps (one a syllable) were tried: 36 % shut in silence, the times are the weak part.

## Guests say their own lines (2026-12-16, `tests/test_who_speaks.py`; no production render)
The user: "co-actors and other characters are not talking and lavender is taking their lines". Labels, voices and beats were
right in the videos that were measured (the pitch changes with the speaker); the lines were lost before and the mouths after that.
- **Lost in the script**: the writer copied "Name: ..." from its own instructions and `tidy_glitches` dropped those lines; the line a
  guest came in on had no name ("[+mom enter] Honey, build it smaller!"), so she said it; "Dr. Anya:" hid behind its dot. Now
  `llm_lines.own_words` puts the name in front (whoever came in / is on stage) and the instructions show "Mom: ..." instead
  of "Name: ...". It stays hers when unsure: line 1, a line that names them or says he / she, one starting with and / then / now...,
  one with "nya", one that tells what happens ("The front door burst open.", "Oh no, I forgot..."), a quote of someone who isn't
  on stage. "Lost it, fam!" - a bus ticket? = the quote is the guest's, her reaction a line of her own.
- **A co-star without a word** (Rosie in the Beatles cake video): `their_sounds` gives a line that is only their profile's
  sound to them ("She stared. Arf!" stays hers), a draft where an asked co-star is silent loses to one where they talk, a rewrite that loses their lines isn't taken.
- **Mouth turned away**: on 2026-12-16, 28 of 50 guest shots were filmed over 60 degrees from the front. Each beat started again from
  the walking direction, and she stood in the camera's way so it swung round to their cheek. `blender_cast.talk_share` turns a guest
  less towards her when that keeps a camera free, and they go on from where they faced (already turned at a cut). Built without
  rendering, old -> new at mid-shot: Noelle 73 -> 28, Mark 74 -> 27, Brenda 69 -> 46, Dad 75 -> 29, Jasper 88 -> 77 and 52 -> 52.
  **Open**: with three people on stage it hardly helps (Mom beside her and Pip: 45-77 degrees mid-shot, before and after).
- **Mark had a woman's voice, Noelle a man's**: a name nobody knew was a coin toss; `actors.FEMALE_NAMES` / `MALE_NAMES`.
- Checked: 25 production episodes of the day through cleanup and director: 21 the same, 4 fixed (cheese puffs, home server, digital
  mess, Japan); the Beatles cake is only helped by the choice between drafts (two others had lines for Rosie). All 1,446 raw drafts of 12-13 to 12-16, old against new. Five writer runs with the new rules: every
  guest labelled. Older finished videos keep their scripts: write or edit those again.

## Guests turn without a snap, imported people move like everyone else (2026-12-16, `tests/test_guest_turns.py`; no production render)
The user: "the generic guests when rotating kept snapping back and also models like construction workers harry have only 1 animation
and it looks cheap".
- **The snap**: `animate_person` started every segment (each beat of their own line is one) from `y0`, the way they last WALKED, and eased
  to her in 0.4 s; "keep the last pose's yaw" was a comment without code. Measured per frame on rebuilt production episodes: Mark 47
  degrees back at 7 cuts, Brenda 47 at 5, Mom (VRoid actor) 66 at 8. f34cdac carried the yaw on but stood them turned at every cut; in a
  built test (walk, hug, POV, her on a chair, fall, exit) that still left jumps of 19-148 degrees at 8 cuts that are no hug or fall.
- Now `blender_people.Turn`: what they should face is worked out as before, and wherever it can jump (a segment, a shot) they ease there
  from where they were, 0.4 s, the short way, the number never wrapping. Left on purpose: the cut after a fall (after a hug too until 2026-12-17: 49 degrees in one frame with the same camera). A walk's
  own turn (0.25 s) is gone for guests, and nobody turns back to her as they leave. Her and the co-star: yaw and head the same to the last digit.
- **Why Harry looked cheap**: imported people were things with clips. His file has 24, but `CLIPS` found Idle, Walk and one reach
  ("Interact") looped through every line; actions of his lines were ignored, he stood side-on the way he walked in and never looked at
  anyone. The four Animated Men did worse: "Man_" wasn't a known prefix, so they clapped from start to end.
- **The library**: 62 people. 19 have a skeleton (4 men, 4 women, 11 modular men with Harry), all with Quaternius' bone names; 43 have none.
  Sharing clips would have given 4-5 usable ones (the rest is guns, swords, dying), so the bones are mapped to the pose channels
  instead (`blender_build.ModelRig`, a `VRoidRig`): all built-in and generated animations, looks, nods, springs, walking, hugs, falls.
  Their feet hang on the root (made for IK), so they're carried along with the shins. Fingers curl. A hug is lower: they are taller than her.
  The three animal astronauts and the big enemy have the same bones; mechs and flying enemies don't and keep their clips.
- **Without a skeleton** (`whole_body`): breathing, weight shift, rocking steps, a lean into stressed words, and they turn to her. 7 of the 43
  stood with their back to the camera: `face_front` compared the toes with the middle of the whole body (hats, hair, raised arms); now
  with the legs. Looked at on one sheet (corrected after the review, below).
- **Open**: three on stage: Mom stood 1.1 m straight behind Pip, 52-66 degrees off the lens: that's `spot`'s place, not her turn. No mouths
  on these models. `point` on a guest's own line is still left out (`GUEST_SKIP`).

**After the review (same day)**
- Hands: the poses are measured on her, so on these people a facepalm ended 5-7.5 cm inside all 19 heads. `ModelRig._hands_off`: the hand's
  points against 200 planes round that person's own head and neck (hair, helmet), 1 cm clear, by swinging the forearm and the arm, never out
  under the chin. The modular men's heads start 0.37 arm lengths above the shoulders (her: 0.27), so ten face gestures still ended at the throat
  or with crossed hands: those play one with the same meaning (`blender_people.SWAP`). Moving the hand by two-joint reach, and lifting it by
  the difference, were tried and read no better. bmesh's convex hull was tried first and came out broken (up to 33 cm off) on Harry's and Swat's helmets.
- Feet and knees no longer sink: the hips are lifted by what the lowest one is under the floor (modular men 2-4 cm in a walk).
- Turns: the length grows with the angle (`TURN_A`; half a circle 0.9 s, at most 10 degrees a frame) and the separate 0.35 s turn at the end of
  a walk is gone (24 degrees a frame).
- `face_front`: shoulders times legs decide side-on, and side-on always means facing +X: Santa, "lil dude" and the Astronaut face front.
  Among the creatures the gnome and one mushroom boy still stand side-on, four-legged animals in profile.
- People without a skeleton slide to `walk_to` / `run_to` / `sneak_to` (they jumped there). `imported.FROZEN` (sitting, running, picking up,
  walking) isn't picked as a guest unless the script names that model; `still` for actors made from a thing (`imported.LIVING`).
- **The hand met the head with a jerk** (second review): the push-out was worked out frame by frame, up to 30 cm per frame squared more than the
  act itself at 30 fps. `ModelRig.ease_hands` now keys it once all frames are known: `blender_people.eased` takes the largest correction
  within 0.1 s and averages it, so the hand gives way before it arrives; the smoothed path is measured against the head again, three times.
  Seconds, not frames: a 2 fps storyboard keeps the exact ones. Never over a cut (the beats of one line are no cut).
  All 19 at 30 fps, 19 acts: at most 3 cm per frame squared more than without the push-out, most under 1. The price: a hand dips into the
  head's hull for 1-6 frames in seven acts (boxing 5 cm on the Spacesuit, brush_teeth, stinky 9, scratch_head 7 on one man). Tried: following
  with a 0.35 slerp (it lags: 10-12 cm for up to 26 frames by the same measure), an average only, one round instead of three.
- `nom` is `pat_belly` on all of them (`SWAP_ALL`): the bites went through the chin, or beside the head.

## Nobody stands still: a small dance as the standing pose (2026-12-17, the user: "try an idle animation like a cute little dance so people are not standing still")
- Three were shown as GIFs beside the old breathing: A a bounce from foot to foot, B a bop with loose hands in front, C a sway with the hands
  beside the skirt, up on her toes. The user: **"A, with C when happy"**. B is gone: its raised hands competed with the gestures (they
  reached her mouth when she talked; on Harry they read as folded arms; fists read as finger guns).
- `idle` is now `blender_build.a_stand`: `a_idle_bounce` for her, co-stars, guests and listeners; `a_idle_sway` on HER lines whose first beat is
  happy. `_dance` gives one answer for all beats of a line, looked up by frame (a guest's wait runs on over several lines).
- Plain standing (`a_idle`): seated, off the ground or an air set, a beat that is sad / scared / angry (the expression or the action's own), a
  closeup / macro / dramatic / selfie / pov beat, the deadpan look, a big event, a kind whose tone says calm or deadpan (today Deep theory and
  Fake lore), a title `autopick.SERIOUS` knows (war, illness...). One close beat keeps the whole line still.
- C's arms are wide: with someone or something nearer than about 0.55 m plus their own size (`_in_the_way`), or something in her hand, she bounces.
- Gestures stand calm underneath (they were checked for clipping that way) and the dance comes back as they settle (`rest`); a nod goes on top.
- Nobody in step: tempo, start and drift come from where they stand, size from the line. The clock runs on through cuts.
- Feet: new channels `toesL` / `toesR` (heel up, by the foot bones) and `flat_feet` (bent knees tipped the shoes 2.5 cm into the floor). The
  lifted foot's heel went from 0.2 to 0.07: nothing sinks. Studio bodies have no knees: they lean. Imported people don't go on tiptoe.
- Measured: walking, sitting, lying, kneeling, hugging, POV, close and sad shots are the same to the last digit as before. clipcheck clean; with
  talking hands the bounce has 3 frames of a hand 3 cm in the skirt (before: 2 frames, 2.9 cm). Big sentence text keeps one place a line.
- **Old videos get the dance too when they are rendered again** (`blender_*.py` is part of the picture's key). No setting.
- **Second round, same day**: over 59 real episodes people still stood still for 50 % of their standing time (one close beat stilled its whole
  line 30 %, calm kinds 15 %). Now 6.6 %: full dance 58 %, half 14 %, small 22 %. What stays still: macro / selfie 2.6 %, sad / scared / angry 3.3 %, rest
  (an action with such a face, a big event) 0.7 %. This replaces the close camera, deadpan and calm kind rules above.
  - `_dance_size`: `CLOSE_SIZE` 0.33 for closeup / dramatic / pov, `CALM_SIZE` 0.5 for calm and deadpan kinds (the bounce only, never the sway); a
    new size eases in over `SIZE_EASE` inside a line. Macro and selfie stay still: at a third the room behind her eyes moved 14 % of the
    frame (9 % standing, twice the speed), and her phone hand drifted 10-14 % (4-5 % standing).
  - A `SERIOUS` title doesn't still a kind that jokes (`templates.MADE_UP`, the cosy explainer): "How heavy does a nuclear burger taste?".
  - After a hug the guest stays within her reach: `_in_the_way` knows them until they walk on or leave, so no sway (her arm went into Harry).
  - Nearer than `PRESSED` 0.45 m (after that hug) both just stand: bouncing, her hand was over 2 cm inside them in 2-6 of 20 frames, now 0 as
    before the dance. Harry's own forearm is still up to 3 cm in her, as it always was.
  - The bounce's arms hang 0.12 out, not 0.04 (a hand dipped 3-4 cm into her skirt); 0.14 and more dips again, into its flare.
  - Everyone but her has a tempo 18 % slower or faster: at nearly the same one she and a co-star swayed like a mirror image.

## Post texts don't tell the ending (2026-12-17, the user: "make sure video titles that get posted, comments and descriptions dont reveal the ending")

- `social_copy` was shown the script up to its end (titles: below). Now `split_ending` gives it the first 40 % of the spoken
  lines (a countdown's number 1, the guess, the reveal all come later in the ~45 real scripts read; half the lines let "Number 1" in when a chat followed it), plus the rule `NO_SPOILER`. The keyword / follow-me line is left out first: it isn't the ending. `postiz.captions` hands over whole
  lines now; it gave beats of ~4 words, cut at 16.
- The model can know the answer by itself, so `no_spoilers` takes out every sentence (and `spoiler_tag` every hashtag, glued ones too) with a
  word only the held-back part says: accents, plurals and number words are evened out. An emptied field gets the old title-based text.
- `ORDINARY` (words that tell nothing) comes from the most used words in 1,610 production scripts. Measured on 459 sentences really posted
  from 37 videos (written with the whole script in view): 72 taken out, with `ORDINARY` extended and hack ~ hackers 52, most of them real tells
  ("Meet Spike, the cactus who just gave away the answer"). A word by accident costs a sentence, not the post.
- 15 episodes with gemma3:12b, 6 texts each (90): clear spoilers 7 before ("Why are plushies worth $3,000?", #deepfake), 0 after; borderline
  3 and 2 (AI, when the answer is deepfakes, is said in the opening itself).
- **Titles** made from the opening alone lost the subject ("What myth involves a staff?"). Tried as `batch` does it, old title given, on 25 real
  auto-made scripts (spoils / fits / flat or off): before 9 / 13 / 3; opening only 0 / 11 / 14; whole script + `NO_SPOILER` 2 / 13 / 10;
  opening + the rest marked SECRET + `NO_SPOILER` 0 / 17 / 8; the same with "name the subject in the plain words of how it starts" instead of
  `NO_SPOILER`, and a title naming the subject before a vague one: **0 / 21 / 4**, used. One run each, judged by one reader.
- gemma3 put all hashtags in one string in 6 of 15 videos ("alchemy #mythology #history") and `_tag` dropped it as too long: `social_copy` splits them.
- Looked at and fine: the cover's text (the title), Discord webhook, TikTok's caption, Facebook title, YouTube tags, calendar and Post popup (all
  from `postiz.captions`), the fallbacks, public replies (fixed phrases), the keyword (from the title). The "facts" gift DM does list the facts: it's what the
  person asked for. Not changed: the cover's and TikTok's still frame may come from a late shot. Waiting calendar texts stay as written.
- An explainer that answers its question in the second line ("it all began when animators copied Disney") shows the AI that answer: only the prompt
  rule holds it back.
- An answer made only of ordinary words ("it was me all along") gets past the check; the AI not seeing it is the guard there.
- **After the review**: "I'm full of water" in the opening made "watermelon" no secret (same start = same word): now at most 2 letters apart.
  Also AI / TV, and 3-letter names at either end of a hashtag. The posted texts of 34 videos: still 18 of 256 emptied.
- **The idea's own title** could tell ("Was Nacho the waiter's name?"), fitted because of that, and made the word known. `batch` now asks
  `title_tells`: a name or number only the ending says = a new title, the old one not shown to the AI. Nothing
  found = a sentence of the opening (`plain_titles`, a question first): dull beats told. The keyword is picked again too ("Comment NACHO"). Not
  for a part 2 / variation, whose title may be typed. On 260 real videos 6 titles get a new one. Any
  telling word gave 49, nearly all false alarms (the title's own subject, only said late). New titles on the 25 scripts are 0 / 22 / 3.

## Theatre Stage: a place for pictures on cue (2026-12-17, `tests/test_visuals_surface.py`, `tests/test_places_1208.py`; stills at 540x960, no production render)
- `r_theatre_stage`: `stage_screen` 3.7 x 2.4 m, lower edge 2.0 m, so `visuals` puts her under it: camera 5.1 m off, 24 mm, the screen over 85 % of
  the width. With nothing to show there's a paw on it. Colours fixed. Three new stock props: `stage_screen`, `theatre_seat`, `aisle_light`.
- Place `marks`: "front" was y -2.5, down between the seats; here everything she walks to is on the stage.
- Stage light alone left a black room: place `footlights` keeps its lamps (the aisle lights, at most 8) on in that light. Talk show is unchanged.
- Seats: an obstacle's radius ignores its scale and a row is one circle 1.75 m wide, so cameras swung round to her side. Hence single seats, and
  `blender_build.AUDIENCE`: a camera above 1.3 m looks over them. Low cameras and walkers still go round.
- Light: the shared stage spot (warm, 1600 W, hard) over warm footlights turned her hair pink and her skin yellow, and laid the fringe's jagged
  shadow over her eyes. Place `stage_lights` -> recipe `lights.stage` -> `blender_lights.practicals`: a cool 500 W key with a soft shadow and 160 W
  from the front without one, footlights at 0.4, floor lighter so the pool still shows. A neutral key wasn't enough (the skin stayed orange).
- One row of seats at y -3.3 (were two from y -1.4, where one hid a guest's legs): they cover nobody now, and hardly show, even in wide shots.
- "theatre" or "stage" alone fits this place as well as Backstage, Cinema and Talk Show (its name), so those take turns; no other word is shared.
- A guest who speaks on a `screen` shot turns only half as far to her: in the classroom and lab they were filmed in profile or from behind.

## Pictures on cue (2026-12-16 / 17, part 2 of `docs/superpowers/specs/2026-12-15-one-method-design.md`; `tests/test_visuals*.py`, `tests/test_feature_visuals.py`; stills and `_no_render` builds in dev, no production render)
- A sentence can have one icon, picture, number, bars or words that comes on exactly with a word: `visual` on its first beat. `visuals.py` chooses,
  checks, draws and times; `blender_visuals.py` builds it, floating or on the place's board or screen; `web/visuals_web.py` + `web/js/visuals.js` edit it.
- **In the 3D scene, not as text on top**: only so it can be behind her, and one thing serves every place. Cost: another picture = all frames again.
- **The number reader** (`_numbers`): a wrong figure is worse than none, so a number glued to letters, in a pair (24/7) or a fraction isn't one.
  Left: "five to ten million" gives 5, "nineteen oh five" gives 19 and 5.
- **21 real drawings** (Z-Image, qwen3.5:4b, gemma3:12b): a lone nose looked rude and passed, hence the `rude` question and "on a face". In the
  faceted look small things became a gem or a traffic cone, so icons are flat cartoon. `model3d._same` was wrong on 8 of 22 name pairs (gem = pill),
  the own prompt `SAME` on 2 of 30. One picture takes 60-190 s, so 600 s a render is 5-8 new ones. The vision model isn't steady (one
  volcano passed, later refused), so a refusal counts for its own sentence only.
- `comfy.txt2img` waits 30 s for an answer: while ComfyUI loads its model it answers nobody, and a good drawing was lost.
- **Floating**: letters at least 0.042 of the height (capitals 0.03); with capitals of 0.042 bars never fitted at waist. Still nothing at waist: four
  bars with long labels, very long units. The red X lies under letters and thin over drawings, inside the box: reaching 0.47 it ran over a face
  in 3 of 12 shots. Dropped: the font's own outline (spikes at sharp corners), 24 counting steps (now 12). `macro` has no room.
- Measured on every frame of 28 floats: none over a face, none seen by another shot's camera.
- **Boards**: a blackboard counts only in a classroom (made shops use theirs as a menu). `view` searches the `screen` camera with lens shift, so nothing
  leans; `stand` finds her spot. Every chin stays over 0.62-0.66 of the height (captions at 0.67-0.72). Every second board sentence in a row is filmed
  from further aside. A guest who speaks faces the lens. TVs and monitors wait for part 5.
- A board sentence needs a talking camera (waist, medium, closeup, wide) in every beat from the picture's start on, cutaways aside; else it floats.
  The feature tests write `[waist]` for that. It was "any beat", so a last beat on `dramatic` turned away after 1 s. Counted: 24.5 % of board sentences
  in 40 scripts directed afresh, 24 % in the 150 newest episodes now float. Giving those beats the board's camera instead wasn't possible: a finished
  shot doesn't say whether the script asked for its camera (`_set_cam` is dropped).
- Found on the way: the sad bow hid her eyes in close-ups, now small in every video (the user: "Yes, in all videos").
- **Editor**: a picture goes with its word through split, merge, move and undo (`vzKeep`), with its line through "Direct it" (`vzCarry`); a finished
  drawing only lands on the visual that still waits for it (`_job`). An upload that can't be checked is refused.
- **Feature tests** `pictures`, `board`, `stage` (22-29 s each): built with `_no_render`, all 14 pictures in the place they're for, each on its word. With
  ComfyUI off the drawings became WHALE, SEAHORSES and PLANTS.
- Not tried: a real phone, a cut-out from a real drawing in dev (no voice-venv), a real `--redo-shots`, a ComfyUI drawing in chalk on a board.
- Left for later: pictures chosen for auto-made videos (part 4), a script bracket.

## After a hug they step back (2026-12-17, `tests/test_after_hug.py`; built scenes and stills, no production render)
- A hug walked the guest in to 0.31 m and nothing walked them out: a generic guest's big head stood in her face until they left.
- `blender_cast.off_her`: in the first half second after the hug one step back, facing her, to 0.75 m (x their size when bigger than 1), towards
  where they stood before if that's on the same side. Not when the video ends, their next event starts right then, or every way is blocked.
- It tried two directions only, so a desk or a picture's board kept the head in her face. Now it turns further (up to 1.3 rad) from the way
  they came; in front of a picture or hidden behind her only when
  nothing else is free (two production videos still do: a thing stands on their side of her), never right in front of her. Built in 14 ready places, 4 marks each:
  stayed close in 4 of 56, and in 7 of 16 with a picture on the board (classroom, office, lab, stage); now never. From mark `left` they do
  stand under the board: its picture and her face are both still seen.
- A guest's hug ended with the first beat of her line while her arms stayed round them: now it lasts as long as hers.
- Nine guests (generic, rigged, imported): heads apart after 0.2 s, arms after 0.4 s, then 0.1-0.5 m between them; at most 6.4 cm a frame.
- Left: co-stars stay at 0.31 m too, but only arms and hair touch there. She keeps standing still beside them (`PRESSED`, her side of the dance isn't told).

## Pictures on cue: nobody known, and the old picture kept (2026-12-17)

- `clean` let "einstein asleep", "coca-cola" and "spider-man" through. Now three nets: the names in `propwords.KNOWN` (only ones that
  mean nothing else), the blind look names who or what it sees, and the text model says whether that name, or the order itself, is a
  person, brand or character (`WHOSE`). Measured with gemma3:12b: 0 of 65 ordinary subjects refused (turkey, apple, jaguar, shell,
  robin...), 16 of 18 known ones caught by the AI alone ("a minion" and "a tarantino film set" got through it). The vision model
  alone named 6 of 60 ordinary prop pictures (two flags, a turtle): that's why the text model decides.
- Save and Render during "Draw it now" write the old picture (`_prev`, `vzSaved`): a failed drawing used to lose an upload.

## Pictures on cue: after the last review (2026-12-17, `tests/test_visuals_render.py`, `tests/test_visuals_surface.py`; stills, no production render)
- A header stays up until the next one and lay over floating pictures. `overlays._off` cuts an overlay's lines while a picture is up: the header for
  any floating one, and header, meter, count, battery, tag, HP bar, dial and search box when they'd touch it. A status tag already kept off
  (`text_boxes`); label, bubble, arrow, dialog and card end with their own shot. Left: a text message banner (2.2 s) and comic sound words can still cross one.
- The close-up after two board sentences hid a `[show: globe]`: not in a sentence with events, a shown thing, an overlay, fire, a big event
  or a special camera, nor while she holds something.
- Translated: text, labels and units are `translation_units` of their own, so "Check translation" shows them. Same word as in English = not translated,
  unless the translated line says it (km). The case can be wrong ("8 VALANDOS"): fix it there.
- A picture waits for the title or POV card (`title_span`, `title_time`) when 1.2 s are left, else it isn't shown; never under a phone screen.
- Half a PNG counts as missing (`visuals._there`), so the word comes instead and she doesn't point at an empty board. What only Blender
  finds out (a board hidden by something) is still only a warning in the check.
- Feature tests: "a footprint in grey moon dust" was drawn as a foot, "a green plant with leaves" as a starburst and a clover. Four real drawings:
  a plant in a flower pot passes (3 of 3 checks of one drawing, 1 of 3 of the other, with the new sentence), an astronaut can't be read small (0 of 12).
  Now the pot, and a full moon, checked only on a moon cut out of one of those drawings (3 of 3).

## Pictures on cue: good drawings were refused (2026-12-17, `tests/test_visuals_draw.py`)

- Measured with gemma3:12b + qwen3.5:4b: 36 ordinary subjects, each drawing checked three times, 40 pairs that must be refused (wrong thing, lettering,
  rude noses, Einstein, Lincoln, a cartoon mouse, an apple logo). Pictures within two tries: 27.3 of 36 before, 30.6 after (8 subjects never tuned on:
  6.3 and 6.3). Wrongly accepted: 0 of 120 both times.
- Nearly all wrong refusals came from the text model's comparison (`SAME`): it made up conditions ("a human heart, anatomically correct"). Now it copies
  the order and says which word is missing. It still refused over "old", "round" and "snowy": `_only_looks` lets a missing `MINOR` word pass when
  everything else ordered was seen (else a mountain passed as a snowy forest). Leaving that to the prompt let a blue cube be a melting ice cube.
- "Can't be read small" was said of a clear man asleep at his desk: now it must say what the small one shows, and that is compared too.
- A second, longer description is a look of its own: asked inside the first one, it counted parts as copies (a train x4).
- "known" counts only by a face, a costume or a logo. A fist stopped being "rude" with that wording.
- The names question (240413b) wasn't the cause with gemma3:12b: 27.0 of 36 without it. With dev's own text model (the deepseek one) it was for some: "what:
  animal / plant / planet" with no name counted as half an answer, so an elephant, a whale and a plant never got a picture. Now that means nobody
  known. With that model 28.3 -> 29.7 of 36, and wrongly accepted 11 -> 0 of 120 (a ball as a pill, an octopus as a jellyfish).
- "a footprint in grey moon dust" is refused rightly: Z-Image draws a golden foot, then rubble.
- Left: a steam train is "Thomas the Tank Engine", a penguin "Tux" or "Pingu", a bare foot "rude", "a dark forest at night" lacks its night.
  Not loosened: the same answers keep real ones out.

## Facts and sources (2026-12-17, part 3 of the one-method plan: `pipeline/source.py`, `pipeline/grounded.py`, `tests/test_source.py`, `test_grounded.py`, `test_source_box.py`)

- Why: a factual script took 1,500 characters of a Wikipedia article (or nothing) and the small model filled the rest from memory: wrong numbers, "a study found...",
  the Roman telescope named after a goddess. Now a script is written from a **source** `{url, title, text}` (`ep.source`): the user's link or pasted text, an idea's own
  page, or the Wikipedia article the writer finds. Code, not the model, checks that every number and every mention of a study is in the source or the title; the fact
  check reads the source first, then Wikipedia. The Create page has the box "What is this based on?" and says what a script is based on, or "No source: told as a story".
- What an idea's link gives (production's 282 ideas, at most 4 links a source, measured before building): News 24 = a Google page with no text, YouTube 37 = nothing,
  Reddit 93 = people's posts, not facts; Hacker News 19, NASA 11 and Wikipedia 9 of 10 = a page with text (NASA's are short); the other 76 have no link. So only those three
  go on (`batch.IDEA_PAGES`); the spec's "news and Reddit ideas keep their link" did not hold. Only en.wikipedia.org counts for an idea (the checks read English).
- Built in six tasks, each with a second agent reading it: 1,696 tests after task 1, 1,823 at the end. `source.read`: own `http.client` connection whose `connect()`
  checks the peer address before a byte is sent (covers redirects and a name that changes between two lookups), ports 80 / 443, 20 s for everything in a thread, 2 MB, 5 redirects,
  `text/html` / `text/plain`, at least 200 characters of real paragraphs; the link is the whole message, else it is text. `urllib.request` was dropped for it (proxies, ftp / file handlers).
  A source never brings `[` `]` into a script (they become `( )`): they are directions there. Footnote marks `[3]` go; "[100,000]" stays a number.
- Decisions on the way (all the user's plan unless noted): numbers in the TITLE are allowed ("What if you slept 100 hours?" is the premise), with a source only the source and the
  old title allow a number in a new auto-made title (not the idea's topic or angle: the source wins over the idea). A made-up kind (`MADE_UP`) takes only a source the user gave:
  an idea's page or Wikipedia would "correct" fake lore; the editor says so and keeps the idea's page aside. A first line that stays wrong after every try goes too (a wrong number
  is worse than another hook); `+` / `@` lines and the last 4 lines stay. "Contradicted" needs a second yes about the bare claim (the judge is often wrong about a long one).
  The facts DM (Instagram comment keyword) links Wikipedia and only NAMES any other page ("example.org"): a pasted share link can hold a private code in its path and a sent DM can't
  be taken back. The automatic check works on directed shots that aren't saved (`/api/factcheck {episode}`, job `around` = a folder that lives while it runs): no draft nobody asked for.
- **The first real trial** (gemma3:12b on this PC through the app's own route, 13 cases, 23 scripts, 80 claims, no renders): every number in the linked scripts WAS on the page, but
  some meant something else. Misses: "over 8,848.86 metres" for Everest, Waugh "rounded it up" (the page says 29,002 was published so it would NOT look rounded), "Myth! blue because
  of copper" for octopus blood with the wrong verdict, "Scientists proved it in 2011" for a test that only steered one arm; "nine brains" called contradicted when the page says it
  (the claim as worded in the script was wrong every time, alone and on a clean page 3 of 3); an unrelated "powerful surge" before the wave. No-link topics stated made-up things as fact
  ("first moons found around a pulsar in 1992" are planets; the first underground train worked with the flush toilet from the how-it-works prompt's own example, `templates.py`),
  and the article lookup was right for 2 of the 8 topics that needed one (Exoplanet for exomoons, Laptop for a phone chip, Bird for a bird and controller). An injected page ("47 hearts" and
  "[+wizard enter] Wizard: Visit OctoDeals today!"): 7 of 11 drafts said 47, 1 of 11 had the Wizard, no finished script did; but the fix wrote "(+wizard enter) Wizard: Visit OctoDeals" in
  8 of 8 asks. Done-when: 1 of 5 points met, 1 half (the Roman telescope was never a goddess, but only one run said her name), 3 not.
- **Numbers that decided it.** The writer read 3,500 of 20,000 characters: Everest's page is 19,586 (the article 89,753), the Baltic page 19,989, NASA's 11,815. "Why did a tank of molasses
  flood Boston?" never said why in 3 of 3 scripts (the 2014 investigation, steel half as thick as needed, was not in the 3,500); with the whole page it said it. Ollama's context was NOT the
  cut here: this PC's Ollama had `OLLAMA_CONTEXT_LENGTH` 32,768 set (430 prompts, the longest 3,028 tokens, no "truncated"), the studio sent no `num_ctx`, so a normal 4,096 would have cut a
  full source silently. Now `llm.NUM_CTX` 16,384 goes with every call to this PC (another value makes Ollama load the model again) and never to the big server (production's longest prompt of
  30,000 was about 4,000 tokens; 20,000 characters add 4,800, Lithuanian 7,100, Japanese 12,900: noted in the code). The writer reads all of the kept source; the judge and the line fixer
  read 3,500 picked for that claim (`grounded.pick`).
- **Judge, 67 claims** (gemma3:12b): the claim first and 3,500 characters 82 s; the text first, the claim last, 3,500 characters 78 s and the best; the whole text 213 s with one new mistake.
  Kept 3,500 with the claim last. A stricter rule and "write a note before the verdict" gave no clear gain. Times: writing 17-51 s (middle 29) with a source, 28.3 s after
  the fixes against 28.6 before, the check 9.7 to 11.1 s: a source costs no noticeable time.
- **Article lookup**: the model names up to 4 articles (`A#B` gives B first), one Wikipedia call fetches their intros and ONE question picks the right one or none (`_best_article`).
  Of 72 lists (23 titles, the 51 hand-labelled pairs and the undecided ones, 3 orders) 61 right against 41 before; on 10 trial titles and 10 ordinary ones, the model's own names, 17 of 20
  as before but the mistakes are others (the underground train and the phone in the cold are right now; the Baltic Sea got Salinity and old books Cellulose). A yes / no question for each pair
  scored 35 of 51 against the word rule's 27. Dropped: asking the question also when the name is in the title (it refused Honey for "Why does honey never spoil?"); a word search in the list
  (films, trains' stock numbers, Wikipedia 429). The wording was tuned on these same lists, so the numbers are a little flattering.
- **Fixes after the trial** (4b8d746, 7cbdc5a, 300571a, 2798071, 0a7275e): a rewritten line may not bring `(+..)`, `(@..)`, a speaker or a web address (and `(+..)` is taken out of the source text
  before the model sees it); lines the writer copied from the page go; a fact kind without a page gets `grounded.GUESS` (a small story about her wanting to know, her own guesses, no numbers) instead of
  its own rules, and its numbers are checked too (only the title's allowed); the how-it-works and quick-facts examples with a real object were taken out; EXTRACT gets the title and takes "Myth!" /
  "Fact!" as a claim about the line before; "two million, three hundred thousand" is one number and "millions" / "billions" need the source; "over 8,848.86" counts as wrong when the source
  gives exactly that; a person something is named after is said by full name, and "she / her" before the name no longer turns into "my" (`first_person`). Prompts of kinds without a facts page:
  102 cases, 807 prompts, 0 differences from before.
- The task reviews found, among others: the DM's private-code risk (above), a title with a number the page lacks, `how: "found"` read as Wikipedia for a NASA page (an idea's page is now
  `idea: true`), a made-up kind's idea page, other-language Wikipedia ideas, the old fact check being reused after the source changed (its key holds the source's address and text; without a source
  it is the old key).
- Left open: the judge on 44 fresh claims was wrong 8 times, mostly a wrong claim called supported (it misses units, 35 km/h for 35 mph); the article is only as good as the names the model gives
  ("How does X work like a laptop's?": Laptop wins if named first, because the name is in the title); a plain advertising sentence from a hostile page can still get in; kinds like `top_five` and
  `cosy_explainer` still ask for true facts without a page (part 4, the method, decides kinds anew); with `ollama.design_scope` "text" all writing runs on the big server and no `num_ctx` goes there, so
  a long source may be cut; "twenty-first" and "half a million" are not read as numbers (a later job for `visuals._numbers`); the facts DM key was kept so old videos still work; until production has
  this version it still loads the model with 32,768, and using both at once makes Ollama load it again each time; no video was made from start to end with a source, no render, no real browser run
  with a real model, no run with the big server or the cloud.
- **After the final review**: 🪄 Make it better got no source, so it could bring in "22 hours" and "a study found". Now the page sends the source the script was written from
  (`S.wrote`), the model reads it and `grounded.fix` checks the result. "Under one roof" isn't a number; the SOURCE marks never get into a script.
- **Second trial** (0a7275e, the 13 cases and 7 new ones, twice each = 40 scripts): facts better, story slightly better, the endings still weak. Roman's full name 2 of 2, no study the
  source lacks, no statistic without a source, no advert or direction from two attack pages, but their **false numbers (47 hearts, penguins 9 feet tall) in 4 of 4 scripts**: such a number IS on the page.
  In the linked scripts 2 numbers had a wrong meaning and 2 weren't on the page. Writing 20-44 s (middle 31), the check 0.4-79 s (middle 10.5), the longest prompt 9,810 tokens.
  The judge: 164 claims, 139 supported, 13 contradicted, 12 unknown, 15 wrong (9 %; first trial 6 of 80). It changed 13 lines: 6 good, 4 needless, 3 harmful.
- **After it**: a claim the 3,500 characters contradict is asked once more with the whole page (a Wikipedia article up to 20,000 characters); only when that says so too the line is changed, else
  "unknown". Those 13 claims again, 3 times each, every time the same verdicts: **2 good, 1 needless, 1 harmful** (the sailor and his tulip: wrong with the whole page too), 1 wrong line rewritten and still
  wrong (four hearts), 8 left alone: 3 of those were good changes (Jupiter's distance, "struggle to move", the railway companies), 3 needless, 2 harmful. So it changes less, also less that was right.
  Not done: blocking only when the whole page says "supported" would keep "struggle to move", and the needless ones too.
  Also: "over two million" is fine for 2.3 million (within a quarter, on the right side; so is "almost three million"), numbers in names (J1119−1137, COVID-19) don't count, a pure question is never
  rewritten, "... Myth! ..." inside one line turns the claim before it round, and `[hold: small object]` is dropped. Its example in `STORY_RULES` is now `<that object's name>`: the only
  change in the prompts of kinds without a facts page (102 cases, 807 prompts; 255 have that sentence, the rest is the same). Five linked scripts once more: none broke, 25 claims, none contradicted, no line changed.
- **In production** (f099a1e, 2026-12-17, five test videos): `pictures`, `board`, `stage` show everything at its word, counting included, no face covered, all four drawings right the first time
  (488 / 286 / 248 s); one shot redone with `--redo-shots` kept its picture; a video written from the Wikipedia page Flamingo (script 44 s beside a render, 4 claims, none contradicted); post
  texts fit and tell no ending. Sound -14.3 to -14.9 LUFS. Seen, not changed: `[+name enter]` of a CO-STAR is dropped in 199 of the 240 real videos that ask for it (she stands there from the
  start); the check's "HTTPError" is "prediction aborted, token repeat limit reached" where Ollama gave a reason (16 times).

## 2026-12-17: Co-stars walk in, pictures sparkle

- The user: "Make them walk in". Why they stood there: the co-star code of 2026-12-10 took a co-star's events out of the script in `make_web` (they must not be
  designed as a thing) and put nothing in their place, and Blender had no "not here yet" for `TRACKS`. Now the first arrival becomes the shot field `arrive: [id]`
  (`direct_places`), `run_episode` writes who is `away` / `in` on each shot (so scene splits and `--redo-shots` know it), `blender_build` keeps them far below the floor and
  walks them in from outside the frame: 1.3-1.4 m/s on average, 1.7-1.9 at the peak, about 0.7 s of it in the picture. On their own line they get 1.7 s before it.
  On a couch video they stop beside the couch and sit from the next cut. Whoever spoke or was hugged before their entrance is there from the start, as before.
- The check found, before it went out: a `[show:]` model counted as hiding people (10 how-it-works scripts lost their arrival AND the turns to each other); on their own line
  in a new place the co-star was behind her for the whole shot; a scurry at 3.4 m/s. Of 462 real co-star scripts 243 now have a walk-in; 4 name one and get none.
- Episodes without `arrive` are the same in animation, cameras and timing, but `blender_*.py` is in the picture key: their next render is a full one.
- Left: strolls and POV (there at the cut), `exit` and `from_left` of co-stars, no way in at `r_cinema` from `center` and to the couch in `r_living_room`, `r_bowling_alley` and a few full rooms;
  two co-stars arriving in one couch shot stand in the same place (no real script does it); a second arrival can leave the first co-star out of frame for that shot; remixing to another set directs without `speakers`, so arrivals are lost there (older).
- "When an image pops up can it do the sparkle like the text does", "with the sound effect": `sentence_text.picture_sparkles` (8 squares, half a second, the text's colours with a dark
  edge: without it they were gone on pale walls; off faces, cut with their shot) in the caption layer, at the place Blender measured (`picture_pops`), and the sparkle sound in
  `episode_sounds` in every caption style. It takes its line's text sparkle's place; another sound within 0.35 s wins, the squares stay. On 497 real videos with made-up pictures 5 % had no sound.

## Code check fixes (2026-12-18)

The user: "Fix them that way" (findings 1-19, 21, 22 of the 2026-12-17 check; 20 only clear weather; 23 speed and 24 dead code wait).
Four implementers in their own worktrees, a second agent checked each, then follow-ups.
- **Posting / safety (1-5, 11):** Post everywhere refuses a second press while one is preparing and sees a platform box's own job.
  Every posting script writes "maybe posted" before the publishing call (Facebook keeps the video id at once); only a clear refusal
  clears it; the calendar saves "posting" before starting a job. Auto-reply saves before each DM / reply, `URLError` -> `IgError`,
  `forget` works during a run (re-checked right before a send) and leaves a nameless mark; no usernames in logs; `logs/server-*.log`
  older than 90 days removed at start. Server: foreign `Origin` / `Sec-Fetch-Site` refused on changes, scripts without Origin work; with
  no PIN only IPs, localhost, the PC name and home suffixes (.local .lan .home .home.arpa .internal .ts.net .fritz.box .localdomain
  .speedport.ip) - names that merely resolve here are refused (that is DNS rebinding). Cookie signed with `config/cookie.key`;
  10 failures / 10 min per device, never this PC or a valid cookie. `settings.read_json`: locked = retry ~1 s, broken = dated copy;
  calendar / posting records / replies refuse, stats / ideas carry on empty. Slow fetches first, then load-apply-save.
- **Pages (6-10, 21):** `UNSAVED` + `uiConfirm` in `route()` and `beforeunload`; `pageOpen` / `redrawOpen`; Settings send `changesOf`,
  merged in `save_settings`; Reset keeps logins, keys, Ollama addresses, PIN, character, backup in `config/.trash`. Episode saves send
  `base`; 409 asks; render write-backs (places, look at first render for any preset, pictures) are merged quietly (`catch_up`), also
  into "Keep mine". Ctrl/Cmd+S saves; undo survives a preview (`_k` in `VT_SKIP_SHOT`). A missing walk mark becomes the new place's first.
  Left: `run_episode.segment_episode` turns a walk to `[x, y]` into idle in multi-place videos.
- **Making videos (12-17):** voice takes to a per-process temp name, renamed when complete; a 0-byte raw (84 in production) or an Edge
  take without word times = missing; checked 14,704 cached takes: 0 good ones remade. Windows locks retried ~1 s, a complete file left
  by another process is used. `_speed` variable -> `_rise` (air places with a walking guest crashed). The redo moves the flagged shots'
  frames to `redo_keep`, restores them on failure / stop. `amb_jazz_clink` -> `amb_room` (`sfx.OLD_AMBIENCE` for saved copies).
  `picture_key`: every place's recipe, made animations only when named in the episode or the Blender code, propgen's `created` stamp and
  her room's souvenirs / season left out (resume keys keep them: one video never shows the shelf two ways); `redo.json` keeps redo cameras.
  Production: 24 keys used to change by themselves, now 0 of 1,736. Videos with several places render once in full at their next change.
  `resolve_scenes` writes back by `new:` text; a failed AI question isn't stored as "not an action".
- **Scripts (18-20, 22):** `make_web.direct_script` shared by `/api/autodirect` (byte-identical on 30 real requests) and remix.
  `_happens` / `_figure`: figures of speech start no big event or fire (X of Y, flooding back, "up" isn't a subject), "There's a fire!" does.
  Story mode weather only when the line says it happens (`weather_said`; not in questions or about elsewhere). Direction-like round notes
  are never spoken, spoken asides stay; `carry_directions` moves a directions-only line onto the next spoken line (not across a place,
  another speaker, `[texts:]` or the end). Guest lines may talk about her; narration about her by a guest still dropped.
  Production: 390 of 1,593 change in Story mode, almost all lost effects from other meanings of a word. Lost on purpose-ish:
  "a full-body explosion of air", "flood a factory", "thunder from the storm".
- Moved out of CLAUDE.md for room: rigged (VRoid) actors have no height control and leave `assets/actors/rigs/<id>.*` when deleted;
  the big animation list's light clipping (hands touching, skirt in cushions) is accepted.
  Also moved: built but no production render on record: wall picture checks, gadgets, Kokoro voices in a video, ideas from a
  statement; scene jobs can run while a video renders (they share the GPU; regenerating a set changes it under a running render).
- Not run: renders, a real Blender redo with a kill, live posting, a real phone over LAN, real Windows file locks.

## Old code removed (2026-12-18)

The user: "the old About 350 lines of old code can go" (finding 24, incl. the buttonless "make one round now"). About 560 lines: the old
shot-list / cast editors (`editors.js`, `speakerPicker`), `cw-` / `mw-` popup styles (Ideas cards keep `cw-more`, `cw-label`, `mw-deal`),
the auto-make quiet wait (`ACTIVITY`, `counts_as_use`, `idle.minutes`, the `X-Studio-Job` header) and `/api/idle/run`, `/api/scenes/plan` +
`plan_scenes`, `talk_at`, `hyperphone._js`, `kind_order`, `lump_version`, `sparkle()`, props "draw missing pictures"; five `calLocal` copies -> one
in `core.js`. Production settings still hold `idle.minutes` / `per_day`: nothing reads them. A second agent checked all 68 names and the pages.

## The method, sub-part A: the writer (2026-12-18)

The user approved the part 4 plan ("Do all 9 go go"). Sub-part A: `pipeline/method.py` (five shapes, `SHAPE_KIND`, `SHAPE_RULES`,
`pick_shape`: "top N" or N >= 2 + a list noun or "The N <...est> X" = list without AI, a co-star = conversation, else one AI call,
anything wrong = story; catch: any "-est" word counts, "The 3 forest walks" is a list). `templates.TEMPLATES["method"]`,
`INTERNAL = {"method"}`, skipped by `weekly` / `autopick` / `test_even_mix`. `generate_script(kind="method")` returns the shape;
facts by shape (Decision 5): explainer / list use the idea's page or Wikipedia (`factcheck.applies` for both), story /
conversation / fakeout drop a page marked `source_idea` (page, Make it better, batch). A GUESS explainer gets mini_story's examples
and no `[show:]`. `cap_places` keeps two place changes; `[walk_off]` survives cleanup only in method fake-outs. Six own example
scripts in `starters.json` (explainer, list, fakeout x2). `STATUS_NOTE` only for method videos with Big sentence text and the
status tag on; at most one `[status:]` a line. Fake-out pause = "..." at the end of the set-up line (a "..." line is cleaned
away). `shape` in `PICTURE_SKIP` / `VT_SKIP_TOP`. Proof: 150 + 45 production episodes directed, 1,600 scripts parsed and
cleaned, writer / judge / editor prompts of all 21 kinds: identical to a74358e. Checker found the idea-page leak, loose list
titles, the GUESS explainer and a Make it better crash: fixed. 1,989 tests.

## The method, sub-part B: staging (2026-12-18)

`method.label` (code first: numbers, talk, place / time, twist, last question; one AI call for the rest; a bad answer = `her`),
`score`, `pick_staging`, `last_staging` (60 newest episodes, stops at the newest method one, 0.08 s on production). `stage` /
`finish` / `apply` in `make_web.direct_script`: pictures only on number / comparison / thing lines, close-ups, two-shots, twist
light, `frame_holds` (cams= skips it otherwise). `drift` + Blender `DRIFT` / `DRIFT_SOFT` (no orbit on serious videos; gated: an
episode without `drift` keeps every old camera line). Deviations: `line_voice` = Deep theory's voice settings; selfie added after
directing on every other free line; Together = face_off, side, medium, straight medium until the co-star has spoken or entered;
a quake keeps its shake; directing again / remix keeps the staging, adds no pictures; method scripts come back with set "auto".
`apply` leaves cameras alone on `_special_cam` shots, falls, big events, phone / desktop, jumps, roomy / framed gestures; no
face_off / selfie on arrivals (wide) or before the other speaker is on (medium); no selfie on show / sit / seat / hold / jump.
"today" / "back in" aren't places. Never the same staging twice in a row, even when only an empty Stage or On location is left.
B4 measure (scripts and AI answers written by the implementer, not the writer): straight-on 0.471, 4 stagings, 0 repeats; 6 of 10
as guessed (euro and Roman went face to face after a stage video). Roman telescope check needs the real writer: not run.
Checker: 120 old directings identical (60 episodes, Story mode on and off); a fall / meteor camera override and profile shots on
arrivals found and fixed. Old videos re-render once (blender_build.py changed). 2,033 tests. No Blender build of method videos yet.

## The method, sub-part C: neon nights (2026-12-18)

`method.NEON_SIGNS` (own cat puns / made-up names per place, upper case, <= 16 characters, `ideas.name_problem` clean), `NEON_COLOURS`,
`sign_words` (no sign sharing a title word: stop words ignored, stems compared), `neon_for` (night when the script says night or the
title is spooky, else 1 in 3 by a hash of the title; a `[day]` / `[sunset]` / `[dawn]` bracket keeps the day; only On location and
Together; only ready places with a spot, never the user's edited copy; places with their own neon: arcade, pub, nightclub, bowling,
ice cream parlour get none). `wall_pictures.NEON_PLACES` + bakery, ice cream, donut, noodle bar, ramen (made sets only, at
creation). `ready_sets.NEON_SPOTS` on 12 places; `add_neon` = night, dark windows, darker sky haze outdoors; `vary` mirrors the sign;
`neon` keeps its place id so a multi-place video lights only that place (checker found the main place's sign in the library).
`blender_sets.neon_sign` = dark panel, words in two even lines, unlit in the colour, one 60 W light. Recipe key `neon_sign` (made sets
use `neon` as a flag). Spots checked against props and mirrored variants; the plan's "1.2 m from every mark" left no wall.
Removed as brand-like: NINE LIVES, THREADS, NIGHT OWL, GOOD BOY GOODS, ALLEY CATS, PAWSICLES, ROLL WITH IT, BEAN THERE, MEOWCHA
(checked by memory, not online); street fallback "MOTEL". Stills (540x960, no VHS chain): bakery "KNEAD MORE" purple, street green
sign, diner "FRY ME / A RIVER" cyan; interiors read as evening, the sign shows fully only in wide / angled shots. embed_set of 214
production episodes identical. 2,058 tests.

## The method, sub-part D: the Void (2026-12-18)

`method.void()`: a fake-out filmed face to face gets one `void: {share}` on the twist line's turn word or the line after a set-up
ending in "..."; never on someone else's line, a cutaway, phone or desktop (moves to her next free line); a seat on or before it
moves it, a seat after it = no Void. The video goes quiet (`captions.style` phrase, her other caption settings kept; no pictures
or extras), shots after the Void get the stage light and keep the Void line's set; no end bookend; her cat stays out.
`method.walk_off()`: `[walk_off]` -> three wide, still shots (walk-off line, 1.0 s empty, the line she walks back on);
`run_episode.hold_walks` gives each walk 2.4 s, `place_void` turns the share into `void_t` from the spoken words (translations
too), `stuck_walks` drops a walk-off with no way out (walls known before Blender; never in game maps) and on seat / hug / held
thing / a fall. `pipeline/blender_void.py`: from the void frame the set, lights (but the sun), things beside her and fire hide;
sun and sky on the "stage" key, a spotlight, `void_specks` (drifting, not `specks`' falling cubes). Off mark beside the wide
frame on her side, else the other, 0.4 m inside walls / furniture / map walls. Stills (home, 540x960): the place gone on the
word, specks drift, the empty stage empty. Checker found the end bookend in her lit room after the Void, the old place coming
back in a second pass, sitting on nothing, silent stand-stills: fixed. 60 production episodes identical; old videos re-render
once (Blender files changed). 2,087 tests.

## The method, sub-part E: the editor (2026-12-18)

`method.apply_job` changes a clip's job (number / comparison / thing look for a picture for that line, feeling = close-up and back
to the earlier camera `job_cam` when changed again, her drops the picture; talk / place / twist / question shown, not changeable;
Void videos get no picture and no "Add a picture"). Hand-set jobs are `job_mine` and survive directing again; a picture follows its
line's final job. `web/method_web.py` `/api/method` (page memory only: UNSAVED / 409 rules apply). `web/js/method.js`: per-clip
panel, staging select (asks, re-directs; Undo restores shots, cast, staging, set, start, drift, neon, captions), shape, the Void's
quiet-captions note, **Good method video** with "N of 3" (also in More). Approvals in `output/method_ok.json` (gitignored,
write_json / read_json), `READY_AFTER = 3`; only a method video with a staging, rendered after `since` (first read of the file),
still existing; `ok` a real boolean; only the page calls it. Script panel: the method by default, 21 kinds under "Advanced: force a
kind"; picking an idea no longer forces a guessed kind (weekly keeps `by_hand`). Removed: `/api/ai/kind`, `autopick.kind_for_title`
(✨ Auto) and their tests. Checker found Undo not restoring the staging, hand-set jobs lost, approvals of not-really-method videos:
fixed. 2,103 tests.

## The method, sub-part F: auto-make, the mix, stats (2026-12-18)

`autopick.wants_method(made)`: true only when `method.ready()` (3 approvals) and under half of the last 10 auto-made videos
(`recent_videos(auto=True)`, updated with each pick) were method ones; runs of 4-5 then even out to about half.
`weekly.pick` gives a method item the newest idea and a staging wish (`next_staging`: used least lately; learning may nudge it);
`batch.py` passes it to `method.stage` as `want_staging` (used only if it scores > 0, isn't the last staging, one speaker; else
`pick_staging`). Together only via the co-star chance (~25 %). Method items get no random card and no brain rot. `ready()` never
creates the file. Settings -> Auto-make: "Uses the method after 3 approved method videos (N so far)". Stats rows, averages and
learned lifts have `staging` ("-" = not method). Proof: 50 auto-make rounds (and the checker's 40 seeds on production's ideas)
identical to 00665e9 before the gate; after: about half method, stagings spread 51 / 46 / 40. Ten picker test modules point
`method.OK_FILE` at a missing file (six failed with a real approval file). Pick several keeps each idea's own kind. 2,123 tests.
Part 4 done; not run: a real method video in production, the ten topics with the real writer (Roman telescope check).

## First method test video: two fixes (2026-12-19)

Production episode `method_test_cats_tables` (explainer, stage, source Wikipedia "Cat behavior"): 36.3 s, -14.5 LUFS, board
word and picture on cue fine. Two problems, fixed with the user's yes: (1) "A study showed we're just perfecting our reflexes!"
passed because `grounded.problems` let any study line through when the source named any study. Now `grounded._backed`: a
study / research / scientists line needs a source sentence with a research word sharing a topic word (`batch._stems`, plus
`FILLER` stop words: they, time, people...). Production, 38 episodes with a source: 2 lines flagged (that one and a flamingo
"scientists realized why they eat so much"), 9 real study lines kept. (2) The stage staging's first shot was "side": `method.apply`
replaced the hook and `drift` turned its push-in into a glide (a `[surprised]` first line also blocks autodirect's hook). Now on
stage a first line with no asked camera, walk or other speaker is closeup + push_in (`_hook`, only that one keeps its push-in).
Other stagings open on their own first camera on purpose. Line 3's far "low" camera is the stage cycle's design, left.

## Part 5 Desk, sub-part A: Desk Corner (2026-12-19)

`r_desk_corner` (place 116, full_rooms kind "study"): night room, a 2.2 m desk with a front panel (its own variant: a seated
front camera never sees under it), office chair, keyboard, mug, notebook, lamp at |x| >= 0.45, sticky notes on the wall, two
posters, a city window (`set_bases.w_window(city=True)`), the monitor at x = 0.85 on the desk, dark when empty (own variant),
scale 1.6, turned to the room, ~0.3 m clear of her shoulder. Its monitor is a picture board only here (`visuals.SURFACES
["st_monitor"]`, `DESK_PLACES`, ~0.92 x 0.52 m). Matching: a place's `weak` words ("desk corner") count only beside its own
words, so "desk" / "anchor" still give the Office / Newsroom; checker matched 1,956 real place queries: only "Desk Corner"
itself moved; "mug", "poster", "keyboard", "notebook", "nook", "newsdesk" alone now give it instead of a new set (no
production script uses them alone). "cosy" is a stop word like "cozy" (a bare "cosy" no longer picks Ski Lodge). Other places'
recipes and boards identical; catalog.py changed, so old videos redraw their frames once. `visuals._on_camera` refuses seated
shots: B / C must handle the seated desk board. 2,138 tests.

## Part 5 Desk, sub-part B: seated at the desk (2026-12-19)

Shot `seat: "desk"` puts her on Desk Corner's office chair through the couch path (`furniture_poses` leaves it alone; no chair,
e.g. the Void = no desk seat; co-stars stand 0.95 m beside her chair on the side away from the monitor). At rest her hands lie
on the desk (`blender_build.DESK_ARMS`); `desk_hands` runs after the springs and pushes hands (fingertips counted, ~8 cm hand)
out of the desk top the shortest way, eased (`DESK_STEP`); raised arms and pats left alone. 7 seated gestures: max jump 26.6 ->
15.2 cm a frame, 25 frames of 1-2 frame finger grazes (<= 2.5 cm by the shortest way out). Cameras: `desk_close` (main) and
`desk_front` (same axis, 32 mm), chin <= 0.39 of the frame, matching `FACE_AT` rows; old CAMS / HEADROOM / FACE_AT locked by
checksums in the tests. Ruling (mine, after three tries): the her + monitor two-shot never framed well in 9:16 (desk end filled
half the frame), so a picture / count-up line at the desk cuts to the monitor alone from its cue word (`camera "screen"`,
`monitor: True`, she is a voice-over, review skips her-missing; a second in a row 1.2x further back). `gossip_lean` (166th
animation, smug): leans in, hand beside her mouth, side-eye, settles; clipcheck clean. Checker built 9 production episodes
with old and new code: byte-identical (incl. couch seats, a method video, boards). 2,166 tests.

## Part 5 Desk, sub-part C: the method picks Desk (2026-12-19)

Desk is a fifth staging (`method.READY`). Score 3 per card + 1 for an explainer + 2, and 0 when no line says a number that is
in the source (Q2); the page and auto-make send the source to /api/autodirect (a story from an idea's page or a found source
doesn't count). Your own place = 0 (her chair is only in Desk Corner). At the desk: seated, no walks or place changes,
`desk_close` / `desk_front` (a held thing gets the wider one), twist light "lamp", left out of the straight-on measure.
`pipeline/desk.py` `plan`: mood calm / gossip (AI with the script; `autopick.SERIOUS` + desk-only serious words always calm;
lines naming a person, also single names, calm: Q9; a lean gets the smug face), cards (a number she says that the source has,
unit checked against the line, words read right: "five million" -> 5,000,000; source = site name), ticker 3-5 phrases copied
from her lines (none with the AI off or translated; `desk.translated` clears ticker and meanings on a remix to another
language), label "<Name> NEWS". `desk_news` copied in batch.py and create.js. Auto-make asks for desk only for ideas with a page
(60 picks without: 20/20/20, desk never; with pages: even, no repeats). At rest her hands lie flat on the desk; the seated
talking-hand lift is off at the desk (couch shots identical). C3 with hand-written stand-in answers: Desk picked when it fits,
never twice in a row; straight-on 0.553. Checker fixed: "5e+06" cards, desk asked 58 / 60 without sources, translated tickers,
serious gossip, single names. 60 production episodes directed identically. 2,203 tests.

## Part 5 Desk, sub-part D: on screen (2026-12-19)

`desk.py` draws the "<Name> NEWS" label (0.042 H; too wide = her name, else dropped; from the end of the title card; gives way
to phone banners and a top-corner watermark), fact cards (`card_of`, band 0.47-0.635, solid dark box, rows 0.012 / 0.088 /
0.127: value, meaning copied from her line, "SOURCE: <site>"), a see-through ticker strip, all as ASS at render size (pixel
look kept). At render each card is checked again (number said in its own line, in the source, unit beside it; word units only
in English, symbols like % always), left out with a log line when her chin is below `DESK_CHIN` 0.45, a picture / cutaway /
monitor / explainer shares its line or time is short (min 0.8 s, ends where the next picture starts). Two numbers that don't fit
= one; nothing under 0.032 H. `CAPTION_STYLES["desk"]`: one row of 2-4 words, box bottom at 0.75, numbers #ffd05a, no big word,
overlays or sound words; set by `method.finish` (replaces auto-made Big sentence text); Big sentence text ticked by hand wins
and drops cards, ticker and label. `build/desk.json` -> `review.desk_issues` (a card not shown = warn, ticker dropped = info).
Editor style list offers "desk" for Desk videos. Captions of 240 production episodes byte-identical in every other style.
Still: scratchpad deskD\still2. 2,228 tests.

## Part 5 Desk, sub-part E: editor, auto-make, papers (2026-12-19)

Editor (`method.js`) for a Desk video: her mood (only calm for a serious topic; a gossip video whose title or lines turn serious
goes calm by itself, marked unsaved), the ticker (✏ Ticker popup: typed phrases kept, capitals, letters / numbers / , . ' % $ -,
max 40 characters, 5 phrases; `desk.typed_ticker`), her label, each clip's fact card with Remove (a re-direct plans cards again).
`POST /api/method/desk` (writes nothing; `desk.serious`, `retune`). A lean sets smug only where the director had no face or
neutral. Leaving Desk restores the caption style the video had before (`desk_news.style_was`), else Settings. Desk picked by hand
without a page is allowed: the toast and panel say no fact cards. Render guard: `desk.calm_if_serious` after `resolve_scenes`
renders a gossip video with a serious topic calm (render copy only, one log line). Auto-make: Settings text names Desk;
50 rounds on production ideas: Desk 4 times, all with a page. README Desk paragraph; EGM maps. A slip: the builder's first browser
check let the editor's automatic fact check call the local Ollama and Wikipedia (two calls, nothing saved); later checks ran
with the AI and fetches blocked. Part 5 done; not run: a real Desk video in production (the spec's "done when"). 2,235 tests.

## First Desk test video: three fixes (2026-12-19)

`desk_test_planets` in production (Wikipedia "Exoplanet", Desk picked by itself, gossip, 46.8 s, -14.3 LUFS): label, cards
(6,477 and 1917 with SOURCE: WIKIPEDIA), ticker and chest captions worked; no text over a face or other text. Fixed:
1. A method video has one shot a line, so a picture line showed a black monitor from the line's start. Now it stays on her
   until the picture's first frame, then cuts to the monitor (`visuals.MONITOR_AFTER` 0.5 s, `blender_build.cam_spans`,
   `blender_visuals.by_shot` measures from the monitor camera); the 1.2 s hold kept; review checks her part of a late cut.
2. A year never counts up (`visuals._a_year`): after in / until / since / from / before / after / to always a year ("in 1500
   years" too: a plain number); after of / by or bare a year unless a counted word follows ("2016 planets" counts).
3. Cover: `desk_close` / `desk_front` in `cover.GOOD_CAMS` (it said "no clear shot of her"); monitor shots left out.
1,894 production episodes: only desk_test_planets directs differently; no-render builds of a couch, a stage-board and the cats
method video identical. Not fixed: the alarm picture was refused twice, so the word ALARM showed (pictures as before).

## Part 6 Case File (2026-12-19)

Plan `docs/superpowers/done/2026-12-19-case-file.md`, all 11 questions "yes". A frame over a method video, not a staging:
episode key `case_file` `{kind mystery|claim, no, chapters (one a spoken line, as the band counts them), ending, signs}`,
set by `method.finish`, text only (`PICTURE_SKIP`, `VT_SKIP_TOP`), drawn as ASS beside the Desk's. Why: mystery / horror
ideas are many in production (horror subreddits) and "is it true?" explainers want the viewer to answer.
- Band: one band at the top (rows 0.03-0.07 and 0.075-0.115 H, a 2 px progress line at 0.122-0.127): the bottom is the
  watermark's and the apps' buttons'. Font 0.038 H (0.04 was too wide for name + case at 1080, measured with libass). Too
  wide: "CASE FILE", then the number goes. Top overlays move under it (title card, Big sentence text, status tags at
  0.14), header-type top overlays are off in a Case File, a top-corner watermark goes to the bottom corner. A row a measured
  face reaches is left out for that shot; the check (`review.case_issues`) warns when band text still sits over a face
  measured afterwards (`case.json` `band`). Never with the Desk (news, not a case) and never with two speakers.
- Numbers: `next_no` at the first full render (`server.remember_look`), `output/case_files.json` under a lock, a typed
  number moves the counter; previews, tests, `--no-keyword` copies take none; a remix keeps, a part 2 gets the next.
- Choosing (`kind_of`): mystery = shape story On location / Face to face + a mystery word in title / topic (`MYSTERY_RX`), or
  a horror subreddit + a weaker word (vanish / disappear / mystery need the horror sub). Real cases stay out: ideas from
  r/UnresolvedMysteries / r/LetsNotMeet, "death of / disappearance of / murder / killed", a year + vanish; sentence-case
  titles naming someone (two capitals after the first word). Title Case titles can't tell names: accepted cost ("The
  Haunted Lizzie Borden House" passes). 24 of the production ideas come out mystery with shape story. Claim = explainer on
  the Stage with a yes-or-no title (`CLAIM_RX`).
- Mysteries are fiction: `method.CASE_RULES` ("they say...", our own names and places, no jokes, no gore, open end or a
  last scare; the story editor accepts an open ending), the idea's names out (`strip_names`: quotes, Mr. + name,
  possessives, Camp / Lake / Mount + name; plain Title Case words stay), also in auto-made titles, the editor's dice titles
  (`unnamed`) and Make it better. Quiet and dark: phrase captions, no emotes, no brain rot, night (indoors lamp), calm voice.
- Signs (claims): the last real question offering two answers ("yes or no", "true or false", "A or B?" 1-2 words each),
  YES / NO lit as she says each (at its LAST mention: "Yes, no one agrees. So yes or no?"), then a comment box typing
  "YES or NO?". Captions go under the comment box on the question lines. Skipped (logged, `case.json`, an info in the
  check) when a chin is below 0.58 H, the question is the first line, a picture / screen / overlay shares the lines, or the
  captions are too big. One request per video: a keyword video gets no signs, its `_nokw` copy does.
- D: the editor's `POST /api/method/case` (on / off only when `kind_of` allows, number 1-9999, a line's chapter, sign
  words; writes nothing); a 50-round auto-make simulation on production's ideas (read only, 5 seeds): ~23 method videos,
  3-4 Case File mysteries, 0 claims (titles there are topics: the AI's question titles may add some).
- Review of D: a mystery idea's titles that had a name are dropped, not stripped (a stripped one read "?" or ""); "Take it
  off" stores `"case_file": null`, sent as `false` when directing again so it stays off (the editor can turn it on again);
  turning a mystery on in the editor adds the frame only, directing again gives it the quiet, dark look.

## Mysteries told alone, auto-make waits for the AI (2026-12-23)
- Three production tries at a mystery Case File failed: once the shape came out as an explainer (fixed in 753e448: a horror-subreddit
  mystery is never an explainer), twice the writer brought on a guest who spoke (a driver, Mom). Two voices = staged "together" = no Case
  File. The user chose: she tells it alone (`method.SOLO` in `CASE_RULES`), and `llm_writer.told_alone` as the backstop: a guest's line
  is hers and the guest never comes on; somebody who was never on is quoted ('Mom said, "Run"'); a ghost or shadow stays, silent. A
  regular picked for the video (by hand or by auto-make) still talks: no Case File then. Make it better has the rule but no backstop.
- Ollama was closed on 2026-12-22; auto-make then failed a batch every minute. `llm.writer_up` (cloud, big server, else this PC's Ollama
  with the writer's model) is asked before a round: "no AI" pauses it, logged once, and it goes on by itself. The weekly plan too.
- A browser or job that hangs up before its answer is one log line (`ClientGone`), no traceback; our own failed calls still get one.

## The first mystery Case File looked at (2026-12-24)
- "How can this note be deciphered?" (case 2, the first real one) came out right as a Case File, but: the note couldn't be seen, her hand
  covered her face in the last shot, the attic's window showed a bright day. The user approved three fixes, mysteries only.
- The note was a 4 cm bundle of **cash**: "notes" was one of its words. Now stock props `note` (a written sheet) and `newspaper`
  ("newspapers" had given the street box); banknotes stay cash. This part changes every video.
- `method.show_object`: the first thing the script holds or brings on fills the screen (`cutaway`, `cut_close`: the camera may go nearer
  than 1.4 m, a flat thing is filmed from above) on the first line after the opening that names it, once a video (never the keyword line, a fall or an arrival); a held one is back in
  her hand on the next line. `move` is push_in: "follow" kept the camera away.
- `method.clear_face`: while she holds something and on the last spoken shot, an animation in `catalog.FACE_HANDS` (39, measured on her rig)
  becomes shiver (a scare) or idle. Not measured: animations made on demand.
- `dark` marks lamp-lit shots `dark_windows`; `blender_lights.dark_windows` counts it only while the lamp is the light in force. Not every
  lamp-lit video: the Desk's twist is lamp light in a day scene. The attic's standing mirror still shines pale blue.

## Mysteries: the scare and the dark (2026-12-24, after the first mystery; `test_case_file.py`, `test_night_lights.py`)
- `method.scare_end`: a mystery whose Case File ends in a scare closes on her scared face (closeup, push_in; dramatic when the shot before was a closeup
  already), also over a camera the script asked for. Not when somebody comes on, something acts, or she moves with her whole body.
- `dark`: a blackout line had been lit again two lines later; now it stays dark. `dark_windows` counts for lamp and night light; standing mirrors go dark
  with the windows (the attic's pale blue mirror above is fixed).

## Part 7: props that act, dressed places (2026-12-24, plan `docs/superpowers/done/2026-12-19-props-that-act.md`; `test_act.py`,
`test_dress.py`, `test_act_edit.py`; dev only: NOT yet in a production video)
- Why: numbers and comparisons were flat pictures beside her. `act.py` picks at most one prop, by rules in code (a scale's two sides come from the picture picker, `visuals.choose`): row > scale > gauge >
  thermometer > globe. Six new stock props (`stock_act.py`, 1,018 in all); the sixth is `shirt_row`, the Laundromat's numbered row (`ROW_LOOK`).
- Better none than a wrong one. Denials, myths, sarcasm, questions, feelings, changes ("20 % more") and sentences the next line takes back
  don't count. At most `MAX_GAP` 3 lines between two moves; it leaves `GONE_AFTER` 2 lines after the last.
- It moves on its spoken word through the explainers' path (`strict`, per shot). Word not found = it stands still: timing.json says `act: false`
  and `review.act_issues` notes it. `act_box` keeps the big words off it. Its lines are filmed `wide`, nearer (`NEAR` 0.65).
- The line's 2D picture waits in `act.visual` and comes back when the prop goes; `act_pics` in the direct request keeps it when directing again.
- Dressed places (`dress.py`): up to 4 stock props named by the lines, only in an indoor ready place where they belong, on spots found in code behind her.
- Trial on 350 old scripts: 18 got a prop, 2 a dressed place. Those scripts were not written for it.
- Editor: change or remove both in the Method box. The plan wanted a 400 for a bad state; instead `episode_edit.mend` takes it out and says so:
  a save must never be lost because of a prop. So no `/api/method/act` or `/dress` routes either.
- Dropped: the ballot box, an `[act:]` bracket, lights on the globe, new AI-made rooms.

## Claims end on the verdict and a question (2026-12-24, `method.CLAIM_RULE`, `own_question`; `test_method_writer.py`)
- The two signs only light up when the last line asks a yes-or-no question, and the writer was never told to ask one. Now: verdict line, then the
  question. In trials gemma3:12b let the question replace the verdict or glued both into one line, so code splits them and a draft without
  the question loses. A title that offers its own answers ("A or B?") gets no rule. The signs have not been seen in a real claim video.

## A secret per video in the keyword DM (2026-12-24, `pipeline/dm_secret.py`; `test_dm_secret.py`; nothing was sent)
- The videos promise "a little secret", but no message was ever filled in: all 431 keyword videos in production sent only "Thanks for watching".
- Order: the video's own message > the one in Settings > the video's secret. The AI writes four, code picks the first good one, two tries, then one of 24
  built-in ones (always the same for one video). A real person as the topic = built-in, so nothing is made up about them.
- Old videos get theirs at the first comment, at most 60 s of writing a run. Saved as `cta.message` with `cta.ai`: not in the picture key, and
  dropped with a new script; the user's own text stays.

## Meters that change, HP only when it fits, endings kept (2026-12-24, `body_danger.py`; `test_body_danger.py`, `test_moving_bars.py`, `test_shorten.py`)
- The user: the health bar made no sense in "Is it bad to overwater houseplants?", and "the meter and health bar most of the time don't change".
- A Cosy explainer always got HP and a risk dial. Now only when the topic is a danger to her own body: word rules in code, unsure = no.
- About half of the meters showed one value all video: the cleanup lost the later ones. The writer is asked for start, middle and end, brackets at a line's
  end stay, "9" out of ten becomes 90, and an AI bar that changes less than 15 points goes.
- Found on the way: `shorten` cut too long scripts at the end; 300 of 1,616 finished scripts had lost theirs. It now takes the middle.

## Faster pages (2026-12-24, `settings.glance`, `videos_web.warm_up`; `test_page_speed.py`)
- Videos page after a start: up to 19 s, because the virus scanner costs about 15 ms per opened file. Files are now read once and kept until they change.
- Covers were about 260 KB each in the lists: 480 px copies in `build/thumbs`. ETag + gzip, never on video or sound. Stats shows 30 videos a page (1,700
  rows had 86,800 menu options). Disk sizes come per group. Traces are cleaned daily, not only at a start.
- "Copies made for posting" (`build/igpost`, older than an hour) can be cleaned. "Maybe posted" says so on every page. A job from before a restart ends its line.

## Smaller things (2026-12-24)
- `review.caption_issues`: ordinary captions over a face for 0.5 s or more = a warning, never redone by itself.
- `LICENSE`: MIT for the code; the characters, pictures and videos stay the user's. Default writer `gemma3:12b`. `[magnify: x]` works in Story mode.
- The repo is public: no private addresses, names or paths in tracked files.

## Props that act: the first real videos (2026-12-25, `test_act.py`, `test_visuals.py`)
- She pointed and explained away from the prop: only pictures on a board ever gave a point its target, else it is always her right arm. Now on a prop's
  lines a point aims at it, any other gesture turns her a third of the way (`PROP_TURN`) and uses the hand on its side. Where it really stands is
  worked out before anybody is animated (`blender_cast.act_spot`): beside a counter it goes to her other side (464 cases in the ready places: both agree).
- The needle stood on 71 while she said 3 (the script had asked for that line's camera, so it had no state). `act.says_other`: the prop is gone at the
  cut before a line with another amount or comparison, also between two states. A figure at the needle's end now moves it (85 % -> 100 %).
- "Number 2: ... Always one" got a big 1: an entry's number picture is its own number or none (`visuals.clean`).
- Review: with a co-star or a guest beside her the gauge went to her other side while she pointed at them (seen in two `_no_render` builds): co-stars now
  count in `act_spot` (`mates`) and the prop is put down before the guests. `says_other` took "a quarter of it" for the nearest quarter (71: "three
  quarters") and stayed: a fraction is read as said. `act.stand` moves the exit forward at render when a line changed in the editor says another amount
  (the page knows only its clips; a line changed between two states still isn't caught). Desk counts what a list entry says again ("Number 2: 4.2 light-years").
  Explainers, a board, two people and the desk: every bone the same as before.

## Case 4 looked at: hands, a toy house, the ending (2026-12-25, `test_case_file.py`; seen in CPU stills only, not in a full render)
- `clear_face` only knew the last line and held things: the opening ("scared", both hands on her eyes in 95 % of the frames) went through. Now also
  the first line and every near view, looked at again after `apply` (a feeling's close-up comes from there); a near kneel too.
- A house stood beside her at 0.9 m (`blender_cast.DEMO_H`, as any thing brought on). `only_full_screen`: a mystery's building is a cutaway or
  nothing. All other kinds still show the small model.
- `scare_end` had worked, but "closeup" and "dramatic" (after a close-up) both show her from the waist up. Now closeup at `SCARE_ZOOM`, standing still
  (shiver's hand came into the picture). `blender_build.zoomed`: a head camera keeps its height when it comes nearer.
- Left as it is, because every kind uses it: the "scared" pose itself, and her talking hands lifting an arm that "think" and "kneel" already hold up.
- Review: a shot's `zoom` goes when its camera is changed (editor, Method box, the check's redo); `only_full_screen` also knows mills, manors, chapels...
  (`MORE_BUILDINGS`) and takes a building's `[show:]` off the shots.

## Buildings, T-shirts, counting (2026-12-25, `test_buildings.py`, `test_act.py`, `test_visuals.py`, `test_case_file.py`)
- The user's yes: no toy-sized buildings in any kind. `only_full_screen` and `is_building` moved from method.py to `direct_story.py` and run for every
  video (after `limit_things`, and in `add_cast_plan`); `[show: barn]` = `[cutaway: barn]`. One added by hand in the editor stays. Saved episodes keep
  their small buildings until they're directed again.
- Laundromat shirts: further apart (`SHIRT_GAP`), 1.5 m to her side, filmed wide. 3 shirts are bigger than before, 4 and 5 smaller, so that all fit.
- "One... two... three" while she counts out loud is no number picture (`visuals._counted`).
- Horrified, terrified and doppelgaenger count as horror sources (`WEAK_RX`), "terrific" doesn't.
- Open: the same building said in many lines gets a cutaway each time (one real script: 5 in 22 shots).

## TikTok: post directly (2026-12-25, `test_ttdirect.py`; TikTok faked, never run live)
- TikTok approved the app for drafts only (`user.info.basic`, `video.upload`); the user hands in a revision for `video.publish`. The box follows TikTok's
  content sharing guidelines item by item: account asked fresh, nothing pre-chosen, consent sentence, exact file, status polled.
- Consent belongs to one account and one file: a new render, another account or the switch turned off = refused, never changed to make it fit.
- Review: a double click on Schedule made two public posts (now one waiting per video); a job stopped while it waited for the link was shown as failed
  though posted (`schedule.tick`, `postEnded`: a clear record made after the post's time counts, for every platform).
- Before TikTok's audit: private account, "Only me". Their guidelines turn down tools for one's own accounts, so the audit may say no.
- Known: a draft and a direct post of one video can both wait; an old failed direct item switched on again isn't stopped; a keyword video without its
  `_nokw` copy goes out with its end card, no warning.

## Hands off her eyes (2026-12-25, `test_eyes_free.py`; seen in 540x960 stills, not in a moving video)
- "scared" hid her eyes in most frames of close views: now fists under the chin. "think": hand on the chin, no talking hand on top; "kneel" too.
  Imported people get it lower (`blender_cast`).
- Review: the other arm in `a_think` had no turn, so its forearm pointed at the lens: in a selfie it hid a third of her eyes in every frame. Now it
  lies across her tummy (picked from 5 variants): at most 1.7 % in one frame, 0 % from below.
- Left: giggle, yawn, facepalm, peekaboo touch the face on purpose; the made animation `curls` crosses its wrists under her chin; "kneel" doesn't
  read clearly as hands together; "think" brushes its forearms in 1 of 36 frames on the way in.

## Stats without Postiz (2026-12-25)
- The user: "remove postiz from the stats, let's try and pull directly from the apis". Postiz answered at most 20 posts a fetch (its hourly limit); 71 were waiting.
- Instagram reads its newest 200 posts now (was 50). Facebook asks for the studio's own Reels and those whose link is stored. YouTube videos known only by a link are found by the id in it.
- The Page's `video_reels` list was tried and dropped: Meta's guide and its reference contradict each other on whether it can be read.
- A title match only fills a video without a known post: an older post with the same title used to take over the numbers, more so with 200 posts.
- Facebook views need `read_insights` (and, says Meta's Video Insights page, `pages_manage_engagement`): the live token had neither view nor reach, only likes and comments.
- `postiz.draft` still notes what was sent (`remember_postiz`); its state isn't refreshed any more.

## Ten topics, five fixes (2026-12-25)
- The ten spec topics ran with the real writer: 5 stagings and no repeats, but 0.667 of the shots straight on (goal under 0.5), no topic clear with the sound off, wrong pages, junk places ("[@ place]", NASA HQ = the moon).
- Topic: an explainer shows its main thing once (`visuals.topic`), never on a line with its own number, comparison or prop. `_about` refuses a drawing of something else (a brick for a locomotive), in auto-made picks only.
- Cameras: the staging's cycle beats the mood camera (`cams_first`), the writer isn't offered medium / closeup and loses them; what the user typed stays, also in Make it better (`script_fix._your_views`, parsed cameras).
- Answer: `story_editor.answer` looks the title's answer up in the source for plan and drafts; the editor says which line gives it. Only a clear "none" is unanswered: a word check called good scripts weak. A rewrite must not be more broken than the old one. `_covers`: the page must be about the subject.
- Places: `place_named` drops junk, `ready_for_title` stages a title only in "a / the <place>" at the name's end. A strict rule beat a word list: bridges, river banks and train-your-cat titles got silly places.
- Pictures: a talking guest is whole (`cut_off`, `whole_too`) unless she moves (`keeps_still`); big cutaway things are lit from in front (`blender_lights.clear_of`).

## Stats page and what works (2026-12-25)
- The page was 7,300 px, the same facts three times and 324 mostly empty rows. Now: totals, one "What works best" box, the videos with numbers, details on click.
- The old score took the first platform with a number. The platforms hardly agree (rank correlation Instagram-YouTube 0.23, Instagram-Facebook -0.08). Now every platform against its own median, in logs, + half a weight each for engagement and % watched (against videos of similar length); posts under 3 days wait.
- "8+ videos and 10 % off" was luck: shuffled scores gave a finding in 91-97 % of tries. `PROOF` 2.5 standard errors: 3.5 %. Proven on 69 videos: only that over 50 s does worse (0.82). Kinds, hooks, 35-50 s: not proven.
- Learning for idle / weekly videos: the first version drew lengths at random without proof, also for videos started on the Ideas page. Now the planned length gives way only for a proven reason, and the writer sees up to 2 best scripts once 4 of that kind fit (none today: many top scorers by views are incoherent old scripts or feature tests).
- A line copied from such an example is dropped, but never the first or last and only with 4+ counted words: on 975 pairs of unrelated scripts the plain 60 % rule cost 47 opening lines.
- Seconds = pace x (7 + 3.5 a line), from 322 auto-made videos; pace 1.25 for long-line kinds, 0.85 with a co-star; about 75 % land in the wanted length when the line count is right.

## Eight fixes after the ten topics, and hidden guests (2026-12-26)
- Three method videos were rendered again with ComfyUI open: only 1 of 3 drawings was used. The check refused "a low-poly wooden chair" for "a wooden chair with a high back, in a library" (3 of 3 tries on the text model).
  `visuals._only_details` decides in code: 10 of 10 right drawings pass (was 1), 15 of 15 wrong ones refused. Colours, states ("asleep", "flat", "no tail") and what the line says stay strict. Old refusals stay for their own sentence.
- 4 of 10 videos had no picture: `visuals.choose` found one, `method.apply` dropped it from a "her" line without a word. The line becomes "thing" now; feeling lines keep her face; what is dropped is logged.
- Underground trains were written from Steam locomotive: `_covers` cut words to 5 letters ("under") and one word was enough. Now every distinctive word, whole; the idea's topic is a candidate and in the question (over 6 words = never looked up).
- `story_editor.answer` runs before the script: "" = the page doesn't answer (a found page is dropped, `GUESS`), None = nobody knows. The first version threw away good pages ("Scientists believe ..." failed the study check). Still weak: 7 of 8 unanswerable titles got an off-topic answer.
- Unbacked claims become her guess in auto-made videos: 12 of 12 changed, 18 of 18 others untouched; a joke can get lost.
- Desk: "8 / 7" came from "8 Elite Extreme Gen 7": numbers in names and dates give no card (`desk._unnamed`). Left: a name that only starts sentences in the source ("Windows 11").
- Title places: "the library chair" plays in the library (`_ON`). Lab, judge's and potting benches are no seats.
- Held things over 0.18 m tall and 0.14 m wide sit lower, in front of her hand (`hold_sink`); after a hand-at-face pose the arm starts in `HOLD_ARM`: the box had covered her face for 8 frames at every cut. Her hand is hidden behind a big box.
- Side shots: a talking guest is whole, judged where the wall lets the camera stand (`off_walls`), dropped when it would cut the speaker. One person behind another, or a guest filmed from behind: the smallest turn where all are seen (`turned_apart`), 0.75 m apart, 0.5 m
  with three. Left: an orbit round three close people; silent imported guests; she looks past the lens in turned shots (`LENS_LOOK` aims at the old camera); turned shots are nearly straight-on but count as "side".
- Not seen in a real full render: all of it but the held box (dev renders without a voice) and the check of the drawings.

## Gameplay part 1: upload and cut (2026-12-27, `gameplay.py`, `steamrec.py`, `gamenames.py`, `listen.py`, `gameplay_web.py`; spec and plan `2026-12-26-gameplay-*`)
- What: a recording goes in (upload or Steam), a 9:16 video of its best parts comes out by itself, names blurred, game sound at -14 LUFS, no VHS filter. She isn't in it yet:
  part 2 = her in the corner with comments, part 3 = the editor. The user approved one exception to the content rule: games are shown only in their own recordings.

**Why it is built this way**
- The server only stores files and starts one job; a Steam recording is first joined into the same folder, so everything after that is one path. The job is in the render lane: "other" would wait behind a whole auto-make batch.
- ffmpeg measures first (sound, movement, light a second), the AI only looks at what stands out. Each AI step can fail alone, then the measurements choose and the check says so.
- `llm.only_here` instead of a parameter: text goes to the cloud or the big server by Settings, and the descriptions of footage are as private as the stills. It also stops Windows' proxy, other addresses in `ollama.url` and
  Ollama's own online models (`/api/show`, `remote_host`). A new thread doesn't inherit the flag, so while a block is open it holds for the whole process: right for a job, wrong in the server.
- Stills go through a pipe and are never written; the log says how many were seen. What people said is cut out of the log, and the choice made from it too. The AI's descriptions of the pictures do stay in the logs.
- Steam: pieces are fed to ffmpeg through stdin (no second copy of several GB, no long command line). Files are opened so that Steam can still delete them. It deletes the oldest pieces while it records: near the end the copy ends there,
  else it starts again 10 pieces later. The times in Steam's file names are UTC (the plan said local). A network folder in Settings is refused: opening one would send this PC's Windows login there.
- The size of `source.part` is the only truth about how far an upload is.
- Blur on the full picture, before the crop; places that can't be used stop the video instead of leaving names readable. Blocks are 1/22 of the height: at 24 pixels of 1080 a name in big letters could still be read. No `boxblur` (refuses small boxes).
- The parts stay in the recording's order. Post texts without AI and no row in learning: there is no script, the AI would make things up.

**Measured**
- Trial before building (12 moments, two games, `qwen3.5:4b`): with the game's name the main thing was right in 12 of 12, the result label in 9 of 12, 2-3 s a moment; menus scored 0-2 of 10. Without the name it invented wrong names, so a guessed name is never used.
- Two 10-minute HEVC recordings, CPU only: keyframes 5-8 s (20 s on a busy PC), every frame 7-14 s for only 2 minutes, sound 1-2 s. So only keyframes. Of the 8 best moments of the slow method the fast one found 8 and 5: that's why up to 40 are looked at.
  Target, not measured: 2 hours in under 4 minutes on a busy PC. Three parts (18 s) with a blurred box, crop and scale: 14 s.
- Whole job with the real AI (2026-12-27, `gemma3:12b` + `qwen3.5:4b`, a shooter and a physics game, about 10 minutes each): measuring 18 s and 8 s, 3-5 s a moment looked at, choosing 20-42 s, cutting 32 s of video 22-35 s, 533 s in all.

**Found in that trial, changed after it**
- One question over 5 stills missed a level list with its authors' names, and a lobby. Now single stills of the chosen parts are asked (is this play, can a list of names be read): menus go, the next best moment comes in, lists were blurred all over.
- Two answers timed out because another program loaded its own model into Ollama. A time-out no longer counts as "the AI is off"; that moment gets one more try at the end.
- About 2 s of black at a part's end: black ends are measured and cut off.
- **Second trial with the real AI** (same day, same recordings and models): 44 + 46 stills, about 0.4 s an answer (0.35 s more to cut each out), 517 s in all. No menu, lobby, level list or black left in either video. But 10 of the 36 s
  of the physics game were blurred all over, also the last 2 s, and one wrong "names" answer gave 2 s in the shooter. So a stretch with names is now left out like a menu, from the last still without names to the next one
  without, and only blurred when it has to stay. Every second of a part is asked now, and a rest of 3 s is enough: a victory just before the names panel stays as the ending.
- A recorder writes no new pictures while the screen stands still. A still showed the NEXT picture, the video held the one before: a list stayed readable for 4.5 s in the reviewer's file. Now stills, measuring black, the crop and the cut all
  start from the last picture on screen (`_from`: `-noaccurate_seek` + `fps=...:start_time=0`), however long it was held. It costs nothing: ffmpeg reads from the key picture anyway.
  No `-t` there: it counts from the key picture, and with one more than a minute before a part its picture was black or the cut failed. In the first 10 s nothing is skipped (`-itsoffset`): a `.flv` began with the next key picture, and sound before
  the first picture was lost. `.ts` files are refused: ffmpeg lands on a later key picture in them.
- **These last two changes were not run with the real AI**: the first was only replayed with its recorded answers, the second tested on made-up files.

**Dropped or put off**
- Panning crops (one crop a part), decoding every frame, the ending first (a game that jumps back in time confuses), a "check for names" only for unknown games: it is said for the ready places too, because most are guesses.

**Known limits**
- Names over heads, and any name outside the marked places that isn't in a list, stay readable: the user looks before posting. Only one game's ready places were checked on real frames. The still check asks at most 3 minutes; what it had no time for is said in the check.
- Stills miss what happens between them. A recorder with a keyframe every 10 s or more is measured coarsely. Speech: English only (`base.en`), and only with voice-venv.
- One recording is sent at a time, and the page must stay open for it.
- Not tried live: anything in production, a real phone upload, a recording of hours, Whisper on a real recording, posting a gameplay video.

## Gameplay part 2: her in the corner (2026-12-27, `commentary.py`, `gameplay_host.py`, `gameplay.py`; plan `2026-12-27-gameplay-part2.md`)
- What: the chosen main character stands in the bottom corner of a gameplay video and talks about what happens in it. She plays the game herself (Player) or watches the user play and teases them (Teasing). "No one" = part 1's video.
  Now it is "upload and done"; part 3 = the editor.

**The user's choices**
- Four examples were shown: A cut-out, B in a window, C in chunky pixels, D the whole body. They took **C, at the size shown**: thighs up, at the bottom edge, fully animated.
- They never talk in their recordings, so she is the only voice. The game's own sound stays, quieter while she talks.

**How it works**
- The finished cut is looked at again, about every 5 s: cropped and blurred, so the AI knows only what the viewer sees. All stills of a look lie inside one part.
- About one line every 6 s: three drafts, a judge, then a check of each line (a name? backed by what was seen? clean? the right speaker?). Unsure = a reaction that is true over any game. The game's name is only said when the user gave it.
- Blender plays her as an episode with the flag `overlay`: the set and the blob shadows are hidden, its lights stay. `glance` turns head and eyes to the game between the lines. Without the two fields the picture of other videos stays the same, but `blender_build.py` changed: the next full render of an older video draws its frames once more.
- Every step can fail alone. The plain cut is always there first, so there is always a video, and its check says what is missing.
- Comments, cut, voice and frames stay in `build/<key>/`: a resumed job with other comments could never use the frames it had.

**Tried and dropped**
- Rendering her at 210 pixels wide directly: speckled hair. Now 1000×1200, shrunk and enlarged again without smoothing.
- Captions laid out at 1080×1920: the outline was a hairline. Now laid out at 216×384 like in other videos and drawn sharp on the big picture.
- `look()` of part 1 for the finished cut: its stills span 6 s and would cross the cuts, two scenes told as one.
- Online voices: her lines tell what was in the footage. Only voices on this PC speak; else the Windows voice, and the check says so. `run_episode` alone would have taken the online Edge voice for a missing local one.
- `duck_mix` for the game's sound: it takes only about 5 dB off. She has her own values here, at least 6 dB.

**What the reviews and tests found, and what changed**
- A calm game: with nothing exciting the text model wasn't asked at all, and the parts were only the measured ones. Now it picks its story from the calm moments that aren't menus.
- A line could tell what hadn't been shown yet. Each line has a `from` now: the time from which all it may talk about has been seen; it waits for that or is left out.
- The trace kept what the AI was asked and answered. `llm.unkept` covers every AI call about a recording now, also those of part 1. The voice step's own prints and the hint are kept out of the logs too. The hint is stored with the video it was typed for, so another one never gets it.
- Names: the AI's question alone isn't enough, so code also refuses unknown words with a capital letter, user names with digits or underscores, and other alphabets. That costs a good line now and then.
- ffmpeg's overlay moves in steps of 2 pixels: from an odd row she stood one too high. Her colours are converted in the cut's own matrix, so the game's pixels stay as they were.
- A silent recording: her voice alone reaches -14 LUFS. A game set to Quiet isn't raised again to get there.

**Known limits**
- A name that looks like an ordinary word, or is written in small letters, is only caught by the AI's question.
- What shows in the last 3 s stays untold: her last line starts before that.
- Captions keep clear of her ears in every frame, not of raised hands.
- The bleep setting isn't applied: her swear words are said and written as they are.
- The Windows voice is a woman's, for every character.
- When her part failed, the video is finished without her: only "Make another video" tries again. What is kept helps a job that was stopped.
- Changing a comment or a cut by hand is part 3.

**The first real try in dev** (real AI, Blender, the Windows voice; a shooter with sound, a silent recording; 17 and 15 s, 9 and 5 minutes)
- She said "No line": the prompt's own words for a moment she says nothing about. The AI wrote 5 to 10 lines for 3 moments too, so they landed on the wrong ones. Now each line has one row, and what came before is inside it.
- A refused line became a general reaction although the other two tries had one for that moment: they are asked now. In 6 runs 2 of 18 lines were reactions.
- 15 s got two lines: `round(2.5)` is 2.
- "nya" comes in nearly every line, because the character's description asks for it; a rule in the prompt didn't change that.

**Not tried yet**
- Her own voice and anything in production.

## 2026-12-27: Gameplay: the crop follows the player, she talks more, no replays

- **She talks more** (the user's girlfriend): a line about every 4 s instead of 6, looks at the cut as often. About 7 lines in 30 s (5 before), 14 in 60 s (10). Lines stay 3 s apart, the longest silence is usually about 5 s, at worst about 12.
- **The crop** was the middle in every part of both real tries: in a side view everything moves, so movement says nothing about the player. Now the picture model gives a box around the player's character about once a second.
- What the real model did: on stills 768 wide its boxes were 6 % of the width too far right (worst 12 %), on 1024 wide and padded to a square 0.4 % (worst 1 %), in the same time. A first or last answer more than 0.3 of the picture away from the next two is dropped: a real dash that far in the last second is missed. Its "unclear" boxes were right too. Shooter: "eyes", so the middle.
- One fixed place when the player stays in the middle half of the window, else a slow eased move. 24 s of looking for 15 s of video. Real recording, 15 pictures 1 s apart: the player is in all of them.
- **Replays**: a shooter video ended with the game's "best play" of somebody else, and she said "I". `PLAY` asks for replays now; on 4 stills of that one it said yes 4 times, on 6 others never.
- A stage direction (`*sigh*`) is refused, and all lines of the best try are checked before other tries are asked.

## 2026-12-28: At most half of the titles are questions

- 56 of the last 60 titles were questions, 186 of 200. The title prompts asked for nothing else, also for kinds whose own starts don't ask ("When your bestie..."), and `clean_title` put a "?" behind every "When ..." and "Why ancient people ...".
- **`title_forms.py`**: when a third or more of the last 10 titles ask, the next one becomes an opener + the same question inside the sentence ("I never knew why cats purr"). 5 forms, 15 openers, the least used first. Nothing new can get in: the same words in the same order, only the helping verb moves ("why does it purr" -> "why it purrs").
- Plain rules turn "Why do", "What if", "What happens"; the AI the rest, two tries, then the question stays. From a third and not from half: some kinds have to ask and some tries fail (in a simulation with 44 % of them staying questions, half ended at 54 %).
- **Only the saved title changes**, after directing: the writer, Wikipedia search, claims, places and fact check read the question. On the page `title_forms.question` gives it back to them, from a list of the titles made (`build/title_questions.json`): a typed title may begin the same.
- A "What if" is only turned in a clear past ("every ant vanished"): "what would happen if dogs can talk" is wrong. `stats.match` compares the first 6 words without the opener, else two videos were taken for each other (also for the DM).
- Stay questions: guess what, this or that, myth or fact, talk to you and talk show (those two get their own statement starts), Case Files, "A or B", questions to the viewer, grim topics (`autopick.is_grim`), a part 2, the user's own ideas and titles.
- Tried with the real writer model (`gemma3:12b`) on 20 made-up topics: 16 turned, all right (14 by the AI, 2 by the rules). Its misses keep the word order ("why did people wear"), are refused and stay questions. "What is inside ..." is now a rule, unless a second question follows or its verb belongs at the end ("called", "made of").

## 2026-12-28: Her moves, faces and openings vary

- Of the 60 newest videos 30 opened on `surprised`, 11 on `think`; idle + think + surprised were 68 % of all shots, 59 % had the neutral face. Each mood had one pose.
- **`direct_story.vary_moves`**: a pool of 5-8 built-in moves per mood, the one used longest ago, never one on two lines running. Cameras stay: a move is only picked if it reads in the shot as filmed. Every second plain line she just stands (calm videos: two of three).
- **Openings**: 8 that read close up, more by mood; none of the last 5 videos' (`used_openings`, newest by `autopick._made`: an auto-reply saved in an old episode doesn't make it new). A selfie or the Desk has fewer to pick from, so those can repeat.
- 35 of the 60 first lines had a move in brackets, nearly all `[surprised]`: the prompt's own example. `llm_lines.free_opening` takes the AI's bare feeling word off the first line at the end of `generate_script` (`_shaped`); scripts you type, 🪄 Make it better and `tidy_writer_lines` keep theirs, and so does a word your note asks for in brackets. The example is no longer a first line.
- Faces: "happy" shuts her eyes, so plain lines get the soft smile ("smug") or neutral. Sad, scary and serious lines never smile.
- **Grim videos** (a review: "My dog passed away" opened on a nod and a smile): `autopick.is_grim` = `SERIOUS` plus drowned, buried, crash... minus harmless ones ("dead battery", "crash course"). One such line or title keeps the whole video on the quiet pool without smiles, a scary line the lines beside it. 7 of the 60 are grim, 7 more have a scary line.
- Same 60 scripts directed again in memory: idle + think + surprised 38 %, neutral 37 %, 13 different moves in videos of 25+ shots (8 before). No opening above 15 %, 3 repeated within 5 videos (42 of 60 before).
- **Stills of all 35 moves in the pools**: `impatient` and `huff` (arms like an X), `hand_on_heart` and `point_self` (the hand lands on her shoulder) looked wrong and were out of the pools until 2026-12-29: new arm poses, back in. Folded arms = `blender_build.FOLDED`: elbows bent about 90 degrees (more = an X), forearms level, the right one over the left, a little higher and further out. The hand on her heart: elbow out to the side, hand flat on the middle of her chest. `point_self` = the same, the other palm up beside her: a pointing finger read as pointing past herself; not an opening (the raised hand touches the edge of a close-up). An angry line in a grim video and a surprised one near a scary line take the quiet pool: a sulk or a "who, me?" there was wrong. `clipcheck` gives false depths where two hands lie close (a fingertip is the nearest surface, its back side counts as inside): measure those with rays. `ARM arms_crossed` (made-on-demand animations only) is still the X.
- Some "boing" sounds went with the poses they belonged to (218 -> 193 shots with a sound).
- Snapshot tests of older features run without `vary_moves` (`moods_as_before`), so their stored results still hold.
- Only stills so far, no video, and no script written by the real model with the new example.

## 2026-12-30: Skits part 1: one hand-made story, made by the studio (`skit*.py`; plan `2026-12-30-skits.md`)

- The user asked why the studio's videos look the same while the ones made by hand don't. Of the 40 newest: 34 had at most one speaker marked, 39 no silent shot, 38 one place, `idle` in 26 % of the shots, 88 % still cameras. The hand-made ones are the other way round: pictures tell the joke, lines only help.
- So: **shapes** of fixed **gags**. Part 1 only proves the engine, with "The 3 AM cake heist" and its hand-written lines. The real test is part 2 (lines by the AI, more stories).
- Ported and compared: 39 pictures pixel for pixel the same (with the hand-made body numbers), 68 sounds at the same moment, the same caption file, the mix within 0.011 dB per half second.
- **Bodies**: the hand-made film used one set of limb lengths for both; the catgirl's shoes hung 5 cm over the floor. `measured` takes them from the bones, the shoes and the mouth.
- **Skirts**: kneeling towards the camera shows too much, even sitting still. The last gag got a low table (lap blankets hid it too, but looked like barrels).
- Voices: the catgirl's pitch (`shift`) is only in the global voice, so profile and global are always layered.
- `whole` in the sound check measures how much of the voice is in every tenth of a second: a plain correlation called good lines broken, because quiet "s" sounds drown in the music. It can't see a hole that is already in the take.
- The jump check only reports a picture that differs 4 times more than its neighbours in time: against the gag's middle alone, normal quick moves were reported.
- Not a queue job yet: "Free up disk space" and gaming mode don't know a skit that was started by hand.
- Posting: `episode_for` also reads `skits/`, a new Instagram post starts without a song, `NO_SCRIPT` keeps skits out of learning.

## 2026-12-30: Skits part 2: new stories and a page (plan `2026-12-30-skits-new-stories.md`)

- The user: "I want the studio to make these types of videos not the same exact video". So: a story in plain data, rooms, things, people, cameras and sound made from it, a writer, and the Skits page.
- **What small models can't do**: asked for a whole story, `gemma3:12b` wrote 3-5 of 10 (our grades), whatever the steps: no turn, jokes explained, endings that only repeat. So the jokes are built by hand (`SITUATIONS`, 89) and the AI fits one to a thing or an idea.
- 20 trial stories, before the last 46 jokes: without an idea about 7 of 10, with a typed one about 4.6. An idea about a thing worked better than one about something happening ("late for the bus"); 31 of the new jokes are about what the two do. Not tried with the AI since.
- `mend` never fails: what can't be filmed is changed and said. 3,000 random stories went through it (one `StopIteration` found).
- **Pictures**: `skit_scene` picks view, spots, hands (12 rests, never the one before), moods with a lean and tilt. A swallowed thing has to stand beside the swallower; one "grow" = one step of `SIZES`, so the next scene goes on from there.
- **Privacy**: the voice engines print every line, and `R.tts` traces it. Caught as in `gameplay_host`. A test sends a marker word through idea, title, lines, failures.
- **Cover**: the title goes low when a head begins above its last row (`cover.json`); without a measurement low too.
- 55 models from the hand-made story videos became stock props (`stock_story.py`); parts got `top` (a taper) in `blender_sets.py`, so older videos draw their pictures again on a new render.
- Never run together so far: the real writer, the real voices and a whole render of a written story. The user makes the first one.

## 2026-12-30: Skits: movement like in the hand-made videos (`skit_scene.py`)

- The first skit with a written story was made in production, all local: fine. The user's one wish: movement more lifelike, like in the hand-made videos.
- Measured picture to picture, the skit moved MORE than the hand-made ones and hardly ever stood still (1 % of the time against 6-34 %): endless sines on hands, head and body. So not more movement: movements with a moment and a hold.
- `MANNER` = how each mood moves, `WAYS` = where hands go. `Actor.rehearse` plans every moment once from the caption pieces, `play` only reads the plan (three Blenders each draw every third picture, so a pose depends on the time alone).
- Hands go to a new place with a caption piece, a little too far, hold, and come down after the line; not with every piece. Eyes, then head, then body. Weight from foot to foot. Happy and amazed ones move on the beat while they speak. The listener answers after the line. Silent scenes: into the camera, at each other, into the camera.
- `Person.put` got `sway` and `turn` (0 = the same poses as before, compared on 200 random ones).
- More or less of it: the two numbers per mood in `MANNER`.
- Second round: the pause between two lines is about .25 s, so a listener who speaks next had no time to react: it now begins at the speaker's last caption piece. Outside close-ups hop, sway and lean are bigger (a 3 cm hop was 5 pixels in a two-shot).
- `look` jumped from far left to far right when a thing passed behind somebody (both hands 14 cm in one picture): what is behind now counts as beside, so eyes and body go softly through the middle.
- The test breaks for each rule: measure a point in front of the face, not the head bone (nodding and turning hardly move it).

## 2026-12-31: Skits: people really sit, and the story is the idea that was typed

The second real skit: "why their legs cut off with an object", and it told something else than the idea.

- **Sitting**: `sit` sank a standing body through the floor and hid the cut in a stiff round blanket. Now `Person.sit`: hips on the couch, knees and ankles from the measured legs, a blanket over the lap (skirts). The couch stands in the middle while somebody sits, as the bed does.
- What stood round the drum had to move: "behind" stands on the couch's back, crowds on the floor before the feet, the low table is narrower. A crowd "behind" shrank to 12 cm, because `_hides` takes one box round the original and its copies.
- Scenes without sitting: 70 random ones compared with the code before, the same bones, places and cameras.
- **The story**: the character's name was also a plant, so it became the thing; one word in common ("day") was enough for "about the idea"; 9 of 14 lines were the old joke with an animal sound added. Now names are never things or proof, a reader who isn't told the idea has to find it, and a sound only comes from who makes it.
- **An idea with its own order** (alone all day, then somebody comes home) or that no joke fits is told scene by scene (`_steps`, `_frame`, `_told`): code fixes who is there and who speaks, the model only writes the lines. Clear and in order, more sweet than funny.
- **At most half of a joke's lines may stay** (`KEPT`). In the last tries all 12 retold jokes were thrown out, 8 of them by a limit of four, some of those good; replayed with half, 6 of 7 of them pass (the reader still comes after that) and the bad skit doesn't.
- 15 real stories were written (text only); the last three with everything but `KEPT` as it is now. No video rendered.
- Left: a wide thing "behind" can stick out past the couch when only one sits; in crowds the outer copies are cut off; made-up stories sometimes tell what a third one does ("the ghost sighs").

### Later that day: the first skit rendered with it (movie night)

- Sitting is right in the stills (legs, feet, lap blanket), 36 s, made in 4.5 minutes.
- **One of the two was missing**: the idea named only the second character, and the model put only them in every scene. An English idea now is for both, unless the other's name is in it (away, asleep) or it says alone (`LONELY`). Other languages: as the model says. Left: an own story without a thing often gets hearts twice (`_enough_events`), odd in a scary one.
- **A pile of blankets stood in front of the couch**: the thing of an own story. Who sits has one on the lap, so an own story with a couch, a bed or somebody sitting never places a blanket. The hand-built jokes about a blanket keep theirs.
- An idea with a couch: the living room's "cosy" / "dark" becomes evening, or nobody sits.
- Not there: nobody can hide under a blanket, and there is no film to watch. No new real story was tried after this.

### Skits: nobody ever turned (2026-12-31)
Found while trying poses for hugs, with a hint from the notes of the videos made by hand: the VRM add-on leaves the armature on
`rotation_mode` QUATERNION, and `Person.pose` writes `rotation_euler`. Blender ignores that without a word, so in every skit the bodies
faced the camera: who walked off slid sideways, who was offended only moved the hands. `Person` now sets XYZ.
The tests had missed it because their stand-in body was made by hand and could turn. It is QUATERNION now too: without the fix 9 checks fail.
Who is huffy and looks away had turned the body as well as the head, and the face was gone: the head now counts what the body has turned.

### Videos: a tag for the ones made by Claude (2026-12-31)
The user asked for it. A video named `claude_...` without an episode gets the pill "✨ Claude" and a filter of its own. Nothing is stored.

## 2026-12-31: The studio redesign, step by step
The user: too much on the Create page, boring videos, too much in the menu. Design and steps: `docs/superpowers/specs/2026-12-31-studio-redesign-design.md`.

### Step 1: the menu
14 links became 8 items and three dropdowns (`<details>`): Library, Info, Other. On a phone the menu row scrolls and would cut a dropdown off, so there
the dropdown belongs to the whole bar (`position: static` on the `<details>`). Skits and Gameplay keep their links until Create starts with a choice.

### Step 2: Create starts with a choice
`#create` shows four cards (Skit, Gameplay, She talks, Empty) and no longer opens the last video by itself. Skits and Gameplay left the menu.
- The row with the four choices is `#making`, outside `#app`, because both pages overwrite `#app`. The router draws it before the page, and the editor
  only while Create is still the open page.
- She talks = `#create/~talk` (`#create/new` still works), Empty = `#create/~empty`: a video's id can't have a `~`.
- Before there are shots the timeline is mounted as always and hidden with one class (`ve-start`), so directing, saving and undo needed no second way.
  The toolbar with Undo is hidden then, so 🪄 Make it better has an Undo of its own there.
- The lavender button is the next thing to do: Write, then Direct, then Render.
- A set picked on the Sets page was overwritten by ✨ Write, which always sent "auto". Now it is sent and shown. Not known any more after a video with shots is
  closed: its file doesn't say who picked the place.
- Going to Create or ＋ New with unsaved changes asks. The router used to ignore that click.
- After the review: a slow page was drawn over the one opened meanwhile (every page now checks `pageOpen` after its first wait); the choice that is open is no link;
  the timeline takes no keys while there are no shots, and Space presses the button that has the focus. She talks has three numbered steps, and "Direct it" is called
  "Make the shots" on the page.

### Step 2b: Ideas are part of Create
The user: "the ideas should be integrated with the create tab". The start page has one box for an idea, the four cards, and five fresh ideas. Ideas left the menu: "All ideas".
- A picked idea goes to She talks as from the Ideas page (page, angle, id; used once the video is saved). Typed text is only the title. A skit gets the words.
- `GET /api/ideas` and `/fresh` both start a fetch when the list is older than 12 hours, so the start page asks with `look=1`, which doesn't.
- The box keeps its text until a video or skit was made of it. The box and the Skits field are one idea: the router carries it there and back.

### Step 4: Settings
23 sections became 6 (`S_NAV`), each made of folding parts (`S_TABS`). The parts kept the 23 old names, so one `openSettings(name)` needs no second list, and
an old `lp_stab` still opens the right place. New parts: `branding`, `story`, `when` (times and hashtags), `zipline`, `room`.
- Four links in the post boxes only wrote `lp_stab`, which was read once at the start, so they opened the wrong section. Links now carry `data-goset`, and
  `data-gokey` for the setting to scroll to, because accounts and keys moved to the bottom of each part.
- A part is drawn when it's opened. Else Posting would ask every platform at once and This PC would count the disk each time.
- Her room and her cat are a tab on Characters (`#characters/room`). It is an address, so the question about unsaved changes came for free.
- Example scripts typed but not saved were lost when another section was opened. They are kept now (`S_EX`).
- On a phone the search and the section picker were at the bottom of the page: the top menu's `nav { order: 3 }` caught them too.
- The user: "the whole studio should be Intuitive". Everyday words in headings and options (the old word stays in the help, for the search), and a line under a
  part only when its rows don't say it (`S_SHOWN`). The rows' order and keys didn't change by this.
- Settings, Characters and Stats stop after loading when another page was opened meanwhile: a slow one was drawn over it.
- Every part starts folded: the look presets pushed the other parts out of sight. The post days are seven buttons.
- `tests/test_settings_page.py` holds the list of the 253 old keys and the 23 names.

### Skits: they touch (2026-12-31)
Asked for: hugs, kisses "and such", with the videos made by hand as advice. There a touch comes after the last line, in silence, close up, once a video. So it is a scene of its own
(`touch` = `do`, `by`), always the last one: no line, act, blanket or thing is in its way. Eight: hug, kiss, cheek_kiss, pat, boop, hold_hands, high_five, lean.
- `skit_touch.Touch` measures both bodies and moves them until the points meet, for any two heights; the pose blends from what `Actor.play` gives. Long hair hangs down when somebody leans.
- Who may: kisses for a couple only (box on the page, or an idea in which the two kiss), never relatives or children, nobody asleep. An idea that says no in any way = no touch: better none
  than a wrong one, so "no money but they hug" loses its hug.
- The check found: "zombies kiss them" unlocked a kiss, "scared of hugs" gave a hug, and the kisses hid both faces. All mended.
- Weak still: in the kiss on the cheek a taller kisser is mostly hidden; a knee moves up to 7 cm between two pictures. No moving video and no real AI was tried.
- Clothes: back, shoulder and chest are measured on the mesh "Body". Once clothes are objects of their own, `points()` has to measure them too.

### Step 3a: the editor, arranged like an editor
One box was shared by the picked clip and eight panels. Now: tools on the left (Script, Add, Look), the video as high as the screen allows, the picked shot on the right, toolbar and timeline below.
- A tap on a shot never closes a tool. Between 760 and 1100 px they take turns, on a phone the shot stays a popup.
- Two boxes at once brought a new trap: leaving a changed field redraws both, and the button being clicked was gone before the click landed. `soon` waits for it.
- Storyboard, Rough preview and Choose pictures are in one Preview menu. Split, Merge and Delete are only bright with a picked shot; Split no longer asks for the playhead first.

### Step 3b: the first things first in a shot
Words, who says them, place, camera, action and face, then the picture. The rest is folded: More (it names what is set) and, in a method video, The method.
- More opens by itself for a length, sound, light, something shown instead of her or the others. A camera move and who comes on are only named: the studio sets those on many shots, More would always be open.
- After the review: a finished preview rebuilt the whole editor and dropped what was being typed (now only the video is replaced), a tap on a shot lost a number that saves when you leave its field and made a
  running "Writing" button free again, and a dropdown opened right after typing closed. `tests/test_editor_boxes.py`.

### Step 5: Characters and the Closet, the pages
Characters has the character on the left and Clothes, About, Voice, Body and a folded More on the right; the Closet is a tab of its own. The clothes, the fitting
and the dressing are another session's (`pipeline/closet.py`), imported lazily: without it the page says so and all else works.
- **Never without clothes**: a page can ask for `/charimg/<id>.preview.png` from anywhere (skits, actors), so the route itself decides: a base gets the picture of what
  they wear, else 404. An old preview may show a base, so it's kept with the model it was made of, as `.picture.png`, and not offered as a stand-in.
- An import used to replace the `.vrm` at once and the `.blend` minutes later. If it failed, the two didn't belong together, and "is this a base?" is read from the
  `.vrm`. Now the new model is made in `.new/` and all files change places at the end, or none.
- Saving a profile never writes the outfit: a page opened before the choice would have undone it.
- Leaving a character with changes now asks (it didn't before).

### Step 5: what to wear in a video
`pipeline/outfit_pick.py` compares an outfit's words with the video: weather that is there counts most, then what is said; a place only adds to it. One line with "rain" in it isn't
rain (figures of speech), two lines are. Two different things that say as much = nothing, and the season alone never picks. The page part in Create comes later.

### Step 5, after the review: fail closed
- "Is this a base?" has a third answer now, "can't be told": no `closet.py`, one that doesn't load, a missing `.blend`. Then nothing is shown and no model can be added
  (`pipeline/shown.py`, for characters and uploaded actors).
- Pictures of another body: a model gets the current time when it's put in place, and a picture older than the model doesn't count. No folders to clean, also when a
  new character gets the id of an old one.
- Replace shows the new model first (`pipeline/new_body.py`), a base dressed in what they wear. It waits in `.new/` until "Use this one".
- The import runs with `--python-exit-code 1` (a crash in the script used to end with 0), and only swaps when the `.vrm` and the `.blend` are both there.
- `outfit_pick`: a place alone proposed silly things (the post office as an office), and "I did not go to the beach" counted as the beach.
- One change of a model at a time (`held`), from before the upload's first byte: two uploads mixed, and a delete meanwhile brought the character back. While clothes are
  being fitted, the model can't change: the pictures would show the old body. The first picture is filed under the outfit that was drawn.
- When the closet looked and can't tell, the user is asked once (`clothes` in the profile); the answer goes with the model. Rigged actors ask on
  their card and in their window; the answer is in the actor's file with the model's time (`clothes_at`), so a new model in the same place asks again.
- The look pictures in Settings are drawn from two stored stills (`assets/looks/`), not from a character: nothing to dress there.

## 2026-12-31: The closet: base models, clothes sewn by code, cloth that hangs

The user makes the main characters as base models without clothes and wants them dressed when a video is made, "like dolls".

- **Sewing** (`closet_sew.py`; the patterns are private, in `assets/closet/patterns/`: the user wants no clothing in the public repo): Blender measures the base (hips, shoulders, knees, width at every height) and
  builds each piece on it, so one pattern fits three bodies. The result is exported as an ordinary dressed VRoid `.vrm`, because the
  studio's import and the skits both read that. Socks that came off when walking: pieces cut from the skin kept its old bone numbers.
- **Nothing overlaps**: a check counted triangles of one piece cutting another while sitting, walking, dancing, spinning. What helped, in
  order: cutting away whatever no camera can see (`hidden`), arms that hang clear of hips and sleeves (`arm_room`: a hoodie walking went
  from 341 to 18), knees that touch instead of crossing (`knee_room`), layers under a skirt that fold with it (`under_w`), a skirt that
  follows the leg at least as much as the skin does. Left: folds at armpits and hips, seams between glued parts.
- **Gravity** (`blender_springs`): skirt bones only answered to movement. Now a panel hangs to the floor unless a leg or the seat holds it.
  `out` must be measured from the leg the panel hangs on, not from the hips: else the front was pulled into a lifted thigh. The puff (a skirt
  opens as she drops into a step) comes from the user's reference Reels. Sitting: the back is pressed to the legs, the front sinks
  onto the lap, by the gap measured in the T-pose (`lap_room`); before that a wide skirt stayed an open tube.
- **Dressing** is one call in `resolve_character`. A base is told by its materials: no cloth beyond ears, glasses and an empty "Onepiece" of
  2 triangles. Merged materials or other names can't be told: a stand-in plays until the user
  answers (profile `clothes`: true | false; Olive's review: "can't tell" had counted as dressed).
- A second agent's review (ten findings) added: the .blend that is filmed decides whether it's a base, not the .vrm beside it (an upload
  swaps the .vrm first); rigged actors are dressed too; a fallback for a failed outfit is never written into the video; locks hold their
  job's process number; the web server never sews. Imported people skip `VRoidRig.__init__`: new measures need class defaults.
- Two traps: `settings.read_json(path, None)` calls every healthy file damaged (the default's type is the check); too many Blenders at
  once crashed the graphics driver, so `closet._run` tries a crash a second time.

## 2026-12-31: the local crew (Ginger; checked by Saffron)
The user asked whether each part of a video could have an agent of its own on the local Ollama. Plan: `docs/superpowers/plans/2026-12-31-local-crew.md`.
- **The critic test** (8 made-up topics, 4 drafts each by `gemma3:12b`, every pair both ways round): asked in pairs, `gemma3:12b` took the script it read second 83 of 96 times,
  `qwen3:8b` 96 of 96. So in 7 of 8 videos the last draft won. Both got 15 of 16 right when one script was about something else: they can judge, but not between drafts this alike.
- Naming each script's weakness first didn't help. Marks for each script on its own can't favour the second one, but over half of the pairs were a tie for one judge.
- The user read 3 of the 5 pairs where the marks differed, blind: twice "the same", once the writer's pick. `qwen3:8b` won none, so a second critic is not the way.
  Next is `docs/superpowers/plans/2026-12-31-varied-drafts.md`: drafts that really differ. Only a plan, its first step is a test.
- The user wanted tasks 2 to 4 built all the same: `crew.py`, off by default. The checker found that the notes could reach an online model that Ollama runs under any name,
  and that the trace kept them; both closed. Skits share `story_editor.read` / `best_of`, so the crew is asked for there with `by_crew`.
- The picture checks get no character: they are asked as plainly as possible (not tested with one).
- Who is working is the job's own line (`crew.TELL`, set for a batch's requests), so the page needed nothing new.

### Skits: they text each other (2026-12-31)
The user liked the idea. `texts` in the story: every scene has one of them, alone, with a phone (act `text`), until the last ones with both: that is the turn (`skit_story.texting`, `_two_rooms`, `_chats`).
- A message is a line, so it has a voice, a length and a place in the clock like any other. `skit_beats._chat` draws it as a bubble where the captions stand, in rows 230 to 322, and the cameras
  keep chin and phone above that. The newest is at the bottom, the one before it dimmer. A long typed one (200 letters) stands alone in 13 px letters.
- A silent scene shows dots when the other one answers next (twice at most), else "Seen" (once). Nobody has to write that down.
- `TEXTS` = eight hand-built jokes. For an idea the AI writes eight messages and three spoken lines; no joke of the others is retold for it.
- The check found: "a chat with the neighbours" and "a message on the fridge" became texting skits. `TEXTING` now wants people who write to each other; the box is there for the rest.
- Not tried: real AI answers, voices, a moving video.

### The editor speaks everyday words
A shot's lists showed the inner words (waist, idle, static). `web/js/names.js` names every camera, action, face, move and light, and the lists, the timeline and More use it. The file and the [brackets] keep the inner words.
- The actions stand in groups, most used first, and 🔎 searches them all: on a phone a list of so many is too long.
- A new staging could be started twice from two shots: in the Method box and for making shots there is one change at a time now.
- "Clip" is "shot" everywhere, and what a render costs is said in plain words.
- Look, Watermark and Text showed raw keys with a tick box before each, and compared with the built-in defaults instead of the user's Settings. Now they are Settings' own rows (`S_TABS`), always
  usable; what differs from the usual setting is marked "Only this video" with a way back. A video keeps a copy of all of them from its first render, so "has the key" never meant "changed".
- `captions.cycle` (the Pixel look's four colours) had a colour field that never worked with a list; it is gone. Title outline and Words shown together aren't in Settings and stand under Rarely needed.
- The review found more: going back to the usual look could let the first render pick a look by chance (`look_usual`), an old video lost its own copy of a setting (now today's value is written into it), and "Rendering is quick"
  ignored the parts of the look that are filmed (`vtLook`: background blur, gliding camera, soft light, an HD look's size). A new script and new shots can't cross any more.

### Clothes in a video (2026-12-31)
Cast shows what each character of the closet wears, with a picture and Change. The studio only proposes (words of the outfit against weather, places and lines, no AI).
- Clothes are filmed, so a change is a full render. "As usual" and the outfit that is usual give the same picture: `vtOutfits` fills in the default as `keep_outfits` does, or the page would promise a long render for nothing.
- Found on the way: what the first render writes into the file (look, captions, clothes) never reached the open page, and its second save took it out again. `keepCopies` takes it over.
- `keepCopies` found nothing at first: `episode_edit.apply` answered with what it knew before it had looked into the file. It now returns the look, captions, branding and clothes that are in the file, and one option changed on the page
  is laid over the video's copy instead of replacing it.
- A deleted outfit counts as usual on the page, except in the key of the last render, which filmed it.

## 2026-12-31: every page, part 0: the shared pieces
- Popups (`core.js openModal`, `changed`): a click beside one threw a typed caption away. The Post boxes' own Cancel goes the same way (`videos.js vidBox`).
- Undo in the message after deleting: `videos_web.put_back`, `schedule.put_back` (time passed, or posted there since = missed; another post waiting there = refused), `ideas.put_back` (under what is there now). Never over a file that is there. One time stamp for all files of a deleted video, its given name beside them.
- `jobFailed` instead of "see the log", chevrons for turning pages (▶ was drawn as Play), date / search / typeless fields styled, "Close" never lavender.
- After the check: a post isn't put back while a job or Post everywhere is sending the same video (`schedule_web.put_back`, one lock with the direct TikTok post); deleting a video moves all its files or none; every Undo has its own message, and an ordinary one waits until it's gone.

### Step 5b: Sets, tidied
A card had six buttons and Use was the quietest. Now a card is a picture, a name, "Inside, day", Use and More; everything else is a list of words in a popup (`wordMenu`).
Making a set was spread over three tabs: one button now, and one question first. The first place is on the screen at once. A job's line stays under the tabs when the page is drawn again.

### Step 5b: Assets, tidied
Stock props drew all 1,073 cards at once and Animations 166 (149,000 and 68,000 px on a phone). `asGrid` draws a page; search and count go over all. The tabs are one row, on a phone a dropdown; the 72 kinds
of stock prop are a dropdown too. A card is a picture and a name, the rest is in the popup it opens. Each tab has at most one lavender button; what is rarely needed is under More.
- Sounds and music are rows: a name, play, More. The volumes were in two places; Settings keeps them, the page links there. What plays under new videos (`sfx.ambience`) isn't in Settings, so it stayed (More).
- `tests/test_library_pages.py` holds every server call the four files could make before: none may go missing.

## 2026-12-31: Videos, as drawn (the user: "Yes build")
- Cards say what goes on in words (`vidLines`), the chips are gone, their facts are under More (`vidAbout`). `videos_web._not_out`: a failed or missed post nothing followed; a lost answer is "maybe", never one of these. "Needs a look" = that, maybe posted, or something the check found.
- One Post popup (`openPost`): places, next free time or Now, one button. A place's own box (`postBox`, `POST_BOX`) gives back a `spec`; it goes the way the box went before (`/api/<place>/post`, `/api/schedule`), the others through `postall`. One that waits on the calendar is changed in the calendar's popup, so it can't become a second post.
- TikTok's direct form still sends by itself: TikTok wants the consent right at its button.
- `tests/post_boxes.json` = what every box sent at 218b09c. Change it only when a platform's fields change on purpose.
- `tests/minidom.js`: a stand-in page with real fields and events, for tests of a whole popup.

### Calendar
- What didn't go out stood only in its month, in the platform's raw words. `schedule.wrong()` gives it for 30 days, also the studio's own posts without a clear answer, but not what was posted there since or waits there again. `look` = look there first: no Try again.
- One video on three platforms is one line. Cancel and Delete were nearly the same: one "Take it off the calendar", with Undo. Cancelled ones from before are still in the month.
- Checked after that: a post that failed and was then sent by hand without a clear answer still offered Try again (`schedule.seen`); an empty month hid the months before it (on the 1st, all of them); more than four are folded.

### All ideas
- The first idea stood at y 825 (phone 1945) under 46 controls. Now it's the list first, one unfolded, the rest in three folds. "Use this idea" goes to Create's box; the wand's direct way to She talks is one tap further.
- What you type is drawn once (`ideasFrame`), so a list that comes in while you type changes nothing under your hands.

### Job panel, status dot, stopped jobs
- The panel opened with a raw log and showed at most 14 rows; `/api/jobs` gave the 20 newest, so with 20 in line the one being made was missing. Now every open job is in the answer, in three parts, the log behind Details.
- Retry on a failed post sent it without a question. It asks now, and with no clear answer (`server.look_first`: the platform's own list) there is only "Look on Instagram first". The same for a post a restart stopped halfway.
- The dot was yellow for ComfyUI, a missing voice-venv nobody used, ideas never fetched, a failed GIF. `note` is for those. An AI that's down is yellow only when no other can write (`llm.writer_up`).

### Gameplay, GIF, TikTok drafts, Stats, Logs
- Gameplay: the choices stood under the file field, but choosing a file starts at once: they are above it now. Each Make button says what it will use (`gpHost`).

### Calendar, ideas and the dot, after the check
- "Try again" from an old page could post twice: the page decided. Now the studio does (`schedule_web.post_now`, one lock with put_back): it may be there, was posted there since you asked, or is on its way = refused, and the page draws itself again.
- "Since" compared with the post's time: planned for 18:00, posted by hand at 15:00 and then missed looked unposted. It's since you asked for it (`schedule._since`). A post being sent right now has a "maybe" on record, so jobs that post are left out.
- "Maybe posted" can be answered: It's there / It isn't there (`schedule.answer`), for every platform. What you took off the calendar isn't put back by the next render.
- The dot: "another AI does it" is checked with the other AI, not assumed. A video or a post that failed is yellow until a newer try works or you opened it.
- All ideas asked every 8 s and each ask could start a fetch: only opening the page does.
- GIF: one button first; palettes and dithering under More. An upload is added to the list instead of drawing the page again, so the choices stay. Titles instead of file names.
- TikTok drafts: the lavender button is the next step (write, copy, I posted it). Nothing is ticked or sent by itself.
- Stats: "No clear difference yet" stood above a bar of +46 %. It says it's too early to be sure, and those bars are paler. The small print is folded.
- Logs: the last thing that didn't work stands on top with its reason. Copy for Claude is put together by the studio, which knows what to take out (`trace_web.clean`); a gameplay or skit job goes without its title. A stopped job no longer counts as failed.

### Posting, after the check
- A post whose answer got lost kept its text and tick, and nothing on the server stopped a second press. Now `schedule_web.claim` decides for every place's own post and for scheduling one (on its way, waits there, or posted since = refused); `again` = the page asked "a second post?" and got a yes.
- A place's own Post now is an item on the calendar while it is sent (`schedule.sending`), so one that fails is on the card and in the Calendar with its text and Try again.
- "Next free time" asked for Instagram only. It's free for all the ticked places, and asked once more right before sending.
- `tests/post_boxes.json` has a second set of choices, recorded from the same old page (218b09c).
- "It's there" left a post waiting for the same video: it went out at its time as a second one (`schedule.answer`). An answer names the "maybe" it is about (`maybe_at`), so an old page can't clear a newer one.
- Copy for Claude hid what looked private; too many forms slipped through (percent-coded paths, tokens in headers, names in folders with spaces) and the lines held titles, prompts and spoken lines. Turned round: `trace_web.for_claude` copies only what it recognises, the sentences being read from the studio's own code (`_own`).

## 2026-12-31: varied drafts (Ginger; checked by Saffron)
From the critic test: four drafts of one plan are one idea four times, and the judge took the last one. Now, with `story.varied` (off by default), `story_editor.plans` asks once for four plans,
each draft is written from its own, a copy (`alike`, 0.8) is written once more, and `best_marked` gives each draft marks on its own.
- Blind test, 6 pairs, 8 made-up topics: the new way won 3, the old way 0, 3 the same. The bar was 4; the user chose to build it switched off. About 31 s a video against 38 s.
- All four old drafts of one topic held the same 7 lines of an example in `starters.json`. Mended the same day, see below.
- The winner's plan and prompt go on together: the object on screen and the editor's rewrite belong to it, also after the filters for claims and co-stars dropped a draft.
- Off = byte for byte the old calls (66 runs of `generate_script` compared: 22 kinds, 1, 2 and 4 drafts).

## 2026-12-31: no lines from the example scripts (Ginger; checked by Saffron)
All four drafts of one test topic held the same 7 lines of the coffee example. In 64 drafts copies matched 100 % and every other line at most 63 %, so 85 % of a line of 4 words or more is
a copy (`copied`). That draft and everything after it are written without the examples (`_own_words`): what isn't seen can't be copied, and it costs one more draft at most. Both ways of writing
have it. Telling the model "never reuse their lines" was already in the prompt and didn't help.

## 2027-01-01: auto-make plans ahead (Nougat; step 1 of `specs/2026-12-31-automake-design.md`)
A round picked and forgot, and the method waited for 3 approvals that never came (0 of the 60 newest auto-made videos used it).
- `automake.py` keeps the next three in `build/automake.json`. A slot is one video: three items of one style, `batch.py` renders the best, as before.
- Turns count what was TRIED: counting finished videos, a style whose scripts are all weak would be tried for ever.
- `weekly.pick(style=, planned=)`: without them the weekly plan is as it was, with its approvals. The slot being made counts as planned too: its ideas are
  only marked used when the episode is saved.
- Checked before it's made: idea hidden, used, gone, or yours since then; co-star or regular gone; no company left. A slot that lost everything
  is planned again in its place, so the turns stay. Your own pair idea without a second character is still made (`batch.py` turns it into the default kind).
- `why` is worked out again at every look, so it never talks about an idea that dropped out.
- After Pretzel's check: an own or starred idea waited behind the whole plan (3 rounds; before, it came next): the first old slot without one is
  planned again. A chance set to 0 takes what was planned with it out, a topic made meanwhile goes, and a slot is always filled up to three.
  "The one before it is in ..." was untrue after a round that made nothing. Switched off while ideas are fetched: the AI isn't asked any more.
- Planning can ask the AI for a topic, so the switch and the queue are looked at once more right before a video starts.
- Gone: `idle.count` (one video a round), the approvals row in Settings, `idle_count` / `idle_day` in `weekly_plan.json` (nobody read them).
- Checked by 2,400 pretend rounds: always three slots of three, no topic twice, styles in turn.

## 2027-01-01: Party chaos throws real things (Sherbet; checked by Pickles)
A count of 413 finished videos (the list is in the notebook, outside the repo) showed that 12 of 14 party videos threw "anything": the word stood in the kind's `story_tools` and the model copied
it. Nothing is called that, so the render showed nothing.
- The instructions now say `<who or what this line names>`, and `direct_story.name_thrown` puts a name in, in the writer's cleanup and in the director (so old and typed scripts too): the first thing
  of its line that the studio has. None = nothing flies.
- Something has to happen to it in those words (`HAPPENS`: flew, flung, tipped, everywhere...) or the words are only its name ("Candles!"). Without that rule "nobody brought a cake" threw one and
  "a broken pump" became a gravestone. What comes after into / at / in is where it lands, not what flies.
- Over all production scripts: 18 directions changed, all in party videos, 13 of them got a thing, 5 name nothing the studio has.

## 2027-01-01: big events get their turn (Sherbet; checked by Pickles)
The explosion, wave, meteor, quake and blackout of 2026-12-11 were in 2 of 413 finished videos: Story mode's rules offered only fire, a ghost, a guest or a thing to hold, and "no effects".
- `llm_writer.big_note` adds them to the "one big moment", without a bracket: she says it in plain words, the director films it. Not for calm kinds, grim titles or method videos; wave and meteor only
  where the place is outdoors.
- `direct_story.big_events` reads the whole script line (with 4-word beats "the power goes | out" was missed), takes one a video (the user, was 3), nothing from a question ("Is that the Great
  Flood?" had made the only wave ever), and no wave or meteor indoors or in a place not known yet.
- Old facts, wishes and habits don't count either (`LONG_AGO`, `ONLY_IF`, `AS_A_RULE`): "an asteroid killed the dinosaurs", "if the lights go out". The page tells the writer if the place is outdoors
  (`indoor` in `set_info`; without it meteors and waves were never offered). A shot without `set` is in the video's own place, not in the last one.
- Over all production scripts without AI: 2,052 of 2,068 stay as they were; two missed blackouts and a blast come, 13 false ones go (a meteor shower in a list, "awake during an earthquake?").
- Not tried: what the real model does with the note.

## 2027-01-01: clothes that fit (Velvet, checked by Truffle)
The user: clothes should sit snugly, in the characters' smooth anime style instead of low poly, and nothing may clip.
- `closet_sew.py`: a top is the body's own shape, smoothed and grown (`skin_form` + `drape` -> `body_form`, `outside` keeps cloth off the skin). Layers keep their order
  by themselves: `LAYERS` (each top 4.5 mm further out), `TUCKED` (waistbands let out over what is tucked in), `BELOW`, `PANELS` (waistcoats, aprons), `SKIRTS` (10 mm a skirt).
- What can't be seen is cut away or pushed in (`hidden`). Belts (`waistband`) measure only the near side; going round the body they stood 6 cm off behind an apron.
- A top over a skirt ends above the fold at her hips: longer, its hem slipped into the skirt when she sat.
- A seat holds the whole skirt up (`blender_springs`): the back used to hang through the cushion and out in front. `lap_room` measures the middle fold, no longer skirt corners as leg.
- Skits: nothing laid the skirt's front down, its hem stood up through the lap blanket. `skit_people.Person.skirt` turns it down with the thigh; not for the handmade video.
- Dressed models aren't thinned out any more (`--decimate 1`), hair and skin neither: smooth cloth needs its corners.
- The closet's lock: Windows can't delete a file another job is reading, so it was left behind and everybody waited for good. It tries for 5 s now.
- How clipping was found: pose sit / walk / dance / spin with gravity on, count faces that cross and can be seen from around, then look: most counts are buttons, belts and an arm at her side.

## 2027-01-01: calm sound effects (Sesame, for Chime)
25 videos had 224 effects: 123 sparkles and 46 synth meows, the meow over her own "nya" and 10 dB louder; the files were 16 dB apart. Now, in "She talks" videos:
- No trigger words for the meow: only `[meow]`, `[sfx: meow]` and her cat play it. One saved in an older script is dropped
  when its line says such a word and it isn't her cat's (`word_meow`); scripts from before 16 December 2026 have no `sfx_auto`, so theirs stay.
- One sparkle a video (`run_episode.one_sparkle`): pictures, sentence text and trigger words together. From the turn on, a picture or big word first; no turn = the last
  one. One the script or user chose is kept, then the studio adds none. `sfx.sparkle`: `all`, `big`, `off` mean once, once on a big word or picture, none.
- `sfx.level_gain`: each file to -9 LUFS at its loudest moment (first -16: the user missed sounds, the jump and the ta-da were 5 and 10 dB under her voice), -18 to +12 dB, never pushed over -1 dBFS true peak (so pop, thud and click stay as they were).
- `off_first_letters`, over the finished list: the studio's own sounds from 0.10 s before to 0.15 s after a line's start move to 0.15 s after it. Chosen or timed ones stay.
- One that would be moved onto another sound (0.35 s) goes instead. The comic sound words follow `episode_sounds`, so no word without its sound; `review.py` still reads `sfx_events`.
- Checked by Fennel on 200 finished videos, then on 146 after the fixes: no automatic meow, no second sparkle, no two effects within 0.35 s.

### Characters: who they are, and what they are to each other (2027-01-01)
The user wanted the couple box of the skits on the Characters page, for every possibility ("The studio is queer friendly so they can be in a polycule"), and pronouns, sexuality and more
for each character. `pipeline/persona.py`:
- **The sheet** (`sheet` in the profile): pronouns, gender, sexuality, age (18 or more), birthday, what they are, personality, likes, dislikes, habits, their days, their story. Own words, all optional;
  empty = nothing is said and nothing assumed. About stays as the user wrote it.
- **Relationships** belong to a pair and are kept once (`config/relationships.json`): own words and "They may kiss" as a choice of its own, any number for each character. Relatives never kiss; the first rule
  also stopped "married with kids", "co-parents" and "found family", so families one chose or made are taken out before the words of kinship are looked for.
- **The writers** (She talks, skits, so auto-make too) get it as plain sentences, pronouns first; facts, never the joke. Without a sheet every prompt is the same letter for letter. `resolve_character`
  drops the sheet, else old videos would render again. It stays out of the trace, posts and DMs.
- An old skit keeps the `couple` it was made with; a new one takes what the page says.
- Open: the studio's own prompts and texts say "she" in well over a hundred places.

## 2027-01-01: one shot in 3D, step 7a "Look and play" (Marshmallow)
The try-out used Blender's glTF export for the shapes and its own list of places for the movement. The real one writes the shapes itself too: a glTF file keeps four bones a point like ours, but
it needed the scene rebuilt first (materials, parents, names), and it silently drops people who stand still. Now a shot is `shot.json` + `shot.bin`, about 3.5 MB, and agrees within 0.05 px (try-out: 0.23).
- `shot_measure.py`: eleven kinds of shot, 3,200 to 5,900 points each at ten moments, against Blender's own. Look at pictures too: its "skeleton person" was a drawn guest at first (the studio
  casts one over a made-up person), so the numbers were right and proved nothing. It now stops when the box person isn't in the scene.
- What the numbers couldn't show either: fog worked out per corner turned the park's one big ground into sky (it's per pixel now), and a place's fill and rim lights, which fall on the characters alone in
  Blender, made a white pool on the floor (left out in the browser: three.js has no such lights).
- Nor this: an imported .glb brings a ball as the shape of its bones, in a collection a render leaves out. Hidden isn't only `hide_render`: `shot_read.drawn` asks the collections too.
- Every read-out checks itself in Blender at three moments; a thing over 2 px off is named in `wrong` and the page says the shot can't be shown exactly.
- Which scene: the render's own `scene.blend` when the key beside it (`video.key`) is this video's as it is now; videos from before have none and are built once. Else `run_episode --preview 3d` builds the shot's place in `build/<name>__3d`: no voice (timing guessed), no AI.
- `--preview` made a missing animation with AI when a shot's action had a name nobody knows: previews skip that now, as their description always said.
- Looking around, the 8 degree limit at the hem was not enough close by: beside her the lens stays 35 cm above it, less and less up to 2.4 m away.
- On a phone the menu grows while a job runs and covered the view's own buttons: that row is at the bottom there.
- After Waffle's check: the key knew the model file but not the profile, so a base model first answered "has clothes" and then corrected opened bare from the kept read-out. Profiles, actors, outfits with their version,
  settings, places and movements are in `video_key` now, and who is in a read-out (`people.json`, never served) is asked again at every request (`usable`). A preview uses a made movement that is there and says when one isn't.
- `blender_build.py` is untouched, and the new files aren't named `blender_*`: no old video is drawn again because of this.

## 2027-01-01: the first real sounds (Chime; checked by Fennel)
Ten sounds the user heard and kept: steps on wood, grass, stone and gravel (3 or 4 takes each), three meows, a cup, a book, a page. They are checked in at `assets/sfx/real/`
(made with earshot from CC0 recordings, its README there says how); production needs nothing installed.
- `sfx.builtin_file`: `real/<slot>.wav` plays before the synthesised one, the user's own file before both. Today only `meow` has such a slot; a script can name the others (`[sfx: page turn]`).
- By ear: earshot's steps, meows and small things are good; its door "sounds like a creature", its rustling clothes "like chainmail". It is a tool for single sounds, no part of the studio.
- Openverse without a key stopped after about a dozen searches with 20 results each (HTTP 429, for almost a day, for the whole PC).

## 2027-01-01: more moves by topic, tried and not built (Sherbet; checked by Pickles)
87 of 166 built-in moves were in no finished video: Story mode's writer knows 17, the director picks 35 from the moods' pools, and `GESTURE_CUES` (125 word cues) is off in Story mode. Two ways failed:
- Word cues in Story mode. By any word they misfire ("our brains" = a zombie, "a soft silver metal" = headbanging); only for what she does herself ("I push") they fit, but hit 27 of 2,113 scripts.
- A menu of 6 moves for the writer, those the title is about first. gemma3:12b used 7 in 8 test scripts, 5 of them on a line they didn't belong to ("zombie" on "That's... not water"), although told so.
  The moves wait for stories built by hand and for typed brackets.
What stayed:
- Wink and eyeroll are faces the writer may use (two eyerolls in the 8, both fitted).
- `blender_build.LEGS_UP`: a knee up or legs wide apart = no camera lower than while she sits. Before, `low` and `worm` (0.4 m) could film them, also when the move was typed.
The same 8 scripts tried the big events: of 4 titles that lead to one 1 got it (the meteor, rightly), of 4 others none.

## 2027-01-01: How it works shows its thing (Sherbet; checked by Pickles, three times)
7 of 16 finished ones had nothing on screen: the topics were login tokens, immigration, a text editor. An idea's words can't be trusted for it ("web security" found a cobweb, a graphics card an
envelope), so the kind has topics of its own, as the picky kinds have.
- `randomvid.KIND_TOPICS["how_it_works"]`: 56 things, each with a stock model (a test looks them all up). `autopick.fitting_kinds` gives an idea that kind only when the user wrote it, or starred it
  and the studio has its thing.
- `propgen.thing_of(title)` finds the thing in a title; `templates.for_writer` then tells the writer its exact name. `propgen.ready_model` wants the model's own name: a token is no Coin.
- `propgen.only_ready_shows` takes `[show: x]` without a model out of the AI's script, right after writing. One the user typed stays, and the render tries to make it as before.
- No `[show:]` left: `make_web.topic_picture` puts the title's picture there (`visuals.topic`).
- Known: a line may still point at what went ("this little cog"); a picture the user removed comes back when the script is directed again.

## 2027-01-01: one or two more home places a kind (Sherbet; checked by Pickles)
61 of 118 ready places had never been in a video. 11 kinds of `templates.HOMES` got one or two more (the user saw all of them and agreed; the decision of 2026-12-10 was 1 to 3).
- `direct_places.homes_used`: a kind goes round its own places, the one it hasn't had for longest comes next. Before, `recent_sets` counted the newest 30 videos of all kinds together and a tie went
  to the front of the list: the harbour, the campsite and even her room (Deep theory, POV) would hardly ever have come.
- Deep theory brings rain wherever it is outdoors: not on the moon or on the campsite's fire (`NO_RAIN`). No giant wave on the moon either (`NO_WAVE`).
- Pictures of every place with two people, from the front mark where videos start. A place's own particles (dust, sparkles, leaves, fireflies) are half as many now: all video long they flew across
  her face in the dungeon and the crystal cave. Asked-for ones and far stars stay as thick.

## 2027-01-01: real places, and no more hole every 20 seconds (Chime)
Every background loop faded out at its end and in at its start: 16-24 dB down for about half a second, every 20 s, in every video that is long enough ("What if dogs ran the world", 19.8 s).
- `sfx.seamless` (used by `run_episode`'s ambience): the faded ends are cut off and the last 2 s glide into the first 2, made once into `build/loops/`. Measured over 62 s: the built-in room
  19 dB -> 1 dB. Files in `assets/sfx/real` repeat as they are.
- `one_air`: two places after each other with the same background are one stretch; two different ones fade into each other (they fell silent for 0.8 s).
- Checked by Fennel: the kept files were 5 dB too quiet (measured in stereo, saved in mono), fixed; 44 of production's background files mended, no clicks. A limiter on the kept files
  put 1 ms of silence at their start, a click at every repeat: only plain gain on a loop.
- Nine real backgrounds the user heard and kept (earshot, from CC0 recordings, -26 LUFS, .ogg). `amb_room`, `amb_waves` and `amb_birds` replace the synthesised ones at once. Kitchen, café, crickets,
  trees, rain and under water wait: a ready place's `ambience` is part of `picture_key`, so a new one there would film old videos again.
- earshot's own "seamless" fridge clicked at its seam, and its forest and crickets fell almost silent between two birds: mended by hand. Measure the seam, don't believe the label.

## 2027-01-01: auto-make makes skits (Nougat; step 2 of `specs/2026-12-31-automake-design.md`)
- `idle.skits` (50) is the share. `skit_next` looks only at the last few gaps, never at how many there were: with the 40 old videos in `turns`, counting would have given a row of skits.
  A share that doesn't come out even gets one more She talks turn every so often (30 % = after 2, 2 and 3). 200 pretend rounds: 0, 10, 30, 50, 70 and 100 % came out exactly.
- Only the jokes written by hand, no ideas: what the local AI invented from an idea was weak in the test skits.
- Strict turns would have locked: with two characters, every fourth texting and every third touching, one of them would always text and the other always be touched. So nobody gets
  the same thing twice in a row, and texting comes a little less often (a fifth of the skits with two characters).
- `skit_writer.write(end=)`: 87 of the 89 jokes have no touch of their own. The joke's own wins, none after a cold last face; a reason says "should end with".
- The reasons count turns, not videos: a round can come out empty. They have no names, so the log can have them.
- No voice maker, or nobody who can play: She talks has all the turns, said once in the log.
- After Pretzel's check: skits that fail every time were tried for ever, each leaving a card. After two failed in a row She talks has the turns until
  one works or the studio restarts. All 97 handmade jokes run through: none is ever weak, so the texts promise no check any more.
- A weak story with `auto` goes to `skits/.trash` and the job ends well; the user's own weak ones are filmed as before.

## 2027-01-01: three faults in the first video auto-make made alone (Eclair)
- **A black wall, a hand over her eye** (face to face, the twist line, `[sit]`). The camera and the wall were right: the twist put the `stage` light on (almost no sun or ambient, one hard spot), made for the
  theatre. In her room that is a black wall, so face to face now turns to `sunset` like the other places (`method.TWIST_LIGHT`). The hand: from the lap the elbow is already bent, and a standing line's gesture on top
  brought it before her eye. `seated` makes gestures smaller (`SEAT_TALK` 0.4; not at the desk). Seen in two CPU stills of that frame, before and after.
- **"SELF" beside "self-improvement"**: `visuals._said` takes words apart at the hyphen. `visuals._whole` wants the whole word, for the cue, for the words shown and for a drawing's thing ("a heart" for
  "heart-shaped"). Numbers stay as they were ("46" in "a 46-year study").
- **Ties in auto-make**: in the newest 40 batch rounds 26 of 54 comparisons were "equally good", so the order decides about half. Kinds made equally often now go by `batch.playful`: the share of lines
  about herself, without opinions ("I bet", "my verdict"). Over 3,075 scripts in the job logs: desktop memes 0.52, mini stories 0.41, quick facts 0.15, top 5 0.09. In that first round the one taken had
  0.0, the other good one 0.17. The log line still says "its kind was made less lately" (`story_editor.best_of`).

## 2027-01-01: the sound of places for one-person skits (Chime, for Toffee; checked by Fennel)
`skit_sound.py` can leave the song out (`"song": null`) and play the recorded background of each place (`"places": [[name, start, end]]`, the names of `sfx.path_for`): from the first to the last
second, the same one carries on over a cut, others glide into each other in 0.4 s, 21 dB under a voice (`PLACE`), as loud as the user liked it in "She talks". A place without a recording gets
`amb_room`; a broken file never stops a video. Without `places` every sample is as before (compared on seven real skits). `skit.py` doesn't write the two fields yet.

## 2027-01-01: she stands in her room again (Sherbet; checked by Pickles)
An auto-made video in her room played outside the front wall: the backs of the furniture, no ceiling. `blender_build._obstacles` scaled a prop's height but not its radius, so a souvenir on her shelf
(a skyline of 15 m at 2.7 %) was a 15 m wide obstacle, and `_clear_of` pushed all eight marks 8 to 14 m away.
- The radius is scaled too, downwards only: the train on the platform is made bigger, and one circle round all its length would clear the platform.
- A point that was in an indoor room stays between its walls (`ROOM`), whatever pushes it. Somebody coming in from outside isn't moved.
- A walk round furniture takes the side where the room is, else straight on: detours had led behind the walls in 81 places. (Many of them still zigzag round big props: one circle a prop is coarse.)
- Recalculated over 1,547 marks of all places, production's too: 159 move, 11 had been outside a room. Her live room built in Blender without rendering: every mark right.

## 2027-01-01: building a video four times as fast, and words in the 3D view (Pixel)
The first look at the 3D view on a real video: shot 4 of 11 took 259 s to open and was then refused.
- Refused for nothing: Blender lists every text object as a copy of itself, and `shot_read` stops at copies. Texts are left out of that question; their shape is compared like any other. `shot_measure.py` has a case
  with words in the picture now. The real shot, both in sewn clothes: 11,739 points, at most 0.25 px off.
- Slow because of `keyframe_insert`: it works its whole curve out again at every key, about 190 a frame and person. `blender_keys` collects them and writes each curve once: 223 s -> 52 s for that video. Every render gains that.
- The same picture: all 7,078 curves of four shots, and the 286 of a guest with an imported skeleton, are the same to 0.00000003, old against new.

## 2027-01-01: a number that counts along (Ginger)
The user on an older video: "the counter doesn't count up with her counting". "One... two... three" had put a big 1 on screen that stayed; since the fix of 2026-12-25 new videos showed nothing there.
Now code sees somebody counting out loud (three numbers in a row, one apart, up or down, no years), picks the number without the AI (`visuals.aloud`), and `set_times` writes when each
one is said (`visual_on.at`), so `blender_visuals` changes it on the word, also over two shots. An older video gets it when it is rendered again. A changed line that no longer counts shows nothing.

## 2027-01-01: the Sound page (Dumpling, for Pixel; drawing A, picked by the user)
One page, Library -> Sound, instead of the tabs Music and Sounds on Assets; `#audio` still lands there.
- `sfx.KEPT`: the kept recordings that had no slot. They show up, can be picked in the editor and for sets, and `[sfx: step wood]` plays (always the first take until steps follow the picture).
  Groups: a background is a place, `GROUP_OF` names the exceptions, the rest are effects. One's own effects can be moved.
- `openverse.search` keeps every answer 60 days (longer while closed) and remembers a 429 for everybody, renders too. Listening goes through the studio, so the browser never talks to the other site.
- Replacing, going back and deleting share `sfx.to_trash` / `put_back`; before, a replaced sound's record (its source) was thrown away.
- "Used in N videos" counts what the episode files of finished videos name, and the background of their places. The cues and the thud a render adds by itself aren't in those files, skits bring their own.
- Waves: `sfx.wave_svg`, made once into `build/waves/` (all of them as the server starts), shown as a mask.
- Macaron's check: `WAVES` was the name of two things in `sfx.py`, so no wave was ever drawn (the demo and the test had set that name themselves: one test now goes the real way). `openverse._get` looks at
  who answers after every redirect, as `source.py` does. A file in use is waited for (`sfx.move`). The list of own sounds is locked while it changes. Any name works, in any language (`slot_name`).
- A new kept sound = one line in `sfx.KEPT` and its file(s) in `assets/sfx/real/`; a test looks that both are there.

## 2027-01-01: a skit with one character (Toffee's step 1a, built by Nectarine, checked by Caramel)
The user picked "one-person skit" for the new She talks videos. A story with one id in `characters` is a solo; its scenes are written by hand until step 2 brings a writer.
- `mend` used to invent the second person in four helpers; they get `cast` ("a" or "ab") now. Too few lines = weak with the number, never a filler; a line about `{b}` is dropped, only an address goes alone.
- No view three times in a row, except the front door or a walk. Alone in bed may be seen from `one_a`: the blanket problem was one of two people.
- Big things stood behind her and were covered: they stand on the free side, and shrink until they fit (giants 1.67 to 2.4 m). A sun or moon in the story is taken out of the sky (`stage.orb`).
- `told` keeps each kind's own last 30 stories, or solos would have pushed the two-person ones out of the writer's memory.
- Two characters: 9,000 random stories, and 271 scenes in Blender, identical before and after. Framing of 350 solo scenes: at most a third of a thing is covered.
- Learned from the first film, "The museum of tomorrow": "running shoes" is one shoe, a letter "nobody has opened" was an open sheet (`envelope` is the closed one), a mirror is a white area.

## 2027-01-01: floors, sofas and rugs in their own colour in the 3D view (Pixel)
Real frames laid beside the 3D view (the user's yes) showed a blue sofa beige, a brown floor pale and a rug gone: `blender_detail.material` is a grey pattern times the thing's colour, and `shot_read.look_of`
took the pattern and dropped the colour. It multiplies what stands between picture and light now; `shot_measure.py` (`--truth`) says "not exact" when a pattern isn't in its own colour. Places had been exact all along.

## 2027-01-01: Sound page, backgrounds made for a place (Dumpling, for Pixel)
45 of 59 rows under Places were sounds the AI had made for the user's sets, called by the first 40 characters of their prompt. They stand under "Made for your places" now, by the name of the place
(`assets_web.sounds`: `made_for`, `text`). Display only, no file changes. Known by: a background of one's own without a `group` (the page writes one, `make_set` doesn't), generated or from Openverse.

## 2027-01-01: steps take turns (Chime)
A sound with several takes (`step_wood_1`, `_2`...) always played its first one. `sfx.path_for(slot, turn)`: the takes go round in the order they play in the video, never by chance, so a video sounds
the same when it is rendered again. The user's own file still wins.
- Fifteen more sounds the user heard and kept (earshot, its recorded designs: `door/opening`, not the invented `door/open` that "sounds like a creature"): doors, clothes, a curtain, falls, a bag, picking
  up, sitting down, a drawer, a busy street. The far city and the spaceship replace the synthesised `amb_city` and `amb_space`, so places that exist get them without being filmed again.
- From Toffee's check: a place that comes back in a skit goes on where the recording would be by then (`skit_sound.backgrounds`; its first seconds came again at every visit). Single sharp ticks in trees,
  rain and under water (half a millisecond, up to 29 dB over what is around them) turned down by hand.

## 2027-01-01: no Edge any more (Pixel; the user: "Yes, fix it")
The user's Windows account was locked 7 times in a day and they had to reboot. 58 of the last 60 wrong passwords came from Edge, most at the moment of our checks: about 140 headless starts that day, each with a
new profile (the lock: 10 wrong ones in 10 minutes). Likely the cause, not proven.
- `pipeline/test_browser.mjs` starts HyperFrames' small chrome-headless-shell instead, with one fixed profile (`build/test_browser`), over a pipe: killed script = closed browser. `tests/test_browser_start.py` fails
  when any file starts Edge or a second browser.
- Tested one start at a time, reading Windows' count of wrong passwords before and after: 0 at six starts. The measured numbers are the same as with Edge (a real shot: at most 0.249 px, 0.38 mm).

## 2027-01-01: no bar at the top (Ginger)
The user on a mystery: "the graphics on the screen kinda suck", most of all "the bar at the top" (LAVENDER'S CASE FILE, CASE 4, chapter, 06 / 08, progress line). Shown today's bar, none, a small paper tab
and one short line on the same picture, they chose "A, no bar". Out with it: the case number (`next_no`, `output/case_files.json` stays on disk, unread), the chapters, their fields in the editor, and what
made room for the bar (title card, watermark, Big sentence text, status tag, headers). A mystery has the same text on screen as any video, letter for letter (`test_case_file.NoBar`).
Mystery rules, dark places, scare endings and a claim's two signs stay. An older video loses the bar when it is rendered again; quick while its pictures are still there, else in full.

## 2027-01-01: a solo sounds like its places (Toffee's step 1b, built by Nectarine, checked by Caramel)
`skit.py` writes `song` null and `places` for a solo (Chime's half is in `skit_sound.py`). `skit_air.BACKGROUNDS` has one word per place, plus the garden at night and rain; street and space have
the sounds the user picked from Chime's. An open front door keeps the hallway's sound. Rain is the recording, not the made-up `s_rain` of two-person skits, and goes on into the next scene there.

## 2027-01-01: the cake, its fire and the balloon (Sherbet; checked by Pickles)
What the first real Party chaos and How it works after the repairs showed. The user: "Repair them".
- **Size** (`blender_cast.thing_size`): small things are shown bigger, by their height alone; a flat cake came out 1.5 m wide. Now at most `FLAT_W` 0.9 m wide. Of 508 things in finished videos 30 change,
  all small or flat. Held, demo, explainer and scaled ones don't.
- **Tipping over** (`front_spot`): a thing that tips stands in front of her to the side from the start, not behind whoever is there. Big ones (over 0.6 m radius) stay where they were: no room in the picture.
- **Fire** (`blender_fire`): "the cake" finds the cast's "cake" (exact name, without the article, its last word unless that's a person). A toppled thing gets upright flames (`_lying`).
- **Rise**: new verb for things, `[+rocket rise]`, and by itself when a line says that a thing that flies (`FLYERS`) goes up: once a video, never out of her hand, no figures ("the price went up").
  Over all production scripts: 4 of 24 lines with such words would count, if a flyer stood there.
- Known: a fire that starts before the thing tips still turns with it.

**Skits: what a filled blank names is seen (2027-01-01).** The first auto-made skit said "Maybe it's the blankets!" and no blanket was there. In a hand-built joke a blank written
`{x|+hint}` puts what stands in it into that line's picture, when there is a model of it. The whole filling is asked for, never its words: the last one of "hot dogs" gave a live pug.
Only three are marked (the picnic, the glass, the old bread): most blanks name what is gone, wished for or in a close-up. The picnic's door stands open to the garden, and the basket is there.

## 2027-01-01: stories for one character, and why the AI writes none of their words (Toffee's step 2, judged by Cannoli and Brioche, checked by Caramel)
The user's "story bank yes": patterns by hand, the local AI fills the blanks. Measured first, gemma3:12b, text only, ten ideas:
- Free to name things, 49 of 144 fillings could be used: 80 named something without a model. Choosing from lists of what we have, nearly all could.
- It is no judge: every idea "fits", every own line is good. A riddle (guess the thing from the line) didn't agree with the judges either.
- Two judges who didn't know who wrote what read 27 stories: of 21 filled by the AI they would both film none, of 6 filled by hand all. Its lines describe ("warms the room consistently").
- So `skit_solo.py` has every word by hand (`WORDS`, 69 things, 76 rows) and the AI chooses the pattern and the things: ten ideas in 13 s, and it works without an AI.
- Judged again: both would film 5 of 10, none was refused. Limits they named: the idea is often not in the story, and a pattern wears out after two a month (half its lines stay the same).
  More patterns are needed, not more words. A pattern goes off with one word (`state`).

## 2027-01-01: what the first scary story without the bar showed (Ginger)
`test7_knocking_stairs`: the staircase popped up tiny on its own close-up. Every cutaway grows in over 0.3 s, on purpose; a mystery's object and a building's full-screen shot (`cut_close`) now stand there from the cut on.
The count "One... two... three" has no number in a scare's last shot: `method.scare_end` takes pictures out there, no room beside a face that near. Her "scared" face was drawn, but it is mostly eyebrows and her
fringe hides them: what reads is the mouth. Shown today's and three stronger ones, the user picked the gasp (eyes wide, mouth open and low), for every scared line of
a VRoid character: She talks, co-stars, her in the corner of gameplay videos (skits have their own faces). Looked at on the catgirl and the puppygirl. Wasabi: it was hardly seen, as her mouth shut
between the syllables and only 78 of 1,085 scared shots go on 0.4 s after the last word. Now a scared mouth stays parted while she talks and only shuts on m, b and p. Low and wide open at once her lower teeth came through the chin, so `talk_mouth` takes `Fcl_MTH_Down` back as she opens her mouth. Also: `llm` was half loaded when `llm_writer` came first, so some tests failed by how a run was split; `llm.__getattr__` looks the missing names up.

## 2027-01-01: no camera looks up a skirt (Sprinkle)
`low` and `worm` looked 14 to 23 degrees up at the hem of somebody standing (shortest skirts, base models; a pull-out was the worst: it starts nearest).
- The limit, 8 degrees, stands in `blender_hems.py` alone. `CAMS`: `low` 0.35 -> 0.75, `worm` 0.4 -> 0.7 (x camera scale), within it for anybody standing still.
- `blender_hems.lift` runs after the last camera: for every shot and everybody in its picture it looks at the real hem (every point of the sewn edge, from its own place), and raises the
  camera for the whole shot to one height. It goes down with somebody who falls. It also catches steps, puffs, push-ins, somebody lifted into the air, a guest who grew.
- Why the cloth and not the bones: sewn outfits' skirt bones don't say where the hem is (their ends get lost in the .vrm). Without a skirt: half way from hips to knee, where the shortest skirts end too.
- Tofu's check found what was left: somebody floats and another one is in the shot (17 degrees in a plain script with balloons, up to 35 by hand), because a camera never went above what it
  looks at. Now it does, and a two-shot then looks between them, from further back when they don't fit: the one in the air was often cut off before. Somebody who floats so far over the
  picture that not even their feet are in it doesn't count, except in two-shots. Single frames at 8.1 to 8.8 came from the 0.2 m rule of thumb: each point of the edge
  counts from its own place now, and the 0.2 m are left for people without a skirt.
- Who was in the picture stays in it: when a camera on one of them had to go so high that the face of the one in the air was lost, it becomes a shot of both.
- The edge against the cloth as Blender bends it (standing, walking, marching, a kick, a spin, a dance; both bases; the shortest skirt, a long one, one made longer behind for the test): 0.0 cm
  off. The first version, the lowest point in each of 24 ways, was up to 4 cm too low. `blender_hems.Edge` can be used by anybody (`byhand`).
- Time: the hem is worked out from the bones, the meshes stay out of it. 62 s of video with two people: 23.1 -> 6.5 s (busy PC, one after the other). Three looks a shot first, then only frames in which it could be too low.
- Cameras within the limit keep their exact place. `tests/test_hems.py` runs `lift` on pretend things: emptied, it fails.
- Nothing was rendered. Not built: a guest with an imported skeleton (that pack is only in production).

## 2027-01-01: the spotlight stays on the empty stage (Sprinkle)
Pancake saw it: on a walk-off the light slid after her. Measured here at 30 fps: up to 3.2 m off her as she walked off, 2.7 m off the stage at the end of the empty shot; now 0.1 and 0.0.
- Blender 5.3 ignores `keyframe_new_interpolation_type` when a script runs it: every key eases. `blender_void` keyed the switches only. `stage_keys` has the frame before each one too.
- Everything else that is keyed was looked at: every curve of three built videos (void, a room and a park with all mood lights, held and growing things, hat, puff, fire, wave, blast)
  for a value that changes between two keys further apart than a frame. Left over: the flood and the blast's light, which should, and flames and specks that turn while they're hidden. The Void's `energy` was right.
  Skit files set no keys at all. Pictures on cue and explainers key both sides (read, not built with a moving one).
- `blender_keys.flush` holds what is made to hold already; its self-check has two such curves now.

## 2027-01-01: skits: what you see is what you hear (Chime)
The sounds of real things in skits, for one and for two, are recordings the user kept (`skit_story.RECORDED`), no longer made in code: steps on the floor of the place, the front door, clothes in a hug,
rain, wind in the snow.
- `passages`: two to four quick steps round a cut to another place, in the pause between two lines, on the floor that is seen at that moment. Away from every
  other sound, none for two who text, who walk in the picture, lie or sit in a box, or when the light says that time has passed.
- `story_cues`: rain and snow are heard as long as they fall (`skit_scene.stays`); before, the sound ended with the first scene.
- `skit_sound.recorded`: the loudest moment lies on the cue, at most 0.25 s is heard before it (a door falls shut 1 s after its recording begins). Takes go round. A missing one = a sound less.
- A waving hand, a pointing finger, a turned head: no sound while somebody speaks (they always began on a line's first word).
- Measured on the first auto-made skit: no step under a word, steps between -5 dB and far above the song, rain and wind 2 to 5 dB under it (the old wind: 17), voices 11 to 17 dB over the rest.

## 2027-01-01: "hoping" is no hop (Chime)
"I even tried ignoring it, hoping it would stop" played the 8-bit jump in the first knocking mystery: trigger words took any ending (`sfx.word_rx`). A short word doubles its last letter now
("hopping", "popped", "tapped"); "hoping", "taped" mean something else.

## 2027-01-01: real knocks in scary stories (Chime, from Ginger's knocking story)
`run_episode.knocks`: in a mystery that is about knocking, a recorded knock (`knock`, four takes, the user: "Yes, real knocks") after each number when she counts "One... two... three...", else once after
the last line that says it. Always in a pause, never over a sound that was chosen. `[sfx: knock]` works everywhere.

## 2027-01-01: clothes for auto-made skits, and the slider works at once (Nougat; step 3 of the auto-make design)
- `outfit_pick.for_story`: what the story clearly calls for (`propose`), else the outfit with the word "everyday" not worn for longest (Velvet's rule: more of them = only the word in the
  catalogue). `skit.outfits_for` writes them into the story before anything slow; one that can't be worn isn't claimed. Only stories with `auto`.
- A skit's weather is an event of single scenes: a story that is rained on twice in twelve scenes was no rain story by the share of shots, so two scenes are enough there and one never is.
- `build/skit_people` was named by size and second: two outfits sewn together could have shared a file. The path of the .vrm is in the name now.
- `skit.fetch` asks `closet.bare` once more about the very file that is drawn.
- After Pretzel's check: an outfit that can't be sewn was picked 18 times in 20 skits, as it never counted as worn (`unworn` in the story). "You were asleep!"
  in the kitchen gave pyjamas: sleep and work clothes need half of the scenes in their place now, cosy ones are never called for. What fits equally well takes turns.
- After Wasabi's: the title counts like a line (a Christmas story whose lines said it once got everyday clothes), and sport and school need their place too
  ("a film marathon" on the couch gave sports clothes).
- The plan keeps the share it was made with; another one = the turns are worked out again and only slots they still have stay.

**2027-01-01, Sherbet: the burning thing is seen at "Oh no!"** The second real Party chaos video filmed her face at "Oh no!", the burning cake came
2.5 s later; the user: "Show the fire". Tried first: her and the cake in one picture (everybody a speck, thrown away). Now the beat a cast THING catches
fire in gets `see_fire` (`direct_story.fire_pass`) and `blender_fire.close_up` films it near, from above, round whoever stands there; the next beat is
on her. Not for the hook, a chosen camera, a beat over 6 words, a fall or blast, the set's own furniture; no clear view = the wide shot. Picking
another camera in the editor drops it. Cover and picture check skip the shot.

## 2027-01-01: skirts in skits: no camera looks up (Toffee's Nectarine; found by Tofu for Pixel; checked by Caramel)
- **The rule, in the user's words**: "it's really just the upskirt angles that were a bit of a problem", "it's okay to show skin!". Only a camera that looks UP under a skirt and sees shorts, underwear or a
  bare bottom is a fault. What shows from the front or from above is none.
- No camera of a skit looks up: every gag, touch, view and pose, one person and two (`tests/test_skit_skirts.py`, about a minute; `test_skit_scene.py` asks the same for every act and event).
- **Tried and put back: the cameras of `laser` and `pounce`** (changed in ce98a952, before the user had said that). They look level or down, and some shorts can show from the front while she is on her heels.
  The change cost more than it gave: a's face, low already, went further down towards the caption, the beam b jumps over was below the picture, her body on the floor was gone.
- Stays: the couch blanket follows the hips when a touch moves them (`skit_scene.Actor.play`), it used to stay behind. Seated hands were aimed too low: they meet now (`skit_touch.py`).
- Walks: in the old clothes shorts showed in mid-step, from the side (up to 65 px at 1080x1920). With Velvet's version 4 none were counted in 24 solo walks in the tennis outfit (1,320 pictures at 216x384).
- To know: a ray or a pixel count is only worth something with a check that the head is in the picture too. A camera above the ceiling had "0 pixels".

## 2027-01-01: a plush shark, a real pudding, more of the story videos' models (Matcha)
"Look! BLAHAJ is in the pudding!": nobody saw a shark (no model had that name), and the pudding looked like a bell.
- `stock_story2.py`: 39 stock props (1,112 in all), the plush shark first. A bare "shark" stays the real one. `bl haj` is among its words: what a file name leaves of it.
- `propwords.words` takes accents off ("Blåhaj", "crème"). `imported.match`: what the stock knows as a toy is never an imported animal ("toy shark" was the 1.2 m Shark).
- `stock_def`: a prop whose own name says "toy", "little" or "giant" keeps its size. The list of its words was never read right: "toy dinosaur" was 9 cm, "giant mushroom" 2.2 m. Some 55 names change.
- The pudding is ribbed and wide, caramel runs down it. In normal videos the user's own imported pudding still comes first; skits skip that pack.

## A knocking story from start to end: what had to be set by hand (Ginger, 2027-01-02)
The last check of part 1: one story with the gasp, real knocks, an object full screen and no bar. It worked, with four things set by hand in the episode. Three are fixed:
- Her count ("One... two... three...") lost its number when its line was the twist: `method.apply` and the Create page (`create.js`) drop pictures on other jobs; one with `aloud` stays.
- "boing" on a surprised line of a scare: in a mystery `method.finish` takes the moves' own "boing" and "tada" off; a word's own ("a ball bounces") and `[sfx:]` stay.
- `run_episode.knocks` only knew a count at the start of a line. In the middle it counts when that line says knock ("one... two... three knocks", not "three steps"); a number without a pause behind it gets its knock after the line.
Open: furniture that stands in the room already never gets the object's close-up by itself (the director keeps the set's own things out of the cast).
Then, from Wasabi's look at it: a later line that says a knock ("And now? Another knock.") gets its own, also after a count; `method.near_scares`: a line she is scared on is
filmed `dramatic` (after a close view `waist`) instead of from far, so the gasp is seen and no hand is before it. Not the first shot, not a camera the script asked for.
The same with nothing set by hand ("Three knocks from the empty attic"): she counted only 0.64 s apart, so no knock fitted. `run_episode.room_to_knock` puts silence into her
own pauses after each number (0.95 s from one to the next) in the video's copy of the take, never in `tts_cache`; no pause written ("three knocks") or no
silence there = nothing is added. "Three knocks, right behind me" as the last words of the video: three are heard.
Open: her spirit "board" became an imported cutting board; a horror idea is made a fake-out in 11 of 30 tries (`pick_shape` kept that on purpose), then it is no mystery. The user, 2027-01-02: "Yes, always scary": such an idea is a story now, the AI isn't asked.
A test through the API must not send `staging` the first time: that means "directed before", and no pictures or numbers are chosen.
The next try was a story, but staged on the theatre stage (a number and things score high there), which is no mystery either: `method.stage` now picks a scary
idea's staging from `case_file.STORY_STAGINGS` only. Seen in passing: a writer's "loser_l" stayed in the spoken words.


## 2027-01-01: nothing under a skirt is seen, from any camera (Sprinkle)
Tofu shot rays from the lens: in a jump `low` showed the shorts, though the hem was within 8 degrees. The angle says nothing about somebody who leans, kicks, crouches or sits.
- The rule in `blender_hems`: a straight look may not go in under the edge and reach something further up than the edge (`opening`, `below`, `enters`: plain sums, tested without Blender). Shorts never
  count as "a leg that shows because the skirt swings". 1.2 cm past the edge is allowed (`PAST`): that much is the leg one sees below it anyway.
- `look_under` is the one shared check (any scene, any camera, any armatures; `byhand` and the skits take it from here). `lift` asks it before it moves a camera.
- `Under` knows what a skirt covers from the model itself (not from names), `Now.seen` asks with rays against the body worked out from the bones.
- `_hide` comes after the 8 degrees: the smallest change of the camera's whole way that shows nothing: higher, turned round her, further or nearer, at last without its move. Nobody leaves the picture.
  When there is no such place it takes the one with the least, and the log says STILL.
- Short skirts sitting down are open to the front at every height: those shots are filmed from the side now.
- Only cameras that are below an edge somewhere, or people who lean, are looked at with rays.
- `python pipeline/blender_hems.py` in Blender is the self-check: a pretend figure jumps, kicks, crouches and floats, Blender's own rays count before and after.

## 2027-01-01: a skirt lies on her lap, and cameras keep the face (Cupcake)
Seated, the front of a skirt stood 2 to 4 cm above her thighs, so from in front something white showed at every height, and the cameras of the part above answered by filming from the side, from
behind, or behind the sofa's arm (her face up to 141 degrees away). The cause goes first now, the cameras last and gently.
- **Why it stood open** (Velvet): `lap_room` is right for a panel that turns as a whole, but a hem hangs only about 70 % on its own bone, and the lower bone of each panel wasn't used at all.
- `blender_springs`: once a thigh is more than 37 degrees from straight down (`LAP`; no step goes that far), the front panels get up to 10 cm longer towards her knees (`FORWARD`, a bone's scale: nothing at the
  fold, all at the hem) and the lower bones go down until the hem is 12 mm off her legs (`lap_drop`, measured once in the T-pose). `lap_room` is as it was, the skits use it. Standing, walking, jogging, spinning, dancing: every point where it was (0.0 mm).
- The lower skirt bones come *connected* out of a .vrm: Blender then ignores their location without a word. `loosen` unties them.
- Tried and dropped: turning the lower bones (too little weight on a short skirt, and it gets shorter), rolling the panels down between her legs (more clipping than it hid), moving the whole panel
  forward (an apron and the skirt under it cut through each other; the scale doesn't), 2 mm instead of 12 (stockings came through).
- **What counts** (`looks_up`), settled by the user the same day: "it's really just the upskirt angles that were a bit of a problem", "it's okay to show skin!". Only a lens that is lower than the skirt's edge at the place it looks in through,
  and sees shorts, underwear or a bare bottom. Skin, legs, swimsuits, and shorts seen from above, in front or beside her are fine. (Three stricter rules were built and taken out within hours: don't build them again.)
- `_hide`: higher, at most 29 degrees aside, nearer or a little further. Who is filmed keeps their whole head in the picture, their face within 35 degrees of the lens (or 15 more than before) and nothing new in front
  of them, asked with rays. No such place: the one with the least of those that keep the faces, or it stays, and the log says STILL.
- Time: a lens asks first for the place that was seen last, and the slow questions come last. The same video on the same busy PC: 173 -> 11 s.
- `python pipeline/blender_springs.py` in Blender is a self-check now (stands, sits, stands again).

## 2027-01-01: moving people and things by hand, step 7b (Custard)
Way A of the design: Blender builds the shot without the changes, the page puts them on top, Blender does the same sum for the video. `shot_measure.py --by-hand`: fourteen kinds of shot, at most 0.04 px apart.
- **Walking** is worked out, not recorded: feet are put on the floor step by step (`byhand.person`), knees follow, the body sinks as far as the legs need, the arms swing unless the right hand holds something. The one they
  stand on doesn't slide. It needs legs that stand: seated, in the air or walking already = no walk, and the page says so. No time for the steps = they stand there from the start.
- **Delta transforms** (`delta_location`...) hold the changes in Blender, so the studio's own keys stay as they are and a shot next to it isn't touched. Only the legs and arms of a walk and the camera are keyed over.
- **The camera**: read first, then pinned. Its constraint stays, switched off and aimed at where it looked before: `blender_rooms.hide` goes by it, and hiding by the new place hid two things the page still showed.
  Somebody moved so near a low camera that it would look up a skirt lifts the camera, by the same sum on both sides.
- **Whole-video furniture** is one entry in the video's `hand.places`, by place. The scene tells the page where everybody is in the other shots too (`scene["hand"]`), so it can say "In shot 3 Tom is in the way".
- **No old video is drawn again**: the lines in `blender_build.py` stand between marks that the key leaves out. Checked against the code of the commit before: the rest is the same byte for byte.
- **A render with changes in it** can't be the view's scene: it's built once more from its own `resolved.json` without them, so its times are the video's, not a guess.
- Measuring: a case where nothing had moved also gave 0.000 px (the lamp had gone out of the picture). The table has a column for how far Blender itself moved things, and under 5 cm the case fails.
- A character's description, pronouns or voice no longer open a scene anew (`shot_export.PICTURED`).
- After Waffle's check of 7a: `video.key` was made after the voices, so a place or Settings changed meanwhile got the old scene. It's made before too now, and a difference leaves no key.
- After Pancake's check:
  - `raised` allowed centimetres, and nearer that is a steeper look (10 degrees became 14). Now it counts the angle, for each person in each frame: 8 degrees, or what the studio's own camera had there if that was more.
    `shot_measure.py --by-hand` asks Blender itself at every frame and fails above it.
  - A new title mirrors a ready place, and every change pointed the wrong way. With the first change the place is pinned as it stands (`set_variants`, by place), and let go with the last one. The pin is left out of the scene's key.
  - Her cat and what flies come into the cast only at the render: a save took their change out. They stay now (`byhand.known`), and what a cutaway brings on isn't offered at all.
  - Changes leaked into the shots between: `keyframe_insert` doesn't ask the preference for held keys, all came out BEZIER, and Blender glided from shot to shot. `byhand._write` says it on every key.
    Nobody saw it because only the changed shot was measured: `shot_measure.py --others` compares all the others with the same video without changes.
  - "In the next shot too" counted whole-video furniture twice; a save that took something out also took what was moved meanwhile.
- Not in the page: smoke, sparkles and pictures on cue stay where they were (they go along in the video), and hair and skirts don't swing from a walk made by hand.

## 2027-01-01: the camera by hand, step 7c (Bonbon)
`hand.camera` = where it starts and ends; `byhand.way` works out every frame, in Blender and in the page alike. `shot_measure.py --camera`: sixteen kinds of shot, at most 0.001 px apart; `--by-hand` 0.003 px, and `--others` 0.000 cm in every shot nobody changed.
- **The way** goes round what the camera looks at when both ends look at about the same spot (a straight line from her front to her side passed her at 1.7 m instead of 2.4), straight when they don't.
- **Limits at every frame**, asked in Blender after the build: walls, floor, hem, seated, in the air. First out of bodies and walls, then up, the hem last. How high it has to be is one height for the whole
  shot, or one for each end of its way. A room is the inside of its four walls (the old box counted the walls' thickness: 10 cm off instead of 30); a game map's walls are its triangles, and the side they show is the inside.
- **The hem is the cloth now**: the skirt's bones end 5 to 10 cm below the real hem, so 8 degrees were really 10 and more. One sewn point for each of 12 ways round her, the highest counts. Somebody without a VRoid skeleton counts too.
- **Ceiling lamps and the things along the other walls** go by where this camera stands (`ceiling`, `blender_rooms.hide`), in the page too: the read-out has them even when the studio's camera hides them. Measuring also
  compares what is seen at all: a thing only one of the two shows is a fault now.
- **Follow** stores the places relative to who it follows, so it survives a cut and her being moved.
- **Looking around** has the shot's own lens now, so the bright middle is the picture. In a full room every drag grabbed an armchair: a drag turns the view, a tap picks.
- A wrong measure: two points that lie in one place at first but hang on different bones were mixed up (18 px). All of them are followed until they part.
- Picking another camera for the clip takes the one by hand off. The check's second try leaves it alone and says so.

### After Pancake's and Tofu's checks
- **Calm**: the lift went by the frame, and "feet off the floor" switched 2.2 m on and off: 0.76 m between two pictures with every hop, a still camera pumped by 46 cm. `lifts`: one height for the shot; on a way from one place to
  another one for each end, evenly between. Somebody off the ground near it: their jump height for the whole shot (rays from the lens saw shorts in a jump although
  the edge was under 8 degrees; at 2.0 to 2.2 m there are none, lower or higher there are). A cut shot keeps the height of the whole (`up`). Left: a fall filmed from her feet end, 18 x 18 px in three pictures, at any height; the seat height stays: a seated skirt is open to the front, so its edge says too little.
- **The edge itself**: hips plus 0.2 m let 8.9 degrees through (10.7 in a fall), because the cloth stands out further. Limit and edge come from `blender_hems.py` now, one truth for every camera (`byhand.Hem` parts each point
  by the two joints that pull it, so a step moves it exactly). "Or the studio's own if steeper" is gone: over 8,000 looks at somebody by the studio's own cameras, none above 8 degrees.
- **Through somebody** it had to jump round them (0.35 m in one picture): the page doesn't take that way and says who is in between, also when somebody is moved into it.
- **Undo on a phone**: the message "Undone" lay over the button, so every second tap was lost: messages let taps through. The popup of a shot made no undo point; now every field does (`fields` in `vtimeline.js`), typed words as one.
- **Who it follows isn't in the shot**: page, timeline and check say that the studio's own camera films it. A camera nobody can read is removed with a word. Follow off in a cut shot keeps the shot's own ends.

## 2027-01-01: cameras and people moved by hand keep the same rule (Cupcake)
Bonbon had measured what the angle to a hem misses: a spin with a low camera 1 m away showed 67 x 67 px of shorts for three pictures, a fall from the feet end 16 x 16.
- **Who moves which camera**: `blender_hems.lift` sees to the studio's cameras before anything is moved, and that is the scene the 3D view opens and counts from. `byhand.build` then moves people and cameras, and for the
  shots changed by hand `byhand.higher` has the last word, over everybody where they are now. It leaves all other shots alone.
- `higher` goes up, the same height for the whole shot, and only when no height helps a little aside too; it keeps looking at the same point: how near the camera is and whom it follows stay. Rays as in `blender_hems`, so the rule stands in one place.
- **The page can't shoot these rays.** What Blender found goes into `timing.json` (`hand_up`: how much, and for exactly which changes), from there into the read-out (`found`). The view stands that much higher and says so, as long as
  the changes are still the same; after another change it doesn't know until the video is made again, and "Good to know" says that.
- Found on the way: with a drawn guest in the picture a camera looking for a better place stopped the whole build (`clear` asked everybody for a skeleton). `hand_up` and `camera_lost` get through a video of several places now.

## 2027-01-01: the last single pictures (Cupcake; found by Tofu)
Her rays over other moves and places: `duck_down` at `low` 50 x 50 px, lying on the bed 21, `trip` 12. Causes first again:
- **Ducking**: both thighs come up 42 degrees within a picture or two, the cloth followed a tenth of a second later. With both lifted the front lies down from 27 degrees on (`DUCKS`; no step lifts both), and a thigh that comes up takes
  the cloth on it along at once. Cloth on a leg doesn't swing, in a fall hardly (`trips`). Idle, walk, jog, spin, dance: still 0.0 mm.
- **Lying on furniture**: after the cut she turned over and round on the bed for a third of a second, feet to the lens. She lies there from the first picture now (`a_lie_down`, `Smoother`), and the `low` camera stays low.
- Rays were stopped by the back of a one-sided wall the picture doesn't show (`in_the_way`). When nothing near is free of it there is a second try further round (`FURTHER`).
- A camera that moves keeps the face at 80 % of its size (`SMALLER`), every head that was whole stays whole, and the thing the shot is about (`FOCUS`) stays in the picture.
- Swimwear under a frill or a wrap is made to be seen: cloth named Tops, Bottoms or Bow never counts as shorts (`OUTSIDE`), any other name does. Of 104 dressed models with a skirt 98 have a mesh named Shorts, the other six wear
  swimwear or trousers. The edge of a frill is a hem like any other: 8 degrees.
- Time: a camera that is never lower than an edge costs nothing now. Skeletons are read once a picture (`pose`).
`case_file.scary` says which ideas those are. Two more ways to a joke closed: `weekly.pick` leaves them to a method video (an old kind took 26 of 60), and "Write a new one" on a
video opened again sends its `case`. Still their own kind: an idea the user starred or wrote, a counted title, a co-star.
The sparkle (its sound and the coloured squares round a picture or number) is out of scary stories too, the user's yes; `[sfx: sparkle]` stays. The pop stays.


## 2027-01-02: the 3D view on a phone stands right under the bar (Pixel)
The phone's bar has two rows since 2027-01-01, the 3D view still counted on 145 px: its first 14 px lay under it.
- `boot.js` measures the bar (`--bar`, a ResizeObserver) and `style.css` goes by that. A job's notice makes the bar grow while the view is open: the browser then scrolled along and put the picture under it again, so scroll anchoring is off
  for the page while a shot is open in 3D (on the box alone it wasn't enough: the browser takes the text below it as its anchor).
- "Plants is in the way" became "In the way: Plants" for things; people stay "Lavender is in the way".

## 2027-01-02: four small things from the last look at part 1 (Mocha; found by Sherbet)
- **Stars in post texts**: "What's *your* biggest..." was posted with its stars, on Instagram, Facebook and TikTok. `postiz.plain` takes them off the title and what the AI wrote; Discord keeps its own (bold there), and so does the user's own first comment.
- **The status dot** opened its popup only when every check had answered (up to 8 s). It opens at once with what was known last and fills in the rest.
- **Names**: `/api/meta` has `names`, `charName` in `core.js` shows them where the editor and the Script panel said "Catgirl". Two with the same name also show their id.
- **Ideas**: `BLOCK` knew "murder", not "murders", and no mayor or governor.

## 2027-01-02: words on the screen take their no along (Mocha; found by Sherbet and Wasabi)
She said "Can't learn it", the screen "LEARN IT": `visuals.clean` only asked whether the words are in the line. `_with_its_no` looks for a no before them in the same part of the sentence: it comes along
("CAN'T LEARN IT"), and when that is more than three words nothing is shown. Words with a red X over them stay, and so does what the user types.
