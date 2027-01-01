# web/js — the studio's browser app

## Overview

These are plain browser scripts with no modules and no build step. They share one global scope and `web/index.html` loads them in a fixed order:

1. `icons_data.js` and `icons.js` come first.
2. Then `core.js`.
3. Then the page files.
4. `boot.js` comes last.

Each page file adds a draw function to `PAGES`, and `boot.js` routes `location.hash` to it. The menu with its dropdowns is in `web/index.html`; `boot.js` marks the open page (Create for Skits, Gameplay and Ideas too) and closes them. The order matters only for code that runs at load time. Every server call goes through `api()` to the `/api/...` routes served by [`web/`](../EGM.md).

## Interface

### Shared core (`core.js`)

| Function | Role |
|---|---|
| `$`, `$$`, `esc`, `options`, `ago`, `titleCase`, `fmtDur` | DOM and string helpers. `esc` escapes `&<>"'`. [core.js:esc] |
| `app`, `META`, `PAGES` | The page root, the server metadata (`refreshMeta` reads `GET /api/meta`) and the page registry. [core.js:app,META,PAGES,refreshMeta] |
| `api(method, url, body, raw)` | The fetch wrapper. It sends JSON, or a raw `{body, headers}` for uploads. [core.js:api] |
| `toast(msg, error, {label, run})`, `guard(fn)`, `busy(btn, label, fn)` | Error and busy handling. A message can have a button: `undoable(msg, back)` = Undo after a delete, `jobFailed(j, msg)` = Details, which opens the job (`showJob`). `reportError` sends `POST /api/client-error`. [core.js:guard,reportError] |
| `openModal({title, body, buttons, wide, onOpen, changed})`, `uiConfirm`, `uiPrompt` | Dialogs. Use these, never `prompt()` or `confirm()`. With a changed field in it a click beside it does nothing, and ✕, Escape and a button without `onClick` ask first. Not asked: search fields, a primary button without `onClick` ("Done": the changes count already), a started job. `enter: false`: Enter in a field presses nothing (the Post popup). `changed`: `false` = nothing to lose, a function for what isn't a field. [core.js:openModal,uiConfirm,uiPrompt] |
| `pageSlice`, `pagerHtml`, `bindPager`, `PAGER` | Lists shown a page at a time. [core.js:pageSlice,pagerHtml,bindPager] |
| `watchJob(job, box, onDone, onGone)` | Polls `GET /api/jobs/<id>?from=N`. `onGone`: the server answers 404, the job is from before a restart; without it `onDone` gets `{status: "failed", stopped, gone}`. [core.js:watchJob] |
| `updateQueue`, `drawQueue`, `toggleJobPanel`, `drawJobPanel` | The top-bar queue and the job panel (`GET /api/jobs`): Making now, Next, Finished. `jobAct` = its buttons; a post asks first, and a job with `look` (it may be there already) has no Try again. `SITES` = where a post is looked at. Job buttons send `POST /api/jobs/<id>/stop\|pause\|resume\|retry` and `POST /api/jobs/<id>/move {to}`. [core.js:drawJobPanel] |
| `voiceEditor(box, voice, onChange, {charId})` | The voice picker. Uses `GET /api/voices/edge` and `POST /api/characters/<id>/voice-ref`. [core.js:voiceEditor] |
| `UNSAVED`, `redrawOpen(page)`, `copyText`, `calLocal` | The unsaved-work guard, a redraw only when that page is open, copying that works without https, local calendar times. [core.js] |
| `WHERE`, `LIGHT`, `LIGHT_ICON`, `COMFY_MODES`, `JOB_ICON`, `ENGINES` | Shared label maps. [core.js] |

### Icons (`icons.js`, `icons_data.js`)

- `iconSvg(name, cls)`, `stripEmoji(s)`, `iconify(root)`.
- A MutationObserver swaps emoji for lucide icons. The data comes from `icons_data.js`: `ICON_SVG`, `EMOJI_ICON` and `EMOJI_DOT`, generated from lucide-static. [icons.js:iconify,watchIcons; icons_data.js:ICON_SVG,EMOJI_ICON,EMOJI_DOT]

### Routing (`boot.js`)

