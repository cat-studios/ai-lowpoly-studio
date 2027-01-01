# web — the studio's HTTP server and API

## Overview

A stdlib-only HTTP server (`server.py`) serves the single-page app, media files, and a JSON API. It also runs a job queue that starts the `pipeline/` scripts as subprocesses.

Each area of the API lives in its own module, `<area>_web.py`. `server.py` sends `/api/<head>` to `<module>.handle(h, method, parts)`. These modules import `server as SV` and read its names (`submit`, `Job`, `queue_render`, `send_json`, `fail`, `body_json`, `body_to_file`, `episode_path`, `slug`, `stamp`) when called.

- **Browser side:** [`./js/EGM.md`](./js/EGM.md).
- **Server side:** the pipeline modules this server imports and runs, in [`../pipeline/EGM.md`](../pipeline/EGM.md).

## Interface

### Starting the server

```powershell
python web/server.py [--lan] [--port N]
```

- `--lan` binds `0.0.0.0`. The env var `LOWPOLY_LAN=1` does the same.
- Without it the server binds `127.0.0.1`.
- The port defaults to env `PORT`, else 8765.
- Env `LOWPOLY_PIN` overrides `settings.server.pin`.

[server.py:main,current_pin]

### Server-level routes ([server.py:Handler.route,Handler.api])

**Login and the app shell**

- `GET|POST /login`: the PIN login page.
- `GET /`: `web/index.html`.
- `GET /static/<path>`: files under `web/`.
- The manifest and icons.

**Media and pictures**

| Path | Folder |
|---|---|
| `/media/…` | `output/`, `output/previous`, `output/previews` |
| `/media/thumb/` | small covers for the lists, made when asked for (`build/thumbs/`) |
| `/propimg/` | props |
| `/visualimg/` | pictures on cue (`assets/visuals`) |
| `/stockimg/` | stock prop pictures |
| `/fxprev/` | effect previews |
| `/impimg/` | imported model pictures |
| `/charimg/` | characters |
| `/actorimg/` | actors |
| `/setimg/` | sets |
| `/sfx/` | sounds |
| `/music/` | music |
| `/traceimg/` | trace images |
| `/animimg/` | animation pictures |

Files are served with byte ranges (206/416). JSON and text are gzipped; files other than video and sound have an ETag (304 when unchanged). [server.py:Handler.send_file]

**API routes that `server.py` handles itself**

| Route | What it does |
|---|---|
| `GET /api/meta` | Catalog, characters, settings, defaults, presets and network info. |
| `GET /api/plan`, `POST /api/plan/run` | The weekly plan. |
| `GET\|PUT /api/idle` | Auto-make. `PUT` changes only `idle.on`. |
| `GET\|PUT /api/gaming {on}` | Gaming mode's switch. `GET /api/idle` carries its state too. |
| `POST /api/server/restart {force}` | Restart the server. |
| `GET\|POST /api/server/update` | What an update would bring; pull it and restart. |
| `POST /api/client-error` | Log a browser error. |
| `GET /api/jobs`, `GET /api/jobs/<id>?from=N` | The job list and one job's log. |
| `GET /api/jobs/interrupted`, `POST /api/jobs/interrupted/resume\|dismiss` | Jobs left open by a restart. |
| `POST /api/jobs/<id>/retry\|stop\|pause\|resume`, `POST /api/jobs/<id>/move {to: first\|up\|down\|last}` | Job controls. |

### API area modules ([server.py:AREAS,ROUTES])

