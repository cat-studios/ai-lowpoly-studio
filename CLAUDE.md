# Low Poly Studio - notes for AI assistants

Automated pipeline + local web app: a short script becomes a vertical (1080×1920) Reel in an N64 / VHS low-poly style,
starring the user's VRoid **catgirl** (just the active profile; other main characters can be co-stars). README.md = the
user's guide, `EGM.md` + `pipeline/EGM.md` + `web/EGM.md` + `web/js/EGM.md` = what each module promises, this file = the
developer map: what is true **today**, by topic.

**How to keep this file**
- It is loaded into every session and sub agent: keep it **under 50,000 characters**.
- New work = change the topic's bullets here (a few lines, replace what's no longer true) and write the long story as a dated
  section at the end of `docs/claude-history.md`. Keep README.md up to date too.
- `docs/claude-history.md` = all dated notes: the why, the numbers, what was tried and dropped. Not
  loaded by itself: search it before redoing something. "History: X" = its section X.
  Where it disagrees with this file or the code, those win.

## Rules: working with this user

**Development and production**
- This repo (`C:\Users\kat5\git\ai-lowpoly-studio-dev`, GitHub) is the development copy: ALL code changes, straight on `main`.
- Production = `C:\Users\kat5\ai-lowpoly-studio`, a clean clone, port **8765** with `--lan`, holding their characters, voices,
  sets, videos, settings. **Never edit, pull, restart or `git clean` there.** Route: push to `main` -> ask the user to update
  (Settings -> Maintenance -> Update the app, or `git pull` + restart) -> test there on :8765.
- Only the user presses Update / Restart. Never start anything on :8765 from dev.
- All personal data is gitignored so a pull never touches it: a new data folder goes into `.gitignore`.
- Test scenes and videos run in production after their pull (dev has no voice-venv and not their assets). Dev: code, unit tests,
  build checks (`_no_render`), storyboards, browser checks.

**Asking first**
- **No test renders or long encodes unless they ask.** They check videos themselves. Say plainly what was not run or tested. When
  they ask: look at the frames / `output/*_shots.png`, measure the audio, check the page also at phone size.
- New ideas / reference videos: propose and wait for a yes before coding. Unsure = ask, never guess.
- Stopping processes, restarting the live app, deleting anything: only with an explicit go-ahead.
- **Never hard-delete their things**: `.trash/` folders, `sets/.hidden.json` for code-built sets, timestamped backups for
  replaced models / voices. Never delete the active character. (Settings -> Free up disk space is their own button.)
- **Never post, schedule or send anything live.** Postiz = drafts only; TikTok = inbox drafts only, never part of Post everywhere.
- Never change the user's settings behind their back: files on disk are theirs (they use the app, often on the phone, while you
  work). Never install Ollama models or use extra ones on the brother's server without a yes; never pull or load models there.
- Nothing about the user goes into requests to outside services (generic User-Agent).

**Content**
- Original content only: their character, our sets, generated / royalty-free audio. No copyrighted characters (games / anime /
  films / famous people are fine as a TOPIC, never shown or modelled; private people, gossip, crime, politics, tragedies stay out). From reference Reels take techniques only.
- New outside assets must be **CC0 / public domain**; nothing that needs credit (no CC-BY, no mocap libraries needing credit).
  Already in and staying, each with its licence file beside it: the pixel explosion (MIT), the three web fonts (OFL), the line
  icons (ISC). No more like them without asking.
- Adult audience by default, no switch: swearing, drinks, smoking, dark humour, innuendo and crude memes OK; **nothing explicit,
  no nudes / porn / fetish, no slurs, no hate slogans, nothing aimed at a group of people, no guessing origin or nationality from looks**. All characters are adults. No camera
  up her skirt (seated, jumping, low shots have limits for this: keep them).
- No fake facts on purpose; made-up kinds are clearly jokes.

**Decisions they made (keep)**
- The N64 / VHS look never changes because of a template or feature (looks are presets the user picks).
- Voices dry: **never reverb / echo on voices**. Voice -14 LUFS, music 5 %. No music in the video by default: ambience. TikTok /
  YouTube music they add themselves; an Instagram Reel gets a song from their own list when it's posted (`igaudio`,
  `instagram.music_auto`).
- Transitions and wipes are silent. Intro / outro breathing room with fades.
- No procedural tail on the catgirl. Every new video = a new episode (editing keeps the file).
- The corner tag ("BOSS: ME") stays off. Captions: white sentence-case phrases (since 2026-12-11), no commas or dashes.
- Better nothing on screen than something wrong; a thing only appears when its line names it. She never holds large objects.
- Story mode on by default (too many checks and extras had made videos worse). Prefer local AI over cloud; no reliance on either.
- Cameras calm: one camera a line, at most one re-framing in it.
- Imported models first; prebuilt places, props and animations before generated ones. Categories are sorted by hand, no AI.
- Your own "models" (actors) only for their role; everyone else is a generic man / woman with random looks and an own voice.
- Her cat only in her room. Her name comes from the Characters page's Name box.
- Instagram keyword ("comment WORD") in ~30 % of auto-made videos (when `instagram.cta_auto` is on; only Instagram answers it), and a copy without it for the
  other platforms. Trial reel: ticked by default in the 📸 Instagram box, **unticked** by default in 📤 Post everywhere.
- Post to Instagram / Facebook / YouTube / TikTok from the studio, Postiz stays for other networks. Interrupted jobs: ask first.
- Create page = the editor. No Series, no Random / Batch buttons, no Custom Video popup: don't bring them back. Popups for choices,
  logs only in the job panel and the 🔎 Logs page. Emoji become line icons. Dark only.
- Auto-make is a plain on / off switch, no daily limit, pauses on low disk.
- Keep the manual way next to every AI helper; AI helpers degrade gracefully when Ollama / ComfyUI are off (only ComfyUI
  "required" mode fails loudly).
- Commands as PowerShell. Use sub agents, a second one checks.

Reference videos (the style target): fast cuts, short captions, title card, eye close-ups, one street with changing daylight.
Next big plan: `docs/superpowers/specs/2026-12-15-one-method-design.md` (the script decides the style; part 1 is built).

## Run it

