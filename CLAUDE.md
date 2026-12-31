# Low Poly Studio - notes for AI

Pipeline + local web app: a short script becomes a vertical (1080×1920) Reel in an N64 / VHS low-poly style, starring the
user's VRoid characters (**catgirl** = the active one). README.md = the user's guide, the `EGM.md` files = what each
module promises, this file = the developer map: what is true **today**, by topic.

**Keeping this file**
- Loaded into every session and sub agent: **under 50,000 characters**.
- New work = change the topic's bullets here (a few lines), the long story dated at the end of `docs/claude-history.md`, README.md too.
- Search `docs/claude-history.md` before redoing something. This file and the code win over it.

## Rules: working with this user

**Development and production**
- This repo (`%USERPROFILE%\git\ai-lowpoly-studio-dev`, GitHub) is the development copy: ALL code changes, straight on `main`.
- Production = `%USERPROFILE%\ai-lowpoly-studio`, a clone, port **8765** with `--lan`, holding all
  their data. **Never edit, pull, restart or `git clean` there.** Route: push to `main` -> tell Mocha (main session): only she, for the user,
  or the user presses Update, never with a job open -> test there. Never start :8765 from dev.
- All personal data is gitignored so a pull never touches it: a new data folder goes into `.gitignore`. The repo and its wiki are
  public (code MIT, `LICENSE`; the characters, pictures and videos are not): no private addresses, names or paths in tracked files.
- Test scenes and videos run in production after their pull (dev has no voice-venv and not their assets). Dev: code, unit tests,
  build checks (`_no_render`), storyboards, browser checks.

**Asking first**
- **No test renders or long encodes unless they ask.** Say plainly what wasn't run. When they ask: look at the frames / `output/*_shots.png`, measure the audio, check phone size too.
- New ideas / reference videos: propose and wait for a yes before coding. Unsure = ask, never guess.
- Stopping processes, restarting the live app, deleting anything: only with an explicit go-ahead.
- **Never hard-delete their things**: `.trash/` folders, `sets/.hidden.json` for code-built sets, timestamped backups for
  replaced models / voices. Never delete the active character.
- **Never post, schedule or send anything live.** Postiz = drafts only; TikTok = inbox drafts,
  or a direct post of one video the user approves by hand in its TikTok box; never automatic, never part of Post everywhere.
- Never change the user's settings behind their back: files on disk are theirs. No new Ollama models without a yes; never pull or load any on the big server.
- Nothing about the user goes into requests to outside services (generic User-Agent).

**Content**
- Original content only: their character, our sets, generated / royalty-free audio. No copyrighted characters (games / anime /
  films / famous people are fine as a TOPIC, never shown or modelled; private people, gossip, crime, politics, tragedies stay out). From reference Reels take techniques only.
  **One exception (the user)**: a game may be shown in a recording they upload or pick from Steam, nowhere else; the studio itself never draws or models it.
- New outside assets: **CC0 / public domain** only, nothing that needs credit. Already in and staying: pixel explosion (MIT), web fonts (OFL),
  line icons (ISC), three.js (MIT, `web/three`). No more without asking.
- Adult audience by default, no switch: swearing, drinks, smoking, dark humour, innuendo and crude memes OK; **nothing explicit,
  no nudes / porn / fetish, no slurs, no hate slogans, nothing aimed at a group of people, no guessing origin or nationality from looks**. All characters are adults. No camera
  up her skirt (seated, jumping, low shots have limits for this: keep them).
- No fake facts on purpose; made-up kinds are clearly jokes.

**Decisions they made (keep)**
- The N64 / VHS look never changes because of a template or feature (looks are presets the user picks).
- Voices dry: **never reverb / echo on voices**. Voice -14 LUFS, music 5 %. No music in the video by default: ambience. TikTok /
  YouTube music they add themselves; an Instagram Reel gets a song from their own list when it's posted (`igaudio`, `instagram.music_auto`). Only skits have music of their own.
- Transitions and wipes are silent. Intro / outro with fades.
- No procedural tail on the catgirl. Every new video = a new episode (editing keeps the file).
- The corner tag ("BOSS: ME") stays off. Captions: white sentence-case phrases, no commas or dashes.
- Better nothing on screen than something wrong; a thing only appears when its line names it. She never holds large objects.
- Story mode on by default. Prefer local AI over cloud; no reliance on either.
- Cameras calm: one camera a line, at most one re-framing in it (method videos: none, one slow drift).
- Imported models first; prebuilt places, props and animations before generated ones. Categories are sorted by hand, no AI.
- Your own "models" (actors) only for their role; everyone else is a generic man / woman with random looks and an own voice.
- Her cat only in her room. Her name: the Characters page.
- Instagram keyword ("comment WORD") in ~30 % of auto-made videos (when `instagram.cta_auto` is on; only Instagram answers it), and a copy without it for the
  other platforms. Trial reel: ticked by default in the 📸 Instagram box, **unticked** by default in 📤 Post everywhere.
- Post to Instagram / Facebook / YouTube / TikTok from the studio, Postiz stays for other networks. Interrupted jobs: ask first.
- The whole studio is intuitive: one clear first step, everyday words, undo. Create = idea + choice, then the editor. Not back: Series, Random / Batch buttons, Custom Video popup. Popups for choices,
  logs only in the job panel and on 🔎 Logs. Emoji become line icons. Dark only.