| Module | `/api/<head>` | Main routes |
|---|---|---|
| `make_web.py` | ai, batch, scenes, autodirect, variation, remix, factcheck, castcards, preview, translate | `POST /api/ai/titles\|script\|source\|secret`, `POST /api/batch`, `POST /api/autodirect`, `POST /api/variation`, `POST /api/remix[/pick]`, `POST /api/factcheck {id\|episode, fix?}`, `POST /api/castcards`, `POST /api/preview`, `POST /api/translate` [make_web.py:handle] |
| `videos_web.py` | episodes, render, videos, stats, zipline, instagram, facebook, youtube, tiktok, postiz | `GET/PUT/DELETE /api/episodes/<id>`, `POST /api/episodes/<id>/apply`, `POST /api/render`, `GET /api/videos`, `PUT/DELETE /api/videos/<key>`, `POST /api/videos/delete\|restore`, `POST /api/videos/<key>/cover`, `GET/PUT /api/stats`, `POST /api/stats/fetch`, `/api/<platform>/check\|connect\|callback\|prepare\|post`, `/api/postiz/channels\|slot\|captions\|draft`, `/api/zipline/check\|link` [videos_web.py:handle] |
| `sets_web.py` | sets, themes, comfy, home | `GET /api/sets`, `POST /api/sets/generate\|starter\|from-image\|from-map\|from-map-make\|pattern\|trash_made\|unhide`, `GET /api/sets/mapview`, `/api/sets/missed[/hide]`, `PUT/DELETE /api/sets/<id>`, `GET/PUT /api/sets/<id>/layout`, `POST /api/sets/<id>/regenerate\|preview\|3d`, `GET /api/sets/<id>/model.glb\|map\|mapview`, `GET /api/themes`, `GET /api/comfy/status`, `/api/home[/pet\|ready\|make\|souvenir/<x>]` [sets_web.py:handle] |
| `assets_web.py` | assets, props, music, sfx, voices | `/api/assets/props[/<kind>[/make3d\|redraw]]`, `/api/assets/props/make3d_all`, `/api/assets/fx[/<name>\|/preview]`, `GET /api/assets/stock`, `GET/DELETE /api/props[/<kind>]`, `/api/music[/generate\|/restore\|/<name>[/wave]]`, `/api/sfx[/regenerate\|/slots\|/<slot>[/generate\|/custom\|/restore\|/wave]]` (a change answers `undo`, `restore` takes it as `at`; the lists say in how many finished videos a sound is `used`; `made_for` = the places a background the studio made for a set is in, null = any other), `/api/sfx/free-recordings[/listen\|/keep\|/<file>]` (Openverse; `closed` = when it answers again), `GET /api/voices/edge` [assets_web.py:handle,assets_api] |
| `characters_web.py` | characters | `GET /api/characters`, `GET/PUT/DELETE /api/characters/<id>` (PUT's `sheet` has only the fields that were changed), `PUT /api/characters/<id>/relationships {other id: {is, kiss}}` (only the pairs that were changed, never in the log), `POST /api/characters/<id>/preview\|activate\|model\|earlier {stamp}\|voice-ref\|say`. `/clothes {clothes}` (the user's answer when `closet.py` can't tell, kept in the profile until another model comes), `/new {do: use\|keep\|again}`: a new model waits in `assets/characters/.new/`, is drawn there (`/newimg/<id>.png`) and takes over only with `use`; the one before is kept with a stamp. A first model is used at once [characters_web.py:handle,waiting,swap_model] |
| `closet_web.py` | closet | `GET /api/closet` (who wears what, the outfits, open fittings), `GET /api/closet/trash`, `POST /api/closet/wear\|fit {character, outfit}`, `/propose {character, episode}` (`{outfit, name, why}`, outfit null = nothing fits clearly), `/delete {ids}`, `/restore {outfit}`, `PUT /api/closet/<id> {name, words, group}`; pictures `/closetimg/<outfit>/<character>/<front\|back\|close>.png`. The work is `pipeline/closet.py`'s, imported lazily [closet_web.py:handle] |
| `settings_web.py` | settings, ollama, fonts, examples | `GET/PUT /api/settings`, `GET /api/ollama/models[/big][?url=]`, `GET /api/fonts`, `/api/examples` (the writer's example scripts) [settings_web.py:handle] |
| `actors_web.py` | actors | `GET/POST /api/actors`, `PUT/DELETE /api/actors/<id>`, `POST /api/actors/guests\|keep`, `POST /api/actors/<id>/model`, `/clothes {clothes}` (the user's answer about a rigged model, in the actor's file; it counts until that model changes) [actors_web.py:handle] |
| `anims_web.py` | anims | `GET /api/anims`, `POST /api/anims/make\|gifs\|tidy`, `PUT/DELETE /api/anims/<name>` [anims_web.py:handle] |
| `ideas_web.py` | ideas | `GET /api/ideas[/fresh?n=]`, `POST /api/ideas[/fetch\|/clear\|/restore\|/<id>/titles]`, `PUT /api/ideas/<id>`; `start_fetch` [ideas_web.py:handle,start_fetch] |
| `imported_web.py` | imported | `GET /api/imported[/models\|all\|duplicates]`, `POST /api/imported/upload\|dedupe\|category\|rebuild\|convert\|delete`, `PUT/DELETE /api/imported/model/<id>`, `DELETE /api/imported/pack/<id>` [imported_web.py:handle] |
| `schedule_web.py` | schedule | `GET /api/schedule[?year&month\|/slot\|/video/<key>\|/postall]`, `POST /api/schedule[/postall\|/<id>/now\|/<id>/delete\|/<id>/restore]`, `PUT/DELETE /api/schedule/<id>`; `after_render`, `spec_for`, `post_all`, `loop` [schedule_web.py:handle] |
| `autoreply_web.py` | autoreply | `GET /api/autoreply[/check]`, `POST /api/autoreply/renew\|forget\|retry\|run`; `run`, `loop`, `state` [autoreply_web.py:handle] |
| `cloud_web.py` | cloud | `GET /api/cloud/models[?fresh]`, `GET /api/cloud/check` [cloud_web.py:handle] |
| `status_web.py` | status | `GET /api/status` → `{level, checks[{name, level, detail, fix?, go?}]}`. `warn` / `bad` only for what a video or a post needs and is switched on; `note` = worth knowing, the dot stays green; `go` = the part of Settings, or `jobs` [status_web.py:handle,checks] |
| `storage_web.py` | storage | `GET /api/storage` (the groups), `GET /api/storage/<group>` (one group's size), `POST /api/storage/clean {what: frames\|old\|leftover\|logs\|previous\|posting\|recordings\|trash\|generated}` [storage_web.py:handle,clean] |
| `trace_web.py` | trace | `GET /api/trace`, `GET /api/trace/job/<id>?after=N`, `GET /api/trace/app/<day>?after=N`, `/api/trace/<job\|app>/<id>/copy` (`for_claude`: only the studio's own sentences, files, times and counts) (read-only) [trace_web.py:handle,for_claude] |
| `method_web.py` | method | `GET /api/method[/<id>]` (approvals, stagings, jobs), `POST /api/method/job` (a clip's job), `POST /api/method/desk {shots, title, source, desk_news, mood\|ticker}` (a Desk video's mood or ticker; nothing asked = is the topic serious), `POST /api/method/case` (a Case File on / off, sign words; nothing asked = may it be one), `POST /api/method/approve`; job, desk and case write nothing [method_web.py:handle,desk_edit,case_edit] |
| `visuals_web.py` | visuals | `POST /api/visuals/choose {title, shots, captions}`, `POST /api/visuals/draw {visual, line, set, title, set_variant}` (job), `POST /api/visuals/upload` (raw body) [visuals_web.py:handle] |
| `gameplay_web.py` | gameplay | `GET /api/gameplay` (recordings, games, free space), `POST /api/gameplay/upload {name, size, modified}` and `PUT /api/gameplay/upload/<id>?at=N` (raw piece; 409 = the file ends elsewhere, ask again), `GET /api/gameplay/steam[/<id>/picture]`, `POST /api/gameplay/make {id\|steam, game, length, sound, tracks, character, mode, side, size, hint}` (job; `note` = no sound; the hint only goes into `recording.json`), `GET /api/gameplay/<id>/still?at=S`, `GET/PUT /api/gameplay/boxes` (places of names), `DELETE /api/gameplay/<id>` [gameplay_web.py:handle] |
| `crew_web.py` | crew | `GET /api/crew` (name, job, model, notes), `DELETE /api/crew {role, id}` (a note is named by its id: its text would be in the server's log) |
| `skits_web.py` | skits | `GET /api/skits` (who can play and why not, what they are to the main character, what is missing, the skits with their job), `POST /api/skits {idea, with, read}`, `GET/PUT/DELETE /api/skits/<key>` (the story to read, the user's own title and lines, to the trash), `POST /api/skits/<key>/make {pictures}` (goes on, or other pictures); jobs `skit_write` (only the story) and `skit` |
| `gif_web.py` | gif | `GET /api/gif[/file/<name>.gif]`, `POST /api/gif/upload\|convert` [gif_web.py:handle] |

### Helper modules (no routes)

- `episode_edit.apply(path, body)`: the video editor's save. `mend(ep)`: takes out a prop that acts, a room thing the render can't show, or a change by hand of somebody or something that isn't there any more; the answer's `mended` says which. Never a refusal. [episode_edit.py:apply,mend]
- `jobsave.py`: `save`, `recover`, `interrupted`, `take`, `alive`, `kill_old`. [jobsave.py]
- `gaming.py`: `loop`, `look`, `switch`, `apply`, `info`, `LIGHT` (jobs that run on while you play). [gaming.py]
- `proctree.py`: `programs`, `tree`, `suspend`, `resume`, `kill`. [proctree.py]
- `logs.py`: `setup`, `request`, `event`, `job_*`, `summary`. [logs.py]
- `update_web.py`: `check`, `update`: only `git fetch` and `pull --ff-only`. [update_web.py:check,update]
- `watchdog.py`: `start(port)`, `dump`, `no_quick_edit`. [watchdog.py]
- `make_icons.py`: a CLI that needs Pillow. [make_icons.py:main]
- `viewer.html`: the three.js page that loads `/api/sets/<id>/model.glb`. [viewer.html]
- `shot3d_web.py` (`/api/shot3d`): one shot for the editor's 3D view. `POST {id, shot, who}` gives a key and starts a `shot3d` job (lane `scene`) unless the read-out is there; `GET /<key>?who=` tells how far it is and that this page still waits; `POST /<key>/close`; `GET /<key>/shot.json|shot.bin`, only while everybody in it still counts as dressed (`shot_export.usable`). A job nobody waits for is stopped (`GONE` 90 s) and never offered again after a restart. [shot3d_web.py:start,state,close]
- `three/`: three.js 0.160 with its GLTFLoader, unchanged, and its licence. `tests/test_shot3d.py` checks that they are the originals.

### Job queue

- **Lanes:** `render` (kinds render, preview, gameplay and skit), `scene` (kind set), `post` (`gaming.LIGHT`: posting, covers and stats) and `other`. Each lane runs one worker thread. [server.py:LANES,lane_of,worker]
- **Statuses:** `queued`, `running`, `done` and `failed`. There are also two flags, `stopped` and `paused`. [server.py:Job,run_job]
- **Progress:** progress comes from stdout lines `PROGRESS <0-1> <stage>`. [server.py:run_job]
- **`around`:** a job may carry a context manager that gives it its own temporary files (the fact check of shots that aren't saved). Such a job is not saved for a restart and never offered again. [server.py:Job,submit]

## Invariants

- **Queue:**
  - Each lane runs one job at a time.
  - The newest 50 jobs are kept, and each job log is capped at 3000 lines.
  - A stopped job ends as `failed`, and `on_done` runs only on exit 0 when the job wasn't stopped. [server.py:worker,submit,run_job,stop_job]
- **Ids:**
  - Episode ids match `[a-z0-9][a-z0-9_-]{0,60}`. [server.py:episode_path,ID_RE]
  - Set ids match `[a-z0-9_]{1,80}`. [sets_web.py:handle]
  - Video keys match `[\w.-]+` (an optional `previous/` prefix is allowed). [videos_web.py:video_file]
- **A base model is never sent without clothes:** every picture of a character goes through `closet_web.look`, `send_picture` or `send_actor_picture`; when it can't be told whether a model is a base (`pipeline/shown.py`), nothing is sent, and without `closet.py` no model can be added. A picture older than the model shows another body and doesn't count. The picture of a replaced model is kept as `.picture.png`, a name no route serves. [closet_web.py:is_base; characters_web.py:KEPT]
- **Uploads:** uploads must be 1 byte to 300 MB. Sets take `.png/.jpg/.jpeg/.webp` or `.bsp`, characters `.vrm`, and imported packs `.zip`. A picture on cue is a PNG or JPG of at most 20 MB, made into a PNG by ffmpeg; one that can't be checked is refused. [server.py:MAX_UPLOAD; sets_web.py; characters_web.py; imported_web.py; visuals_web.py]
- **Gameplay recordings:**
  - No limit for the file, only for one piece (300 MB). The size of `source.part` says how far an upload is; a piece for another place gets 409 and changes nothing.
  - A recording is refused when less than its size + 5 GB is free, with both numbers. One that can't be read as a video goes to `recordings/.trash`.
  - A Steam id from the browser is only compared with the listing, never made into a path, and no answer holds a folder.
  - One job a recording. While it is queued or running, the recording can't be removed.
  - The hint belongs to one video and is only in `recording.json`: not in the job's command, the listing or the server's log. [gameplay_web.py:make,listing, logs.py:SECRET_WORDS]
  - The still for marking names is only in the answer, never on disk (`no-store`). [gameplay_web.py:piece,need_room,make,remove,still]
- **Skits:**
  - The idea is only in `skits/<key>.json`: not in a job's command or title, nor in the server's log. A job's command is only the key, so it goes on after a restart and never writes a second story. [skits_web.py:handle,_submit]
  - What the two are to each other comes from `pipeline/persona.py` when a skit is started, never from the request, and stays in its story. [skits_web.py:start]
  - `auto` and `touch` in a story are only auto-make's (`start(b, auto)`), never from a request. [skits_web.py:start]
  - While a job of a skit waits or runs, its story can't be changed, removed or started again; `pipeline/skit.py:alone` holds that for every other way to start it. [skits_web.py:_free]
  - A job may name itself with a line `TITLE <name>`. [server.py:run_job]
- **PIN:**
  - The `lp_auth` cookie is an HMAC of the PIN with the secret in `config/cookie.key`; another PIN = log in again.
  - 10 wrong tries (`MAX_GUESSES`) from one device lock it out for 10 minutes.
  - The PIN is skipped when none is set or the client is localhost.
  - Requests with a foreign Origin or Host are refused.
  - Without the cookie, `/api` answers 401 and other paths redirect with 303 to `/login`. [server.py:Handler.authorised,pin_token]
- **Deletes are never permanent:**
  - Episodes go to `episodes/.trash`, videos to `output/.trash`, gameplay recordings to `recordings/.trash`, a deleted skit's lines to `skits/.trash`, and sets, props, actors, characters and animations to their own `.trash`.
  - Built-in and ready sets are only hidden.
  - The exception is `POST /api/storage/clean` with `frames`, `old`, `leftover`, `logs`, `posting` (copies older than an hour) or `trash`, which deletes files for good. [videos_web.py:delete_video; sets_web.py:handle; storage_web.py:clean]
- **Source:**
  - `POST /api/ai/source {given}` answers `source.read`'s `{url, title, text}` (`cut` when pasted text was too long), or `{error}` with a sentence meant for the user.
  - `POST /api/ai/script` takes `source` (re-tidied by `given_source`, nothing from the browser is trusted) and answers with the source the script was really written from, or `null`.
  - `POST /api/factcheck {episode}` checks directed shots that aren't saved, in `build/facts_<12 hex>/`, which is removed when the job ends; at most 500,000 characters. [make_web.py:given_source,check_shape,check_folder,handle]
- **Refused while jobs are busy:** storage clean, `trash_made`, and `restart` without `force`. [storage_web.py:handle; sets_web.py:trash_made; server.py:Handler.api]
- **Idle auto-make** runs only when all of these hold:
  - it is switched on, and gaming mode is off;
  - nothing is queued or running;
  - at least 15 GB of disk is free. [server.py:idle_state]
  - It is asked again after planning, right before the video starts. [server.py:run_idle_batch]
- **Post everywhere** covers Instagram, Facebook and YouTube (`POST_ALL`); TikTok only when it is ticked in the 📤 Post popup (`POST_TO`), and only as a draft: a waiting direct post isn't moved from there. [schedule_web.py:POST_ALL,POST_TO]
- **Saved jobs:** `jobsave` saves nothing before `recover()` has run. [jobsave.py:save,recover]

## Side Effects

- **Job processes:**
  - Each job starts a subprocess (`cwd` = repo root, `CREATE_NO_WINDOW`, env `STUDIO_JOB_ID`).
  - Stopping or pausing a job acts on its whole process tree (taskkill /T /F, NtSuspendProcess). [server.py:run_job; proctree.py]
- **Writes:**
  - `episodes/<id>.json`, `output/labels.json` and `build/series/*.json` (batch specs);
  - `build/facts_<id>/` while a fact check of unsaved shots runs;
  - `build/thumbs/` (small covers) and `build/gameplay_thumbs/` (pictures of Steam recordings);
  - `recordings/<id>/` (uploads and `recording.json`) and `recordings/boxes.json`;
  - `build/<platform>_<key>.json` (post specs) and `build/jobs_open.json` / `build/jobs_interrupted.json`;
  - uploads into `build/set_refs/`, `build/maps/`, `assets/...` and `output/gifs/`. [videos_web.py; make_web.py; jobsave.py; sets_web.py; gameplay_web.py]
- **Before a re-render:** the old mp4, shot sheet and cover are copied to `output/previous/`. [server.py:queue_render]
- **First render:** the look is saved into the episode. [server.py:remember_look]
- **Logs:**
  - `logs/server-YYYY-MM-DD.log`, with secret fields masked, kept 90 days (`KEEP_DAYS`);
  - `logs/jobs/<id>.log`;
  - `logs/hang-*.txt` from the watchdog. [logs.py; watchdog.py:dump]
- **Background threads:**
  - 3 lane workers;
  - `plan_loop` (every 300 s) and `idle_loop` (every 60 s);
  - `autoreply_web.loop`, which renews tokens and sends Instagram DMs;
  - `schedule_web.loop`, which posts due items every 30 s;
  - `trace_loop`, which clears traces older than 30 days once a day, and `videos_web.warm_up`, which reads the lists once at the start;
  - the watchdog. [server.py:main; autoreply_web.py:loop; schedule_web.py:loop]
- **Network:**
  - Ollama, ComfyUI and OpenRouter (`/models`, `/key`);
  - the page a user gives as a source (`source.read`, public addresses only);
  - the Instagram, Facebook, YouTube and TikTok APIs, Postiz, Zipline and Discord webhooks;
  - unpkg (three.js) from the browser. [status_web.py; cloud_web.py; videos_web.py]
- **Restart:** starts a new `server.py`, then calls `os._exit(0)`. [server.py:restart_app]

## Verification

```powershell
python -m unittest discover tests
```

A 404 on a new route means the server needs a restart, because it imports the pipeline modules only once. Use the preview servers `studio-dev` (:8766) and `studio-check` (:8767), never :8765.