```powershell
python web/server.py --lan          # dev preview: .claude/launch.json studio-dev :8766, studio-check :8767
python pipeline/run_episode.py episodes/<id>.json [--fresh-voice] [--no-render] [--no-tts] [--full-render]
python pipeline/run_episode.py episodes/<id>.json --preview storyboard|rough|blender [--shot N]   # output/previews/
python pipeline/make_set.py [--idea "haunted bakery"] [--where inside|outside] [--style base] [--comfy auto] [--replace <id>]
python pipeline/ready_sets.py build|recipes|list ; python pipeline/stock_props.py previews|art|match|list
python pipeline/clipcheck.py idle <anim>          # do her hands go through her body?
python pipeline/feature_tests.py list             # one test video per feature, run in PRODUCTION
python pipeline/music_gen.py --style "lofi chill" --seconds 60
python pipeline/sfx.py                            # remakes the built-in sounds
python -m unittest discover tests                 # before every push
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python pipeline/prepare_character.py -- assets/characters/<x>.vrm --out assets/characters/<id>.blend
```
- **Restart the server after editing any `.py`** (it imports pipeline modules once; script writing runs inside it. Job processes
  get new code at once). Web files are re-read: reload with `?v=N`. A 404 on a new route = not restarted.
- Blender code without rendering: an episode copy in the scratchpad with `"_no_render": true` builds every scene, writes
  `timing.json` + `scene.blend`, no frames.
- `--no-render` re-encodes existing frames (refused when the shots changed). Judge poses at `"render_res": [540, 960]`: at
  216×384 facing is misread.