- Auto-make is a plain on / off switch, no daily limit, pauses on low disk or no AI (`llm.writer_up`).
- Keep the manual way next to every AI helper; AI helpers degrade gracefully when Ollama / ComfyUI are off (only ComfyUI "required" mode fails loudly).
- PowerShell commands. Sub agents, a second one checks.
- **Every session and sub agent is a catgirl** with a name and a job (new = a free name, first in the agent's description or the session title; not a
  character's). She signs her commits: `git commit --author="Name <name@catgirl.email>"` (their domain; git config stays).

Designs: `docs/superpowers/specs/`. Plans, our pages, house rules: `~/git/mindmap`
(one-method = built; **gameplay-tab**: to do 3, the editor; **studio-redesign** = being built).

## Run it

```powershell
python web/server.py --lan  # dev preview: .claude/launch.json studio-dev :8766, studio-check :8767
python pipeline/run_episode.py episodes/<id>.json [--fresh-voice] [--no-render] [--no-tts] [--full-render]
python pipeline/run_episode.py episodes/<id>.json --preview storyboard|rough|blender [--shot N]   # output/previews/
python pipeline/make_set.py [--idea "haunted bakery"] [--where inside|outside] [--style base] [--comfy auto] [--replace <id>]
python pipeline/ready_sets.py build|recipes|list ; python pipeline/stock_props.py previews|art|match|list
python pipeline/feature_tests.py list  # one test video per feature, run in PRODUCTION
python -m unittest discover tests  # before every push
```
- **Restart the server after editing any `.py`** (it imports pipeline modules once; script writing runs inside it. Job processes
  get new code at once). Web files are re-read: reload with `?v=N`. A 404 on a new route = not restarted.
- Blender code without rendering: an episode copy in the scratchpad with `"_no_render": true` builds every scene, writes `timing.json` + `scene.blend`, no frames.
- `--no-render` re-encodes existing frames (not when the shots changed). Judge poses at `"render_res": [540, 960]`.

## Environment (Windows 11, PowerShell)
- **Python 3.15** runs the pipeline and server: stdlib only, no pip deps (except `edge-tts`).
- **tools/voice-venv** (production only) = Python 3.11, chatterbox-tts, torch 2.6.0+cu124,
  faster-whisper, Pillow: `local_tts.py`, `listen.py`, icons, `sprite_cut.py`, `picture_colors.py`. Use `python -m pip`. Without it: Edge voices, no sprites or picture colours.
- **tools/kokoro-venv** = own venv (CPU torch, Python 3.10-3.12), made by `kokoro_setup.py`; never mixed with voice-venv.
- **Blender 5.3** headless, `--factory-startup`, engine id `BLENDER_EEVEE`. VRM add-on `bl_ext.blender_org.vrm` must be enabled
  with `addon_utils.enable(..., default_set=True)` or the importer crashes.
- **ffmpeg** 9 gyan full (libass). GPU RTX 4070 12 GB, shared by Blender, Chatterbox and ComfyUI.
- **Ollama** :11434 (send `"think": false`). Writer = `ollama.model` (`gemma3:12b`, the user's
  and the default), vision `qwen3.5:4b`.
- **Big server** = another Ollama on their network (`ollama.design_url`, switch `ollama.big_server`). Its
  owner swaps models: `llm.big_server_model` takes what's there. Down = this PC.
- **ComfyUI Desktop** :**8666** (else `comfy.find_server`). Pictures = Z-Image Turbo
  (8 steps, CFG 1, no negative prompt). Music = ACE-Step 1.5. 3D = TRELLIS 2 (`model3d.FILES`).
- **Node** + HyperFrames 0.10.44 via `npx` (lock screens). Blender MCP add-on on localhost:9876 for "Open in Blender".

## How an episode becomes a video (`pipeline/run_episode.py`)
1. **Resolve**: character, co-stars, scenes (`new:<place>` sets are made now and written back), animations, cast, set. Voice layers: global < character < episode < shot; another `engine` replaces the earlier ones.
2. **Fact check** for fact kinds and videos with a `source`. **Voice** per line (`tts`, cached in `build/tts_cache` by text + voice, word
   times beside it as `.words.json`; temp name until complete, 0-byte raw = missing). Never clean `build/tts_cache`: old videos
   would get new takes. Beats of one line (`beat_group`) are one take.
3. **Timing**: shot = max(given, lead + speech + `audio.tail_pad`); first + `audio.intro`, last + `audio.outro` / end card. `lead`
   and `talk` are used by lip sync, captions and audio: keep them consistent.
4. **Blender** (`blender_build.py`, one key per frame) -> `build/<ep>/frames`, `timing.json`; one pass per stretch in one set (`scene<N>/`).
5. **ffmpeg**: low-res chain (tint, colour depth, captions as ASS at render size so text is pixelated) -> nearest upscale -> blur /
   fringe / grade / bloom -> scanlines -> grain / vignette / fades / wipes. Sound is mixed in its own pass (`render_mix`).
   -> `output/<ep>.mp4` + `_shots.png`; the old one goes to `output/previous/`.
6. **After**: cover A + B, souvenir, regulars' lines, keyword-free copy (`keyword_copy`), the
   check (`review.check`), and once a redo of shots it flagged (`review.fix_plan` -> `--redo-shots`).
- **Frames are reused** when the picture didn't change: `picture_key` = the episode minus `PICTURE_SKIP` / `SHOT_SKIP`, plus every
  `blender_*.py`, every place's recipe (not her room's souvenirs / season), the animations it can use, named files. A text-only shot field must go in `SHOT_SKIP`
  **and** its copy `VT_SKIP_SHOT` in `web/js/vtimeline.js` (a top-level one: `PICTURE_SKIP` and `VT_SKIP_TOP`). Of `cta` the DM's `message` and `ai` don't count (both copies). An interrupted
  render resumes (`partial.key`, `done.key`); a redo keeps other frames (`redo_keep`, `redo.json`).
- A look / caption option that changes the frames must be copied into the episode in `run_episode` (like `dof`, `glide`,
  `soft_light`, `pickup_rings`): `look` and `captions` themselves aren't in the key.
- `server.remember_look` writes look / captions / branding into the episode at its first render, so old videos don't change.
- Sizes: 216×384 @ 30 fps by default, 4 samples (1 for `sharp_pixels` looks), HD looks have `hd_res`. Previews (env `STUDIO_PREVIEW`) make nothing new, only stand-ins.
- Scripts are English; `translate_episode` (en, lt) translates lines, title, end card; `line_src` keeps the English.

## Script brackets (vocabulary in `catalog.py`, parsed by `direct_lines.parse_directions`)
Every word with examples: the wiki's Script Brackets page (the main ones: README).
- `[camera, move, expression, action mark]` at the line's start (166 built-in animations, `[do:word]` for any action), light words,
  weather / effects (`blender_fx.FX`). `Name: ...` = that person speaks. `[@ place]`, `[@ new:<place>]`, `[@ <set id>]` until the next `@`.
- `[+name verb from_left]` brings someone / something on (verbs of things: `catalog`; people: any animation), styles `ghost` / `shadow`,
  `object` = it's a thing. `[cutaway: x]` = full screen, she's a voice-over; `[show: x]` = explainer model; `[hold:]`, `[sign:]`, `[frame:]`...
- Overlays: `overlays.KINDS`, `off` ends one. Screens: `[phone:]`, `[texts: a / b]`, `[desktop:]`; `[walk_off]` only in method fake-outs.
- Only known words survive the cleanup (`llm_lines._bracket_ok`, `KEYED`): **a new one must be added there** and in
  `parse_directions`. Parts split on commas: no comma inside a header / sign (`texts:` excepted, `_bsplit`); `sfx:` names are read whole.