- A page that waits for the server checks `pageOpen(...)` before it draws. `route()` shows an error only while its address is still open.
- `route()` reads the first part of the hash, and `create` is the default. It draws the row with the four choices (`makingRow(makingNow())`) into `#making`, outside `#app`, before the page.
- The start IIFE calls `refreshMeta`, `route`, `updateQueue` and `askInterrupted`.
- `askInterrupted` uses `GET /api/jobs/interrupted` and `POST .../resume|dismiss`. A job with `look` has no tick.
- `refreshStatus` and `openStatus` use `GET /api/status`. [boot.js:route,askInterrupted,refreshStatus]

### Create page: the editor (`create.js`, `videos.js`, `vtimeline.js`)

- **Addresses:** `#create` = the start page (`drawCards`, `MAKE`), `#create/~talk` = She talks (`#create/new` too), `#create/~empty` = Empty, `#create/<id>` = that video. No video id has a `~`. [create.js:createKind,makingNow]
- **The start page's box** is `START`: `text`, and `idea` when one was picked (typing drops it: typed text never claims a source). It is one idea with the Skits field: `startRoute` copies it to `SK.idea` when Skits opens and back when it is left
  (changed text is no picked idea any more). `talkPreset` gives it to She talks (`ideaPreset`, as the Ideas page). It empties once the video is saved or the skit started. `drawFresh` reads `/api/ideas/fresh?look=1`, which never starts a fetch. [create.js]
- **Before there are shots** `.ve-page` has the class `ve-start`: the timeline is mounted as always, but only the title, the Script panel and a folded More (`drawText(true)`) show. The class goes with the first shots and never comes back while the video is open. [videos.js:stage]
- A picked set is `S.place`: ✨ Write and 🎬 Make the shots keep it until it's taken off (`S.off`: an Undo can't bring that one back unseen). It is known while the video is open, and for a saved video without shots. [create.js:scriptPanel]
- `pageCreate()` opens the editor on a new or saved video: `editorPage(id, root, preset)` [videos.js] with the timeline `veTimeline` [vtimeline.js] and the ✍ Script panel `scriptPanel` [create.js]. `openEpisodePicker` is 📂 Open.
- `CS` holds the asked AI model and the preset for the next new video (from the Ideas and Sets pages). `blankEpisode()`, `episodeId(title)`, `brainrotOn()`, `ctaWord`, `ctaDefault`; `ctaSecret` (`POST /api/ai/secret`) and `ctaForget` (drops the AI's secret when the script changes, never the user's text). [create.js]
- **Two boxes beside the video**, each with its own state: the tool (`T.panel`, `.vt-tool`, the panels of `VE_TOOLS`) and the picked shot (`T.sel`, `.vt-pick`, `fixBody` / `bindFix`). `VT.panel(name)`
  opens a tool by its panel's name (a shot's rare fields sit in a folded More: `moreOf` names what is set and says whether it opens), `""` closes it, `"clip"` goes to the shot. Between 760 and 1100 px one of them shows (`T.side`). `fill` redraws a box only when its content changed, never while a field in it is typed in or its list is open, and keeps
  its scroll, folds, the field you are in and what is marked `data-busy` (`busy` in core.js does); a redraw asked for by a field's `change` waits (`soon`) until the click or Tab that left it has landed. A new render or
  preview replaces only the video (`screen`). [vtimeline.js:fill,inspect,panel; videos.js:VE_TOOLS]
- **A video's own settings** (Look, Watermark, Text): `ownRows(obj)` draws the rows of `S_TABS` (settings.js) with `settingRow`, so names, order and helps are never copied. `usual(obj)` = Settings, with the picked look on
  top; `isOwn` = the video says something else; `backToUsual` takes it out of the video. [videos.js]
- **Clothes** (`wears.js:wearPanel`): `ep.outfits` = `{character: outfit}`, missing = as usual. Shown in Cast only for a model without clothes of its own (`base: true` in `GET /api/closet`), with the closet's own pictures. `POST /api/closet/propose` on a tap,
  and once a character after the shots were made, as a line above the editor; nothing is written without a tap. "No thanks" and "As usual" by hand are kept in localStorage `lp_wear_no`, by video. `vtOutfits` = what the picture key sees: a render writes what they wore into the video.
- **Names** (`names.js`): `SHOT_NAMES` and `ACTION_GROUPS` give the catalogue's words everyday names, used by the lists (`wordOptions`, `actionOptions`), the timeline and More. Only shown: the values stay the inner words. A new
  camera, action, face, move or light needs a name there (a test says so). `pickAction` = 🔎.
