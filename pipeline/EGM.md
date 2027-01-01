# pipeline — script to finished Reel

## Overview

The pipeline is a set of plain Python modules, Python standard library only (plus `edge-tts`). Some of them are also command-line scripts. Together they turn a short script into a vertical 1080×1920 video, then post it and track how it does:

1. The **writer** (`llm_writer`) writes the script.
2. The **director** (`autodirect`) turns it into shots.
3. **`run_episode`** renders the video:
   - resolves the character, cast, scenes and cutaways;
   - records the voice;
   - builds and renders the frames in Blender (`blender_*.py`);
   - captions and encodes with ffmpeg;
   - makes the cover and runs the check.
4. **Posting modules** publish the video or make drafts: Instagram, Facebook, YouTube, TikTok and Postiz.

Modules that run inside Blender (`blender_*.py`, `prepare_character.py`, `*_preview.py`, `imported_probe.py`, `stock_preview.py`) import `bpy`. Every other module runs under the system Python 3. `local_tts.py`, `sprite_cut.py`, `picture_colors.py` and `listen.py` run in the separate `tools/voice-venv` Python, `kokoro_tts.py` in `tools/kokoro-venv`.

The web server is documented in [`../web/EGM.md`](../web/EGM.md). It imports these modules and starts their command-line scripts as jobs.

## Interface

### Render