## Data formats
- **Episode** `episodes/<id>.json`: `title`, `template` (kind), `script` (the text it was directed from), `set`, `start` (mark),
  `character`, `co_stars`, `cast`, `look_preset`, `look`, `captions`, `branding`, `music` (`""` = none), `ambience`, `voice`,
  `language`, `simple`, `cta` `{word, gift, message, ai}` (`ai` = the message is the studio's), `brainrot`, `idea`, `source` (`{url, title, text}`, `null` = none; the page adds `how`, `idea`), `translations`, `hook_style`, `bleep`, `staging`, `to_calendar`,
  `home_bookend`, `outfits`, `set_variant`, `pet`, `shots[]`; a method video's `shape`, `staging`, `drift`, `neon`, `desk_news`, `case_file`, `dress`
  `{place, things[]}`, `taken_off[]` (prop / things removed by hand: a remix leaves them out).
- **Shot**: `line`, `speaker`, `camera` (+`zoom`), `move`, `action` (+`to` mark or `[x, y]`, `at`, `on`, `face`, `times`) or
  `actions[]`, `expression`, `duration`, `beat_group`, `job`, `sfx` (missing = auto, `""` = none), `particles`, `set`, `light`, `events`
  `[{who, do, from?, to?, at?, duration?, sfx?}]`, `cutaway`, `show`, `both` (two-shot), `listen`, `talk_to`, `wipe`, `hud`, `texts`,
  `phone`, `desk`, `seat`, `big`, `act` `{state, word, visual?}` (the prop that acts; `visual` = the 2D picture waiting under it), `want` (an animation to make), `voice`, `visual`, and one field per bracket (`hug`, `hat`, `fire`...).
  The render writes `lead`, `talk`, `word_t`, `mouth`, `line_src`, `visual_on`.
- **Visual** (on its sentence's first beat): `kind` icon / picture / words / number / bars, `word` (its cue), `where` auto / float /
  surface, `side`, `subject`, `text`, `value` `unit` `count`, `bars[]` (`relation` = no figures), `cross`, `file`.
- **Cast** `{name: {type: person|thing, looks, actor?, model_id?, def?, form?, generated?, style?, demo?, held?, label?, act?}}` (`act` = the prop).
- **Set recipe** `sets/<id>.json`: `props[]` (`kind pos rot z scale`), `custom_props`, `marks`, `indoor`, `light`, `palette`, `floor`, `room`,
  `ambience`, `textures`... (`setgen.py`). Metres and radians; camera on the -y side, props face -y.
- **Video** `output/<id>.mp4` + `_shots.png`, `_cover.jpg`, `_cover_b.jpg`, `_check.json`, `_nokw.mp4`; `output/labels.json` = display names.
  Characters, actors, sounds, music: `assets/characters|actors|sfx|music/`.
- Settings: `config/settings.json` over `settings.DEFAULTS`; secrets in `SECRETS` are masked, `SERVER_OWNED` logins are never taken
  from the page. Shared JSON: `settings.write_json` (atomic), `settings.read_json` (broken = copy kept).

## What wins (priority orders)
- **Thing on screen** (`propgen.design`, `resolve_cast`): an imported model that really IS it > stock prop (`stock_props.match`; not
  for a set's built-in kind; a ✅ verified library prop of that exact name wins) > *is it a real thing at all?* (`is_real`, else
  nothing is shown) > imported stand-in (`imported.NEAREST`) > library prop > *one solid object?* (`propwords.not_a_thing`)
  > Made 3D (TRELLIS) > AI shapes. No new sprites (only by hand on the Assets page).
- **Picture on cue**: its `file` > a kept one > drawn > its word > nothing; `where` > the set's board or screen > beside her.
- **Person**: co-star profile > your actor whose name / role fits (`actors.pick`) > generic man / woman (`side_character`).
  Non-speakers may be a posed imported person (`imported.person_def`). A ghost "past self" is her own model.
- **Place** (`direct_places.match_set`): the kind's home places (`templates.HOMES`, when "auto") / ready places and game maps
  (`READY_FIT`) > your made sets > `new:` (made at render). Among close fits the least used lately wins.
- **Animation**: built-in by name or synonym (`catalog.builtin_for`) > one made earlier > made on demand (`animgen.ensure`).
- **Voice**: shot > episode (her only) > actor's own > by gender and name (`actors.role_voice`).
- **Sound**: your own / recorded slot > Openverse recording > synthesised.
- **Look**: episode `look` > `look_preset` > one of `looks_random` > Settings.

## Writer and story
- **Story mode** (`story.simple`, default): `llm_writer.story_script`: plan (`story_editor.plan`: one problem, worse, turn,
  ending, ONE object for `ONE_OBJECT` kinds) -> 4 drafts with example scripts -> knock-out (`best_draft`; `story.varied`, off: plan a draft, marks) -> cleanup
  -> cold read and edit (`story_editor.read` / `edit`: over `WEAK` 25 % lines not following = rewritten, `ROUNDS`) -> `stage` puts the
  object on. Still weak = `weak` + `why`. Off: `generate_script` and the director's automatic extras.
- **The crew** (`crew.py`, off): `ollama.critic_model` judges, `crew.on` = characters, notes in prompts (never off this PC, in traces or skits).
- Too many lines: `llm_lines.shorten` takes them out of the middle, **never the ending** (the punchline).
- Kinds = `templates.TEMPLATES` (21): writer rules, director `pacing`, `EXTRAS` (two on-screen extras a kind), `LIST_KINDS` (no plan), `MADE_UP` (no Wikipedia). A kind is content and pace, never the look. Co-star
  kinds: `randomvid.NEEDS_CO_STAR`. The Script panel writes with the method, the old kinds are under Advanced.
- **The method** (`method.py`, template `method`, `templates.INTERNAL`): shapes; a `job` a line, one `staging` a video
  (`pick_staging`; Desk = `desk.py`), own cameras (`cams_first`: they beat the mood's, no medium / closeup from the AI) + `drift`; `apply` spares `_special_cam` shots. An idea's page only for explainer /
  list. Mystery: `CASE_RULES`, told alone (`told_alone`); `finish`: `dark` (also after a blackout), `show_object`,
  `clear_face`, `scare_end` (a scare ends close on her scared face). Claim: `CLAIM_RULE` = her verdict, then a yes-or-no question alone on the last
  line (`own_question`; not for "A or B?" titles).
- The writer's rules: `llm_lines.writer_system` (`AUDIENCE_RULE`, `SPEECH_RULE`, `MOVES_NOTE`, hook styles). No real example object in a
  prompt: small models copy it (`[show: thing]` too: write `<that object's name>`).
- **Facts**: a script is written from a **source**: the user's link / pasted text (`source.read`), an idea's
  page (`batch.IDEA_PAGES`) or the Wikipedia article `research` finds (`_best_article`; `about_title` for made-up kinds). It wins over
  idea and angle, not the title. The writer reads it all, judge and fixer 3,500 characters (`grounded.pick`). Code checks it
  (`grounded.problems` / `fix`): each number and study must be in it or the title, else the line is rewritten once / dropped. No page,
  or a found one that doesn't answer the title: `GUESS`; the user's own page: `UNANSWERED`. `_covers`: every distinctive title word, whole; the idea's topic is a
  candidate. Auto-made: an unbacked claim becomes her guess (`factcheck.guess_lines`). A `MADE_UP` kind takes **only a source the user gave**.
- `source._clean` turns `[ ]` into `( )`: **a source never brings square brackets into a script**. `source.read` opens only public
  http(s) (checked on the socket). `factcheck` (source first, then Wikipedia; `facts.check` = off) rewrites or drops lines the whole
  page contradicts too. `script_key` without a source stays the old key: **never change it** (the facts DM refuses old videos).
- `llm.NUM_CTX` 16,384 goes with EVERY call to this PC's Ollama (else it reloads the model), **never to the big server**.
- Cleanup: `llm_lines` (`tidy_writer_lines`, `fix_label`...), `llm_writer.first_person` (only lines about herself), `drop_repeats`;
  `HATE` / `EXPLICIT` lines dropped.
- Titles: auto-made: kept when it fits (`batch.title_fits`), else `title_from_script`; at most half ask: `title_forms` turns the
  question after directing. A typed title is never changed. 🪄 Make it better = `script_fix.improve`; `keep_brackets` puts back lost directions.
- Auto-made: `story_editor.CANDIDATES` 3 scripts per video wanted, weak ones never rendered, the judge picks (`batch.choose`).
- AI routing (`llm._chat`): cloud (OpenRouter, `ai.cloud`, off by default, per job text / vision / design, `openrouter.daily_limit`
  $2) > big server (3D design; writing only with `ollama.design_scope` "text"; **never pictures, ComfyUI or voices**: the user) >
  this PC (unless `ai.local` is off). Answers are capped (`MAX_TOKENS` 4096). A slow or dead server is skipped
  for a while (`build/remote_down.json`). Tests patch `llm.chat_json`: keep the routing in `llm.py`.
- **Bars** (meter, HP, dial; not a battery): a bar the AI wrote that changes less than `BAR_SEEN` 15 points goes (`drop_flat_bars`), out of
  10 becomes out of 100 (`out_of_ten`). A Cosy explainer gets HP and dial only when the topic is a danger to **her own body**
  (`body_danger.to_her`, code, unsure = no; `templates.for_writer`). What the user typed stays.

## Director (`autodirect.direct`, re-exports `direct_lines`, `direct_places`, `direct_story`: import `autodirect`)
- Line -> beats of ~4 words -> passes in order. `simple` (Story mode) = `auto_fx` off: no automatic extras (weather only when
  said), AI scene / cast steps, sound cues or cat shots. The script's brackets always run, as do
  `steady_cameras`, `eye_contact`, `gadgets`, `big_events`, `grow_shrink`, `trips` (a fall filmed whole), POV lock.
- Things: `limit_things` (`MAX_VIDEO_THINGS` 3, `MAX_CUTAWAYS` 5, named in its line: `named_in`; exceptions `KEEP_THINGS`), `name_thrown` names what flies,
  `only_full_screen` (a building = one cutaway), `place_objects` beside her, `settle_things` (stay 2 lines), `no_close_holds`, `limit_meters`. Junk, wrong senses,
  metaphors, the set's furniture stay out (`visual_plan`).
- People: only who the script brings on or labels (`bring_labelled`, `enter_before_talking`).
- `MAX_WALKS` 2. First line = a hook close-up with push-in. Talkers face each other (`talk_to`).
- **Moves and faces vary** (`vary_moves`): a pool per mood, a new opening; a grim line (`is_grim`) = all calm. Typed
  ones win; the AI's feeling word on line 1 goes (`free_opening`).
- Big events a line names happen (`big_events`): one a video, no figures or questions, wave / meteor outdoors, calm: blackout only.
- Sit / lie only on furniture (`run_episode.furniture_poses`; floor if said).

## Cameras (`blender_build`: `CAMS`, director: `steady_cameras`)
- Default talking shot = `waist`. One punch in / out after `HOLD_WORDS` 8; `FAR` cameras open a line for one
  beat; every `ANGLE_EVERY` 3 lines another angle. Script brackets win, except over a template camera and over falls.
- `CAMS` offsets are world space (right for her); anyone else's camera is turned by their facing. `_clear_view` / `_wall_clear`
  swing or pull in round props (`OBST`), trees, people, map and room walls.
  A `side` shot where one hides another turns to a front view of all (`turned_apart`). Two-shots turn so everyone is seen; a seated shot never goes behind the seat.
- Modesty limits: `SEAT_CAM_Z`, `JUMP_CAM_Z`, knees together (`SIT_KNEES_IN`), `worm` kept far. `HEADROOM` shifts close shots.
- Close cameras (`CLOSE_CAMS`) never film a walk; gestures that need width stay medium (`ROOMY`); hand gestures have one camera they
  read in (`FRAMED`); a held thing needs waist or wider (`frame_holds`).
- A cutaway hides her; a thing she isn't in must set `cutaway`.

## Captions and overlays
- `run_episode.CAPTION_STYLES`: phrase (default), pixel, boxed, highlight, gradient, game, build, desk. Long phrases split instead of shrinking
  (`fit_chunks`). A kind's `caption_style` applies at the first render. Small styles >= 0.042 H (phone).
- **`build` = Big sentence text** (Text panel, half the auto-made; `sentence_text.py` + `transitions.py`): one switch for captions,
  silent smear / falling-block transitions and status tags. Title card, sound words, most overlays, wipes give
  way (`HUD_OK`).
  Its words never cover a face: `blender_faces.py` measures faces into `timing.json`, `run_episode.text_boxes` adds what else
  has its place (a new overlay too), `_place` finds the spot nearest the middle.
- Overlays: `overlays.parse` -> shot `hud` -> `events` (ASS at render size). Shown when `captions.hud`, `hud_kinds` and the kind's
  `EXTRAS` allow (`hud_always` overrides). Switched-off ones are kept out of scripts (`off_overlays`).
- **Pictures on cue** (`visuals.py`; 3D, so not in `SHOT_SKIP`): picked in the editor or by the method; no switch, no bracket.
  At most 8, only words and numbers she says (`clean`), an explainer's topic once (`topic`); by hand anything; no known names. Z-Image draws, `_check` looks
  blind, two tries; unchecked = never shown. From its word to the sentence's end, min 1.2 s, never over a face or
  cutaway, no big word or card beside it; Desk: a cut from her at its word. Board or screen in the set: camera `screen`, she points. `blender_visuals` never imports `visuals`: `resolved.json` has it all.
- Phone (`phone.py`, lock screens: `hyperphone.py`), desktop (`desktop.py`): made-up apps, no real logos. The watermark moves on call screens.
- **Case File** (`case_file.py`, method, no Desk): top band 0.03-0.127 H minus rows a face reaches; top overlays from 0.14. A
  claim's signs + comment box on its question line, captions under them (keyword video: only `_nokw`).

## Cast and actors
- Main characters = `assets/characters` (co-stars get their own track, `TRACKS`); extra people = actors (`generic` / `rigged` VRoid /
  `imported`), `CAST_TRACKS`. Speaking people always have an actor or a generic body. `characters_named` turns your characters in
  a script into co-stars. `[+<co-star> enter]` = shot `arrive` (`direct_places`); `run_episode` works out who is `away` (strolls, POV, `exit`: no walk).
- Imported people are turned, de-T-posed and lit. With a known skeleton (`blender_people.bones_of`, the 19 Quaternius people) they
  play every animation like a generic guest (`blender_build.ModelRig`). No skeleton (43): the whole body moves (`whole_body`). Others play their own clips. `FROZEN` ones only when named; an actor whose model isn't `LIVING` keeps `still`.
- Guests never snap round: `blender_people.Turn` eases, except as they come on or after a fall. After a hug they step back (`off_her`).
- Regulars (`writer_note`): auto-made videos get one only when the topic fits (`autopick.GUEST_TOPICS`).
- Placement (`blender_cast`): `spot` / `demo_spot` beside her, free of people (`PERSON_R`, `room_for`), props and others, never behind
  someone; big things not behind her; walks go round people (`detour`); arrivals before their line (`first_word`).
- Sizes: held things 0.12-0.3 m on the biggest side (0.42 with writing; big ones sit lower, off her face: `hold_sink`), demo things 0.42-0.9 m (a real animal
  about life-size, 0.3-0.9: `propgen.real_animal`), others real size.
- Seats: measured per prop (`seat_top`, `seat_edge`, `seat_place`; `NOT_SEAT`, two copies: lab benches); one facing away swivels. Her cat: `pet.py`. Her room: `home.py`.

## Closet (`closet.py`, `closet_sew.py`)
- Main characters = **base models without clothes, never drawn as they are**: `resolve_character` -> `closet.dress` (episode `outfits` >
  profile `outfit` > default > `plain`).
- **The clothing is private, never in the repo**: `assets/closet/patterns/`. Changed a pattern = raise its `version`. Nothing explicit.
- Skirts hang and puff (`blender_springs`); limbs keep clear (`arm_room`, `knee_room`).

## Props and models
- **Stock props**: 1,073 built in code (`stock_props.STOCK` + the `stock_*.py` files, each registered in `_merge_more`), one
  palette `PAL`, variants, words; rebuilt from today's code at render (`fix_def`). Never AI-checked or redesigned. Words: the longest
  phrase wins, a phrase belongs to one prop, hyphenated phrases never match; check a place's variant names.
  Round open things are made of boxes: a cylinder is a filled disc.
- **Props that act** (`act.py` = which, when, where; `stock_act.py` = the models): a method video on Stage / On location gets at most one, chosen
  by code from the lines: numbered row (list of 3-5, `ROW_LOOK`) > scale > gauge > thermometer > globe. Never in a
  mystery, fake-out, at the Desk, Face to face or Together. Better none: denials, myths, sarcasm, questions, changes ("20 % more") don't count.
  It rides the explainer path (`move_frames`: only on its word, in its own clip), beside her, never in front; its lines are filmed
  `wide`, nearer; she turns and points to it (`blender_cast.act_spot`), and it goes before a line with another amount (`says_other`). The big words keep off it (timing.json `act_box`); `act` false there = its word never came (`review.act_issues`).
- **Imported** (`imported.py`, index `assets/imported/index.json`): categories = the fixed `CATEGORIES`; new models
  are **Unknown** and, like Building parts, never picked (`NOT_PICKED`) until sorted. `match`: the main noun decides
  (`_main_noun`: a toaster isn't a toaster oven), then what the thing is (`KIND_WORDS`), then where. Real heights: `TYPICAL_HEIGHT` or asked once.
- The index is saved by several processes: never directly, only through `save_index` (lock, merge, backups); `rebuild_index` restores it.
- **Made by AI** (`propgen`): `look_checked` scores a check render (`PROP_PASS` 6, one redesign); ✅ verified by the user overrides.
- **Made 3D** (`model3d.py`): Z-Image drawing -> TRELLIS 2 -> blocky (`blocky_model.py`, 500 faces, 8 colours) -> judged blind -> GLB in
  pack `made_3d`; refused for junk names. A name refused twice waits in `assets/imported/refused.json` until the user retries it
  (Assets -> Props). `propgen._make_model` never raises and stops for the render after 2 refusals, 10 wasted minutes or a timeout
  (`MAKING`): keep both. Its cutaway is dropped only under `SPRITE_BELOW` 3 (the user's choice).
  Flyers have their own record beside the standing one (`flying_copy`).
- **Explainers** (`[show:]`, `design_explainer`): hollow sections + moving parts; a failed one becomes
  a whole Made 3D model or nothing. A model beside her must really be it (`propgen._really`).

## Sets and lights
- **Ready places**: 116 (`ready_sets.PLACES`, checked in at `assets/ready_sets/`), hand-placed with stock props, mirrored / recoloured per
  video (`vary`, not when `fixed_colours`). An edit saves your copy in `sets/`; delete only hides. Theatre Stage (`r_theatre_stage`) has a big screen for pictures;
  cameras look over its seats (`AUDIENCE`). `cafe` / `park` are code; ids stay. 12 have a `NEON_SPOTS` sign spot (method, at night).
- **Dressed places** (`dress.py`, `ready_sets.dress`): On location in an indoor ready place, up to 4 stock props the lines name there stand behind
  her from the first shot: only what belongs in that place and has a free spot. Never her room, the user's edited copy or a mystery.
- **Made sets** (`make_set.create_set`): style `base` (hand-built `set_bases`, default), palette, judged, classic. AI layout ->
  coherent -> new props (max 4) -> view filled -> judged blind -> textures -> preview. A new set never overwrites another id; `--replace` backs up to `sets/.trash`.
- **Wall pictures** (`wall_pictures.py`): cropped, never stretched; checked before use; neon only where it belongs (`neon_fits`).
- **Game maps**: `.bsp` -> `bsp_convert` / `bsp_set`, spot picker `bsp_view` + `mappick.js`. Only maps the user made or may reuse; map
  colours, never their textures. **Pattern worlds**: `opart_set` / `blender_opart`. **Air sets**: `air` + `motion` fall / float, only picked with `AIR_WORDS`.
- **Light**: `LIGHT_KEYS` per shot (sun, ambient, gradient sky + fog together); `blender_lights` = mood lights, place rig (only lights
  the characters), lamps and dark windows (in a mystery also mirrors) at night; `soft_light` off = the flat Classic look.
- **The other three walls** (`full_rooms` lists per kind of place -> `blender_rooms`): recipe `surround`, never `props` - so no obstacle,
  seat or mark - and no shadow; hidden per shot when in the way. A new indoor ready place needs a `KIND` entry. Code that looks for set
  things by object name must skip `around_*` (only dark windows and physics want them).
- Room front + right walls are one-sided (`dollhouse_walls`); ceiling lamps only on `LAMP_CAMS`. Weather never indoors.

## Animation and physics
- Built-ins live in `blender_build` (`a_*`, `ANIMS`) and `animlib` (data: named `ARM` / `HEAD` / `BODY` poses), words in
  `catalog.ANIM_SYNONYMS` and `direct_story.GESTURE_CUES`. A gesture plays, then settles (`settle`, `rest`), varies per line (`vary`),
  one clock over a line's beats (`carry_on`), `LINE_LONG` ones last the line.
- A new gesture must read in silhouette from the front, be picked from rendered variants at 540×960 and pass `clipcheck.py` (put
  `idle` first: a run starts from the T-pose). Motion towards the lens doesn't show; two hands at chest / face read as crossed.
- Her rig HAS finger bones (`HAND_SHAPES`). The elbow only bends forward.
- Her hands stay off her eyes and glasses: `scared` = fists under the chin, `think` = hand on the chin (`hand_to_chin`), other forearm across her
  tummy, no talking hand in `think` / `kneel`, seated too (`test_eyes_free.py`).
- `idle` = `a_stand`: everyone bounces, she sways on her happy lines, smaller in close-ups and calm kinds. Plain `a_idle`: seated,
  in the air, sad / scared / angry, macro / selfie, `SERIOUS`, big events.
- Lip sync: size from loudness (`mouth_track` -> shot `mouth`), shape from word times (`mouth_at`, `talk_mouth`).
- `blender_physics`: flung / tipped THINGS run in Blender's rigid bodies; people keep arcs.
- Made on demand: `animgen` (Ollama writes, vision scores, `PASS` 5). `animlib.NOT_ACTIONS` are never made.

## Sound and voice
- Engines: `local` (Chatterbox clone, Whisper QA), `kokoro`, `edge`, `elevenlabs`, `windows`. Other languages:
  Edge. `speakable` lower-cases shouted words (`SPELLED` abbreviations stay).
- Mix: music + ambience ducked under speech (`duck_mix`); one fixed gain to -14 LUFS (`measure_lufs`) + limiter;
  `dead_air` checks it, one redo. Never one-pass `loudnorm`.
- Effects (`sfx_events`): trigger words (none for the meow), actions, arrivals, a fall's `thud`; `cue_events` (not in Story mode).
  `episode_sounds` decides: one sparkle a video, the studio's own off a line's first letters. `sfx.level_gain`: equally loud.
- Openverse: only `license=cc0`, its title shares words with what was asked; source kept.

## Checks after a render (`review.py`)
- Warn: she's missing / covered, empty picture, captions over a face for 0.5 s (`caption_issues`), lost or < 1 s cutaways, huge held things, silence, contradicted facts,
  stream lengths. The rest is info. Every picture finding is asked twice (grid, then alone). Shots with another speaker's camera aren't "she's missing". The redo
  runs once and only for single-place videos.

## Posting, calendar, stats, auto-reply (tests send nothing)
- `schedule.PLATFORMS` -> posting script: Instagram `igpost.py` (song: `igaudio.py`), Facebook Page
  `fbpost.py` (video or Reel), YouTube `ytpost.py`, TikTok `ttpost.py`. Records in
  `output/<platform>.json`. `schedule_web.loop` is the clock; late > 12 h = missed. 📤 Post = `post_all` (popup `POST_TO`, default `POST_ALL`: without TikTok).
- The user's Instagram token is an "EAA..." Facebook-login one: Graph via graph.facebook.com, private replies on
  `<IG id>/messages` (never `me`), needs `instagram_manage_insights` for stats. Instagram fetches the video from a **Zipline** link
  (direct uploads failed); "IG..." tokens can't use music. `renew_token` should renew tokens by itself.
- "Maybe posted" is recorded before publishing, shown as that everywhere (never "posted" or "failed") and never re-posted by itself. A trial reel is never silently posted as a normal one; a hand-picked song that's refused stops the post.
- **The "text" DM tells a little secret** (`dm_secret.py`) when it has no message of the user's (episode, else Settings): written from title and script when the
  video is made or directed, else at the first comment, saved in the episode, one for everybody. No AI, or a real person in
  the video = one of 24 built-in `SECRETS`. Nothing about the commenter goes to the AI. A new script drops the AI's, never the user's own.
- Auto-reply (`igreply.run_once`, loop in `autoreply_web`): one reply per comment ever (saved before each send), records pruned after `KEEP_DAYS` 90,
  `forget` on request. The public privacy page (outside this repo) promises that: keep it true. `docs/meta-app-review.md`.
- `igreply.file_for` gives `<name>_nokw` (`keyword_copy`) to every platform but Instagram. The "facts" DM links Wikipedia, any other page only by name (`_where`).
- Stats: `stats.py`, straight from each platform, never Postiz. `learn.py`: one score over all platforms, posts from 3 days old; only a `sure` value (8+ videos, `PROOF`) is a finding on
  the page or steers idle / weekly videos (kind, hook, length: `autopick.learned_lines`; best scripts: `examples.best`), never hand-made ones.
- TikTok: uploads <= 64 MB are ONE chunk, drafts take no caption (copied on the TikTok page), 5 pending a day. Direct posts: `tiktok.direct` (off) asks for
  `video.publish`; `ttpost.direct_problem` wants choices, consent, account and the exact file, `creator_problem` asks TikTok again at post time, one
  waiting per video (`schedule.no_second_direct`). Never pre-tick or pre-choose anything in that box (TikTok's rules).
- YouTube: upload quota per Pacific day (`quota`), a cover needs a verified channel.
- Postiz (`postiz.draft`): Discord drafts get a Zipline link (`discord_link`). Wikipedia and Meta limit bursts: keep the gaps (`GAP`).
- **No spoilers** in titles and post texts: the AI sees only the opening (`split_ending`; titles: the rest as SECRET), `no_spoilers` drops what tells it.

## Ideas and auto-make
- `ideas.py`: free sources (Trends, News, Wikipedia, NASA, holidays, Bluesky, Hacker News, YouTube with a key, Reddit via the user's
  Redlib or Arctic Shift) -> `BLOCK` words -> AI picks -> `assets/ideas/ideas.json`. `name_problem` drops brands, the catgirl herself.
  NSFW Reddit posts stay (the user's choice; `BLOCK` minus `ADULT_OK`). Never their Redlib address in the repo. Reddit first (`weekly.PREFER_SOURCES`). Own statement -> outlines (`from_statement`), `invent`.
- 🌙 `server.idle_loop`: `automake.py` plans three videos ahead (`build/automake.json`, true `why`), one a round; method and old kinds
  in turn, counted when tried; the user's ideas next. It and the weekly `plan_loop` (method after 3 approvals) -> `batch.py` through the studio's API.
- `weekly.pick`: the kind made least lately FIRST, then an unused idea that suits it (`fitting_kinds`, word rules on the
  TOPIC; `SERIOUS` = no comedy; `by_hand` ideas keep theirs), else `randomvid.KIND_TOPICS` (then `ideas.invent`): a new picky kind
  needs both. Half `build` captions (`wants_sentences`). `PUT /api/idle` changes only `idle.on`. `to_calendar` = onto the calendar.

## Gameplay (`gameplay.py`, `commentary.py`, `gameplay_host.py`, `steamrec.py`, `gamenames.py`, `listen.py`)
- An upload (any size, goes on after a break) or a Steam recording (Steam's folders are **only read**, never one on the network) ->
  `recordings/<id>/` -> job `gameplay.py make`: measure, hear, look (stills), choose, crop, cut -> `output/gameplay_*.mp4`: 9:16, no VHS
  filter, no episode, not in `learn.py`, post texts without AI. Any AI step may fail: then the measurements choose.
- **Her in the corner** (`hosted`; "No one" = without): `commentary` looks at the finished cut and writes (she plays, or teases the user; 3 drafts, a judge, a check a line; unsure or
  maybe a name = one of `REACTIONS`) -> `gameplay_host`: voice, timing (never before it's shown), Blender, laid over. Whatever fails: the cut without her, the check says so.
- **The crop follows the player in every game** (the user): `follow` asks for a box about once a second (1024 px stills), `_camera` moves
  calmly; seen through the eyes = the middle; no AI = `crop_x`. Replays aren't play. A line about every 4 s (`EVERY`; the user: talk more).
- **Look C (the user's choice, keep the size)**: thighs up at the bottom edge, 5×5 pixels, rendered big and shrunk. Episode flag `overlay` = only her,
  see-through: what is added after the set is built would not be hidden. Shot `glance` = she looks at the game.
- The user never talks in recordings: she's the only voice, the game's sound stays, quieter under her. **Her lines only through voices on this PC** (`OFFLINE`, else Windows).
- The same `--key` with the same choices goes on from `build/<key>/`: `parts.json`, `game.mp4`, `comments.json`, `her/`, `made.json`.
- **Footage, and what was seen or said in it, goes only to this PC's own Ollama** (`llm.only_here`: no cloud, no big server; for
  jobs, not the server). **Stills are never kept** (disk, logs); what was seen or said, the hint and her lines are never logged (`llm.unkept`; the hint isn't in the job's command).
- Other players' names: the user's places (`recordings/boxes.json`) > `READY` > the usual corners, blurred BEFORE the crop. Single
  stills of the chosen parts: menus, lobbies, black, lists of names go; what can't = blurred all over. Names over heads aren't caught:
  the check says so unless the places are the user's and every still was answered.
- The studio never deletes a recording; removing = `recordings/.trash`.

## Skits (`skit.py`, `skit_*.py`, page `skits_web.py` / `skits.js`)
- No episode: idea or none + second character -> `skits/<key>.json` -> `skit.py write` / `make --key`. Never written twice; one key runs once. "Other pictures" = new seed.
- **Writer** (`skit_writer.SITUATIONS`): jokes built by hand, the AI fits one, else the idea is its own story.
- `skit_story.mend` makes any story filmable; lines the user typed (`typed`) are never cut.
- **The idea and lines stay in the files**, never in commands, logs, trace; the title may be seen.
- **Touches** (`skit_touch.py`, `skit_story.TOUCHES`): a silent last scene; kisses only if the pair may (`persona.py`: sheet, relationships), none if the idea says no. `texts` = bubbles.
- `skit_beats`: every moment seen AND heard, once; cuts on a 120 bpm beat. No file named `blender_*`.
- Skirts: no crouched walk, a lap blanket, no open kneeling.
- No song added on Instagram, not in `learn.py` (`stats.NO_SCRIPT`).

## Web app, jobs, logs
- `web/server.py` = stdlib HTTP + queue: four lanes (`LANES`: render, scene, other, post), one at a time each, `PROGRESS` lines
  from jobs (named after the video, never its file).
  API areas in `*_web.py` (`AREAS` / `ROUTES`; `import server as SV`). PIN cookie (`config/cookie.key`), not on localhost, foreign Origin / Host refused.
- Job control: move / stop / pause (`proctree`). Gaming mode (`gaming.py`) freezes all but `LIGHT` jobs: in jobs, limits use `awake`, never `time.time()`. After a restart open jobs are offered again (`jobsave`, posts unticked).
- `web/js/*.js` = plain scripts in one global scope, order in `index.html`, `boot.js` last. Dialogs: `openModal`, `uiConfirm`,
  `uiPrompt`, never the browser's. Long lists: `pageSlice`; rare things: `wordMenu`. Nothing scrolls sideways at 375 px. `UNSAVED`, `redrawOpen`, old episode save = 409. Copy: `copyText` (no clipboard on http).
- Settings: 6 sections (`S_NAV`) of parts (`S_TABS`; `room` = Characters). Jumps: `openSettings`.
- **Closet** (`closet_web.py`, `outfit_pick.py`): VRoid models' pictures only as `shown.py` allows.
- Create: `#create` = box, 4 cards, ideas (`look=1`: no job); `~talk`, `~empty`, `<id>` = `editorPage`, `veTimeline`, `scriptPanel`; no shots = `ve-start`. Shots' words: `names.js`; cut / move / join: `vzKeep`.
- The clip's Method box (`method.js`) also changes or removes the prop (`act*`) and the room's things. **A save is never refused because of
  them**: `episode_edit.mend` takes out what can't be shown and says so.
- **3D view** (`shot3d.js`, `shot3d_web.py`): `shot_export.py` opens one shot (the render's `scene.blend` when nothing changed since, else
  `--preview 3d`), `shot_read.py` writes every place at every frame to `build/shot3d/` and checks itself: over 2 px off = never shown.
  The browser works out no movement. After a change: `shot_measure.py` (no render). Next: the 2027-01-01 design.
- **Speed**: `settings.glance` (**never change what it returns**), `videos_web.warm_up`, `build/thumbs`, gzip + ETag.
- The server writes episode files under `igreply.EP_LOCK` (the auto-reply writes there too).
- Look of the app: `style.css` `:root` colours, Inter / JetBrains Mono / VT323 from `web/fonts`. One lavender accent, amber
  (`--accent2`) for warnings and running jobs, no gradients / glows / uppercase, weights 400 / 500. A new emoji = an entry in `EMOJI_ICON`
  and `ICON_SVG`. Look pictures: `look_previews.py` after changing a preset;
  its chain copies run_episode's final encode.
- 🔎 Logs: `studiotrace.event` -> `logs/trace/`, daily `logs/server-*.log`, `logs/jobs/`.
- Update button (`update_web.py`): only `git fetch` + `pull --ff-only`; never a reset, stash, clean or checkout.

## File map
Each file's promise: the `EGM.md` files. Not named above:
- `llm.py` (AI routing; re-exports `llm_lines` rules + cleanup, `llm_sets` plans, `llm_writer` scripts, titles), `examples.py`
  (`assets/examples/starters.json`; the user's own list wins). `blender_*.py` run inside Blender.
- **web/** `server.py`, `make_web.py` (write, direct, preview, remix), `videos_web.py` (episodes, render, videos, posting), else a `<page>_web.py`;
  `watchdog.py` (`logs/hang-*.txt`), `viewer.html` (a set in 3D).
  **web/js/**: a file per page, `core.js` (helpers, job panel), `editors.js` (pickers), `boot.js` (router).

## Gotchas
**Tooling / Windows**
- No patches through bash heredocs with backslashes (`\n`, `\b` turn into real characters): Write or Edit. Files are CRLF.
- PowerShell adds a UTF-8 BOM: read JSON with `utf-8-sig`. No long `python -c`.
- Windows can't replace an open file: retry (`write_json`). Two writers never share one temp file name; a broken JSON list is never read as empty.
- Application Control can block voice-venv DLLs: report it, no workaround.
- Jobs start with `NO_WINDOW` and `stdin=DEVNULL` (else every child opens a window).
- HTTP headers are Latin-1: `encodeURIComponent`. A MutationObserver only writes on a change (else a freeze). `.empty` is global CSS.

**ffmpeg**
- `blend` multiply on `gbrp` (YUV turns green); `bandpass` needs `width_type=h`; escape commas in expressions.
- Never a bare `apad`: `apad=whole_dur=<length>`, on **every** audio input (amix ended with its first input). ffmpeg gets `-nostdin`.
- `loudnorm` outputs 192 kHz: resample.
- ASS has no vertical gradient (clipped copies instead); libass wants the legacy font name (`fonts.py`).

**Blender**
- `prim()` copies a cached mesh, no operator: a new object's `matrix_world` is only right after `view_layer.update()`.
- 5.x: `use_nodes` only when there's no node tree; `action.fcurves` is gone; socket names differ by version (try both). Look at
  stderr too. An unknown animation, camera or mark stops the render.
- AI parts are at least 2 cm thick (stock 1.5 mm): text or pictures on a face sit further out.
- A generated image: colour space BEFORE pixels (after = black).
- Transparency: dithered alpha at 1-4 samples = speckles: hard cut-out for hair / clothes, `BLENDED` for glass, ghosts, shadows.
- Key BOTH ends of an on / off span; Blender eases between keys. A fresh bmesh mesh has no material slot.
- VRoid: T-pose, arms down by `arm_down`; bone parenting needs `matrix_parent_inverse`. A text's size is 0 before it's drawn.
- Springs need small steps (`Smoother` <= 1/96 s, `blender_springs` >= 48 / s): at 2 fps fixed steps blew up.
- `TRACK_TO` keeps the horizon; tilted cameras use `DAMPED_TRACK`.

**Framing / layout**
- The 9:16 wide shot sees about |x| < 0.36·(y + 6), a medium shot ±1.5 m beside her: important props go in `showcase`.
- `blender_cast.spot` reserves its place (`TAKEN`): peeks need `claim=False`. Side zones use `@` (`far@left`).
- Walks go round `OBST` (`_route`); marks are pushed out of props.
- A one-shot turn (seat, hug, lying) must end with its shot, or every later camera sees her back.

**AI models**
- Models invent names, return objects for strings and drop JSON keys asked last: check types, the important key first. Small vision
  models: blind, simple yes / no, decide in code.
- Z-Image writes fake letters unless told "no text", ignores hex colours (`comfy.colour_word`), and draws what you forbid.

## Status and open items
- Posting runs live in production; learning (`learn.on`) is off there.
- **No real run on record**: a prop that acts with a real voice, a dressed place, a claim's signs, a secret sent as a DM, a public TikTok direct post (needs an audit), Instagram token renewal and music, the Discord webhook, YouTube Analytics numbers,
  ElevenLabs, MDL converters, Lithuanian by a human, a real `.bsp` map, auto-make's plan, resuming after a reboot, dressed bases in a full video.