## Environment (Windows 11, PowerShell)
- **Python 3.15** runs the pipeline and server: stdlib only, no pip deps (except `edge-tts`).
- **tools/voice-venv** = Python 3.11, chatterbox-tts, torch 2.6.0+cu124 (CUDA; pip's default was CPU), faster-whisper, Pillow:
  `local_tts.py`, icons, `sprite_cut.py`, `picture_colors.py`. Only in production; its `pip.exe` points at an old path, use
  `python -m pip`. Without it: Edge voices, no sprites, no picture colours.
- **tools/kokoro-venv** = own venv (CPU torch, Python 3.10-3.12), made by `kokoro_setup.py`; never mixed with voice-venv.
- **Blender 5.3** headless, `--factory-startup`, engine id `BLENDER_EEVEE`. VRM add-on `bl_ext.blender_org.vrm` must be enabled
  with `addon_utils.enable(..., default_set=True)` or the importer crashes.
- **ffmpeg** 9 gyan full (libass). GPU RTX 4070 12 GB, shared by Blender, Chatterbox and ComfyUI (they can fight for memory).
- **Ollama** :11434 (send `"think": false`). Writer model = `ollama.model` (the user switched to `gemma3:12b`, the best in the
  comparison; the code default is the older deepseek one), vision `qwen3.5:4b`.
- **Big server** = the brother's Ollama, 10.1.2.196:11435 (`ollama.design_url`, switch `ollama.big_server`): he swaps models,
  `llm.big_server_model` takes what's there. Often down: then this PC.
- **ComfyUI Desktop** :**8666** (`comfy.find_server` also probes 8188 / 8189 / 8000). Pictures = Z-Image Turbo
  (8 steps, CFG 1, no negative prompt). Music = ACE-Step 1.5. 3D = TRELLIS 2 (`model3d.FILES`).
- **Node** + HyperFrames 0.10.44 via `npx` (lock screens). Blender MCP add-on on localhost:9876 for "Open in Blender".

## How an episode becomes a video (`pipeline/run_episode.py`)
1. **Resolve**: character, `resolve_co_stars`, `resolve_scenes` (`new:<place>` sets are made now and written back), `real_sounds`,
   `home_bookends`, the cat (`pet.add_to_episode`), `resolve_cutaways`, `resolve_animations`, `furniture_poses`, `resolve_cast`,
   `embed_set`. Voice layers: global < character < episode < shot; another `engine` replaces the earlier ones.
2. **Fact check** for fact-heavy kinds (`factcheck`). **Voice** per line (`tts`, cached in `build/tts_cache` by text + voice, word
   times beside it as `.words.json`; batches `prefetch_local`). Never clean `build/tts_cache`: old videos would get new takes. Beats of one line (`beat_group`) are
   one take.
3. **Timing**: shot = max(given, lead + speech + `audio.tail_pad`); first + `audio.intro`, last + `audio.outro` / end card. `lead`
   and `talk` are used by lip sync, captions and audio: keep them consistent.
4. **Blender** (`blender_build.py`): set, characters, cast, animation (one key per frame), cameras, effects -> `build/<ep>/frames`,
   `timing.json`. One pass per stretch in one set (`scene<N>/`).
5. **ffmpeg**: low-res chain (tint, colour depth, captions as ASS at render size so text is pixelated) -> nearest upscale -> blur /
   fringe / grade / bloom -> scanlines -> grain / vignette / fades / wipes. Sound is mixed in its own pass (`render_mix`).
   -> `output/<ep>.mp4` + `_shots.png`; the old one goes to `output/previous/`.
6. **After**: cover A + B (`cover.py`), souvenir (`home.collect`), regulars' lines (`actors.remember`), keyword-free copy
   (`keyword_copy`), the check (`review.check`), and once a redo of shots it flagged (`review.fix_plan` -> `--redo-shots`).
- **Frames are reused** when the picture didn't change: `picture_key` = the episode minus `PICTURE_SKIP` / `SHOT_SKIP`, plus every
  `blender_*.py`, animation and named file. A text-only shot field must go in `SHOT_SKIP` **and** its copy `VT_SKIP_SHOT` in
  `web/js/vtimeline.js` (a top-level one: `PICTURE_SKIP` and `VT_SKIP_TOP`). An interrupted render resumes (`partial.key`, `done.key`).
- A look / caption option that changes the frames must be copied into the episode in `run_episode` (like `dof`, `glide`,
  `soft_light`, `pickup_rings`): `look` and `captions` themselves aren't in the key.
- `server.remember_look` writes look / captions / branding into the episode at its first render, so old videos don't change.
- Sizes: 216×384 @ 30 fps by default, 4 samples (1 for `sharp_pixels` looks), HD looks have `hd_res`. Storyboard 2 fps, rough
  270×480 @ 12 fps; previews (env `STUDIO_PREVIEW`) make nothing new, only stand-ins.
- Language: scripts are English; `translate_episode` (en, lt) translates lines, title, end card; `line_src` keeps the English.

## Script brackets (vocabulary in `catalog.py`, parsed by `direct_lines.parse_directions`)
- `[camera, move, expression, action mark]` at the line's start. Cameras: wide medium waist closeup side low high dramatic back
  lead macro tiny silhouette selfie pov fisheye face_off dutch worm top. Moves: static glide push_in pull_out orbit follow shake.
  Expressions: neutral happy surprised angry sad smug scared wink blush eyeroll. 165 built-in animations (`BUILTIN_ANIMS`),
  `[do:word]` for any action. Light: day sunset night dawn stage lamp rays backstage. Weather / effects: `blender_fx.FX`.
- `Name: ...` = that co-star / cast person speaks. `[+name verb from_left]` brings someone / something on: enter exit crash_in
  fall fly_by appear vanish bounce spin shake hold grow shrink fling tip_over (+ any animation for people), styles `ghost` /
  `shadow`, `object` = it's a thing. `from_` / `to` / marks.
- Places: `[@ place]` until the next `@`; `[@ new:<place>]`, `[@ <set id>]`. `[sign: PRAGUE / 1601]`.
- Things: `[cutaway: x]` (full screen, she's a voice-over), `[show: x]` / `[show: x open]` / `[show: x part]` / `[show: off]`
  (explainer model), `[hold: x]`, `[hold: paper "TEXT"]`, `[hold: bag of nuts]`, `[magnify: germs]`, `[frame: x / 1440]`,
  `[hat: crown]`, `[fire: window]` / `[fire: off]`, `[pattern: rings]`.
- With people: `[hug]`, `[hug mom]`, `[kiss]`, `[pat]` `[poke]` `[cuddle]`; `[emote: heart]` / `[emote: off]`; `[sfx: cat purr]`.
- Overlays (`overlays.KINDS`): meter / battery, count, label, bubble, sticker, header, arrow, pov, dialog, card, hp, gauge / risk,
  search, status (`[status: NIGHT 1 ok / KISS 77 / 168]`), tag (off). `off` ends one.
- Screens: `[phone: lock|home|call|off]`, `[texts: a / b]`, `[desktop: on|off]`, `[step_out]`, `[drag]`.

## Data formats
- **Episode** `episodes/<id>.json`: `title`, `template` (kind), `script` (the text it was directed from), `set`, `start` (mark),
  `character`, `co_stars`, `cast`, `look_preset`, `look`, `captions`, `branding`, `music` (`""` = none), `ambience`, `voice`,
  `language`, `translations`, `simple`, `cta`, `brainrot`, `idea`, `hook_style`, `to_calendar`, `home_bookend`, `set_variant`,
  `bleep`, `pet`, `shots[]`.
- **Shot**: `line`, `speaker`, `camera` (+`zoom`), `move`, `action` (+`to` mark or `[x, y]`, `at`, `on`, `face`, `times`) or
  `actions[]`, `expression`, `duration`, `beat_group`, `sfx` (missing = auto, `""` = none), `particles`, `set`, `light`, `events`
  `[{who, do, from?, to?, at?, duration?, sfx?}]`, `cutaway`, `show`, `both` (two-shot), `listen`, `talk_to`, `wipe`, `hud`,
  `texts`, `phone`, `desk`, `seat`, `touch`, `kiss`, `hug`, `hat`, `emote`, `fire`, `big`, `puff`, `react`, `want` (an animation
  to make), `voice`. `lead`, `talk`, `word_t`, `mouth`, `line_src` are written by the render.
- **Cast** `{name: {type: person|thing, looks, actor?, model_id?, def?, form?, generated?, style?, demo?, held?, label?}}`.
- **Set recipe** `sets/<id>.json`: `indoor`, `light`, `palette`, `floor`, `fog`, `room`, `props[]` (`kind pos rot z scale`),
  `custom_props`, `marks`, `ambience`, `particles`, `textures`, `air` / `motion`, `map`, `pattern`, `ready`, `lights`, `materials`.
  Metres and radians; camera on the -y side, props face -y.
- **Character** `assets/characters/<id>.json`: `name`, `about`, `model`, `voice`, `tail*`, `camera_scale`, `bits`. **Actor**
  `assets/actors/<id>.json`. **Sounds** `assets/sfx/`, **music** `assets/music/`. **Video** `output/<id>.mp4` + `_shots.png`,
  `_cover.jpg`, `_cover_b.jpg`, `_check.json`, `_nokw.mp4`; `output/labels.json` = display names.
- Settings: `config/settings.json` over `settings.DEFAULTS`; secrets in `SECRETS` are masked, `SERVER_OWNED` logins are never taken
  from the page. Write shared JSON with `settings.write_json` (atomic).

## What wins (priority orders)
- **Thing on screen** (`propgen.design`, `resolve_cast`): an imported model that really IS it > stock prop (`stock_props.match`; not
  for a set's built-in kind; a ✅ verified library prop of that exact name wins) > *is it a real thing at all?* (`is_real`, else
  `nothing_def`: nothing is shown) > imported stand-in (`NEAREST`) > library prop > *one solid object?* (`propwords.not_a_thing`)
  > Made 3D (TRELLIS) > AI shapes. No new sprites (only by hand on the Assets page).
- **Person**: co-star profile > your actor whose name / role fits (`actors.pick`) > generic man / woman (`side_character`).
  Non-speakers may be a posed imported person (`imported.person_def`). A ghost "past self" is her own model.
- **Place** (`direct_places.match_set`): the kind's home places (`templates.HOMES`, when "auto") / ready places and game maps
  (`READY_FIT`) > your made sets > `new:` (made at render). Among close fits the least used lately wins.
- **Animation**: built-in by name or synonym (`catalog.builtin_for`) > one made earlier > made on demand (`animgen.ensure`).
- **Voice**: shot > episode (her only) > actor's own > by gender and name (`actors.role_voice`).
- **Sound**: your own / recorded slot > Openverse recording > synthesised.
- **Look**: episode `look` > `look_preset` > one of `looks_random` > Settings.

## Writer and story
- Settings `story.simple` (**Story mode**, default): `llm_writer.story_script`: plan (`story_editor.plan`: one problem, worse, turn,
  ending, ONE object for `ONE_OBJECT` kinds) -> `story.drafts` 4 drafts with example scripts (`examples.note`) -> `best_draft`
  knock-out (`judge_pair`) -> cleanup -> `story_editor.read` / `edit` (cold read; over `WEAK` 25 % lines that don't follow = rewritten,
  `ROUNDS`) -> `stage` puts the object on. Still weak = `weak` + `why` in the answer.
- Off: `research`, `plan_script` (game, beats, what is seen: `visual_plan.apply`), two drafts scored in code
  (`score_script`), `cold_read`, `review_script`, and all the director's automatic extras.
- Kinds = `templates.TEMPLATES` (21): title starts, writer rules, tone, lines, director `pacing`, `EXTRAS` (two on-screen extras a
  kind), `LIST_KINDS` (no plan), `CHAIN_KINDS`, `MADE_UP` (no Wikipedia). A kind is content and pacing, never the look. Co-star
  kinds: `randomvid.NEEDS_CO_STAR`. `autopick.kind_for_title` = ✨ Auto.
- The writer's rules: `llm_lines.writer_system` (`AUDIENCE_RULE`, `SPEECH_RULE`, `MOVES_NOTE`, hook styles). No real example object in a
  prompt: small models copy it (`[show: thing]` too: write `<that object's name>`).
- Facts: `about_title` accepts a Wikipedia page only when every word of its name is in the title (or the model named it and the
  intro shares words). `factcheck` (templates in `TEMPLATES`) rewrites or drops contradicted lines; the judge is lenient.
- Cleanup (`llm_lines`): `tidy_glitches`, `tidy_writer_lines`, `fix_label` (labels that aren't people), `limit_nya`,
  `limit_cutaways`, `fix_self_names`; `llm_writer.first_person` (only lines about herself), `drop_repeats`, `HATE` / `EXPLICIT` lines dropped. Only known bracket
  words survive (`_bracket_ok`, `KEYED`): **a new bracket word must be added there** and in `parse_directions`.
- Bracket parts split on commas: no comma inside a header / sign (`texts:` is the exception, `_bsplit`); `sfx:` names are read whole.
- Titles: `batch.title_fits` keeps an auto-made video's title or `title_from_script` names it from the finished script; a title
  the user typed is never changed. 🪄 Make it better = `script_fix.improve`;
  `keep_brackets` puts back directions the model lost.
- Auto-made: `CANDIDATES` 3 scripts per video wanted, weak ones never rendered, the judge picks (asked both ways round;
  a tie = the kind made least lately: `batch.choose`). Brain rot mode: word bank, one-word captions,
  at most `MAX_BRAINROT_SHOTS`.
- AI routing (`llm._chat`): cloud (OpenRouter, `ai.cloud`, off by default, per job text / vision / design, `openrouter.daily_limit`
  $2) > big server (3D design; all writing too only with `ollama.design_scope` "text"; **never pictures, ComfyUI or voices**:
  the user) > this PC (unless `ai.local` is off). Every answer is capped (`MAX_TOKENS` 4096: one never stopped). A slow or dead
  server is skipped for a while, shared between jobs (`build/remote_down.json`). Tests patch `llm.chat_json`: keep the routing
  in `llm.py`.
- History: Story mode; One story, read before it's rendered; Example scripts; Overnight review (2026-12-15); Reel-factory ideas;
  Visual-first planner; Plans that stay on topic; Adult audience.

## Director (`autodirect.direct`, re-exports `direct_lines`, `direct_places`, `direct_story`: import `autodirect`)
- Line -> beats of ~4 words -> passes in a fixed order. `simple` (Story mode) sets `auto_fx` off: no automatic weather, vices,
  magnifiers, holds, signs, face close-ups, frames, `show_topic`, `gestures`, `reactions`, `emotes`, headers, recap cutaways,
  `teaser`, `deadpan`; also no AI scene / cast steps, sound cues or cat shots. What the script's brackets ask always runs, as do
  `steady_cameras`, `eye_contact`, `gadgets`, `big_events`, `grow_shrink`, `trips` (a fall filmed whole), POV lock.
- Things: `limit_things` (`MAX_VIDEO_THINGS` 3, `MAX_CUTAWAYS` 5, named in its line: `named_in`; exceptions `KEEP_THINGS`),
  `place_objects` beside her, `settle_things` (stay 2 lines), `no_close_holds`, `limit_meters`. `visual_plan.is_junk`,
  `wrong_sense` (a Linux shell isn't a sea shell), `is_metaphor`, `FURNITURE` (the set has its own).
- People: only who the script brings on or labels (`bring_labelled`, `enter_before_talking`). Others speak for themselves.
- At most `MAX_WALKS` 2 walks. First line = a hook close-up with push-in. Conversations turn to each other (`talk_to`).
- Big events named by a line really happen (`BIG_EVENTS` -> `blender_events.py`: wave, quake, meteor, blast, blackout).
- Fire (`fire_of`), ghosts / shadows (`cast_style`), hats, vices (smoke, drinks), packages with writing (`package_of`), invented
  machines (`stock_props.gadget`), sit / lie only on real furniture (`run_episode.furniture_poses`, else floor only if said).
- Duo kinds: `couch_date`, `vibe`, `walk_and_talk`, `party`, `hugs`, `montage_end`.
- History: Show it, move, look at you; Fewer things (2 sections); Things beside her; Things grow, big events; Couch date; Party chaos.

## Cameras (`blender_build`: `CAMS`, director: `steady_cameras`)
- Default talking shot = `waist`. One punch in / out after `HOLD_WORDS` 8; `FAR` cameras open a line for one
  beat; every `ANGLE_EVERY` 3 lines another angle. Script brackets win, except over a template camera and over falls.
- `CAMS` offsets are world space (right for her); anyone else's camera is turned by their facing. `_clear_view` / `_view_blocked` /
  `_wall_clear` swing or pull in round props (`OBST`), trees (`PARK_TREES`), people (`in_way`), map and room walls (`MAP_BVH`).
  Two-shots turn so everyone is seen; a seated shot never goes behind the seat.
- Modesty limits: `SEAT_CAM_Z`, `JUMP_CAM_Z`, knees together (`SIT_KNEES_IN`), `worm` kept far. `HEADROOM` shifts close shots.
- Close cameras (`CLOSE_CAMS`) never film a walk; gestures that need width stay medium (`ROOMY`); hand gestures have one camera they
  read in (`FRAMED`); a held thing needs waist or wider (`frame_holds`).
- Options in Settings -> Look: `dof`, `glide`, `soft_light`. A cutaway hides her; a thing she isn't in must set `cutaway`.
- History: Calmer cameras; Cameras and fixes; Fixes from six; Guests hidden on their own lines; Waist-up shots.

## Captions and overlays
- `run_episode.CAPTION_STYLES`: phrase (default), pixel, boxed, highlight, gradient, game, build. `phrase_chunks` breaks at pauses,
  `fit_chunks` splits instead of shrinking, `word_starts` = word times from the voice. A kind's `caption_style` applies at the first
  render. Key words bigger (`captions.word_sizes`), hook word pops. Small caption
  styles stay at 0.042 H or more (smaller was unreadable on a phone).
- **`build` = Big sentence text** (per video, editor's Text panel, half of the auto-made; `sentence_text.py` + `transitions.py`): one switch for captions,
  sparkle sounds, silent smear / falling-block transitions and status tags. Title card, sound words, most overlays and wipes give
  way (`HUD_OK`). Other styles must stay byte for byte the same.
  Its words never cover a face and sit as near the middle as that allows: `blender_faces.py` measures every face into
  `timing.json`, `run_episode.text_boxes` adds whatever else has its own place (a new overlay goes there too), `_place` finds the spot.
- Overlays: `overlays.parse` -> shot `hud` -> `events` (ASS at render size). Shown when `captions.hud`, `hud_kinds` and the kind's
  `EXTRAS` allow (`templates` `hud_always` overrides). Switched-off ones are also kept out of scripts (`off_overlays`).
- Phone (`phone.py`, lock screens by `hyperphone.py`) and desktop (`desktop.py`) use made-up apps, no real logos.
- The watermark moves on call screens. History: Reel styles; Phone mode;
  Big sentence text; Signs, sized captions; Cosy life-sim.

## Cast and actors
- Main characters = `assets/characters` (co-stars get their own track, `TRACKS`); extra people = actors (`generic` / `rigged` VRoid /
  `imported`), `CAST_TRACKS`. Speaking people always have an actor or a generic body. `characters_named` turns your characters in
  a script into co-stars. An imported person is turned, de-T-posed and lit (`face_front`, `relax_tpose`, `brighten_person`).
  With a known skeleton (`blender_people.bones_of`, the 19 Quaternius people) they go through `animate_person` like a generic guest, on
  `blender_build.ModelRig`: every animation, look, walk; hands stop at the measured head (`_hands_off`, smoothed by `ease_hands`; `SWAP`), feet on the floor. No
  skeleton (43): the whole body moves (`whole_body`). Other skeletons play their own clips (`play_clips`). Models `FROZEN` in a pose are
  never picked unless named; an actor whose model isn't `LIVING` (a wall) keeps `still`.
- Guests never snap round: `blender_people.Turn` eases (0.4-0.9 s, the short way), except as they come on or after a hug / fall.
- Regulars: personality, catchphrase, gag, history (`writer_note`); auto-made videos get one only when the topic fits
  (`autopick.GUEST_TOPICS`).
- Placement (`blender_cast`): `spot` / `demo_spot` beside her, free of people (`PERSON_R`, `room_for`), props and others, never behind
  someone; big things not behind her; walks go round people (`detour`); arrivals before their line (`first_word`).
- Sizes: held things 0.12-0.3 m on the biggest side (0.42 with writing), demo things 0.42-0.9 m (a real animal
  about life-size, 0.3-0.9: `propgen.real_animal`), others real size.
- Seats: `seat_top`, `seat_edge`, `seat_place` (measured per prop); a seat facing away swivels (`swivel_seats`).
- Her cat: `pet.py`. Her room: `home.py` (souvenirs, seasons, labels, optional bookend shot).
- History: Generic people; Recurring cast; Props, hugs and guests; Hair, skirt and chest bounce (seats part).

## Props and models
- **Stock props**: 1,007 built in code (`stock_props.STOCK` + thirteen `stock_*.py` files, each registered in `_merge_more`), one
  palette `PAL`, variants, words; rebuilt from today's code at render (`fix_def`). Never AI-checked or redesigned.
- **Imported** (`imported.py`, index `assets/imported/index.json`): categories = the fixed `CATEGORIES`; new models
  are **Unknown** and, like Building parts, never picked (`NOT_PICKED`) until sorted. `match`: the main noun decides
  (`_main_noun`: a toaster isn't a toaster oven), then what the thing is (`KIND_WORDS`), then where. Odd names: `COMPOUNDS`,
  `HOLDERS`, `BIG_NOUNS`. Real heights from `TYPICAL_HEIGHT` or asked once.
- The index is saved by several processes: never directly, only through `save_index` (lock, merge, backups);
  `rebuild_index` restores it.
- Stock words: the longest phrase wins, a phrase belongs to one prop, hyphenated phrases never match; check a place's variant names.
  Round open things (hoops, wheels) are made of boxes: a cylinder is always a filled disc.
- MDL and text FBX are converted (`mdl_convert`, `fbx_ascii`); glass is blended (`smooth_glass`), invisible materials fixed.
- **Made by AI** (`propgen`): templates for animals, vehicles, signs; `clean` grounds and settles parts; `look_checked` scores a
  check render (`PROP_PASS` 6, one redesign); ✅ verified by the user overrides. Made 3D (`model3d.py`): Z-Image drawing -> TRELLIS 2 ->
  GLB in pack `made_3d`; refused for junk names.
  `model3d.make` returns `{motion, checked}`: made blocky (`blocky_model.py`, 500 faces, 8 colours), then judged blind; a name
  refused twice waits in `assets/imported/refused.json` until the user retries it (Assets -> Props). `propgen._make_model` never
  raises and stops for the render after 2 refusals, 10 wasted minutes or a timeout (`MAKING`): keep both.
  Flyers have their own record `flying_<kind>`; a thing that also stands gets a `<who>_flying` cast member (`flying_copy`),
  only when both are made models. `fly_by` of a thing that stands on stage takes off from there (`take_off`).
  A made prop's cutaway is dropped only under `SPRITE_BELOW` 3 (the user's choice).
- **Explainers** (`[show:]`, `design_explainer`): hollow sections + moving parts; quality limit of small models, so a failed one becomes
  a whole Made 3D model or nothing. A model beside her must really be it (`propgen._really`); exact stock names skip the junk check, a lone unknown word (cog) is asked of the AI (`is_real`).
- History: Stock props; 1,000 stock props; Model categories by hand; A toaster; Explainer objects; Invented gadgets.

## Sets and lights
- **Ready places**: 114 (`ready_sets.PLACES`, checked in at `assets/ready_sets/`), hand-placed with stock props, mirrored / recoloured per
  video (`vary`, not when `fixed_colours`). An edit saves your copy in `sets/`; delete only hides. `missed_places` counts what videos
  asked for. `cafe` / `park` are code (`set_cafe`, `set_park`); ids stay for old videos.
- **Made sets** (`make_set.create_set`): style `base` (hand-built `set_bases`, default), palette, judged, classic. AI layout -> coherent
  (`llm.make_coherent`) -> new props (max 4) -> view filled (`fill_view`) -> judged blind (`judge_picture`, `SET_PASS`) -> textures ->
  preview. A new set never overwrites another id; `--replace` backs up to `sets/.trash`.
- **Wall pictures** (`wall_pictures.py`): cropped, never stretched; checked before use; neon only where it belongs (`neon_fits`).
- **Game maps**: `.bsp` -> `bsp_convert` / `bsp_set`, spot picker `bsp_view` + `mappick.js`. Only maps the user made or may reuse; map
  colours, never their textures. **Pattern worlds**: `opart_set` / `blender_opart`. **Air sets**: `air` + `motion` fall / float, only
  picked with `AIR_WORDS`.
- **Light**: `LIGHT_KEYS` per shot (sun, ambient, gradient sky + fog together); `blender_lights` = mood lights, place rig (only lights
  the characters), lamps and dark windows at night; `soft_light` = real soft shadows, off = the flat Classic look.
- **The other three walls** (`full_rooms` lists per kind of place -> `blender_rooms`): recipe `surround`, never `props` - so no obstacle,
  seat or mark - and no shadow; hidden per shot when in the way. A new indoor ready place needs a `KIND` entry. Code that looks for set
  things by object name must skip `around_*` (only dark windows and physics want them).
- Room front + right walls are one-sided (`dollhouse_walls`); ceiling lamps only on `LAMP_CAMS`. Weather never indoors.
- History: Ready places; Room, places and camera polish; Set styles; Sets from Source engine maps; Gradient sky; Look check for sets;
  Wall pictures; Rooms furnished all the way round.

## Animation and physics
- Built-ins live in `blender_build` (`a_*`, `ANIMS`) and `animlib` (data: named `ARM` / `HEAD` / `BODY` poses), words in
  `catalog.ANIM_SYNONYMS` and `direct_story.GESTURE_CUES`. A gesture plays, then settles (`settle`, `rest`), varies per line (`vary`),
  one clock over a line's beats (`carry_on`), `LINE_LONG` ones last the line.
- A new gesture must read in silhouette from the front, be picked from rendered variants at 540×960 and pass `clipcheck.py` (put
  `idle` first: a run starts from the T-pose). Motion towards the lens doesn't show; two hands at chest / face read as crossed.
- Pose channels: arms (`arm raise rot elbow`), `nod turn twist`, `roll lift pitch`, `knees_in legs_side`, `wristL/R`; fingers by
  `HAND_SHAPES` (her rig HAS finger bones; older notes saying no are wrong). The elbow only bends forward.
- `idle` = `a_stand`: everyone bounces, she sways on her happy lines; one answer a line (`_dance`), smaller in close-ups and calm
  kinds (`_dance_size`). Plain `a_idle`: seated, in the air, sad / scared / angry, macro / selfie, `SERIOUS`, big events.
- Life: `Smoother` springs (`ease_arms`: arms crossfade), `windup`, `glances`, `stress_beats`, blinks, lip sync: size from loudness
  (`mouth_track` -> shot `mouth`), shape from word times (`mouth_at`, `talk_mouth`), hair / skirt / bust (`blender_springs`),
  listeners look at the speaker.
- `blender_physics`: flung / tipped THINGS run in Blender's rigid bodies; people keep arcs. The blast is a pixel
  sheet in `assets/fx_sprites`.
- Made on demand: `animgen` (Ollama writes, vision scores, `PASS` 5). `animlib.NOT_ACTIONS` are never made.
- History: Gestures settle; Hands out of her body; Arms through her head; the "10 gestures" sections (what was dropped and why);
  Eyes, word beats; The Void's five moves.

## Sound and voice
- Engines: `local` (Chatterbox clone, Whisper QA), `kokoro`, `edge`, `elevenlabs`, `windows`. Other languages always use
  Edge. `speakable` lower-cases shouted words (`SPELLED` abbreviations stay).
- Mix: music + ambience ducked under speech (`duck_mix`); one fixed gain to -14 LUFS (`measure_lufs`) + limiter;
  `dead_air` checks the mix and redoes it once. Loudness never by one-pass `loudnorm` (it died mid-video).
- Effects (`sfx_events`): trigger words, actions, arrivals, a `thud` where a fall lands (timing.json `land`); your own sounds win over built-ins. `cue_events` story cues (not in Story
  mode). Reactions (gasp, giggle...) per sound switch. `audio.bleep` off by default.
- Openverse: only `license=cc0`, the title shares words with what was asked, stored with its source. History: Real sounds from Openverse; Room sound; Kokoro.

## Checks after a render (`review.py`)
- Warn: she's missing / covered, empty picture, lost or < 1 s cutaways, huge held things, silence, contradicted facts,
  stream lengths. Info: weak props, arrivals with no room, clashing sounds, pace (gaps, cuts, quiet stretches), same camera too
  long. Every picture finding is asked twice (grid, then
  alone). Shots with another speaker's camera aren't "she's missing". The redo runs once and only for single-place videos.

## Posting, calendar, stats, auto-reply (keys from Settings; nothing is sent by tests)
- `schedule.PLATFORMS` -> posting script: Instagram `igpost.py` (Reel / trial reel, cover, song from your list `igaudio.py`), Facebook Page
  `fbpost.py` (video or Reel), YouTube `ytpost.py` (OAuth, quota, Discord link), TikTok `ttpost.py`. Records in
  `output/<platform>.json`. `schedule_web.loop` is the clock; late > 12 h = missed. 📤 Post = `post_all` (popup `POST_TO`, default
  `POST_ALL`: without TikTok).
- The user's Instagram token is an "EAA..." Facebook-login one: Graph via graph.facebook.com, private replies on
  `<IG id>/messages` (never `me`), needs `instagram_manage_insights` for stats. Instagram fetches the video from a **Zipline** link
  (direct uploads failed); "IG..." tokens can't use music. `renew_token` should renew tokens by itself.
- A trial reel is never silently posted as a normal one; a hand-picked song that's refused stops the post.
- Auto-reply (`igreply.run_once`, loop in `autoreply_web`): one reply per comment ever, records pruned after `KEEP_DAYS` 90,
  `forget` on request. The public privacy page (outside this repo) promises that: keep it true. `docs/meta-app-review.md`.
- `igreply.file_for` gives `<name>_nokw` (`keyword_copy`) to every platform but Instagram.
- Stats (`stats.py`): Instagram, YouTube, Facebook, Postiz, typed views; `learn.py` nudges auto-made choices, never hand-made ones.
- TikTok: uploads <= 64 MB are ONE chunk of the file's size, drafts take no caption (copied by hand), 5 pending a day, sandbox users
  only until TikTok approves the app. YouTube: upload quota per Pacific day (`quota`), a cover needs a verified channel.
- Postiz (`postiz.draft`): Discord drafts get a Zipline link (`discord_link`). Wikipedia and Meta limit bursts:
  keep the gaps (`WIKI_GAP`, `GAP`, `PZ_MAX_CALLS`).
- History: Instagram keyword auto-reply; Post calendar; Facebook Page posting; YouTube uploads; TikTok drafts; Songs; Token.

## Ideas and auto-make
- `ideas.py`: free sources (Trends, News, Wikipedia, NASA, holidays, Bluesky, Hacker News, YouTube with a key, Reddit via the user's
  Redlib or Arctic Shift) -> `BLOCK` words -> AI picks -> `assets/ideas/ideas.json`. `name_problem` drops brands, the catgirl herself.
  NSFW Reddit posts are kept (the user's choice; `BLOCK` words still apply, minus `ADULT_OK`). Their Redlib address never goes into
  the repo (empty default). Reddit first (`weekly.PREFER_SOURCES`). Own statement -> outlines (`from_statement`), `invent`.
- `server.idle_loop` (🌙) and `plan_loop` (weekly) -> `batch.py` through the studio's own API; `autopick`, `randomvid`, `learn` choose kind,
  guest, co-star, place. `weekly.pick`: the kind made least lately FIRST, then an unused idea that suits it (`fitting_kinds`, word rules on the
  TOPIC; `SERIOUS` = no comedy; `by_hand` ideas keep theirs), else `randomvid.KIND_TOPICS` (unused first, then `ideas.invent`): a new picky kind needs both. About half get `build` captions (`wants_sentences`, never `NO_SENTENCES`). `PUT /api/idle` changes only `idle.on`. Finished ones
  can go on the calendar (`to_calendar`).

## Web app, jobs, logs
- `web/server.py` = stdlib HTTP + queue: three lanes (`LANES`: render, scene, other), one job at a time each, `PROGRESS` lines
  from jobs; a job is named after the video (`videos_web.video_title`), never its file.
  API areas in `*_web.py` (`AREAS` / `ROUTES`; they `import server as SV`). PIN cookie, localhost exempt.
- Job control: move / stop / pause (`proctree`). After a restart open jobs are offered again (`jobsave`, posting jobs unticked).
- `web/js/*.js` = plain scripts in one global scope, order in `index.html`, `boot.js` last. Dialogs: `openModal`, `uiConfirm`,
  `uiPrompt`; never `prompt()` / `confirm()`. Long lists through `pageSlice`. No page scrolls sideways at 375 px. Copy with `copyText`
  (no clipboard on plain http).
- Editor = `videos.js editorPage` + `vtimeline.js veTimeline` + `create.js scriptPanel` (`#create/<id>`, `#create/new`).
- Look of the app: `style.css` `:root` colours, Inter / JetBrains Mono / VT323 from `web/fonts`. One lavender accent, amber
  (`--accent2`) only for warnings and running jobs, no hue gradients / glows, weights 400 / 500, no uppercase labels; fonts stay
  local (works offline on the LAN). A new emoji = an entry in `EMOJI_ICON`
  and `ICON_SVG`. Settings tabs: `S_TABS`, `S_NAV`. Look pictures: rerun `look_previews.py` after changing a preset, and
  keep its chain in step with run_episode's final encode (a hand-made copy).
- Videos: ✏️ Edit · 📤 Post · More (variation = part 2 / another kind, remix + compare, guests, cover, shots, GIF, delete to trash). The
  editor can ✂ split, 🔗 merge, trim, add, undo, preview, and says "Quick" or "Full re-render".
- 🔎 Logs: `studiotrace.event` -> `logs/trace/` (older than 30 days: cleaned when the server starts), daily `logs/server-*.log`, `logs/jobs/`.
- Update button (`update_web.py`): only `git fetch` + `pull --ff-only`; never add a reset, stash, clean or checkout there.
- History: Create = the editor; Videos page; The web app's look; Settings page redesign; Job controls; Update and restart button.

## File map

**pipeline/ - the render**: `run_episode.py` (everything above), `catalog.py` (shared vocabulary), `settings.py`, `progress.py` (PROGRESS
lines), `fonts.py`, `studiotrace.py`, `cover.py`, `review.py`, `gif.py` (< 10 MB), `castcards.py` (what
plays each cast member; API only), `feature_tests.py`, `clipcheck.py`.

**Writing**: `llm.py` (AI routing, re-exports the next three), `llm_lines.py` (writer's rules, cleanup), `llm_sets.py` (set / cast / scene
plans), `llm_writer.py` (`generate_script`, titles, translation), `story_editor.py`, `script_fix.py`, `examples.py`
(`assets/examples/starters.json`; the user's own list wins), `visual_plan.py`, `factcheck.py`, `templates.py`, `ideas.py`, `batch.py`,
`weekly.py`, `autopick.py`, `randomvid.py`, `learn.py`.

**Directing**: `autodirect.py` (`direct`), `direct_lines.py` (one line), `direct_places.py` (sets, cast plan, `tidy_events`), `direct_story.py`
(passes over the shots).

**Inside Blender**: `blender_build.py` (rigs, animations, cameras, build), `blender_cast.py` (other people and things), `blender_sets.py`
(props, rooms, maps), `blender_rooms.py`, `blender_models.py`, `blender_lights.py`, `blender_detail.py` (materials),
`blender_fx.py` (particles), `blender_fire.py`, `blender_puff.py` (smoke), `blender_events.py` (big events), `blender_hats.py`,
`blender_opart.py`, `blender_physics.py`, `blender_springs.py`, `blender_people.py` (guests: turning, bone names), `blender_live.py` (open a shot in the running Blender).

**Animation**: `animlib.py` (format, poses), `animgen.py` (maker, GIFs).

**Sets**: `setgen.py` (recipes, zones, themes), `make_set.py` (`create_set`), `set_bases.py`, `ready_sets.py`, `home.py`, `pet.py`,
`full_rooms.py`, `missed_places.py`, `opart_set.py`, `bsp_convert.py`, `bsp_set.py`, `bsp_view.py`, `wall_pictures.py`, `set_preview.py`, `set_export.py` (GLB), `starter_sets.py`, `picture_colors.py`.

**Props and models**: `propgen.py`, `propwords.py` (what a name is about), `stock_props.py` + the thirteen
`stock_*.py`, `stock_art.py` (paintings), `stock_preview.py`, `imported.py`, `imported_probe.py`,
`imported_preview.py`, `mdl_convert.py`, `fbx_ascii.py`, `model3d.py`, `blocky_model.py`, `sprite_cut.py`, `comfy.py`.

**Characters**: `prepare_character.py` (VRM -> .blend), `character_preview.py`, `actors.py`.

**Text on screen**: `overlays.py`, `sentence_text.py`, `blender_faces.py`, `transitions.py`, `phone.py`, `hyperphone.py`, `desktop.py`, `look_previews.py`,
`fx_preview.py`.

**Sound**: `sfx.py` (slots, synth, `generate_sound`), `openverse.py`, `music_gen.py`, `local_tts.py`, `kokoro_tts.py`, `kokoro_setup.py`.

**Posting**: the scripts in that topic, `postiz.py`, `zipline.py`.

**web/**: `server.py` (routes, lanes, idle / plan loops), `make_web.py` (write, direct, preview, remix), `videos_web.py` (episodes, render,
videos, posting), a `<page>_web.py` for each other page, `cloud_web.py` (OpenRouter), `status_web.py`, `storage_web.py`,
`episode_edit.py`, `logs.py`,
`watchdog.py` (no Quick Edit freeze; a hung server writes `logs/hang-*.txt`), `make_icons.py`, `viewer.html` (3D view, three.js from unpkg).

**web/js/**: a file per page, and `core.js` (helpers, job panel), `editors.js` (pickers, shot rows), `vtimeline.js`, `mappick.js`,
`icons.js`, `icons_data.js`, `boot.js` (router).

## Gotchas learned the hard way
**Tooling / Windows**
- Don't patch files through bash heredocs with backslashes (`\n`, `\b` turn into real characters): write a patch script with the
  Write tool or use Edit. Files are CRLF in the checkout; check line endings from Python, not `grep`.
- PowerShell adds a UTF-8 BOM: read JSON with `utf-8-sig`. Prefer temp scripts over long `python -c`.
- Windows can't replace a file another process has open: retry (`write_json`). Two writers never share one temp file name; a broken
  JSON list must never be read as empty.
- Many probes (`imported._probe`, `gif`, `make_set`) raise `SystemExit`: `except Exception` doesn't catch it, use
  `except (SystemExit, Exception)`.
- Application Control can block DLLs in voice-venv: report it, never work around it.
- Jobs start with `NO_WINDOW` and `stdin=DEVNULL`; a server without a console makes every child open a window.
- HTTP headers are Latin-1: file names are sent with `encodeURIComponent`. A hidden browser pane pauses timers.
- A MutationObserver must only write when something changes (or the page freezes). `.empty` is a global CSS class.

**ffmpeg**
- `blend` multiply on `gbrp` (YUV turns green); `bandpass` needs `width_type=h`; escape commas in expressions.
- Never a bare `apad`: `apad=whole_dur=<length>`, on **every** audio input (amix ended with its first input). ffmpeg gets `-nostdin`.
- `loudnorm` outputs 192 kHz: resample. Compare stream lengths with ffprobe to spot broken videos.
- Never two ffmpeg on one output; a `timeout` may leave ffmpeg running (check `tasklist`).
- ASS has no vertical gradient (clipped copies instead); libass wants the legacy font name (`fonts.py`).

**Blender**
- `prim()` copies a cached mesh, no operator: a new object's `matrix_world` is only right after `view_layer.update()`.
- 5.x: `use_nodes` only when there's no node tree; `action.fcurves` is gone; socket names differ by version (try both). Look at
  stderr too for tracebacks. An unknown animation, camera or mark stops the render (`SystemExit`).
- AI parts are built at least 2 cm thick (half-size floor 0.01; stock 1.5 mm): text or pictures on a face must sit further out.
- Set a generated image's colour space BEFORE its pixels (after = all black).
- Transparency: dithered alpha at 1-4 samples = speckles: hard cut-out for hair / clothes, `BLENDED` for glass, ghosts, shadows.
- Key BOTH ends of an on / off span; Blender eases between keys. A fresh bmesh mesh has no material slot.
- VRoid: T-pose, arms down by `arm_down`; bone parenting needs `matrix_parent_inverse`. A text's size is 0 before it's drawn.
- Springs need small steps (`Smoother` <= 1/96 s, `blender_springs` >= 48 / s): at 2 fps fixed steps blew up and she vanished.
- Physics proxies need their origin in the middle of the shape. Parts drawn "invisible" may be alpha 0 (`fix_invisible`).
- `TRACK_TO` keeps the horizon; tilted cameras use `DAMPED_TRACK`.

**Framing / layout**
- The 9:16 wide shot sees about |x| < 0.36·(y + 6), a medium shot ±1.5 m beside her: important props go in `showcase`.
- `blender_cast.spot` reserves its place (`TAKEN`): peeks need `claim=False`. Side zones use `@` (`far@left`).
- Walks are routed round `OBST` (`_route`, `WALK_MARGIN`); marks are pushed out of props.
- A one-shot turn (seat, hug, lying) must end with its shot, or every later camera sees her back.

**AI models**
- Models invent names, return objects for strings, glue words together and leave out JSON keys asked last:
  validate, check types, ask for the important key first. Small vision models: ask blind and simple yes / no, decide in code.
- Told the target, a vision model agrees with it; asked for a list of problems, it finds some everywhere.
- A check render must show only the thing (`cutaway` on the shot): it once judged her legs.
- Z-Image writes fake letters unless told "no text", ignores hex colours (`comfy.colour_word`), and draws what you forbid.

## Status and open items
- Posting to Instagram, Facebook, YouTube and TikTok has run live in production; learning (`learn.on`) is switched off there.
- **No live / real run on record**: Instagram token renewal, Instagram music, the Discord webhook, YouTube Analytics numbers,
  ElevenLabs, MDL converters on real game files, a real `.bsp` map, the weekly plan firing by itself, starter sets and the regenerate
  popup from the browser, resuming after a real reboot. (A keyword DM worked live.)
- **Built, no production render on record**: wall picture checks, gadgets, Kokoro voices in a video, guests no longer hidden on their own lines, ideas from a statement.
- **Next** (the one-method plan): pictures on cue, facts and sources, the method, desk, Case File, props that act. The writer isn't
  told about `[status:]` yet (part 4).
- Rigged (VRoid) actors have no height control; deleting one leaves its `assets/actors/rigs/<id>.*` files.
- The local model still writes odd jokes and wrong facts; Lithuanian needs a human check. The picture check sometimes fails with an
  Ollama HTTP error (cause unknown).
- The big animation list has light clipping left (hands touching in a few gestures, skirt in cushions): accepted.
- Scene jobs can run while a video renders: they share the GPU, and regenerating a set changes it under a running render.