- The timeline's `VT_SKIP_TOP` / `VT_SKIP_SHOT` copy run_episode's `PICTURE_SKIP` / `SHOT_SKIP`: they decide "Quick" or "Full re-render". [vtimeline.js:vtPicture]
- **The source:** `ep.source` = `{url, title, text, how}`, the box "What is this based on?". `how`: `new` (not written from yet), `old` (the script is from an earlier one; empty `text` = that one was removed), `found` (the writer's own Wikipedia article, looked up again on the next write), none = yours and used; `idea: true` = the idea's own page (`ideaPage`: NASA, Hacker News or English Wikipedia ideas only, the same list as `batch.IDEA_PAGES`). `null` = written without one ("No source: told as a story"). The studio reads `how` and `idea` too, for part 2s and remixes (`batch.page_of`, make_web's variation). 🪄 sends the source the script was written from (`S.wrote`), not a newer one in the box. [create.js:scriptPanel,ideaPage]
- The box reads on change (`readSource`) and ✨ Write waits for it. Pasted text longer than 20,000 characters says it is cut (`S.cut`, never saved). A made-up kind sets the idea's page aside (`S.kept`) and puts it back when the kind changes. [create.js:readSource]
- Directing a video with a source or of a fact kind sends its shots to `POST /api/factcheck {episode}`; nothing is saved. A result only counts for the script it started with (`S.checked`). [create.js:autoCheck]

### Pickers and helpers (`editors.js`)

- `checkTranslation` (`POST /api/translate`).
- `pickActor`, `pickImportedModel` (both read `GET /api/actors`).
- `speakersOf`, `mainId`, `langName`. [editors.js]

### Pictures on cue (`visuals.js`)

- **Plain functions on shots** (run in Node by `tests/test_visuals_js.py`): `vzRuns` (the sentences), `vzKeep(shots, op)` (cut, move, join: each picture goes with its word), `vzCarry(from, to)` (by the line's text), `vzSettle(shots, done)` (finished drawings), `vzBuild` (the Change popup), `vzSaved` (what is saved). [visuals.js]
- `visualPanel(o)` is the block in every clip's panel (`html`, `paint`, `click`, `pick`) and the Choose pictures button (`choose`). Routes: `POST /api/visuals/choose|draw|upload`, `/visualimg/`. [visuals.js:visualPanel]
- `shot.visual` sits on the first beat of its sentence. `visual._job` marks the one that waits for a drawing, so a result never lands on another or a newer picture. `_job`, `_prev` and `_fail` are never saved: `vzSaved` writes the old picture while its replacement is drawn. After a restart the visual waits for the resumed job. Only Draw it now replaces a drawn or uploaded file; Save keeps it. [visuals.js:vzSettle,vzBare]

### One shot in 3D (`shot3d.js`)

- `openShot3d({host, id, shot, picture, changed, again, closed})` puts the view over the video (`veTimeline.in3d` opens it) and returns `{close, check}`. It saves nothing: a change by hand goes into the open video through `write` / `writeNext`, with the timeline's own Undo. While it is open it takes Space, Escape and the arrow keys before the timeline does. A closed view tells the server, so building stops. [shot3d.js:openShot3d; vtimeline.js:in3d]
- `shot3dScene(THREE, meta, bin)` places everything as `pipeline/shot_read.py` wrote it: `show(k)`, `floor(p, k)` (the lowest a camera may be while looking around). It never works out a movement and never shows a moment between two frames. `pipeline/shot_measure.py` checks it against Blender. [shot3d.js:shot3dScene]
- A read-out with anything in `wrong` isn't shown. [shot3d.js:show]
- `shot3dHand(S, THREE, v)` (`shot3d_hand.js`) is the moving: names, handles, arrow keys, what is in the way (over the whole shot; for the whole video also the other shots of that place), what goes along (`group`), the question for furniture. [shot3d_hand.js:shot3dHand]
- `shot3dCam(S, v, h)` (`shot3d_cam.js`) is the camera by hand: Starts here, Ends here, Nearer, Further, Follow, the studio's own, in the next shot too. Every tap is one Undo. What a limit does is said, also when it's at another moment of the shot; a way through a wall of a game map is refused. While looking around a drag turns the view and a tap picks. Who it follows isn't in the shot, or it can't be read (`S.lost`): the page shows the studio's own camera and says so, and the timeline names that one. [shot3d_cam.js:shot3dCam]
- `byhand` (`byhand.js`) is the sum, the same as in `pipeline/byhand.py`: change both, then `python tests/test_byhand.py --store` and `pipeline/shot_measure.py --by-hand`. `way` is the camera by hand with its limits at every frame; `hem` comes from the read-out. `split` and `merge` keep the changes when the timeline cuts or joins shots (`merge` says when a second camera is gone). [byhand.js:person,way,split,merge; vtimeline.js:split,merge]

### The method (`method.js`)

- `methodPanel(o)` is the method's block in every clip's panel of a method video (`html`, `paint`, `pick`, `click`, `load`): the clip's job, the staging (asks, then directs again), the Void's note, Good method video. A Desk video also shows her mood (calm / gossip, calm only for a serious topic: full re-render), the ticker (✏ Ticker, as typed: quick), her label and the clip's fact card (🗑 Remove: quick). A mystery says Scary story (Not scary / Make it scary: counts when the shots are made again), a yes-or-no question its two sign words (quick). Routes: `/api/method`, `/api/method/job|desk|case|approve`. Nothing is saved until you save; Undo brings shots, `desk_news` and `case_file` back. [method.js:methodPanel] The prop that acts (`actHtml`, `actStates`, `actSet`, `actRemove`...) and the things in the room (`dressHtml`, `dressOff`) are changed on the page only, no route; the server mends them at the save.

### Pages

| Page | Functions | Main routes |
|---|---|---|
| Ideas | `pageIdeas` (asks), `ideasFrame` (once: the fields you type in), `drawIdeas` (the list, again and again), `ideaClick`, `ideasPull` (get new ones), `openPlan`, `openBatchDialog`, `tplOf` [ideas.js] | `/api/ideas` (+ `/fetch`, `/<id>/titles`), `/api/plan` (+ `/run`), `/api/batch` |
| Sets | `pageSets(cached)`, `setMore` (one set), `setsMore` (the page), `makeSet(way)` (idea, picture, map, pattern), `setJob` (a job's line under the tabs), `wordMenu(title, items)` and `howHtml` (also used by Assets), `editSet`, `openRegenerate`, `openLayoutEditor`, `openThreeD`, `openHome`, `drawMissed` [sets.js] | `/api/sets` (+ `generate`, `<id>/regenerate`, `<id>/layout`, `<id>/preview`, `<id>/3d`, `from-image`, `from-map`, `pattern`, `missed`, `unhide`, `trash_made`, `starter`), `/api/home` |
| Map spot picker | `openMapRegion({file\|set\|from_set})` [mappick.js] | `/api/sets/mapview`, `/api/sets/<id>/mapview`, `POST /api/sets/from-map-make` |
| Assets | `pageAssets(tab)`, `asDo` (More and the tab's one button), `asSearch` + `asGrid` (a searched list, a page of cards at a time), `showAnim`, `makeAnim`, `assetsProps`, `assetsStock`, `assetsFx`, `assetsAnims` [assets.js]; `assetsImported` (Select: its bar at the bottom), `impFailed`, `impPacks`, `editImp` [imported.js]; `assetsActors`, `actorEditor` [actors.js] | `/api/assets/props\|fx\|stock`, `/api/props`, `/api/anims`, `/api/imported`, `/api/actors` |
| Sound | `pageSound(group)` (also `#audio`), `sndPlay` (one at a time, takes in a row), `drawSounds` (a search covers all groups), `drawFree`, `lookFree` (only on a tap), `keepFree`, `soundMore`, `musicMore`, `addSound`, `addMusic`, `saveSettingsPatch` [sound.js] | `/api/sfx` (+ `/free-recordings`), `/api/music` |
| Gameplay | `pageGameplay`, `gpUpload` (pieces of `GP_PIECE` 16 MB, asks the studio where it stands after a break, gives up after `GP_TRIES` 20 in a row), `gpSend`, `gpMake`, `gpSteam`, `gpBoxes` (mark names), `gpBox`; `GP` = the upload and the choices of this window [gameplay.js] | `/api/characters` (names), `/api/gameplay` (+ `/upload`, `/upload/<id>`, `/make`, `/steam`, `/boxes`, `/<id>/still`) |
| Skits | `pageSkits`, `skFormHtml` (idea, second character), `skBondHtml` (what the two are to each other), `skMissing` (why none can be made), `skStart`, `skRead` (the story to change), `skRow`; `SK` = what is typed and picked in this window [skits.js] | `/api/skits` (+ `/<key>`, `/<key>/make`) |
| Videos | `pageVideos`, `drawVideos`, `vidCard` with `vidLines` (what goes on with a video, in words) and `vidAbout` (the rest, under More), `VID_FILTERS` (the first four are buttons, the others a dropdown), `openPost` (the places, when, one button: `/api/schedule/postall`, or a place's own route when its text was changed), `postBox` with `POST_BOX` (a place's fields <-> the `spec` its script takes), `ttDirect`, `openPostiz`, `openMore`, `openCheck`, `openVideoEditor`, `openCover`, `openGuests`, `openVariation`, `openRemix`, `openCompare` [videos.js] | `/api/videos`, `/api/episodes/<id>/apply`, `/api/instagram\|facebook\|youtube\|tiktok/prepare\|post`, `/api/schedule` (+ `/postall`, `/slot`), `/api/postiz/*`, `/api/zipline/link`, `/api/remix`, `/api/variation` |
| Calendar | `pageCalendar`, `calWhy` (what happened, in a sentence), `calAgain` (asks; never for a post with `look` = it may be there), `calAnswer` (It's there / It isn't there), `calItem`, `calDelete` [calendar.js] | `/api/schedule?year&month`, `/api/schedule/<id>` (+ `/now`, `/delete`) |
| TikTok | `pageTiktok`, `drawTiktok` [tiktok.js] | `GET/POST /api/tiktok/drafts` (caption, done), `/api/tiktok/prepare` |
| Closet | `pageCloset` (`#characters/closet`), `drawCloset`, `clStand`, `clCard`, `followFit` (a fitting job, also one started before), `deleteOutfits`, `openClosetTrash`; `CL` = what is tried on and filtered. Shared with Characters: `charTabs`, `CHAR_SEL`, `whoHtml`, `stageHtml` [closet.js] | `/api/closet` (+ `/wear\|fit\|delete\|restore\|trash`, `/<id>`) |
| Characters | `pageCharacters`, `drawCharacter`, `shortHtml` / `longHtml` / `sumUp` (who they are), `bondsHtml` / `bindBond` (relationships), `newIn` (a save sends only what was changed of these), `pageRoom` (`#characters/room`: her room and cat, with the rows and Save bar of settings.js) [characters.js] | `/api/characters` (+ `<id>/activate\|say\|model\|new\|earlier\|preview\|relationships`), `/api/settings` |
| Settings | `pageSettings`, `bindSaveBar` (from here on changes count), `openSettings(part, key)`, `drawSettingsTab` (a section), `drawPart`, `settingRow`, `bindSettings`, `saveSettings`, `settingsSearch`, `refreshIdle`, `setIdle`, `drawPet`, `S_NAV` (the six sections), `S_TABS` (their parts) [settings.js] | `/api/settings` (+ `/reset`), `/api/idle`, `/api/storage` (+ `/<group>`), `/api/server/restart\|update`, platform `check` and `connect` routes |
| Stats | `pageStats`, `drawStats` (`ST` = what is open or picked), `stWorks` (what works best, from `learned.dims`; only `sure` values are findings), `stRow`, `stDetails` [stats.js] | `/api/stats` (+ `/fetch`, `/<key>`) |
| Logs | `pageLogs`, `logsBad` (what didn't work last), `logsCopy` (for Claude), `openTrace`, `pollTrace` [logs.js] | `/api/trace`, `/api/trace/<job\|app>/<id>?after=N` (+ `/copy`), `/traceimg/` |
| GIF | `pageGif`, `gifTitle` (a GIF by its video's title) [gif.js] | `/api/gif` (+ `/upload`, `/convert`) |

## Invariants

- **Errors and polling:**
  - `api()` throws `Error(data.error || statusText)` on any non-2xx answer. [core.js:api]
  - `guard` sends only TypeError, ReferenceError, RangeError and SyntaxError to the server. [core.js:isBug]
  - `watchJob` stops polling only on status `done` or `failed`. [core.js:watchJob]
- **Create:**
  - A link the user typed that can't be read stops ✨ Write with the server's sentence and writes nothing; an idea's own page that can't be read never stops it. A changed or removed source never keeps the old name or the old fact check on screen. [create.js:readSource,sourceHtml]
  - A new video is saved under a new id the first time; a save of a file changed elsewhere is refused (409). [videos.js:editorPage]
- **Settings:**
  - A part keeps the name its section had before 2026-12-31, so every old name works. Every jump goes through `openSettings` or `data-goset` / `data-gokey` on a link. [settings.js:openSettings]
  - The crew's list is `crewList` in `crew.js`; its model and switch are normal rows. [settings.js:settingRow; crew.js]
  - `schedule.days` is seven buttons; none pressed is stored as `[]` = every day, as `schedule.py` reads it. [settings.js:weekDays]
  - A part is drawn when it's opened: a folded one asks no platform and measures no disk. [settings.js:drawSettingsTab]
  - Example scripts not saved yet are kept in `S_EX` while another section is open. [settings.js:examplesEditor]
  - 💾 Save never changes `idle.on`: it writes back the server's current value. [settings.js:saveSettings]
  - Reset keeps the active character, the PIN, every login and key, and the AI servers' addresses; the old file is backed up. [settings.js:bindMaintenance]
- **Icons:** `_iconAttrs` writes an attribute only when its value changes, so the icon observer can't loop. [icons.js:_iconAttrs]
- **Cast:**
  - A speaking person can't be played by an imported model. [videos.js:castAct]
- **Gameplay:** the upload lives in `GP`, so other pages of the studio don't stop it; closing the browser tab asks first. One file at a time. [gameplay.js:GP,gpSend]
- **Limits:**
  - A batch holds at most 10 videos. [ideas.js:pageIdeas]
  - Map spot sizes are clamped to 3–40 m, and spots only go on floors. [mappick.js:list,onpointerup]
- **Videos:** a place's box can't be used while `prepare` reports it isn't ready or has problems. What every box sends is pinned by `tests/test_post_boxes.py`. [videos.js:postBox]

## Side Effects

- **localStorage:** `lp_stab` (the section), `lp_sopen` (parts left open), `lp_settab`, `lp_vidfilter`, `lp_edit`, `lp_brainrot` and `lp_gameplay` (the Gameplay choices, never the hint), `lp_skits_second` and `lp_skits_read` (never the idea).
- **sessionStorage:** `lp_intr_seen`, and the caption style Big sentence text replaced. [settings.js; sets.js; videos.js; create.js; boot.js]
- **Timers:**
  - the queue re-polls itself;
  - `refreshStatus` runs every 120 s and `refreshIdle` every 30 s;
  - `pollTrace` runs every 1.2–15 s;
  - `gpLook` looks every 2 s for a gameplay job started elsewhere, `skLook` for a skit's. [core.js:scheduleQueue; boot.js; settings.js; logs.js; gameplay.js]
- **Load-time listeners:**
  - the icon MutationObserver on `document.body`;
  - document click and change delegates in `sets.js`, `assets.js`, `characters.js` and `videos.js`;
  - `window` error handlers that report bugs. [icons.js:watchIcons; core.js:reportError]
- **Server jobs:** renders, set builds, previews, uploads, imports, and the social posts all start server jobs, and `watchJob` tracks them. Posts to Instagram, Facebook and YouTube are live and ask with `uiConfirm` first. [videos.js:drawVideos]
- **Deletes:** deletes ask with `uiConfirm`. The server moves the files to `.trash` folders; the pages only say "the trash". Videos, calendar posts and Clear all on Ideas have Undo (`POST /api/videos/restore`, `/api/schedule/<id>/restore`, `/api/ideas/restore`). [sets.js; assets.js; videos.js]
- **Network:** nothing outside the studio. three.js 0.160 comes from `web/three`, loaded when a 3D view opens (`window.__THREE`). [shot3d.js:s3Three; mappick.js:show3d]
- **Clipboard:** Zipline links, TikTok captions and log events are copied to the clipboard. [videos.js; logs.js]

## Verification

```powershell
python -m unittest discover tests
```

There is no JS test runner; `tests/test_visuals_js.py` (`visuals.js`), `tests/test_gameplay_js.py` (`gameplay.js`), `tests/test_skits_web.py` (`skits.js`) and `tests/test_act_edit.py` (`method.js`) run plain functions in Node when it is there. Check pages in the dev preview servers (`studio-dev` on :8766 in `.claude/launch.json`).
