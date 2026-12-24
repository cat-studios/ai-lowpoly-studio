# Low Poly Studio — repository blueprint

## System Overview

Low Poly Studio is a local web app and pipeline. It turns a short "What if…?" script into a vertical 1080×1920 Instagram Reel in an N64 / VHS low-poly style, starring the user's VRoid character.

[README.md](./README.md) is the user guide. [CLAUDE.md](./CLAUDE.md) is the developer map. This file is the contract index: what each part promises, and which part talks to which.

```
browser (web/js) ──HTTP──▶ web/server.py ──subprocess jobs──▶ pipeline/*.py CLIs
                                 │ imports                         │
                                 ▼                                 ▼
                         pipeline modules            Blender · ffmpeg · voice-venv
                                                     Ollama · ComfyUI · social APIs
```

### How a video gets made

1. **Write.** The writer `pipeline/llm_writer.py` turns a title into a script.
2. **Direct.** `pipeline/autodirect.py` turns the script into shots.
3. **Render.** `pipeline/run_episode.py`:
   - records the voice;
   - renders the frames in Blender;
   - captions and encodes the video with ffmpeg;
   - makes the cover and runs the check.
4. **Post.** The posting modules publish the video or make drafts. The calendar (`pipeline/schedule.py`) can run them at set times.

### How the web app runs the pipeline

The web server:

- runs one job at a time in each of three lanes: render, scene and other;
- reads the `PROGRESS` lines that jobs print;
- runs the timers for idle auto-make, the weekly plan, the calendar and the Instagram auto-reply.

## Subdirectories & System Boundaries

| Directory | Contract | Boundary |
|---|---|---|
| `pipeline/` | [./pipeline/EGM.md](./pipeline/EGM.md) | Everything that makes, renders, checks and posts videos. Each module is importable, and many are also command-line scripts. Some run inside Blender or in `tools/voice-venv`. Talks to Ollama, ComfyUI, the social and stats APIs, and the files under `build/`, `output/`, `assets/` and `sets/`. |
| `web/` | [./web/EGM.md](./web/EGM.md) | The HTTP server, the JSON API (`/api/<area>`, one `*_web.py` module per area) and the job queue. It imports `pipeline/` modules and starts pipeline scripts as jobs. Its browser half, `web/js/`, is documented in [./web/js/EGM.md](./web/js/EGM.md). |

Folders not documented here:

- `tests/`: unit tests.
- Data folders, gitignored: `assets/`, `sets/`, `episodes/`, `output/`, `build/`, `logs/`, `config/`.
- `tools/` (the voice venvs) and `docs/`.

## Global Invariants

- **Nothing the user made is hard-deleted.** Deletes and replacements go to `.trash/` folders, or to `sets/.hidden.json` for ready places and built-in sets. This covers:
  - episodes, sets, props, actors, characters and packs;
  - sounds, music and videos.
  
  [pipeline/actors.py:remove, pipeline/imported.py:delete_models, pipeline/make_set.py:backup_set, pipeline/setgen.py:hide]
  
  Exceptions:
  - Settings → Free up disk space empties render frames and `.trash` folders, by the user's choice [web/storage_web.py];
  - trace logs older than 30 days are pruned [pipeline/studiotrace.py:prune].
- **Secrets stay on the server.**
  - Secrets in `config/settings.json` are masked before they reach the browser [pipeline/settings.py:public_settings].
  - Tokens and keys are kept out of logs and error text [pipeline/igreply.py:graph, pipeline/zipline.py:_req].
- **Nothing goes public without the user.**
  - Postiz posts and TikTok uploads are drafts only [pipeline/postiz.py:draft, pipeline/ttpost.py:post].
  - TikTok is only part of 📤 Post when the user ticks it, and stays a draft [web/schedule_web.py:POST_TO].
  - Jobs interrupted by a restart are resumed only when the user asks [web/jobsave.py].
- **Ids and files are safe.**
  - Ids match `[a-z0-9_-]` patterns [pipeline/settings.py:valid_id].
  - A new set never overwrites another set [pipeline/make_set.py:create_set].
  - JSON that both the app and the user edit is written atomically [pipeline/settings.py:write_json].
  - Uploads are size-capped [web/server.py].
- **Old videos keep their look.** A video's first render saves its look into the episode file, so later changes to the global settings don't alter it [web/server.py:remember_look].
- **AI and ComfyUI are optional.** Without them, the helpers fall back to plain defaults (a picture on cue becomes its word). The exception is ComfyUI's `required` texture mode, which fails loudly [pipeline/llm.py:chat, pipeline/comfy.py:texture_set].

## Global Side Effects

**Processes started:**

- Blender 5.3, headless;
- ffmpeg and ffprobe;
- the `tools/voice-venv` Python for Chatterbox, Whisper and Pillow, and `tools/kokoro-venv` for Kokoro;
- HyperFrames through `npx`, for the phone's lock screen;
- PowerShell `System.Speech`.

[pipeline/run_episode.py:tool]

**Network calls:**

- **Local AI and tools:**
  - Ollama (local, or the big server);
  - OpenRouter;
  - ComfyUI (Z-Image, ACE-Step, TRELLIS 2).
- **Fact check, ideas and voices:**
  - Wikipedia;
  - the idea sources;
  - Openverse (CC0 sound recordings);
  - Edge TTS and ElevenLabs.
- **Posting and stats:**
  - Instagram and Facebook Graph;
  - YouTube Data, Analytics and Google OAuth;
  - TikTok;
  - Postiz;
  - Zipline;
  - Discord webhooks.
- **Browser only:** `unpkg.com` serves three.js to the 3D views.

**Files written:**

- `build/`: renders, caches and job state;
- `output/`: videos, covers, checks and post records;
- `assets/`: the libraries and stats;
- `sets/`;
- `episodes/`;
- `config/settings.json`;
- `logs/`: server, job and trace logs.

**Web server listening:**

- `127.0.0.1:8765` by default;
- `0.0.0.0` with `--lan`, behind an optional PIN.

[web/server.py:main]

## System Verification

```powershell
python -m unittest discover tests
```

Web pages can be checked on the dev preview servers in `.claude/launch.json`: `studio-dev` on :8766 and `studio-check` on :8767. Test renders run in the production install, not in this copy (see [CLAUDE.md](./CLAUDE.md)).
