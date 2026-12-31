# Studio redesign - design and steps

2026-12-31, checked against the code by a second agent. The user picked direction **A** ("A, 3D view later"). They said yes to building steps 1-5 the same day; 6, 7 and 8 each wait for their own yes.

## Why
Create is built around one kind of video (she stands and talks), shows every tool before there is anything to edit, and those videos
come out boring. Skits and Gameplay grew beside it as pages of their own. The user wants Create to be **the hub for making every
video, while it still looks like a traditional video editor**, a shorter menu, and Settings that are easier to find.

## What the user decided
- One editor that starts with a choice: Skit, Gameplay, She talks, Empty. The tools appear once there is something to edit.
- The old style of video stays "once in a while", reworked.
- Menu with dropdowns: Info (Stats, Logs), Other (GIF and the like), "things like that too".
- Settings: condensed, options moved to where they make sense.
- A 3D view like in their reference video is a must and has to work without mistakes; it comes after the page itself.
- When their input is needed: a short video demo to look at, not only text.

## Approaches
- **A, picked**: one page, a choice first, then the editor. Calm, and most of today's code stays.
- B: modes Write / Edit / Direct with the 3D view first. Most work: today's 3D view only looks around a set.
- C: a start page with drafts and a separate editor page. Simple, but one page more on the way.

## Must stay true
- **The whole studio is intuitive** (the user). For every page, checked before it's pushed: one clear thing to do first; the next step is
  visible, not explained; buttons say what happens in everyday words; the same thing works the same way everywhere; rarely used
  things are folded, never gone; a mistake can be undone.
- Every option and tool that exists today can still be reached. Moving a setting changes where it is drawn, never its key or value.
- Old addresses (`#skits`, `#gameplay`, `#gif`, `#logs/job/<id>`, `#create/<id>`) keep working. Old videos stay editable.
- Dark, one lavender accent. No sideways scrolling at 375 px. Menus work by touch and keyboard.
- Not back: Series, Random / Batch buttons, the Custom Video popup.
- `pipeline/skit*.py`, `web/skits_web.py`, `web/js/skits.js` and their tests are another session's: not edited in steps 1-5 without asking it.
- No renders and no real AI runs without a yes.

## Steps (each is pushed by itself)

### 1. The menu
Create, Ideas, Videos, Calendar, Library (Characters, Sets, Assets), Info (Stats, Logs), Other (GIF, TikTok drafts), Settings.
Skits and Gameplay keep their menu items until step 2 is in. The open page's group is marked. A dropdown opens on tap, closes on
Escape, on a tap outside and after a choice, and isn't cut off by the phone's scrolling menu row.

### 2. Create starts with a choice
- `#create` shows four cards; "Go on with" opens the last edited video, 📂 Open the others.
- Skit and Gameplay cards link to `#skits` and `#gameplay`. The router draws the cards above those pages, outside `#app` (the pages
  overwrite `#app` and only work at their own address), and marks Create in the menu. Then both leave the menu.
- She talks and Empty get reserved addresses of their own, handled before a video id is looked up. She talks = today's title and
  Script panel; language, comment keyword and caption style sit in a folded More, because ✨ Write and 🎬 Direct use them.
- When there are shots the editor appears, and stays for as long as that video is open (so ↩ Undo of the first 🎬 Direct works).
  What expects a mounted timeline: `directed()`, Render, 🪄 Make it better.
- Empty = the editor with one empty shot.
- An idea or a set goes straight to She talks, filled in. The picked set is shown there and ✨ Write keeps it (today it is
  overwritten). A remix still renders straight away, as now.
- Going to Create with unsaved changes asks first (today `boot.js` ignores that click).

### 2b. Ideas are part of Create (drawn, waits for the user's yes)
- The start page begins with one box, "Type an idea, or pick one below"; then the four cards; then five fresh ideas with "Show others".
- With an idea in the box, Skit and She talks light up: a tap goes there with the idea filled in. Gameplay and Empty work without one.
- "All ideas" opens today's Ideas page with everything it can do (sources, stars, hiding, several at once, weekly plan); it leaves the menu
  and counts as Create. Showing the start page never starts an AI job: it reads what is there, and offers "Get ideas" when there is nothing.

### 3. The editor, tidied (two pushes)
- 3a: one shared box becomes two. Left: Script, Add (Cast, Places, Sound, Text), Look (Look, Brand). Right: the picked clip. Middle:
  the video. Below: the timeline, shots with their picture. Each box has its own state; the old panel names keep working inside.
- 3b: in a clip the words, place, camera, action and face come first; the rest is under More.
- On a phone: video, timeline, then one row of buttons; a tapped clip opens in a popup, as now.
- Some tests read `create.js` and `videos.js` as text and need updating with steps 2 and 3.

### 4. Settings: 23 sections become 6
| New | From today's sections |
|---|---|
| Look & text | Look, Captions & title, On-screen extras, watermark and end card |
| Sound & voice | Sound & timing, Default voice |
| Making videos | Example scripts, Story mode (now under AI models), Sets and props, Ideas & fact check, Auto-make, Brain rot |
| AI | AI models, Cloud AI, ComfyUI |
| Posting | Post times (now under Instagram), hashtags (now under Postiz), then a folded part each: Instagram, Facebook, YouTube, TikTok, Postiz with its channels, Zipline. Each keeps its own first comment and cover |
| This PC | Video file and language, Gameplay's Steam folder, Gaming mode, Phone & PIN, Maintenance |