| Module | Entry points |
|---|---|
| `run_episode.py` | CLI `run_episode.py [episode] [--no-tts] [--no-render] [--full-render] [--fresh-voice] [--say TEXT] [--character ID] [--out] [--no-keyword] [--preview storyboard\|rough\|blender [--shot N]]` [run_episode.py:main]. Steps: voice and timing → `resolved.json` → Blender per scene → captions and ffmpeg → shot sheet → cover → check → copy without the keyword. Also importable:<br>• `resolve_character`, `resolve_co_stars`, `resolve_cast`, `resolve_scenes`, `resolve_cutaways`, `resolve_animations`<br>• `tts` (`trace=False`: not a word of it in the logs), `prefetch_local`, `word_starts`, `write_captions` (`CAPTION_STYLES`; `side` in the look = the free space beside the rows)<br>• `run_blender`: `blender_build.py` on a resolved episode → its exit code and all it said<br>• `picture_key`, `frames_complete`, `render_mix`, `keyword_copy`, `embed_set`<br>[run_episode.py:resolve_cast,tts,write_captions,picture_key,render_mix] |
| `blender_build.py` | `blender -b --factory-startup --python blender_build.py -- resolved.json frames_dir [scene.blend]` [blender_build.py]. Holds `ANIMS`, `CAMS`, `LIGHT_KEYS`, `OBST`, `TRACKS`, `CAST_TRACKS`, `VRoidRig`, `build_track`, `fix_faces` and `seat_place`. It passes its globals to the other Blender modules as one namespace. Per-episode flags: `_no_render`, `_still`, `_export_glb`, `_resume_frames`, `_head_track`, `samples`, `overlay` (only the main character, on a see-through background; the set's lights stay). Shot field `glance`: how far head and eyes turn to the side, > 0 = the left of the picture; missing = no change [blender_build.py:see_through,look_at_game]. |
| Blender helpers | One module per job:<br>• `blender_sets.build(recipe, helpers)` and `make_thing`: sets and props<br>• `blender_keys.key`, `flush`: one key a frame, written together<br>• `blender_hems`: `TILT_DEG`, `NEAR`, `least` (how steeply a camera may look up at a hem), `Edge` (where that is, from the bones); no `bpy` at import; **`look_under(scene, camera, people, made)`: what a camera sees under skirts in this frame, for whom, how many pixels ([] = nothing): the one check for videos, moved cameras and skits** (any armatures, no globals; only shorts, underwear or a bare bottom for a lens lower than the skirt's edge; skin, legs, swimsuits and looks from above or in front don't count); `Under`, `Now`, `rise`: the same from the bones, fast, for finding a place. `lift`: moves the cameras of a built scene a little, everybody's face stays to the lens, else the log says STILL<br>• `blender_cast.build`: the cast; `spot`, `demo_spot`, `offstage`, `detour`<br>• `blender_fx.build`: particles; `FX`, `effective`<br>• `blender_fire.build`, `blender_puff.build`<br>• `blender_hats.build`/`write`<br>• `blender_lights.build`/`place_rig`<br>• `blender_opart.build`/`animate`<br>• `blender_detail.apply`: material detail<br>• `blender_models.load_model`: obj/fbx/blend/glb<br>• `blender_people`: guests: `Turn`, `bones_of` (no `bpy`)<br>• `blender_springs.Springs`: hair, skirt, chest; `lap_drop`: how far a hem goes down to lie on a lap<br>• `blender_physics.add`/`run`: flung and tipped things<br>• `blender_events.build`: the big events (wave, blast, meteor...)<br>• `blender_rooms.build`/`hide`: a room's other walls<br>• `blender_faces.measure`: where every face is on screen, into `timing.json`<br>• `blender_void.apply`: a fake-out's black stage and walk-off<br>• `blender_live.open_shot`: a shot in the Blender that's open<br>• `blender_visuals.build`: pictures on cue, from the shots' `visual_on` only<br>[blender_sets.py:build, blender_cast.py:build, blender_fx.py:build, blender_models.py:load_model] |
| `progress.py` | `report(frac, stage)` prints `PROGRESS <0-1> <stage>`. Also `quiet()` and `FrameWatcher` [progress.py:report] |
| `studiotrace.py` | `event(kind, title, job=None, **data)`, `source(name)`, `step`, `save_image`, `read`, `prune(days=30)` [studiotrace.py:event,source,read,prune] |
| `visuals.py` | Pictures on cue (`shot["visual"]`). CLI `visuals.py draw <json>` prints `VISUAL=`. Importable: `choose`, `clean`, `draw`, `prepare`, `surfaces`, `set_times`, `film`, `stand_by`; `KINDS`, `MAX_PICTURES` 8 [visuals.py:choose,clean,draw,prepare,set_times] |
| `sentence_text.py`, `transitions.py` | Big sentence text (`captions.style` `build`): `plan`, `ass_lines`, `sparkles` (where the video's one sparkle may play); the silent transitions `cuts`, `smear_filters`, `block_lines` [sentence_text.py:plan, transitions.py:cuts] |
| `hyperphone.py` | The phone's lock screen drawn by HyperFrames: `lock_overlays`, `render` [hyperphone.py:lock_overlays] |
| `look_previews.py` | CLI: an example picture of every look preset in `web/looks/` [look_previews.py:make] |
| `clipcheck.py` | CLI `clipcheck.py <animation>...`: do her hands go through her body [clipcheck.py:check] |
| `overlays.py`, `desktop.py`, `phone.py` | Screen overlays (HUD, desktop, phone). `parse`/`events` make the HUD's ASS subtitle lines. `filters`/`ass_lines` make the desktop and phone modes [overlays.py:parse,events, desktop.py:filters, phone.py:filters] |
| `cover.py` | CLI `cover.py <episode> [--shot N]`. Importable: `make`, `candidates`, `pick` [cover.py:make] |
| `review.py` | CLI `review.py <episode.json>`. Importable: `check(...)` returns the list of issues; also `pace`, `real_cuts` [review.py:check] Also `caption_issues` (captions over a face, a warning) and `act_issues` (the prop never moved, a note). |
| `factcheck.py` | CLI `factcheck.py <episode.json> [--fix]`. Importable: `check_episode`, `fix_lines`, `guess_lines` (auto-made: an unbacked claim becomes her guess), `applies`, `given`, `script_key`, `relevant`; `TEMPLATES`, `MAX_CLAIMS` 12. A video with `source` is checked too: each claim against the source first (`from` `yours`), then Wikipedia (`from` `wikipedia`) [factcheck.py:main] |
| `source.py` | What a script is written from. `read(given)` takes a link or pasted text and returns `{url, title, text}` (`url` `""` for text; `cut` when pasted text was longer than `MAX_TEXT` 20,000). `name(src)`, `Unreadable` (its message is shown as it is). CLI none [source.py:read] |
| `grounded.py` | Checks a script against its source, in code. `problems(lines, text, title)`, `fix(...)`, `pick(text, claim)` (`LIMIT` 3,500), `note`, `Picked`, `GUESS`, `NO_FACTS` [grounded.py:problems,fix] |
| `gif.py` | CLI `gif.py <input> [--out --width --fps --colors --dither --max-mb]` prints `GIF=` [gif.py:main] |
| `sfx.py` | CLI `sfx.py` (synthesises the built-in sounds again). Importable: `SLOTS`, `trigger`, `suggest`, `generate_sound` (a recording from `openverse.py` first, else a synth), `add_custom_slot`, `level_gain` (the dB that make every effect equally loud) [sfx.py:SLOTS,level_gain] |
| `openverse.py` | `find`, `fetch`: CC0 recordings only [openverse.py:find,fetch] |
| `music_gen.py` | CLI `music_gen.py --style --seconds --bpm --engine auto\|ace\|synth --name` prints `MUSIC=` [music_gen.py:main] |
| `local_tts.py` | voice-venv CLI `local_tts.py jobs.json`: Chatterbox, then a faster-whisper check [local_tts.py] |
| `kokoro_tts.py`, `kokoro_setup.py` | kokoro-venv CLI `kokoro_tts.py jobs.json`; the setup script makes that venv [kokoro_tts.py:main, kokoro_setup.py:main] |

### Director

| Module | Entry points |
|---|---|
| `autodirect.py` | `direct(script, set_name, start, cast, scene_policy, speakers, beat_words, …)` returns `{start, shots, cast}`. It re-exports every name of the three modules below [autodirect.py:direct] |
| `direct_lines.py` | One line at a time: `parse_directions(line, marks)`, `mood_of`, `action_of`, `cast_kind`, `cast_style`, `tidy_line`, `label_speaker`, `bring_labelled`, `expand_beats_grouped` [direct_lines.py:parse_directions] |
| `direct_places.py` | `match_set(place, sets, policy)` returns a set id or `new:<place>`. Also `auto_set`, `add_scene_plan`, `add_cast_plan`, `tidy_events`, `is_abstract` [direct_places.py:match_set] |
| `direct_story.py` | Passes over the finished shots. Among them:<br>• `story_weather`, `held_things`, `show_topic`, `place_signs`, `framed_pictures`<br>• `limit_things`, `settle_things`, `no_close_holds`<br>• `gestures`, `vary_moves` (another move and face per line), `used_openings`, `eye_contact`, `face_closeups`, `hugs`, `couch_date`<br>• `walk_and_talk`, `vibe`, `emotes`, `reactions`, `conversations`<br>• `auto_header`, `place_objects`, `steady_cameras`<br>[direct_story.py:show_topic,steady_cameras] |
| `templates.py` | `TEMPLATES`: 21 kinds of video plus the internal `method` (`INTERNAL`: no kind to pick for an idea; auto-make plans it by style). Also `DEFAULT` `what_if`, `get`, `as_list`, `pacing(tid, beats_on)`, `wants_game`, `wants_facts`, `MOOD_KEYS` [templates.py:TEMPLATES,pacing] `for_writer(tid, title, idea, source)` gives the writer a kind's rules and extras for this topic. |
| `visual_plan.py` | `apply(lines, beats, visuals, log, title)`. Also `thing_name`, `key_of`, `is_junk`, `is_vague`, `is_metaphor`, `is_furniture` [visual_plan.py:apply] |
| `catalog.py` | The shared vocabulary:<br>• `ANIMS`, `EXPRESSIONS`, `CAMERAS`, `MOVES`, `LIGHTS`, `CAST_VERBS`, `PARTICLES`<br>• built-in `SETS`, `SET_STYLES`<br>• `all_sets()`, `set_kind(r)` (ready, map, pattern or made), `as_dict()`<br>[catalog.py:all_sets] |
| `animlib.py` / `animgen.py` | Animations stored as data: `library`, `validate`, `aliases`. `animgen.ensure(word, line)` and `make`. CLI `animgen.py make <name> [desc] \| gifs [--redo]` [animlib.py:library, animgen.py:ensure] |

### Writer and AI

| Module | Entry points |
|---|---|
| `llm.py` | `chat`, `chat_json`, `job(kind)`, `LocalOff`, `openrouter_chat`, `big_server_model`, `spend_today`, `over_limit`; `MAX_TOKENS` 4096; `NUM_CTX` 16,384, sent with every call to this PC's Ollama and to no other server. `only_here()`: calls inside go to this PC's own Ollama or raise `LocalOff`; use it in a job, not in the server. `unkept()`: the trace keeps of the calls inside only that they happened and their rules, not what was asked or answered. It re-exports `llm_lines`, `llm_sets` and `llm_writer` [llm.py:chat,chat_json] |
| `llm_writer.py` | `story_script` = Story mode (the default): a plan, drafts judged in pairs, a cold read (`story_editor`). Else `generate_script(..., source=None)` runs in this order: the source (given, or `research`: a Wikipedia article picked from a list) → plan → 2 scored drafts → cold read → review → `grounded.fix`; it reports the source it really used. Also `plan_script`, `score_script`, `review_script`, `polish_script`, `translate_lines`, `generate_titles`, `rank_titles`, `social_copy` [llm_writer.py:generate_script] |
| `method.py` | The method (part 4): `SHAPES`, `SHAPE_KIND` (the old kind underneath), `SHAPE_RULES`, `pick_shape` (a counted title = list, a co-star = conversation, else one AI call; anything wrong = story), `tools_for`, `cap_places`, `one_status`, `keep_shows`. `generate_script(kind="method")` uses it and reports `shape`. Directing: `stage` (jobs, `score`, `pick_staging` over `READY`: stage, on location, face to face, together, desk), `finish`, `drift`, `void`, `at_desk`; the editor's `apply_job`, approvals `approve` / `ready` [method.py:pick_shape,stage,finish, llm_writer.py:_shaped] Endings: `scare_end` (a mystery's scare), `CLAIM_RULE` / `claim_rule` / `own_question` (a claim's verdict and question). `finish` also adds the prop that acts. |
| `act.py`, `stock_act.py` | Props that act (part 7). `plan(shots, shape, staging, title, set_id, cast, asked, pics)` picks at most one prop and its moves, in code; `def_for`, `moves_of`, `in_place`, `stand` make it for the render; `check` / `mend` for a save; `CAMS` = the stagings that may have one, `ROW_LOOK`. The six models are stock props in `stock_act.py` [act.py:plan,def_for,moves_of,mend] |
| `dress.py` | Dressed places (part 7): `plan` finds up to `MAX_DRESS` 4 stock props the lines name and a free spot for each; `check` / `mend` for a save. `ready_sets.dress` puts them in the recipe [dress.py:plan,mend] |
| `dm_secret.py` | The little secret of a comment keyword's DM: the AI's, checked in code, else one of the built-in `SECRETS` (always the same one for a video) [dm_secret.py:SECRETS,problem] |
| `body_danger.py` | `to_her(...)`: is the topic a danger to her own body (then a Cosy explainer gets an HP bar and a risk dial). Rules in code, unsure = no [body_danger.py:to_her] |
| `story_editor.py` | `plan`, `plans` (one a draft, `story.varied`), `stage`, `read`, `edit`, `best_of`; `CANDIDATES` 3, `WEAK`, `ROUNDS` [story_editor.py:plan,read,edit] |
| `script_fix.py` | 🪄 Make it better: `improve`, `keep_brackets` [script_fix.py:improve] |
| `llm_writer.py:_own_words` | A draft with a line of an example script is written again without the examples, and so is all that follows: one more draft a video at most [llm_writer.py:copied,_own_words] |
| `crew.py` | Who does which part of a video (`ROLES`), the critic's own model (`critic`: missing or online = the writer's), the text before a role's prompt (`brief`), its notes (`notes`, `remove`); `unseen` keeps the notes out of the trace, `working` tells the job's line. Off by default [crew.py:critic,brief,notes] |
| `examples.py` | The example scripts the writer imitates: `load`, `save`, `pick`, `note`; `best` = your own best-scoring scripts, only for videos made without you while learning is active [examples.py:best] |
| `case_file.py` | Part 6 Case File: `kind_of` (mystery / claim / None, real cases out), `plan` (ending, signs), `strip_names` / `unnamed` (a mystery idea's names out), `signs` / `sign_lines` (a claim's two signs, comment box). No bar at the top any more [case_file.py:kind_of,plan,signs] |
| `desk.py` | Part 5 Desk: `backed` / `cards` (numbers said that the source has: the Desk's score), `plan` (mood, fact cards on shot `fact`, ticker and label in `desk_news`; one AI call, calm when it fails), `card_of` (checked again at render), `bands` / `ass_lines` (label, cards, ticker as ASS at render size), `translated`; the editor's `serious`, `retune` (the mood's acting again), `typed_ticker` [desk.py:plan,card_of,ass_lines,retune] |
| `llm_lines.py` | `writer_system`, `HOOK_STYLES`, `pick_hook_style`, `fix_label`, `tidy_writer_lines`, `limit_nya`, `fix_self_names`, `off_overlays`, `drop_off_overlays` [llm_lines.py:writer_system] Bars: `drop_flat_bars`, `out_of_ten`, `overlay_kinds`; too long: `shorten`. `free_opening`: the AI's own feeling word off its first line. |
| `llm_sets.py` | `design_set` (from text or a picture), `make_coherent`, `make_theme`, `find_cast`, `find_scenes`, `place_for_title` [llm_sets.py:design_set] |
| `awake.py` | `clock`, `run`: time limits that stand still while a job is paused |
| `comfy.py` | `find_server`, `status`, `txt2img`, `object_sprite`, `texture_set(mode required\|auto)`, `floor_prompt`, `colour_word` [comfy.py:texture_set] |
| `model3d.py` | CLI `model3d.py <kind> [looks] [out.glb]`. Importable: `make`, `ready`, `missing_files` (TRELLIS 2 through ComfyUI) [model3d.py:make]. `blocky_model.py` runs in Blender: the painted mesh becomes a few hundred flat faces in 8 colours |
| `learn.py` | `model`, `choose`, `rank`, `report`; `DIMS` (kinds, stagings, places...), `PRIOR` 3. One score a video over every platform it is on, posts under `GROWN` 3 days left out; `sure` = more than luck, only those steer [learn.py:scores,lifts] |

### Sets, props and models

| Module | Entry points |
|---|---|
| `make_set.py` | CLI `make_set.py --idea --where --light --seed --name --ai --comfy --image --replace --room --floor --theme --style` prints `SET_ID=`. Importable: `create_set(...)` [make_set.py:create_set] |
| `setgen.py` | `generate_random`, `generate_from_plan`, `generate_air`, `save`, `load_all`, `recipe_path`, `preview_path`, `hide`/`unhide`; `THEMES`, `PROPS`, `READY_DIR` [setgen.py:load_all] |
| `set_bases.py` | Hand-built set bases: `create(...)`, `pick_base`, `dress`, `palette_pass`; `BASES` (12) [set_bases.py:create] |
| `ready_sets.py` | CLI `ready_sets.py list \| build [ids] \| recipes [ids]`. Importable: `PLACES`, `recipe`, `place_things`, `vary`, `variant_of`, `dress_made` [ready_sets.py:recipe] `dress(...)`: the dressed place's things. |
| `full_rooms.py` | `furnish(recipe)`: what stands along a room's other three walls [full_rooms.py:furnish] |
| `wall_pictures.py` | Pictures on walls: `crop`, `panel_uv`, `neon_fits`, `check` [wall_pictures.py:crop,check] |
| `opart_set.py` | Pattern worlds. CLI `opart_set.py --name --kind --palette --shape --change-every --speed --no-preview` prints `SET_ID=`. Importable: `make_for`, `wants_pattern` [opart_set.py:make_for] |
| `bsp_convert.py` / `bsp_set.py` / `bsp_view.py` | Sets from Source engine `.bsp` maps:<br>• `bsp_convert.py <bsp> [out_dir] …`<br>• `bsp_set.py <bsp> --name … [--replace id]` prints `SET_ID=`<br>• `bsp_view.py <bsp> [--out]`<br>[bsp_set.py:recipe_for, bsp_view.py:view_data] |
| `set_preview.py` / `set_export.py` | Set pictures and 3D files. `set_preview.py <id>...` makes the preview picture; `set_export.py <id>` makes the `.glb` [set_preview.py:preview, set_export.py:export] |
| `shot_export.py` / `shot_read.py` | The editor's 3D view. `shot_export.py <episode file> <shot>` makes `build/shot3d/<key>/shot.json` + `shot.bin`: from the finished video's `scene.blend` when its `video.key` is still this video's (`rendered`; `run_episode` writes it with `key_at_render`), else its place is built without rendering (`run_episode --preview 3d`; no AI, no voice, stand-ins). `shot_read.py` runs in Blender and compares its own read-out with Blender's points: what is over 2 px off is listed in `wrong`. Not named `blender_*`, so no video's picture key changes. Always without what was moved by hand: a render with `hand` in it is built once more from its own `resolved.json` (`plain`) [shot_export.py:export,key_of,rendered; shot_read.py:compare] |
| `byhand.py` | What the user moved by hand in the 3D view. A shot's `hand` = `{v, moves: [{who, part, by, turn, at, how, s?, cut?}], camera?: {from: {pos, look}, to?, follow?, place?, part?}}`, the video's `hand` = `{v, places: {<set id>: [{who, by, turn}]}}` (furniture moved in the whole video: one entry, in no shot). With the first change `set_variants` `{<set id>: n}` keeps a ready place the way round it stood (`run_episode.embed_set`). The sum (`person`, `thing`, `plan`, and `way` for the camera: round what it looks at, never nearer than 35 cm to a wall, steeper up at any point of a hem than `blender_hems.TILT`, or lower than somebody seated allows, at every frame, lifted calmly: `lifts`) is the same as in `web/js/byhand.js`; `tests/test_byhand.py` compares both. `build(B)`, `lamps(B)` and `ceiling(B)` are called by `blender_build` between two `# >>> byhand` / `# <<< byhand` marks, which `run_episode.without_byhand` leaves out of every picture key; `byhand.py` itself counts in the key of a video with `hand`. `higher` has the last word on the cameras of changed shots: rays (`blender_hems.Under`, `look_under`) lift one for the whole shot when shorts would be seen; how much, and for which changes, stands in `timing.json` (`hand_up`), which the page shows (`found` in `shot.json`). `build` also writes who is who into the scene (`tag`, `TAGS`), keeps the studio's camera where it was (or films with the one by hand) and moves the places (`TRACKS`, `CAST_TRACKS`) that smoke, lights, faces and pictures go by. `mend(ep)` takes out who or what isn't there any more [byhand.py:person,build,mend; run_episode.py:without_byhand] |
| `shot_measure.py` | The 3D view against Blender on seventeen kinds of shot, in a real browser (`test_browser.mjs`): CLI `shot_measure.py [case ...] [--by-hand | --camera]` or `--others` (some shots changed by hand: every other one must stay as it was) (`--by-hand`: with people and things moved, `HAND`; `--camera`: with a camera by hand, `CAMERA`, its limits asked in Blender at every frame), exit 1 when a point is over 2 px off. No renders [shot_measure.py:CASES] |
| `test_browser.mjs` | The only browser our checks start: HyperFrames' chrome-headless-shell, one fixed profile, closes with the script; `open()` -> `send`, `close`. Not there = an error, never another browser [test_browser.mjs:open] |
| `home.py` | Her room. CLI `home.py ready\|make\|place`. Importable: `load`, `collect`, `place`, `decorate`, `use_ready` [home.py:load] |
| `missed_places.py` | `record`, `top`, `seed`, `hide` [missed_places.py:record] |
| `starter_sets.py` | CLI `starter_sets.py [count]` [starter_sets.py] |
| `propgen.py` | `design(kind, looks, …)`. Tries in order: imported model, stock prop, library, Made 3D, AI shapes, fallback. Also `fix_def`, `make_real`, `set_verified`, `look_checked`, `add_sprite` (only with `force`). CLI `propgen.py make3d <kind…\|all> \| redraw <kind> \| missing \| <kind> <looks>` [propgen.py:design] |
| `propwords.py` | `head`, `core_words`, `simple_kind`, `without_with`, `is_group`, `not_a_thing` [propwords.py:not_a_thing] |
| `stock_props.py` | The stock prop catalogue:<br>• `STOCK`, `_e`, part helpers `box/cyl/sph/cone/pyr/rock/pic`<br>• `match(kind, looks)`, `pick_variant`, `stock_def(sid, kind, looks, variant)`, `find`, `refresh`, `catalogue()`, `add_more`<br>CLI `stock_props.py [list\|previews [id…]\|art\|match <name> [looks]]`<br>A part may taper: `top: [x, y]`. The other `stock_*.py` files (home, town, food, wild, story...) each register a `MORE` dict through `add_more`; a new file goes in the list there.<br>[stock_props.py:match,stock_def,add_more, stock_town.py:MORE] |
| `stock_art.py` / `stock_preview.py` | Pixel-art pictures drawn in code: `make_all`. Blender previews: `-- <out_dir> [id…] [--size N]` [stock_art.py:make_all, stock_preview.py] |
| `imported.py` | CLI `imported.py import\|list\|previews\|dedupe\|set-categories\|convert\|rebuild\|delete`. Importable:<br>• `match`, `crowd_def`, `person_def`<br>• `load_index`/`save_index`, `IndexBroken`<br>• `import_zip`, `add_made`, `rebuild_index`<br>[imported.py:match,save_index] |
| Model converters | `mdl_convert.py model.mdl out_dir`, `fbx_ascii.py <in.fbx> <out_dir>`, `imported_probe.py` / `imported_preview.py` (Blender) [mdl_convert.py:convert, fbx_ascii.py:convert] |
| `sprite_cut.py`, `picture_colors.py` | voice-venv CLIs: `sprite_cut.py <in> <out> [max_px]`, `picture_colors.py <picture> <out.json>` |

### Cast, characters and pets

| Module | Entry points |
|---|---|
| `actors.py` | `all_actors`, `get`, `pick`, `regulars`, `side_character`, `role_voice`, `save`, `remove`, `from_cast`, `remember`, `writer_note`; `GENERIC_ID` `generic_human` [actors.py:pick] |
| `shown.py` | `is_base(model)`, `own_picture(model, picture)`: may a picture of this VRoid model be shown? A base never, and what can't be told (no `closet.py`, a missing file) counts as one. `ask`: only the user can say it (the profile's `clothes`) [shown.py:own_picture] |
| `new_body.py` | One picture of a character's new model before it is used, a base dressed first [new_body.py:draw] |
| `outfit_pick.py` | `propose(ep, outfits, worn)`: which outfit fits a video and one plain reason, or None when nothing fits clearly. By the outfits' words against weather (not indoors: none is shown there) and lines; a place only adds to it, the season tips the scale, and a line with a no in it doesn't count. `for_story(story, outfits, worn, usual)`: a skit of auto-make's, `propose` first (its weather: two scenes are enough), else the word "everyday" in turn. No AI [outfit_pick.py:propose,for_story] |
| `castcards.py` | `cards(ep)` and `card_for`: what plays each cast member. Makes no AI calls [castcards.py:cards] |
| `pet.py` | `cat_def`, `add_to_episode(ep, cfg)` [pet.py:add_to_episode] |
| `settings.py` | Settings and character profiles:<br>• `load_settings`, `save_settings`, `public_settings`, `write_json` (atomic)<br>• `load_character`, `save_character`, `speaker_names`, `valid_id`<br>• `LOOK_PRESETS`, `SECRETS`, `SERVER_OWNED`<br>[settings.py:load_settings,public_settings] `glance(path, pick, st)`: a file's JSON, kept until the file changes. Never change what it returns; missing or broken = `None`. `locked(path)`: one process at a time reads, changes and writes a shared list. |
| `persona.py` | Who the main characters are and what they are to each other: `tidy`, `changed` (the profile's `sheet`), `bonds(id)`, `set_bonds(id, pairs)` (`config/relationships.json`, one record a pair), `related` (`FINE`, `KIN`: relatives never kiss), `forget(id)` (a new character with an old id); `note(profile, others)`, `notes(people)` = the About text with these in front, for the writers (nothing filled in = unchanged); `unseen` keeps both out of the trace [persona.py:note,set_bonds] |
| `prepare_character.py` / `character_preview.py` | Blender `-- <vrm> [--tex 128] [--decimate 0.5] [--out x.blend]`. Character pictures: `character_preview.py <id>… \| --actor <id>` [prepare_character.py, character_preview.py:preview] |
| `fonts.py` | `list_fonts` [fonts.py:list_fonts] |

### Gameplay

| Module | Entry points |
|---|---|
| `gameplay.py` | A recording becomes a 9:16 video of its best parts. CLI `gameplay.py make <recording id> --key <video> [--game G] [--length 15-30\|30-60\|60-90] [--sound on\|quiet\|off] [--tracks 0,1] [--character ID\|none] [--mode player\|teasing] [--side right\|left] [--size normal\|small]` prints `VIDEO=`; the same `--key` again goes on where it stopped. Importable, in the order of the work: `fetch` (from Steam), `probe`, `silent`, `measure`, `candidates`, `heard`, `look`, `choose`, `pick`, `parts_of`, `follow` (where the player's character is), `crop_x` (by movement), `cut`, `hosted` (the character over the cut), `finish`, `make`; `LENGTHS`, `need_room` [gameplay.py:make,parts_of,cut,hosted] |
| `commentary.py` | What the character says over it. `watch` (the finished cut, looked at again), `write` → the lines and `ai\|reactions` (three drafts, a judge, a check of each line), `gestures`; `FEELINGS`, `REACTIONS` by mode [commentary.py:watch,write] |
| `gameplay_host.py` | The character in the corner. `speak` (→ the lines with their sound, and a note for the user), `fit` (when each is said), `stage` (the episode for Blender), `perform` (its see-through frames), `lay_over` (the finished video), `placed` (a box of her picture → pixels of the video); `OFFLINE` = the voices it may use [gameplay_host.py:speak,fit,stage,perform,lay_over] |
| `steamrec.py` | Steam's own recordings, only read: `found(extra)`, `folders`, `listing`, `network`, `still`, `silent`, `join` (its 3 s pieces as one `.mkv`, nothing encoded again), `clear`, `achievements` [steamrec.py:found,join] |
| `gamenames.py` | Where a game shows other players' names: `boxes(game, root)` returns the places and `yours\|ready\|usual`, `known`, `save`, `chain` (the ffmpeg filters of the blur); `READY`, `USUAL`, `MOST` 12 [gamenames.py:boxes,chain] |
| `listen.py` | voice-venv CLI `listen.py jobs.json`: what is said in short pieces of sound (faster-whisper `base.en`, English) [listen.py:main] |

### Skits

| Module | Entry points |
|---|---|
| `skit.py` | Makes a skit: `write --key` (only the story), `make --key` (story from `skits/<key>.json`, or `--shape`); `write_story`, `outfits_for` (the clothes of an `auto` story, kept in it), `thrown_out` (a weak story of auto-make goes to `skits/.trash`, the job ends well), `mended`, `alone`, `make(key, shape, other, root, stills, story)`; `fetch` (a character's `.vrm` as a `.blend`, kept), `voice_of` (own voice over the global one), `trimmed`. The same `--key` again goes on where it stopped [skit.py:make] |
| `skit_beats.py` | The stories (`SHAPES`) and when everything happens: `filled`, `clock`, `pieces_at`, `cues`, `turn`, `ass`; `SOUNDS` says what each sound is. No Blender, no numpy [skit_beats.py:clock,cues] |
| `skit_writer.py` | `write(idea, people, avoid, find, log, couple, texts, end)` → a story (`end`: the touch after it, only without an idea and when the joke has none), or `NoStory`. `SITUATIONS` = the hand-built jokes, one block each; an idea with its own order of events, or that no joke fits, becomes its own story (`_told`); `parse`, `pictures` turn a sketch into scenes [skit_writer.py:write,pictures] |
| `skit_story.py` | The words a story may use (places, moods, acts, events, sizes...) and `mend(story, characters, find)` → `(story, notes)`: any story made filmable; `shape_of`, `moments`, `scene_cues`, `turn_of` [skit_story.py:mend,shape_of] |
| `skit_rooms.py`, `skit_things.py`, `skit_scene.py` | Blender: 8 places (`build(stage, name, seed)`); `find(name, text)` → a definition, `Thing`, `Shower`; `scene(stage, shot)` → people, things and camera of one scene; `Actor.rehearse` plans each movement's moment, `play(t)` depends on the time alone |
| `skit_film.py` | Blender: renders the pictures, in parts side by side, `--stills` only some; `cover.json` = where the highest head is [skit_film.py:main] |
| `skit_gags.py`, `skit_places.py` | Blender: `GAGS[id](stage)` → `step(t, dur, v)`; `PLACES[name](stage)` → `mood(light, fridge)` |
| `closet.py` | Clothes for base models: `outfits`, `get`, `default_for`, `is_base`, `delete`; `dress(profile, episode)` swaps a base for a dressed copy and never lets a bare one through; `closet.py fit <outfit> <character>` sews and takes pictures [closet.py] |
| `closet_sew.py` | Blender: measures a base, sews one private pattern on it, cuts away what nobody can see, writes the dressed `.vrm` |
| `skit_touch.py` | Blender: `Touch` moves two people until mouth, cheek, crown, nose or palms meet (`skit_story.TOUCHES`), and blends from and back to what they did |
| `skit_people.py`, `skit_kit.py`, `skit_import.py` | Blender: `Person` (pose, stand, walk, sit, loaf, rise, face), `measured`; simple shapes, camera, colours; `.vrm` → `.blend` |
| `skit_sound.py` | voice-venv: `sound.json` → `mix.wav` and `sound_check.json`: music (`sneak` and five songs, or none), effects made in code or recorded (`skit_story.RECORDED`, loudest on their cue), the voices, and the recorded background of each place (`places`) or a soft air [skit_sound.py:main] |

### Making several videos

| Module | Entry points |
|---|---|
| `title_forms.py` | At most half of the titles are questions. `wanted(last)`, `restate(title, last, chat, ok)` (the question's own words behind an opener, or the title as it is), `remember` / `question(title)` (back to its question, from `build/title_questions.json`: only the studio's own titles), `subject(title)` (without the opener), `starts`, `mix` (suggestions) [title_forms.py:restate,question] |
| `batch.py` | CLI `batch.py <spec.json>`. At most `MAX_IDEAS` 10. Importable: `title_for`, `last_titles`, `wait_job`, `drafts`, `page_of`, `title_ok`; `IDEA_PAGES` (`nasa`, `hackernews`, `wikipedia`: the ideas whose link is a page with facts) [batch.py:main,page_of] |
| `randomvid.py`, `autopick.py` | `randomvid.item(rng, template_ids)`, `topic_for`, `CARDS`, `KIND_TOPICS`. `autopick.plan_items`, `fitting_kinds`, `wants_sentences`, `pick_kind`, `learned_lines` (another length than planned, only for a proven reason), `guest_fit`, `co_star_ids`; `wants_method` (the weekly plan: after `method.ready()`, about half), `next_staging`, `recent_stagings` [randomvid.py:item, autopick.py:plan_items,wants_method] |
| `automake.py` | Auto-make's plan in `build/automake.json`: `load()` (what can't be read is left out), `fill(st, db, plan)` (swaps what no longer holds, puts a new idea of yours into the next old slot, plans to `SLOTS` 3, saves; another `share` than it was made with = what its turns don't have goes), `take(st, job)` (the first slot is being made), `skit_next` (the share), `next_style`, `cast` (who can play), `choose_skit`, `why`, `says` (for the log, no idea texts). A slot = one video: `CANDIDATES` items of one style, or one skit `{with, texts, touch}`. `fill` answers why there can be no skits, or "". Only the server's idle loop writes it [automake.py:fill,take] |
| `weekly.py` | `due`, `state`, `mark_ran`, `spec_for`, `choose` (items ready for `batch.py`), `unused`, `pick` (`style`, `planned`: for `automake.py`), `company`, `roll_brainrot`, `calendar_for` [weekly.py:due,pick,choose] |
| `ideas.py` | CLI `ideas.py fetch [source]`. Importable: `SOURCES`, `load`, `add`, `mark_used`, `fresh`, `fetch`, `gather`, `pick_ideas`, `name_problem` [ideas.py:fetch] |
| `feature_tests.py` | CLI `feature_tests.py [list] [names] [--save-only] [--port N]` [feature_tests.py:main] |
| `fx_preview.py` | CLI `fx_preview.py [effect…]` [fx_preview.py:render] |

### Posting and stats

| Module | Entry points |
|---|---|
| `igpost.py` | CLI `igpost.py <video> [--spec json] [--check]`. Importable: `post`, `reels_copy`, `spec_problems`; `PostError` [igpost.py:post] |
| `igaudio.py` | Songs from Instagram's own library for a posted Reel: `search`, `songs`, `add`, `remove`, `choose`, `configuration` [igaudio.py:choose] |
| `igreply.py` | Comment keywords and DM replies. CLI `igreply.py [run [--dry] \| check \| words \| forget <user>]`. Importable:<br>• `run_once`, `retry_failed`, `forget`<br>• `pick_word`, `cta_of`, `keyword_shots`, `file_for`<br>• `renew_token`, `token_state`<br>[igreply.py:run_once] The secret: `secret_message`, `save_message`, `EP_LOCK` (one writer of an episode file at a time). |
| `fbpost.py` | CLI `fbpost.py <video> [--spec json] [--check]`. Importable: `post`, `pages`, `problems`; `KINDS` `video\|reel` [fbpost.py:post] |
| `ytpost.py` | CLI `ytpost.py <video> [--spec json] [--check] [--discord-test]`. Importable:<br>• `post`, `auth_url`, `finish_connect`, `access_token`<br>• `quota`, `spend`<br>• `tell_discord`<br>[ytpost.py:post,quota] |
| `ttpost.py` | CLI `ttpost.py [video] [--spec JSON-file] [--check]`. Importable: `post` (inbox drafts; with a complete `direct` spec a direct post), `approved`, `edited`, `creator`, `auth_url`, `finish_connect`, `disconnect`, `chunks`, `redirect_for` [ttpost.py:post] |
| `postiz.py` | CLI `postiz.py channels \| captions <video> \| draft <video> [--posts f] [--mp4] [--date ISO]` prints `POSTIZ_RESULT=`. Importable: `draft`, `captions`, `next_slot`, `cover_for` [postiz.py:draft] |
| `zipline.py` | CLI `zipline.py check \| upload <file> [--fresh]` prints `ZIPLINE_URL=`. Importable: `upload`, `check`, `folder_id`; `CutOff` [zipline.py:upload] |
| `schedule.py` | `PLATFORMS` (instagram, facebook, youtube, tiktok), `add`, `move`, `update`, `cancel`, `delete`, `next_slot`, `tick`, `month`; `STATUSES` [schedule.py:PLATFORMS,tick] |
| `stats.py` | CLI `stats.py fetch` (with no argument it prints the summary). Importable: `fetch_all`, `fetch_youtube`, `fetch_facebook`, `update`, `summary`, `post_views`, `match` [stats.py:fetch_all] |

## Invariants

**Render**

- `run_episode` deletes `picture.key` before a render and writes it only after a good one.
  - Frames are reused only when the picture key matches and the frames are complete.
  - A resumed render needs `partial.key` to equal the picture key [run_episode.py:picture_key,frames_complete].
- `--no-render` and `--no-keyword` exit when `timing.json` is missing or has a different shot count [run_episode.py:main].
- Voice cache files are written to `.part.wav` and then renamed. The cache key is `sha1(text+voice)[:16]`. A `local` voice falls back to Edge, and Edge falls back to Windows [run_episode.py:tts].
- These steps never fail a render: pictures on cue, the cover, the check (`review.check`), the fact check and the souvenir [run_episode.py:make_visuals, review.py:check, factcheck.py:main, cover.py:make].
- Blender stops with `SystemExit` on an unknown set, animation, mark or camera. The springs take at least `ceil(96/FPS)` substeps a frame [blender_build.py:Smoother].
- **Holding things.** A held thing is 0.12–0.3 m on its biggest side, or 0.42 m when it has writing. Demo things are 0.42–0.9 m. An arrival path stays 0.9 m (`CROSS_GAP`) away from her [blender_cast.py:build,offstage].

**Pictures on cue**

- A drawing that wasn't checked, or failed the check twice, is never shown: its cue word is (4 letters or more), else nothing [visuals.py:draw,prepare].
- Words and numbers the studio picks are ones the sentence says; what the user types in the editor is shown as typed. Real people, brands, known characters and lettering are never drawn; uploads aren't checked [visuals.py:clean,_check].
- Seen from its word to the end of the sentence, at least 1.2 s (`MIN_SHOWN`), never over a face or a cutaway [visuals.py:set_times, blender_visuals.py:float_box].
- It waits for the title or POV card, else isn't shown; never under a phone screen. Overlays that outlast their line make way for it [visuals.py:_shown, overlays.py:_off].
- In a translated video its words are translated or left out, never English [visuals.py:translated].
- A file made by the render is written back into the episode; nothing in `assets/visuals` is overwritten or deleted [run_episode.py:make_visuals].

**Props that act and dressed places**

- At most one acting prop a video, only On location or on the Stage, never in a mystery; a dressed place only On location, never her room, a place outdoors or the user's edited copy [act.py:plan, dress.py:plan].
- The prop moves only in its own shot, on its spoken word. The word isn't said = it stands still, and the check says so [blender_cast.py:move_frames, review.py:act_issues].
- What the user removed (`taken_off`) stays off in a remix [method.py:finish].
- `act` and `dress` are in the picture key, `taken_off` isn't [run_episode.py:PICTURE_SKIP].

**Gameplay**

- Stills, and what was seen or said in a recording, go only to this PC's own Ollama, also with cloud AI or the big server on [gameplay.py:_ask, llm.py:only_here].
- Stills are never written to disk or into the trace; what was seen, what was said, the hint and the character's lines are left out of every log, and the sound cut out for listening is deleted after it [gameplay.py:_still,_ask,heard, llm.py:unkept, gameplay_host.py:speak].
- Steam's folders are only read, and a folder on the network is never opened [steamrec.py:_ours,network].
- Without any AI there is still a video: the measured parts, and the check says so. A recording without sound gets a silent track [gameplay.py:choose,make,cut].
- Names are blurred on the full picture, before the crop. A place that can't be used stops the video. An empty list of the user's own = nothing is blurred [gamenames.py:chain,boxes].
- A stretch where a list of names was seen is left out; it is blurred all over when it has to stay (an achievement, nothing else left, no time left, a short recording). The check says "Check for names", except when the places are the user's own and every still was answered [gameplay.py:choose,_hide_names,make].
- The crop follows the character the player controls, calmly and inside the picture; a game seen through its eyes stays in the middle. When the AI doesn't know, movement decides. A part's `crop` is a number, or `[second, crop]` keys when it moves [gameplay.py:follow,_aim,_camera,_glide].
- A replay, a killcam or another player being watched isn't play [gameplay.py:PLAY,_no_play].
- A stopped job leaves no half video in `output/`; the recording itself is never changed [gameplay.py:_put, gameplay_host.py:lay_over].
- The character's lines are spoken only by a voice on this PC, never an online one: else the Windows voice, and the check says so [gameplay_host.py:_voice,speak].
- A line that isn't backed by what was seen, could hold a name or wasn't checked is replaced by another draft's line for that moment, else by one of `REACTIONS`, which claim nothing. No line is said before what it tells is shown (its `from`) [commentary.py:_named,_written,write, gameplay_host.py:fit].
- Whatever fails with the character, the plain cut is the video and the check says the character is missing. Without the AI there are only reactions, and the check says that [gameplay.py:hosted].
- The character is laid over the cut in chunky pixels, the game beside it stays sharp. Lines never overlap, captions stay above the ears, the game is quieter under the voice, the whole is at -14 LUFS (a game made quiet on purpose stays quiet) [gameplay_host.py:fit,lay_over].
- Work kept in `build/<video>/` is used again only for the same choices [gameplay.py:make].
- Gameplay videos have no episode: post texts are made without AI, and learning leaves them out [postiz.py:captions, learn.py:scores].

**Skits**

- Every cut lands on a beat; a longer line makes its shot longer, never the moves in it [skit_beats.py:clock, skit_gags.py:drift].
- A skit is never shorter than 30 seconds, also with quick voices or few lines: its pictures stay longer [skit_story.py:long_enough].
- What is seen and heard at once has one moment, in `skit_beats` (a written story: `skit_story.moments`).
- The idea and the lines are in the skit's files only: what is printed, traced or said on a failure has numbers and kinds; the title may be seen [skit.py:speak,kind].
- A story in the file is never written again, and lines the user typed are never cut [skit.py:write_story, skit_story.py:mend].
- A story with one id in `characters` is a solo: nobody else and no line is put in, with fewer than 10 lines it is weak and says why (not when the user typed them); without any line it isn't filmed. No view comes three times in a row, except the front door or a walk. Each kind remembers only its own last stories [skit_story.py:mend, skit.py:told,write_story].
- What a solo says is written by hand (`PATTERNS`, `WORDS`); the AI only chooses the pattern and the things that suit an idea, and without one chance does. A pattern whose "state" is "off" is never told [skit_solo.py:write].
- Shoes, socks and gloves named in the plural or as "pair of" are two, the face on the front one; a letter that is closed, sealed or that nobody has opened is an envelope [skit_things.py:find,_pair].
- A solo has no music but the recorded sound of its places (`BACKGROUNDS`), from the first to the last second; rain is heard once, as the place's recording [skit_air.py:backgrounds, skit.py:make].
- No camera ever looks up, so none looks under a skirt; a blanket goes along with who sits under it. `tests/test_skit_skirts.py` asks every gag, touch and view [skit_scene.py:Shot,Actor.play, skit_gags.py].
- In a solo a big thing stands on the free side and gets smaller until all of it fits beside the character; with a sun or moon in the story there is none in the sky [skit_scene.py:_spot,_cameras, skit_rooms.py:sky].
- A character's voice is laid over the global one, never used alone; an engine that isn't installed stops the job instead of taking an online voice [skit.py:voice_of,players].
- Pictures of other lines, characters or picture code are thrown away before new ones are made; a half-written picture is never taken for a whole one [skit.py:fresh, skit_film.py:picture].
- Nothing is written to `output/` before the video is whole; the one before goes to `output/previous/` [skit.py:finish].

**Source and facts**

- A script with a source says only what the source says: every number and every mention of a study, research or scientists is in the source or the title, else the line is written again from the source or left out. Code checks this, not the AI, also after 🪄 Make it better [grounded.py:problems,fix, script_fix.py:improve].
- A source never brings a square bracket into a script (`[` and `]` become `(` and `)`), nor `(+..)`, `(@..)`, a speaker or a web address into a line [source.py:_clean, grounded.py:rewrite,copied].
- No source and nothing found: the script is a story or her own guess, with no facts, dates or studies; fact kinds get `GUESS`. A made-up kind (`MADE_UP`) uses only a source the user gave [llm_writer.py:generate_script, batch.py:page_of].
- Without a source the fact check's key (`script_key`) is the one old videos have. Never change that key: the Instagram facts DM refuses a video whose key no longer matches [factcheck.py:script_key, igreply.py:facts_text].
- `source` is never in the picture key [run_episode.py:PICTURE_SKIP].
- A fact check or a page that fails never stops a script or a render. "Contradicted" needs a second answer about the bare claim [factcheck.py:_checked].
- The Instagram facts DM links Wikipedia; any other page is only named [igreply.py:_where].

**Director**

- At most 2 walks a video (`MAX_WALKS`).
- Main characters are never cast.
- A speaking person is never played by an imported model [autodirect.py:direct, castcards.py:card_for, run_episode.py:resolve_cast].
- Auto passes never touch the hook, other speakers' lines or cutaways. A camera or expression set in the script wins (shot flags `_set_cam` / `_set_expr`) [direct_story.py:face_closeups,steady_cameras].
- A move or face the script asks for stays. Only a mood's automatic one changes, never the camera; the first is none of the last 5 videos' while the shot has another to pick. Title or one line about death, illness or an accident = no automatic smile in the whole video; a scary line = none around it [direct_story.py:vary_moves,used_openings, autopick.py:is_grim].
- Ready places and maps are tried first, at a fit of `READY_FIT` 0.34. Made sets need 0.5 (0.25 with `loose`) [direct_places.py:match_set].

**Writer and AI**

- `llm` tries routes in this order: OpenRouter, then the big server (text only), then this PC.
  - With local AI off, a failure raises `LocalOff`.
  - `chat_json` returns a dict or raises `ValueError` [llm.py:chat_json].
- Review and polish fixes are rejected if they drop a `+name`, contain `[`, or run long [llm_writer.py:review_script].

- A script that is too long loses lines from its middle, never its ending [llm_lines.py:shorten].
- A bar the AI wrote that changes less than 15 of 100 points is left out; one the user typed stays [llm_lines.py:drop_flat_bars].
- A claim's script ends on her verdict, then a yes-or-no question on a line of its own [method.py:CLAIM_RULE,own_question].

**Sets and props**

- A new set never overwrites another set: `_2`, `_3`… are added to the id [make_set.py:create_set, opart_set.py:save].
- Your copy in `sets/` wins over a ready place [setgen.py:recipe_path].
- The imported index is never read as empty. A broken file falls back to the backup, else raises `IndexBroken`. Saves take a cross-process lock and use a three-way merge [imported.py:load_index,save_index].
- A stock id is unique; `add_more` raises on a clash. Matching needs the name's head word in a phrase, and the longest phrase wins [stock_props.py:add_more,match].

**Posting**

- Postiz posts are always drafts [postiz.py:draft].
- Post texts and auto-made titles don't tell the ending: the AI gets the opening (titles: the rest too, marked secret), its answer is checked against the rest [llm_writer.py:split_ending, no_spoilers].
- TikTok gets inbox drafts. A direct post needs `tiktok.direct`, the scope `video.publish` and a spec with the user's choices and the consent sentence for that very file; automatic posts are always drafts. TikTok is asked again at post time and a choice that no longer fits stops the post [ttpost.py:direct_problem,creator_problem,post; schedule.py:add,update].
- A private YouTube video is never announced on Discord, and Discord mentions are off [ytpost.py:tell_discord].
- YouTube uploads stop when the quota (Pacific day) runs out [ytpost.py:post].
- The secret in a DM: the user's own message always wins; only the title and script go to the AI, never anything about the commenter; it is saved in the episode under `EP_LOCK` [igreply.py:secret_message,save_message].
- Instagram comments get one answer each. Answer records older than 90 days are dropped on save [igreply.py:run_once].
- Instagram Reels must be 3 s–15 min, at most 300 MB, 23–60 fps [igpost.py:spec_problems].
- Facebook Reels must be 3–90 s at 9:16 [fbpost.py:problems].
- A scheduled post cannot be changed while it is posting. More than 12 h late marks it `missed` [schedule.py:tick].

**Settings and safety**

- Secrets never reach the browser. Masked values are restored on save, and `SERVER_OWNED` keys are kept [settings.py:public_settings].
- Tokens and keys are left out of error text [igreply.py:graph, stats.py:_why, zipline.py:_req].
- **Deletes go to `.trash`.** Nothing is hard-deleted. Replaced or deleted things move to `.trash` folders:
  - actors, props, packs and sets;
  - an old `home` room;
  - an old sound, moved only after the new one is made.
  [actors.py:remove, imported.py:delete_models, make_set.py:backup_set, sfx.py:generate_sound]
- Trace events never raise, and they are off under unittest [studiotrace.py:event].
- `missed_places.record` never raises, and it is also off under unittest [missed_places.py:record].

## Side Effects

**Processes started:**

- Blender (`BLENDER` env, else the 5.3 path);
- ffmpeg/ffprobe (`FFMPEG`);
- the voice-venv and kokoro-venv Python;
- `npx` for HyperFrames [hyperphone.py:render];
- PowerShell `System.Speech` for the Windows voice.

[run_episode.py:tool]

**Network: local AI and tools**

- Ollama `/api/chat`, `/api/tags`, `/api/ps` [llm.py:_chat].
- OpenRouter [llm.py:openrouter_chat].
- ComfyUI `/prompt`, `/history`, `/view`, `/upload/image` [comfy.py:txt2img, model3d.py:run].

**Network: fact check, ideas and voices**

- Wikipedia [factcheck.py, llm_writer.py:_article_text].
- A web page the user gave, or an idea's page: `http`/`https`, ports 80 and 443, public addresses only (checked on the connected socket, redirects included), 20 s, 2 MB, 5 redirects; sends only `User-Agent: LowPolyStudio/1.0` [source.py:read].
- The idea sources: Google Trends and News, Wikimedia, NASA, Nager.Date, Bluesky, Hacker News, YouTube, Redlib, Arctic Shift [ideas.py:gather].
- Edge TTS and ElevenLabs [run_episode.py:tts].
- Openverse, a generic User-Agent [openverse.py].

**Network: posting, stats and links**

- Instagram/Facebook Graph [igpost.py, fbpost.py, igreply.py].
- YouTube Data and Analytics, Google OAuth [ytpost.py, stats.py].
- TikTok Open API [ttpost.py].
- Postiz [postiz.py].
- Zipline [zipline.py].
- Discord webhooks [ytpost.py:tell_discord].
- The studio's own HTTP API [batch.py, feature_tests.py].

**Files written, by folder**

| Folder | Written by |
|---|---|
| `build/` | Renders: `build/<name>[__preview]/` (frames, audio, `resolved.json`, `timing.json`, `captions.ass`, `facts.json`, `cover.json`), `tts_cache/`, `translations.json`.<br>Gameplay: `build/<video>/` with `parts.json`, `comments.json`, `made.json`, `game.mp4` (the cut without the character), `frames/` and `her/` (her voice, `resolved.json`, `timing.json`, captions).<br>AI and tools: `research/`, `remote_down.json`, `cloud_spend.json`, `missed_places.json`.<br>Posting: `youtube_quota.json`, `tiktok_token.json`, `postiz_slots.json`, `weekly_plan.json`, `igpost/`, `schedule/`. |
| `output/` | Video files: `<name>.mp4`, `_shots.png`, `_cover.jpg`/`_cover_b.jpg`, `_check.json`, `_nokw.mp4`, `previews/`, `gifs/`.<br>Post records: `instagram.json`, `facebook.json`, `youtube.json`, `tiktok.json` (+ `tiktok_notes.json`: the TikTok page's captions and ticks), `schedule.json`, `zipline.json`. |
| `assets/` | `props/`, `anims/`, `actors/`, `imported/` (`index.json`, backups, snapshots, previews), `visuals/` (drawn and uploaded pictures, `index.json`), `ideas/ideas.json`, `stats/` (`stats.json`, `replies.json`, `token.json`), `sfx/`, `music/`, `frames/`, `fx_previews/`, `characters/`.<br>Repo-tracked, rebuilt only by their CLIs: `stock/` (previews, art) and `ready_sets/`. |
| `recordings/` | Gitignored. `<id>/`: `source.<ext>` (`source.part` until it is whole), `recording.json` (also the hint of its newest video), `found.json` (the measured and watched moments, used again for the next video), `listen/` (sound, only while listening).<br>`boxes.json`: the user's places for names, by game. `.trash/`. |
| `sets/` | `<id>.json`, `.png`, `.glb`, texture folders, `themes/`, `.hidden.json`, `home.json`, `.trash/`. |
| `config/settings.json` | Settings saves. The posting modules write only their own tokens there [ytpost.py:_store, ttpost.py:_store, igreply.py:_store_token]. |
| `logs/trace/` | Trace events and their pictures, pruned after 30 days by `prune` [studiotrace.py:event,prune]. |

**Other:**

- Blender keeps the CONSTANT keyframe-interpolation preference after `attach_to_hand` runs [blender_cast.py:attach_to_hand].
- `resolve_scenes` writes the ids of sets it made back into the episode file [run_episode.py:resolve_scenes].

## Verification

```powershell
python -m unittest discover tests
```

To check Blender code without rendering, run an episode copy that has `"_no_render": true`. It builds everything and writes `timing.json`. For a quick look without a full render, use `run_episode.py episodes/<id>.json --preview storyboard`.