Her room and her cat move to a tab of their own on Characters ("for all characters") with its own save and unsaved question; the
settings search still finds them and links there. Room is left for the outfits.

- One `openSettings(old name)` knows where all 23 old sections went. Every jump uses it (four of today's, from the post boxes, open
  the wrong section), and so does the section the browser remembered. All 23 are tested.
- Special parts keep working when sections share a page: look presets, Try it on a video, default voice, example scripts, connection
  tests, Postiz channels, auto-make status, phone help, maintenance. The Save bar shows wherever something can be saved.

### 5. Characters and the Closet
Clothes live apart from the characters; a base model is dressed from the closet when a video is made, like a doll.
- **Characters** tab: pick who, a big picture as dressed, then Clothes, About, Voice, Body; camera distance, tail, model details and
  delete under More. **Closet** tab: the character on a stand, the clothes beside it; a tap tries one on, one button = worn in videos.
- Who does what: the clothing session makes the clothes, the fitting, the dressed pictures and the dressing at render. This step makes the
  pages and the choice per video. The format is agreed first and written down before either side builds on it.
- A base model is never shown without clothes: not in a video, preview, thumbnail, cover or on this page. No outfit, or one that fails to
  load = a plain default outfit, and the render says so.
- Three dressable characters. The Closet shows what fits the picked one; "Show all" adds the rest with small faces of who each piece
  fits, and a piece that doesn't fit says so instead of being put on.
- Body has **Give a new base model**: pick the .vrm, see the character dressed in it, then "Use this one". The model before it is kept and
  can be put back from the same place. Until "Use this one" videos keep using the old model.
- **Clothes in Create** (the user): a video's Cast shows what each character wears. "Fits the video" picks from their closet by what the
  video needs (place, weather, time of day, what the script says) and says why; a tap changes it by hand, and a choice by hand is never
  changed by the studio. Nothing that fits = what they wear by default.
- **Delete clothes** (the user): in the Closet, one or several. They go to the closet's trash and can be put back. The page says who wears
  it and which videos use it first; whoever wore it gets their default outfit, finished videos keep their file.
- A base that can't be dressed yet says "Base model, needs an outfit", and nothing can film or pick it. Importing a base makes no preview
  by itself (today every import does): the first picture is a dressed one.
- Whole outfits first; a women / men filter; an outfit not tried on somebody yet says so and offers **Fit it**. Page texts use the
  character's name or "they".
- **The base is each character's model** (the user made it so by hand on 2026-12-31), and every new video dresses them. The default outfit
  is their old clothing, remade. The user makes no new studio videos until the Closet is done. Until then what films or photographs a
  character has to refuse a base without an outfit, with a plain message; how a base is recognised is part of the format.
- Characters whose clothes are part of their model work as now. A video keeps the outfit it was made with.

### 5b. Every other page gets the same overhaul
The user, 2026-12-31: "Make sure that the whole studio gets an overhaul to be intuitive". So also Videos with its post boxes, Calendar, Sets,
Assets, Stats, Logs, GIF, TikTok drafts, Gameplay, the job panel, the popups and the messages; Skits together with the session that owns it.
Each page is looked at with real-looking data against the rule under "Must stay true", at computer and phone size. The user sees a picture or
a short demo of what changes most before it's built. Pushed page by page; nothing that can be done today is lost.

### 6. "She talks", reworked (its own round)
The page alone doesn't make the videos better. Seen in stills: the older ones are mostly one place, one character, nothing happening;
the ones the user likes have two characters, several places, and things that drive the story. First a proposal with example stories to
choose from, then code.

### 7. The 3D view (design: `2027-01-01-view3d-design.md`, approved)
Tap a shot, then 🧊 3D: the shot's real place with its people and things, seen through its camera.
- By hand: move, turn and lift characters and things, set where the camera starts and ends, bend arms, legs and head.
- A change counts for this moment, softly around it, or from here to the end. ↩ Undo for everything, and "Back to the studio's own".
- How it stays true: the picture in the browser is exported by the same Blender code that renders the video (`_export_glb`, today
  only for sets), and the changes are applied by that code after its own movement. Not a second copy of the scene.
- Works without the internet: three.js comes with the studio instead of from a web address (MIT licence, ask first).
- Order: 6a look through the shot's camera and play it; 6b move things and people; 6c the camera; 6d poses.
- Each part is done only when: the same moment in the 3D view and in a rendered frame lines up (measured on a set of test shots,
  people and things in the same place), saving and opening again gives the same shot, undo gives back exactly what was there,
  an untouched shot renders as before, and it works with mouse and finger.
- The camera limits that keep skirt shots decent hold here too.

### 8. Skits and gameplay videos open in the editor
Needs a way to save their edits. Skits first need the other session to be done. Then the 3D view works for skits too.

## Decisions of theirs this changes
- "Create page = the editor" becomes "Create = the hub: a choice first, then the editor". `#create` no longer opens the last video by itself.

## Checks per step
Unit tests, a test that no setting key gets lost (step 4), the pages looked at on desktop and at 375 px, a second agent's review.
Where their choice is needed, a short demo video of the working page (or, with a yes, a rendered one) comes first.
README and CLAUDE.md change with the step they describe.
