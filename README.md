# Low Poly Studio (ai-low-poly)

Turn a short "What if…?" idea into a finished vertical Instagram Reel (1080×1920) in an N64 / VHS low-poly style,
starring your VRoid catgirl. You write the script (or let the AI write it); everything after that is automated:
directing, voice, 3D animation, cameras, render, filter, captions, music and sound.

From idea to video:

1. **Idea** - the **Create** page is the video editor: a title, the ✍ Script panel (kind, who's in it, ✨ write,
   🎬 direct), then the timeline. 🌙 **Auto-make** (Settings) makes random videos by itself.
2. **Script** - write it by hand, or have Ollama write it from the title, your character's "about" text and the set.
3. **Directing** - each line becomes one or more shots with a camera, action, expression and sound effect. Override
   any line with `[closeup, angry, boom]`-style directions.
4. **Voice** - your own recording cloned with Chatterbox on your GPU (free). Every line is checked with Whisper and
   regenerated if words are missing.
5. **3D render** - Blender animates your model (walking, jumping, waving, cat ears reacting), with lip-sync and
   facial expressions, plus any other characters, people and things in the scene.
6. **Look** - a post filter matched to the reference video: chunky pixels, colour fringing, washed-out colours,
   scanlines and grain. Seven presets.
7. **Final mix** - pixel captions, title, watermark and end card, music at 5 %, timed sound effects, the set's
   ambience, and a calm intro and outro with fades.

**The opening** decides whether people keep watching, so the first line is a hook (a surprising claim or bold
question of at most 8 words - the AI writer is told so, and its editor checks it), the camera pushes in on her while
she says it (no more walking in) in a close-up, and the hook's key word pops up twice the size as she says it (Settings → Text &
branding → "Hook word pops up big").

**Captions** leave out commas and long dashes (— –); hyphens inside a word stay and the voice still pauses where
they were (Settings → 💬 Captions & title → "No commas or dashes in captions"). Each line's **key word** (a number or
year first, else its longest real word) shows bigger in the highlight colour and small words (the, of, to, is...) a
little smaller, so the eye reads the important word first (Settings → 💬 Captions & title → "Important words bigger";
pixel captions with 2+ words at a time, not the one-word brain rot captions or the sentence styles).

**Batch from Ideas**: on the 💡 Ideas page press **☑ Pick several**, tick up to 10 ideas and **🎬 Make the
videos**: each idea becomes its own video (its own kind of video, its first title or a new one, script, scene and
shots), queued to render one after another. Pick a length, regulars for every video and a note if you like. One
idea failing doesn't stop the others.

**Regulars (recurring cast)**: people who come back from video to video, with the same look and voice.
- Keep a guest from a finished video: Videos → **🎭 Guests** → ⭐ Keep (give them a name - "Mom", "Grandma Rose").
- Or make one by hand: Assets → Actors → + New, tick **⭐ Regular**, and write their **Personality** ("grumpy,
  always hungry").
- Pick them in Create → ✍ Script → **⭐ Regulars**: the script writer brings them in and gives them their own
  lines, in character, and they're played by their own actor.

**The check after every render**: the studio looks at each finished video for the things that go wrong - her
missing or hidden behind something in a shot (the picture model looks at every shot, and asks itself twice before
it says so), cutaways too quick to see or dropped, made props shown although they didn't quite look like
themselves, arrivals with no room beside her, two sounds at once, a broken encode. The Videos page shows
**⚠️ N to look at** (tap it: what, which shots, what to do) or **✓ checked**. Run it again by hand with
`python pipeline/review.py episodes/<video>.json`.

**Cover picture**: every render also makes `output/<video>_cover.jpg` (1080x1920) - the best frame of the video
(the picture model looks at up to 8 shots that show her face and picks one) with the title on top, in the same
look. On the Videos page it's the video's still before you press play; **🖼 Cover** shows it big with ⬇ Download,
🔄 Let the AI pick again, or "use shot N" (the order 🎞 Shots shows). Picking again needs the render's frames
(Settings → 🛠 Maintenance → Free up disk space deletes them).

## Installing on a new PC (Windows 10/11)

1. **Python 3.12 or newer** (python.org; tick "Add to PATH"), then the one package the app itself needs:
   ```powershell
   python -m pip install edge-tts
   ```
2. **ffmpeg** (a full build with libass):
   ```powershell
   winget install Gyan.FFmpeg
   ```
3. **Blender 5.3** at `C:\Program Files\Blender Foundation\Blender 5.3\` (or set the `BLENDER` environment
   variable to your `blender.exe`), plus its VRM add-on for importing VRoid models:
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --online-mode -c extension install -s -e vrm
   ```
4. **Optional - your own cloned voice** (Chatterbox on an NVIDIA GPU; it also checks every line with Whisper).
   Needs Python 3.11 in `tools\voice-venv`:
   ```powershell
   py -3.11 -m venv tools\voice-venv
   ```
   ```powershell
   tools\voice-venv\Scripts\python -m pip install chatterbox-tts==0.1.7 faster-whisper==1.2.1 pillow
   ```
   ```powershell
   tools\voice-venv\Scripts\python -m pip install --force-reinstall torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124
   ```
   (the last one replaces the CPU-only PyTorch that pip installs by default). Pillow in this environment is also used
   for drawn props, "scene from a picture" and the app icons. Without it the app uses the free Microsoft voices.
5. **Optional - AI helpers**: [Ollama](https://ollama.com) (titles, scripts, sets, props, sounds, translations) and
   ComfyUI (textures, prop pictures, music - Z-Image Turbo and ACE-Step 1.5). Pick the models in Settings → AI
   tools. Everything works without them except translating videos into other languages and ComfyUI "Required" mode.
6. Start the app (below). The first start makes the built-in sound effects. Then go to **Characters → + New
   character** and import your VRoid `.vrm` - until then videos use a simple placeholder body.

## Updating to a new version

Your characters, voices, sets, videos, imported packs, animations and settings are not part of the code (git
ignores them), so updating never touches them. In the studio folder, with the studio closed:
```powershell
git pull
```
then start it again. Don't change code files in this folder yourself (a pull would clash with your edits), and never
run `git clean` here - that WOULD delete the ignored personal files.

## Starting it

Double-click `start-studio.bat`, or:

```powershell
python web/server.py --lan
```

Open http://127.0.0.1:8765 on this PC. `--lan` also opens it to phones and tablets on the same Wi-Fi - the console
prints the address (e.g. `http://192.168.1.20:8765`; it can change after a router restart). Without `--lan` only this
PC can open it.

**On your phone:** open that address in Safari → Share → *Add to Home Screen*. It gets the catgirl icon and opens
full screen like an app (Android: ⋮ → *Install app*). Set a PIN in Settings → 📱 Phone & PIN so other people on
the network can't use it (this PC never needs the PIN when it opens `localhost`). After 10 wrong PINs in 10 minutes a
device has to wait; a phone that's already logged in keeps working. Other websites can't change anything in the studio. If the phone can't connect, Windows Firewall must allow
Python on this network: Windows Security → Firewall → *Allow an app through firewall* → Python.

**Updating:** Settings → 🛠 Maintenance → *⬇ Update and restart* gets the newest version from GitHub and restarts the
app (anything still running stops). After a `git pull` by hand, use *Restart the app* there.

The progress bar at the top right shows every running job, named after its video's title; click it for the live log. A failed job has a
↻ **Retry** button there. Videos render one at a time, scenes build one at a time (even while a video renders),
and everything else runs in its own lane.
- **⏸ Pause / ▶ Resume** a running job: everything it runs (Blender, ffmpeg, the voice) freezes where it is and
  carries on from the same spot. Nothing else in that lane starts while it's paused, and a paused render still holds
  its graphics memory.
- **⏹ Stop** ends a running job for good (it asks first); ↻ **Run it again** starts it from the beginning.
- Jobs waiting in line show their place (#1 = next) with **⏫ Next**, **▲ / ▼** to change the order, and
  **✕ Remove** to take one out before it starts.

## The pages

The app is dark grey with lavender (her colour) as its one highlight, line icons, and page titles in a CRT-style pixel
font. Its fonts and icons come with it, so it works without internet on your Wi-Fi too.

### Create
The Create page is the video editor, on a new video or the last one you had open. At the top: the title (a
question works best; 🎲 next to it picks a random fresh idea and gives it a title, ✨ Titles suggests titles - about
that idea, or about what you typed), what state it's in, **＋ New**, **📂 Open** (your videos and drafts, with a search),
**💾 Save** and **🎬 Render**. Under it, the editor (see Videos → ✏️ Edit below: player, panels, timeline).
- **✍ Script** (the first panel, open on a new video): **The method** by default (the writer picks the
  shape; *Advanced: force a kind* has the 21 old kinds), the
  idea the video comes from (💡 - the writer follows it; ✕ drops it), who stars, who else is in it (they talk too), ⭐ regulars, length,
  places (one place / a little journey / let the AI decide), vibe, a note, 🧠 brain rot mode. **✨ Write the script**
  - or write it yourself - then **🎬 Direct it** makes the shots (↩ Undo brings the old ones back). Fact kinds get
  **🔎 Check facts** (your source first, then Wikipedia; ✏ Use the fixed lines). Above the note box is
  **What is this based on?** - a link or text the script is written from (see *What is this based on?* below).
  Not happy with the script? Say what's wrong under it ("the ending doesn't land, less dragon") and **🪄 Make it
  better** rewrites it and makes the shots again (no note = the AI finds what doesn't follow); ↩ Undo brings both back.
- Then 👀 **Storyboard** / 🎞 **Rough preview** from the toolbar for a quick look, change any shot, and 🎬 **Render**.
- A new video gets its own file the first time it's saved (named from the title). The Ideas page's 🪄 and title chips,
  and a set's "Use" button, start a new video with those filled in.
- Random videos and batches: 🌙 **Auto-make** (Settings) keeps making them; the Ideas page's ☑ Pick several makes a
  batch from ideas you choose. (The Random Video, Series, Batch and Custom Video buttons were removed 2026-12-13.)

### Ideas
What's trending today - Google Trends and Google News (science, tech, health) in the US, UK and Lithuania,
Wikipedia (most-read, Did you know, On this day), NASA's picture of the day, holidays, Bluesky, Hacker News,
YouTube's popular videos (with a free API key) and the day's top posts from subreddits you choose (👽 Reddit: read through your own Redlib - put its
address in Settings → 💡 Ideas & fact check, where every source can be switched off and the subreddit list
edited; when Redlib doesn't answer, the free Arctic Shift archive stands in with posts a few days old;
adult posts are included) - turned into video ideas for an adult audience by your AI (no real people, brands or film/game franchises),
plus your own ideas. Auto-make, the weekly plan and the 🔥 trending cards use Reddit ideas first (after ⭐ starred
ones). The list refreshes by itself every 12 hours (or press 🔄). Per idea: ✨ Titles (tap a title to
make a video with it), 🪄 make a video, ☆ star, 🙈 hide. Under "Your own idea", **✨ Make video ideas** turns a statement ("Mr. Fusion is possible in real life") into 5 whole ideas (title, opening, steps, ending) and says what is true about it, and **✨ Generate ideas** has
the AI make up 8 new ones - steered by the optional "Guide the AI" box beside it, or about anything (shown as "✨ Made up by the AI"). Ideas used for a video are marked used, so
you don't repeat yourself. Trending ideas also show up in Create's ✍ Script panel, and among auto-make's topics.

### Sets
Four tabs, each with previews and walkable places:
- **🏛 Ready places** - 115 places built by hand for the vertical wide shot (no AI, the same every time): her room,
  Cafe, Park, homes (bedroom, kitchen, living room, bathroom, dining room, attic, hotel room), shops and food (bakery,
  supermarket, pizzeria, sushi bar, pub, ice cream parlour, toy, flower, pet and book shops, boutique, salon), work and
  town (office, classroom, hospital, vet, police station, bank, courtroom, post office, airport, news studio...), fun
  (arcade, cinema, theatre stage, bowling, nightclub, gym, amusement park, circus...), fantasy and history (castle, wizard's tower,
  dungeon, witch's cottage, pharaoh's tomb, haunted house, spaceship, alien planet...) and outside (beach, jungle,
  volcano, mountain top, zen garden, graveyard, harbour, tropical island, night market, parade ground...), suburbs (a
  suburban street, a cul-de-sac at sunset, a suburb at night) and ten dreamcore places (endless hills with a monolith,
  a pink suburb, poolrooms by day and by night, a porthole corridor, tiled and white stairwells, a road above the
  clouds, a vending hall at night, a concrete overlook). They're dressed with stock
  props and lit with the studio's own light setup.
  Indoor places are furnished on all four walls, so a side or turned camera never films a bare wall.
  **When a video needs a place, a ready place (or a game map) that fits is always used first** - a new set is only
  made when none fits. ✏️ Edit and 🗺 Layout save your own copy (the original stays for updates); 🗑 hides a place and
  👁 Show hidden places again brings them back.
- **🗺 Game maps** - sets cut from Garry's Mod / Source maps (below). Picked first too, like ready places.
- **🌀 Pattern worlds** - the trippy op-art voids (below), made and used like any set.
- **🎲 Made sets** - everything the studio generated, newest first, with the Generate panels. "📋 Places your
  videos wanted" lists the places videos asked for that no ready place fitted, most asked first - build those next,
  or 🎲 Make it. **🧹 Move all made sets
  to the trash** clears them out (to `sets/.trash/cleared-made-<time>/`; ready places, maps, pattern worlds and her
  room stay). Videos made in a removed set can't be rendered again until its files are moved back.
- **How it's made** (also in Settings → 🏠 Sets, props & her room):
  🏛 **Hand-built base** (the default) - one of 12 rooms and outdoor places built by hand in the Cafe/Park
  style (a dressed back wall, lamps, a layout made for the vertical frame, one palette); the AI only picks the base,
  the colours and the things in it. 🎨 **Palette** - the free AI layout with one palette, flat colours, a dressed
  wall and lamps. ⚖️ **Judged** - the free AI layout, checked against the Cafe and Park pictures and redesigned if
  it falls short. 🎲 **Classic** - the free AI layout. Random videos pick one of the first three by chance.
- 🌀 **Trippy pattern world**: a dreamy void whose floor and sky are a moving op-art pattern (marble swirls,
  rippling rings, wavy stripes, a warped checkerboard, zebra lines) in two colours, changing to the next pattern every
  few lines (or when a script says `[pattern: rings]`, `[pattern: next]`). Made in seconds, no AI. An idea with words
  like "trippy", "psychedelic", "op-art" or "swirling void" makes one too (also at render).
- **Generate** a new set: from an idea ("haunted bakery"), from a **picture** (the vision model builds a matching
  scene and takes its colours and ground from the photo), or fully random. Options: inside/outside, time of day,
  theme, room size (small / medium / large), ground, AI on/off, textures, seed.
- **Themes**: *Auto* (from the words in your idea), *Random* (the free AI layout - sometimes odd), *Generated
  theme* (the AI writes a new theme and saves it), or a named one: cafe, park, bedroom, classroom, arcade, kitchen,
  living room, forest, beach, snow, city, desert, space station, graveyard, candyland.
- Scenes check their climate, so snow doesn't end up in a desert.
- **🗺 Set from a game map**: upload a Garry's Mod / Source engine map (`.bsp`, version 19-21) and pick where in
  it: the player start, another spawn point or a named entity, the size (metres each way - sets are 7-14 m), the
  height and which way the camera looks. That square of the map becomes a set she can walk around in: the floor
  under the spot is her ground, places to walk to are found on the open floor, and the walls keep her from walking
  through them. Every surface gets ONE flat colour (the map's average colour for that texture, else a colour from
  its name) - the map's textures are never copied. Walls seen from outside are see-through, like a dollhouse.
  Static props come along when their models are packed in the map. **Only use maps you made yourself, or whose
  license allows reuse.** Pick the spot on the map itself: **🗺 Map** shows the floors from above (one floor level at
  a time) and **🧊 3D** lets you look around with the roof cut off - click a floor to put her spot, drag its arrow
  (or ⟲ ⟳) to turn the way the camera looks; a cone shows what the wide shot sees and turns red when a wall stands
  too close behind the camera, **📐 Fit** sizes the set to the room, **🎥 Camera's view** looks from the camera.
  **➕ Another spot** adds more - each spot becomes its own set, grouped on the Sets page, and a script moves between
  them with `[@ name]`. A map set's **🗺 Move the spot** moves it; **➕ Another spot** makes another set from the same
  map. In map sets the cameras stop at the walls (a wide shot in a small room comes in instead of going outside).
  Command line:
  `python pipeline/bsp_set.py map.bsp --name "My map" [--center spawn|ent:N|x,y,z] [--radius 8] [--models GAME_DIR]`
  (`--spots` lists the places to centre on).
- **Regenerate** a set with changed settings - the old one is backed up first and the new one keeps its name.
- **Wall pictures** (posters, windows, chalkboards, neon signs) are drawn in the shape of their frame, never stretched,
  and looked at before they're used: a wrong, doubled or garbled one is drawn once more, then left out (the frame shows
  plain art instead). Neon signs only hang in bars, shops, cafes, arcades and the like.
- **Map editor**: a top-down view to drag, turn, resize, add and remove props.
- **3D view**: orbit and zoom around a scene (needs internet - it loads three.js from unpkg).
- **Generate 3 Starter Sets** builds three scenes from a list of starter ideas.
- Cafe, Park and the other ready places can't be regenerated (they're built by hand).
- Removing a set moves it (with its textures and 3D view) to `sets/.trash`; nothing is hard-deleted.
- Sets made before 24 Nov 2026 can have two props stacked on one spot (a theme's tables in the middle of the room) -
  fix them in the map editor or regenerate them. New sets don't do this.

**ComfyUI modes** (Settings → 🖼 ComfyUI): **Required** always textures sets (floor, walls or a painted sky, plus
pictures) and fails if ComfyUI is off · **Only when needed** only draws pictures for props that need one · **Off**
never.

### Assets
- **🧱 Stock props** - 1,012 low-poly things (alarm clock, mug, trophy, rocket, treasure chest, paintings, sofas, shop shelves...)
  built by hand in code for this studio, in one palette and style. They come with the studio, and the AI and
  ComfyUI never change them. Many have variants: paintings have eight designs, and a mug or a flag comes in several
  colours. The video's words choose a variant ("a sunset painting"); otherwise the same name always gets the same one. A colour
  word recolours a stock prop ("a blue mug"), and tiny / small / giant change its size. Click one to see its variants.
- **🧊 Props (3D)** and **🖼 Sprites (2D)** - things made on demand when a set or script needs something your imported
  models and the stock props don't have. Things are used in this order:
  1. an imported model of that thing, then a stock prop, then an imported stand-in (an ambulance for a van);
  2. on demand: a made prop from this library, a real 3D model (TRELLIS 2, when switched on), or the AI's shapes.

  Describing words don't count when matching: "a shiny old red alarm clock" is the alarm clock. Names that aren't
  one solid object get nothing rather than a made-up model: rain, Orion, a flock of birds, a hull panel, an idea.
  Sprites are being phased out: nothing new is drawn unless you click 🖼 **Make it a sprite**. Click a prop to see it
  big, fix its description, size or where it sits (floor / table / wall), or 🗑 delete it (moved to
  `assets/props/.trash`). Edits apply to every set and video that uses it on its next render.
- **📦 Imported** - asset packs you upload as a zip of OBJ, FBX, BLEND or MDL models (folders inside are fine).
  Click a model (or ✏️) to give it your own name, description and category - scenes and scripts find it by that
  name. Imported people are for people who **don't** speak (a pedestrian, a crowd, background) - anyone who talks
  is one of your Actors.
  Each model gets a picture. MDL files from Quake 1, Half-Life and Source are converted (not yet tried on real
  game files). You sort models into a fixed list of categories (Vehicles, Animals, Furniture, Food...); nothing is
  guessed. New ones are **Unknown** (the first chip): press **☑ Select**, tap the ones that belong together and choose
  **Move N to: [category]**, or set one model's category in ✏️. Scenes and scripts never use models in **Unknown**
  or **Building parts** (walls, paths, city blocks) by themselves - you can still pick one by hand. A model that is
  already imported (identical file), or the same model in several formats, is skipped on import; **🧹 Remove
  duplicates** cleans up ones imported before. 🗑 deletes one, **☑ Select** deletes several at once (files go to the
  trash folder). To sort from a file: `python pipeline/imported.py set-categories FILE.json [--dry]`
  (`[{"id": ..., "category": ...}, ...]`; anything wrong in it = nothing is changed). Removing a whole
  pack is under **Packs** at the bottom. A prop or cast member whose name matches an imported model uses that
  model; with no exact match the closest one is used (a mail van → the ambulance, a dog → the pug, a police car →
  the cop car). Models are scaled to the real thing's size (a pug is 0.35 m, not the size in its file), and parts a
  pack left plain grey get colours from their names ("Red", "Windows", "Lights").
- **🧍 Actors** - the people who join her in a video (a mom, a store clerk…), each with a voice. Three kinds:
  - **Generic body** (listed first) - the studio's own body in colours you pick. When someone speaks and none of your
    actors' roles fits them, the built-in **Generic male** or **Generic female** plays them in a random look (from their name - "mom", "dude" - else
    at random: men get trousers and short hair), with a voice of their own to match. The same name always keeps the
    same colours, look and voice.
  - **🎙 Voice** (every actor): automatic (from their name and role) or tick *Choose their voice myself*
    and pick one (Microsoft voices from a list, by language) or upload a reference voice to clone (Local clone,
    save the actor first); **🔊 Test voice** says a line in it.
  - **Rigged model** - a VRoid character like the main ones: **📤 Upload a VRoid model (.vrm)** and it walks, talks
    with its mouth and faces, and poses like the catgirl. Best for regulars.
  - **Imported model** - any of your imported models; one with a skeleton (the Men, Women and Modular Men packs) moves
    like any other guest: every gesture, walking, looking at whoever talks. Without one only the whole body sways (a thing, like a table, keeps still).
    Figures frozen in a pose (sitting, running, walking, picking up) are only used when the script names that model. They're lit like her so they don't look dark next to her.
  Tick **⭐ Regular** to offer them in Create's ✍ Script panel; give them a personality, a catchphrase and a running gag, and
  the writer brings those back (it remembers what they said last time). **🎭 Guests** on the Videos page keeps a
  person from a video as an actor.
- **✨ Effects** - the particle effects with looping previews. Change colours, amount, speed and size; **Save &
  preview** renders a new clip, **Reset to default** undoes your changes.
- **🎵 Music** - upload royalty-free tracks once, pick one per episode or set a default (plays at 5 % with fades).
  ✨ **Generate**: ACE-Step 1.5 in ComfyUI composes an instrumental from a style description, or the built-in
  chiptune synth makes an instant loop.
- **🔊 Sounds** - 16 retro effects (boom, coin, boing, jump, ding, ta-da, whoosh, hiss, laser, sad trombone…) and
  8 ambience loops (arcade, waves, birds, wind, city, space, room, spooky), all synthesised. Upload your own file to
  any slot, ✨ generate a sound from a description, or add new slots with trigger words. Effects play on trigger
  words ("BOOM" → boom, timed to the word) and actions (jump, surprised, celebrate), or per shot / with `[boom]`.

### Videos
Every render has three buttons - **✏️ Edit**, **📤 Post** and **More** - and everything else opens in a popup:
- ✏️ **Edit** - opens the video in the editor (the Create page), all on one screen: the title at the top (click it to rename), the video (or
  the storyboard pictures, before the first render) with a column of panels beside it - ✍ Script, ✏ Clip (the picked shot),
  🗺 Scenes, 🎨 Look (picture cards of the looks + per-video tweaks), 🔤 Text (captions, title, language, on-screen
  extras, comment keyword), 🏷 Brand (watermark, end card), 🎵 Sound (music, background sound), 👥 Cast (who and what
  appears) - and under them tracks laid out in seconds (the Text, Cast, Sound and Shots track names open their panel) -
  🎞 Shots (a picture each), 🎙 Voice (one clip per line, with a tick per word), 🔤 on-screen text, 👥 who comes on,
  🔊 sound effects and the background sound - with one playhead (click or drag the time ruler to move it; ▶ / Space
  plays). Click any clip to edit its shot: the words, place, camera and move, action, face, light, sound, a cutaway,
  what comes on (🗑 takes one out). Drag a shot to move it, drag its right edge to make it longer, ✂ Split cuts the
  shot under the playhead in two (a line is cut at the word being said, still voiced as one take), 🔗 Merge joins the
  picked shot with the next, 🗑 deletes it, ➕ Shot adds one after the playhead, ↩ Undo (Ctrl+Z) takes any of these
  back. Dashed shots have estimated
  timing (changed since the render). 👀 Storyboard and 🎞 Rough preview show the shots as they are now without a full
  render. Under the editor it says what 🎬 Save & re-render will cost: **quick** (only sound, text or the look
  changed - the 3D frames are reused) or **full** (every frame again). On a phone the panel buttons are a row under
  the video, an open panel sits under the tracks, the tracks scroll sideways and a tapped shot opens in a popup (move
  it earlier / later there).
- 🖼 **Pictures on cue** (in the editor) - a picture, a number, bars or a few words pop up exactly as she says the word. In a place
  with a blackboard, whiteboard or screen (classroom, office, lab, cinema, **Theatre Stage**) they go on it and she points;
  anywhere else they float beside her, never over a face.
  - **🖼 Choose pictures** (toolbar) lets the AI pick for the sentences that gain from one, at most 8 a video. Sentences that
    already have one are left alone. Videos made without you don't get any yet.
  - Click a clip to see its picture: **➕ Add a picture**, **✏ Change** (one thing cut out, a whole picture, words, a number or
    bars, and a red X over it if you like), **⬆ Upload my own** (PNG or JPG, at most 20 MB), **🗑 Remove**. One picture goes with one sentence.
  - **Appears on the word** = when it comes. **Where** = let the studio pick, left or right of her, or the board or screen if
    there is one. When part of the sentence, from that word on, is filmed from the side, from below or very close, or she walks or sits, it floats instead.
  - In the first sentence it waits until the title is gone (not shown if too little of the sentence is left), and it isn't shown under a
    phone screen. A section header, meter or counter that's in its way is hidden while the picture is up.
  - In another language its words are translated too; 🌐 Check translation lists them. One without a translation is left out.
  - Drawings are made by ComfyUI, when you press **🎨 Draw it now** or else at the render, and the picture model looks at each one before it's
    used (words and numbers are always written by the studio). A bad one is drawn once more. Some minutes each, so one
    render draws about 5-8 new ones; drawn pictures are kept and used again.
  - **ComfyUI or the picture model off?** The video still renders: the word itself is shown instead of the drawing (a very
    short word = nothing). **The AI off?** Choose pictures only looks for numbers, bars and strong words, and says so.
    Your own uploads always work.
  - A picture stays with its word when you split, merge, move or direct again (as long as the line stays the same). Changing one is a
    **full** re-render.
- 📤 **Post** - tick where it goes (📸 Instagram, 📘 Facebook, ▶ YouTube, 🎵 TikTok - TikTok as a draft, so it starts
  unticked), then 📤 Post now or 📅 Schedule at one time for all of them; "✏️ Caption & options" opens one platform's
  own box (your own caption, trial reel, cover, privacy...). Postiz drafts and a Zipline link are in the same popup.
  A video with a comment keyword goes to Instagram as it is and everywhere else as the copy without it - by itself.
- **More** - ⬇ Download, 🎞 Shots, 🖼 Cover, 🎭 Guests, 🔁 Variation, 🎛 Remix, ⚖️ Compare, Rename, Delete.
- Jobs started from a popup show one line (what it is and how far it got); **Details** opens the job panel in the top
  bar, the one place that shows the logs.
- Earlier versions are kept (tagged "Earlier version") and can go to Postiz as drafts.
- 🖼 **Cover** - two cover pictures (A and B) made with every render; tap which one you posted.
- **⚠️ / ✓ checked** - the check after every render (is she visible, short cutaways, weak props, sound clashes,
  stream lengths); tap it to see the shots it means.
- 🎭 **Guests**, 🔁 **Variation** (a part 2, or the idea as another kind of video), 🎛 **Remix** + ⚖️ **Compare**
  (same script in another set, look or language) - see "More ways to make videos".
- Pills show where a video came from: 📺 series, 🎬 batch, 🔁 variation, 🎛 remix.
- **☑ Select** picks several videos (tap them, or Pick this page / Pick all shown) and 🗑 deletes them together - into `output/.trash`, like one at a time. Long lists (videos, sets, props, imported models) show a page at a time.
- **Rename** (display name only) and **Delete** (moved to `output/.trash`).

A video remembers the look it was made with, so changing your global look doesn't change old videos.

### Characters
Profiles with a name, *about* text (the script AI reads it), model, voice, tail and camera distance. Import or
replace a VRoid `.vrm` (old versions are kept as timestamped backups; ear bones are found automatically), make a
preview picture, upload a reference voice, test the voice, and choose the active character. A new character uses
the placeholder body until you import a model. 🗑 Delete moves a character (profile, model, preview, backups and
reference voice) to `assets/characters/.trash`; the active character can't be deleted - make another one active first.

### GIF
Turn a video (one of yours or an upload) into a GIF that stays under 10 MB.

### Settings
One section at a time, picked from the menu on the left (a dropdown on a phone), in four groups:
- **Your videos:** 🎨 Look (presets, pixels, colour, effects, camera blur / glide), 💬 Captions & title, 🎮 On-screen
  extras (game overlays, sound-word stickers), 🔊 Sound & timing (pauses, music, sound effects, her reaction sounds,
  bleeps), 🗣 Default voice, 📼 Video file & branding (language, frame rate, file quality CRF - default 20: lower =
  sharper but bigger, roughly 70 MB a minute of busy footage - watermark, end card), 🧠 Brain rot mode.
- **Making videos:** 🏠 Sets, props & her room, 💡 Ideas & fact check (trending sources, Reddit, YouTube key), 🌙 Auto-make.
- **AI & services:** 🧠 AI models (which AI, Ollama, the big model server), ☁️ Cloud AI (OpenRouter), 🖼 ComfyUI,
  📤 Postiz & Zipline, 📊 Stats accounts.
- **This app:** 📱 Phone & PIN, 🛠 Maintenance (free up disk space, restart the app, test Ollama / ComfyUI, reset to
  defaults - everything except your active character, every login and key (Instagram, YouTube, TikTok, OpenRouter,
  Postiz, Zipline, idea sources), the Ollama addresses and the phone PIN; a copy of the old settings goes to `config/.trash`).

🔎 *Find a setting* (top of the menu) searches every section at once. Changes are kept while you move between
sections; the bar at the bottom says when something isn't saved yet - 💾 Save keeps it. On Look, Captions, On-screen
extras and Video file, *Try it on a video* re-applies the changes to an already-rendered video (fast, no 3D render).

**Free up disk space** (Settings → 🛠 Maintenance) shows what takes room and cleans it: render work files (frames
of old renders - deleted for good; a new render makes them again, but *Re-apply look only* won't work for those
videos until then), earlier versions of videos (moved to the trash), and every trash folder (emptied for good -
this also deletes the code backup in `.trash`). **Everything the AI made** moves every generated scene and every made
3D prop and sprite to the trash, so new videos make fresh ones (ready places, imported models, characters and
finished videos stay). Finished videos and the voice cache are never touched. It waits until no job is running.

Picking a **look preset** for one video (the editor's 🎨 Look panel) replaces that video's saved look
with the preset; tick individual settings in the editor to change them on top of it.

## Couch date videos
**Couch date** (🛋️ in the Script panel's kinds; pick a co-star under "Also in it") makes the cosy two-on-a-sofa kind of
video: the two sit side by side and trade short, silly lines; touch words make them touch ("boop" = a poke on the
cheek, "good girl" = a head pat, "come here" = a cuddle, "hold me" = an arm round the other, "lap" = sitting on the
other's lap); a `[kiss]` line is said and then they kiss for a few seconds, cut from several angles; the last line or
two can be a tag scene somewhere else (`[@ a tea room]`), where a cigarette gets a big cartoon puff of smoke. You can
write the touches yourself too: `[pat]`, `[poke]`, `[cuddle]`, `[arm_around]`, `[lap_sit]`, `[kiss]`. For the soft
pink glow, pick the **Dreamy Pink** look.

## Cosy explainer videos (game HUD, magnifier, hats)
**Cosy explainer** (🎮 in the Script panel's kinds) answers an everyday question ("Is it safe to sleep with your cat?")
like a cosy life-sim game: each point in its own little place, fast cuts (a new shot every couple of words), one
word at a time in yellow-to-orange game captions with your watermark under them, tilted / floor / top-down angles.
For crisp, colourful frames pick the **Cosy Game** look (sharp pixels at 360x640, richer colour). All the pieces
also work in any video:
```
[hp: 100]                   an HP bar over her head ("HP : 100"); [hp: 60] later drains it, [hp: off] hides it
[hp: ratboy 40]             ...over someone else's head (a co-star or cast person)
[risk: high]                a half-circle risk dial with a needle over her head (low / medium / high / a number)
[gauge: fear 70]            the same dial with your own name
[magnify: germs]            she holds up a magnifying glass full of germs (or cells, atoms, bugs, crystals)
[hat: propeller]            a silly hat from this line on: propeller, party, crown, top, cowboy, wizard, chef, bow
[hat: off]                  ...and off again
[dutch] [worms_eye] [top_down]   a tilted camera, one from near the floor looking up, one right above her
```
Her lines about germs, bacteria, dust mites or atoms get the magnifying glass by themselves (twice a video at most;
`[magnify: off]` stops it). In **Cosy explainer** videos, things that appear beside her stand in a glowing **pickup
ring** with their name on a dark tag, like an item in a game (Settings → 🎮 On-screen extras → *Pickup rings*; other
kinds of video don't get them, but the video editor's 🔤 Text panel can switch them on or off for one video - that one
re-renders the 3D frames). Nothing she holds gets a ring. The caption look **Game** (Settings → 💬 Captions & title →
Caption look) is the yellow one-word style on its own; the watermark corner **under-captions** puts your
handle right under them in any style.

## Adult videos
The writer writes for adults (there's no switch): casual swearing, drinks and bars, smoking and vaping, dark humour
and horror are fine, and so are flirting, teasing, innuendo and crude meme jokes ("No Nut November").
**Settings → 🔊 Sound & timing → Bleep swear words** (off by default)
puts a beep over each swear word and shows it as "f***" in the captions. When she talks about a cigarette, a vape or a
drink, she holds one for that line (a built little prop: a lit cigarette, a beer bottle, a wine glass, a cocktail...)
and smoking lines get smoke puffs rising from her hand. "Give me a kiss" with someone there = a hug, a blush and a
heart; alone she blows you a kiss.

## Writing scripts

**The method (new, being built):** pick *The method* in the Script panel and the writer chooses the shape itself: a
little story, an explainer (claim, what we know, the catch, the verdict), a list ("Top 5 ..."), a chat between two
characters, or a fake-out (a sweet start, then she breaks it and teases you). Lists may use well-known facts without a
page; every claim is checked against Wikipedia. A story, chat or fake-out is only written from a page you gave yourself.
With Big sentence text on it may add a status tag (`[status: NIGHT 1 ok]`).
Each method video then gets one **staging**: on the theatre stage (things, numbers, comparisons), on location (the story
happens somewhere, at most two places), face to face (feelings, jokes, talking to you), together (two characters talk)
or at the desk (below).
Each has its own cameras; the camera drifts slowly through every line, one camera a line. Falls, big events and arrivals
keep their usual cameras. A video never repeats the staging of the method video before it.
In the editor every clip of a method video says what the method decided ("a number", "a feeling"...) and you can change
it; the staging can be changed too (↩ Undo brings everything back). When you like a finished method video press
**Good method video** (editor or the video's More menu): after 3 of them about half of the videos auto-make makes are method videos, spread over the stagings (Settings →
Auto-make shows how many you approved). Before that auto-make works exactly as before. Stats show each staging too.
On location and together videos in 12 shops, cafés, diners and the city street can be at **night with a neon sign**:
when the script says night or the topic is spooky, else about 1 in 3. The sign is our own cat pun or made-up shop name
("KNEAD MORE", "FRY ME A RIVER"), never a brand or the video's own words. A `[day]`, `[sunset]` or `[dawn]` keeps the day.
A **fake-out** filmed face to face can use **the Void**: on her twist word the place is gone (black, a few drifting
specks, one spotlight on her) and she carries on. A `[walk_off]` at the start of the line before the last makes her walk
out of the picture, a second of nothing, then she walks back in. A Void video is quiet: plain white captions, no big
words, pictures or extras (you can tick Big sentence text again in the editor), and no room bookend at the end.
**Desk** is chosen by itself when the script was written from a page (your link, an idea's page or Wikipedia) and she
says numbers that are on it; never with two speakers, never twice in a row. She sits at her desk in Desk Corner (a
night room with a city window) and tells the news, filmed close from the front. Her mood is calm and deadpan or gossipy
(she leans in, a hand by her mouth, a side-eye); serious topics and lines naming a person are always calm, and the
mood never changes her words. A number she says that the page has gets a **fact card** (the number, what it counts,
"SOURCE: WIKIPEDIA" or the site's name, never the link); a second number right after counts up on her monitor
instead. Pictures cut to the monitor. A slow **ticker** of her own phrases runs along the bottom, her **label** sits at
the top ("LAVENDER NEWS" from her Name box; none when it's empty) and the captions are 2-4 words in a dark box at
her chest. Nothing covers her face. In the editor every clip of a Desk video shows her mood (change it: full
re-render), the ticker (✏ Ticker: type your own, shown as you type it, in capitals) and the clip's fact card (🗑 Remove); the
staging can be switched to or from Desk. Ticking Big sentence text yourself leaves out cards, ticker and label.
A **Case File** frames two kinds of method video by itself: **mystery and horror stories** (filmed on location or face to
face) and **"is it true?" questions** on the Stage whose title asks yes or no. A band at the top shows "LAVENDER'S CASE
FILE" (her Name box), "CASE 11", a two-word chapter (THE CLAIM, THE CATCH...; THE STORY, THE TWIST...), "03 / 12" and a
thin line that fills as the video plays; a row her face would reach is left out on that shot. The number comes at the
first full render and stays (a remix keeps it, a part 2 gets the next one). A mystery is told as a story people tell,
with our own names and places (the idea's names are taken out), at night, plain white captions, no jokes, and an open
ending or a last scare; ideas about real missing people or crimes never become one. A question that offers two answers
("yes or no?") ends with **two signs** that light up as she says each word, and a comment box that types them; a video
with the Instagram keyword gets no signs, its copy for the other platforms does. Never at the Desk or with two
speakers. The writer keeps a mystery a solo story: what a guest would say, she says. The thing it is about fills the screen once, no hand covers her face while she holds it or in the last shot, and windows are dark by lamp light. In the editor a Case File video shows its number (empty = the next free one), the clip's chapter and the
two sign words (✏ Signs); one that may be a Case File offers 📁 Make it a Case File. All of that is text: quick.

### How the AI writer plans a story (one game, one turn)

For every kind except the list kinds (Quick facts, Top 5, Myth or fact, This or that, Guess what), the writer now:
- picks the video's **game**: the one unusual thing, in one sentence. Every line is a step of it, played straight
  and pushed further each time.
- writes the **story** in a few plain "so... but..." sentences.
- writes the **ending first**, then a hook that asks the question only that ending answers.
- puts one **over-the-top moment** around the middle. It's set up earlier in passing, then pushed much too far, and
  she answers it in about three words.

It is also told how people really talk: contractions, reacting first, no explaining, the punch word last. After the
drafts, a **cold read** looks at the lines like a viewer who knows only the title. It retells the story, names the
joke, and points out lines that were confusing, stiff or off the joke. The checking pass then fixes only those lines.
The render log shows "the game:" and "cold read:".

### What is this based on? (facts and sources)

A video about real facts can be written from a page you choose. Then the numbers in it are on that page.
- **The box** is in Create → ✍ Script, above "Anything the AI should know?". Paste a **link** (on its own, with https://) or the
  **text** itself (an article, notes). A link is read when you leave the box or press ✨ Write the script, which waits for it.
  "✓ Read: "Title" (site)" shows what it got. **See the text** shows it, ✕ removes it. Pasted text stays in the box.
  Leave it empty and the writer looks for a Wikipedia article by itself.
- **What works**: normal public web pages with text, English Wikipedia articles, plain text pages. Not the link to a page that
  needs a login, a PDF, a video (YouTube), a page that only shows after JavaScript, or a Google News link (its page has no
  text). A link to your router or another PC at home is refused. Then it says so in one sentence: **paste the text instead**.
- **Only the first 20,000 characters** are used. When pasted text is longer, it says so.
- **Under the script** it says what it's based on: your page, "Wikipedia: Octopus ↗" (found by the writer), or
  **"No source: told as a story"**. That one means nothing was found, so the video is told as a story or as her own
  guess. Made-up studies are taken out, and in the fact kinds made-up numbers too; in other kinds the AI is only asked not to
  use numbers, so one can slip in. Paste a link and write it again if you want facts.
- **Change or remove the source** after writing, and it tells you the script was written from the old one. Write it again.
- **Made-up kinds** (Mini story, POV, Talk show, Fake lore, Couch date and the like) only use a source you gave. An idea's page
  is left out there, because it would "correct" the jokes.
- **The writer** reads the whole source and says it in its own words. A number or a "a study found / scientists say" that is
  not in the source (or the title) is written again from the source, or the line is left out. This is checked by code, not by
  the AI. "1,200", "1200" and "twelve hundred" count as the same number, and "over two million" is fine for 2.3 million.
- **🪄 Make it better** keeps to the source the script was written from in the same way, also when your note asks for another number.
- **The fact check** starts by itself after 🎬 Direct it, for the fact kinds and for every video with a source. It checks
  each fact the video states against your source first, then Wikipedia. The result shows in the panel, with ✏ Use the fixed
  lines. Your own script is never changed without you. Rendering doesn't wait for it, and checks again before it starts.
  **Switch it off**: Settings → 💡 Ideas & fact check → 🔎 Fact check. The 🔎 Check facts button still works.
- **Honest limits**: the fact check makes mistakes. In the last test 15 of 164 verdicts were wrong. It only
  changes a line when the whole page says it's wrong too, so it leaves some wrong lines alone, and it can still spoil a right one. **Read important facts yourself.** A page made to trick the AI can't bring in
  directions, speakers or web addresses, but a plain advertising sentence can still get into the script. **A false number on such a page can too**
  (in the test it did every time): it is on the page, so the check lets it through. Use pages you trust.
- **Privacy**: your source goes to the AI that writes your scripts: Ollama on this PC, and also the cloud (☁️ Cloud AI) or the
  big model server when you've switched those on for writing. On the big server a very long source may be cut short.
  Wikipedia only gets the claim and a few search words, never your page or text. In the Instagram "facts" message (the DM for a
  comment keyword) Wikipedia is a link; any other page is only named (example.org), never linked.

### Story sound cues and the pace check

Settings → Sound & timing → **Story sound cues** adds the same few sounds to every video, timed by the video's
structure rather than its words. Each one can be switched off:
- a hit before her first word;
- a whoosh into a new place;
- a riser into the turn (a line from a third of the way in that starts "But…", "Actually…", "Turns out…");
- a low boom after the punchline.

They never land on top of another sound, and never on the keyword line. Swap any of them on Assets → Sounds (the
"Cue: ..." sounds).

The check after every render also notes the **pace**. These are aims, not rules:
- her first word by 0.5 s;
- pauses between lines of 0.4 s or less;
- someone talking at least half the time;
- no 5-second stretch without a real cut, a sound or an arrival;
- no picture held over 4 s.

The pause after each line is 0.25 s by default (was 0.6 s; a saved 0.6 is moved to 0.25 once, a value you pick
yourself stays), so lines follow each other in about 0.4 s; change it in Settings → Sound & timing. Pace notes don't count as things to
look at: the card says "✓ checked · ⏱ pace".

### Lines and directions

One line per shot (long lines are split into several shots when "every few words" is on). Put directions in square
brackets at the start of a line.

### Directions
```
[closeup, angry, boom] I said NO pineapple!
[wide, walk_to_counter] Fine. I'll make it myself.
```
Cameras, actions, expressions and sounds from the tables below can all go in the brackets.

The AI script writer reads its own script back like an editor before you see it: it fixes made-up facts, clumsy
English, lines that don't follow on and weak endings, and leaves your directions alone. Titles it suggests come
best first.

**The picture is planned with the story** (2026-12-04): when the writer plans a script, it also decides what you
*see* on every line - one object that line is about (a phone charger, a binder clip, a bed with wheels), what she
does with it, and the shot (her face, the object, from above, through your eyes, the whole room). The studio writes
that into the script as ordinary directions, so you can see and change it before rendering:
```
[+bed_with_wheels appear object, wide, celebrate] So the bed gets wheels and drives to the wall!
```
Small things she holds (`[hold: mug]`); bigger ones come on beside her and stay while the story is about them (two
at most - the oldest goes). Directions you wrote yourself always win. A line that lists earlier things ("a longer
cable, a binder clip, an outlet robot...") cuts to each of them in turn, like a quick recap. Weather, feelings,
and her own paws and tail are never brought on as objects. `object` after the verb (`[+robot appear object]`)
keeps a thing a thing - otherwise a "robot" would be played by a person.

The automatic director keeps her walking to a minimum (a walk now and then, never two close together) and moves
the camera instead: every few shots a new angle that circles, pushes in or pulls back. When she walks away from
the camera, a camera ahead of her films her face; when she points at something behind her, the shot is from the
side so you see the arm and the thing.

### More ways to make videos (2026-11-26)
- **Weather and time follow the story**: a sad line outdoors gets rain, a celebration gets confetti, and a
  "day in the life" video goes from day to sunset to night - unless your script sets those itself.
- **She holds what she talks about**: "look at this cup", "my lucky coin", "holding a cookie" - she holds it up in
  front of her for that line and puts it away after (up to 3 per video).
- **Close-up reactions**: "just kidding" gets a wink, "aww, stop it" a blush, "ugh, seriously?" an eye-roll - each
  in a close-up (up to 3 per video). Write `[wink]`, `[blush]` or `[eyeroll]` in a line's brackets to choose.
- **Regulars have jokes that come back**: give a regular a catchphrase and a running gag (Assets → Actors). The
  writer has them say the catchphrase once, works the gag in, and can call back to what they said last time (the
  studio remembers each regular's lines after every video).
- **💬 Conversation** (a new kind of video): she and a co-star (pick one under "Also in it") talk *with each
  other* - each turns to the other while talking, with two-shots of both - and only the opening and the last line
  go to the viewer. Any script where two main characters go back and forth gets this too.
- **🏠 Her room** ("My Room", on the Ready places tab): her own hand-built room - a pink bed, her desk and computer,
  a cat tree, a bean bag and a souvenir shelf. Any script that says "her room", "my room" or "at home" goes there.
  After every video she keeps one thing from it (a cutaway, something she held) as a souvenir: the newest on her
  shelf, then on the floor along the walls - 10 at most. Sets → Ready places → 🏠 Her room & souvenirs lists them
  (✕ takes one out); switch collecting off in Settings. If you had the old AI-made room, that popup offers
  "Use the hand-built room" (the old one goes to the trash, the souvenirs come along).
  Each souvenir has a little card with the name of the video it came from, and the room's picture is redrawn when one
  comes or goes. The room dresses up for the time of year: a Christmas tree and wreath in December, hearts for
  Valentine's, flowers in spring, balloons for Cat Day in August, pumpkins and bats for Halloween (Settings → "Her room decorates itself
  for the time of year").
  **🐱 Her cat** lives there (and only there): it sits beside her, jumps when she's surprised, spins when she laughs and
  gets its own shots with a meow. Say its name (or "my cat", "kitty") and it gets a shot; "pick up / hold / cuddle"
  + its name puts it in her arms for that line; "pet / pat / scratch" makes it bounce and meow. Change its name, coat
  (plain, tabby, tuxedo, calico, siamese, socks), colours, size and how often it gets its own shots in Settings →
  🏠 Sets, props & her room → 🐱 Her cat - the picture there changes as you pick. Switch it off there, or give one
  video `"pet": false`.
  **Start / end in her room** (Settings → "Start or end every video in her room", or per video in the editor's 🔤 Text panel): a
  short silent shot of her in her room opens the video (a look round under the title) and / or closes it (a wave
  under the end card).
- **Her own reaction sounds**: a little gasp when she's surprised, a giggle when she laughs, "hmm" when she
  thinks, "yay", "aww" or "nya" - in her own voice, just before the line (up to 3 per video; Settings → Render &
  audio → "Her own reaction sounds" switches them all off; the six switches under it turn off single ones, e.g.
  only the giggle - this applies to every video rendered from then on, older ones too).
- **🔁 Variation** (Videos page): a **part 2** of a video (new facts, a nod to the first one) or the **same idea as
  another kind of video** (a Top 5 as a Myth or fact...) - written, directed and rendered by itself.
- **🎛 Remix** (Videos page): the same script in another set, look or language - up to 3 at once. **⚖️ Compare**
  plays them side by side; ⭐ Keep this one marks the one you'll post.
- **📅 Weekly plan** (Settings → 🌙 Auto-make): pick a day and hour, and every week the studio makes that many videos
  from fresh ideas by itself (starred first, a mix of kinds) and leaves each one as a **Postiz draft** - you post
  them. The PC and the studio need to be on; ▶ Run it now on the Ideas page (📅 Weekly plan).
- **▶ Make videos now** (Settings → 🌙 Auto-make, under the status line): one auto-make round right away with
  those settings - no waiting for the studio to be quiet. It works with the switch off and leaves the switch as it is.
  Auto-make pauses by itself while the disk is nearly full or no AI can write (Ollama is closed): start Ollama and it goes on.
- **Videos made without you** (the weekly plan and 🌙 Auto-make) now:
  - write three scripts for every video and render only the best one. A script whose lines still don't follow from each
    other after two rewrites is skipped, and its idea moves to Ideas → Hidden (a ⭐ starred one stays);
  - bring in one of your ⭐ regulars now and then (*A regular joins, in %*): the one whose role fits the topic
    (Business Man for money, Beach Dude for the ocean, the construction worker for buildings, the dragon for myths...),
    and ONLY when one fits - otherwise nobody. Your models play only people their role is about ("+builder" is your
    construction worker; a plain "man" or "worker" never is); everyone else is a generic actor;
  - take the kind of video made least lately (videos still waiting to render count too), then an unused idea that suits
    that kind, or, when none does, one of the kind's own topics (about one video in four; one it hasn't had yet); and of
    the three scripts render the best story (between two equally good ones, the kind that came up least). Ideas you wrote
    yourself, or had titles made for, keep their kind. Serious topics never get a funny or made-up kind.
    Duo vibe and Couch date need *Another main character joins, in %* above 0 (a Conversation can also be with a regular);
  - use **Big sentence text** for nearly every second video (not in brain rot mode, and not for kinds built on their own
    on-screen text: POV, Talk show, Talk to you, Party chaos, Gadget story);
  - use a set you already have that fits the place most of the time (*New set, in %*).
  - Before rendering, a quick-facts / how-it-works / myth / deep-theory video, and any video with a source, has its facts
    checked (the source first, then Wikipedia), and a wrong line is rewritten (or left out).
  - Ideas from NASA, Hacker News and English Wikipedia bring their own page as the source, if it can be read. Other ideas
    look for a Wikipedia article, and with none the video is told as a story. Part 2s and remixes keep their video's source.
    A title the studio makes up from the page or the script never has a number that isn't on the page (an idea's own title can).
  - Titles naming a brand, a game, a show or a person from the news, or about the catgirl herself, are skipped.
- **A/B covers**: every render makes two covers - the picture model's favourite (A) and its runner-up (B). 🖼 Cover
  shows both; tap "📤 I posted A/B" so 📊 Stats can tell you which kind of cover does better.
- **📊 Stats** (new page): how your posted videos did next to what they were - averages by kind of video, length,
  posted cover and set. 🔄 Get Instagram numbers needs your Instagram token and account id (Settings → Stats; read
  only, the studio never posts with it) - or type a video's views in yourself.
- **Who plays people**: anyone who **speaks** is played by one of your **Actors** (Assets → Actors) - the one whose
  role fits, else one of your generic actors in new colours (the same one for the same name). Your imported people
  are used only for people who don't speak (background, crowds). Imported people that come in a T-pose or facing sideways are
  turned to the camera with their arms down.
- **Animated imported people**: an actor from an animated pack (with a skeleton) plays every animation the other guests
  can: it talks with its hands, nods, looks at whoever speaks and does the gesture its line asks for. Its mouth can't move.
- **VRoid actors**: Assets → Actors → open an actor (or ➕ New) → Kind "Rigged model" → 📤 Upload a VRoid model
  (.vrm). It's prepared like a main character (a minute or two) and its picture follows. A VRoid actor walks, talks
  with its mouth and faces, and poses like the catgirl, with the voice you set for that actor - good for regulars.

### Kinds of video (templates)
Create → ✍ Script → **Kind of video** steers the title ideas, the script and the pacing (the look never changes) - and, when the set is Auto, where the video starts: each kind has 2-3 home places it reuses (Top 5 in the museum or library, Deep theory in her room, study or attic...). **✨ Auto** (the default) picks the kind from your title: "Top 5…" = Top 5, "Is it true…" = Myth or fact, "How does…" = How it works, "What if…" = What if, "Why…" = Quick facts; with a co-star picked it's a Conversation (or a Couch date / Duo vibe when the title says so); no rule fits = the AI chooses. The panel shows what it picked - choose another in the list any time:
- 💭 **What if…** - the classic: she imagines something silly and acts it out.
- 🔧 **How it works** - she presents a model of one real thing, opens it and shows how its parts work.
- ⚡ **Quick facts** - a few surprising true facts, each shown with a cutaway, faster cuts.
- 📖 **Mini story** - a little story with a problem and a twist, a second place and a visitor.
- 🏆 **Top 5** - a countdown from number 5 to the most amazing number 1, each with a cutaway.
- 🤔 **Myth or fact?** - three things people believe: "Myth or fact?", then the reveal with the real reason.
- ⚖️ **This or that?** - two things compared round by round; she picks one and asks for yours.
- 🔍 **Guess what?** - clues from hard to easy, a moment to guess, then the big reveal.
- 🤳 **Talk to you** - she talks straight to you through her phone camera (the 🤳 selfie camera: close, from just
  below, her arm reaching to the lens): comfort, a pep talk, a little challenge, with a meter on screen that
  changes as she helps and little "in... / ...out" bubbles for breathing.
- 🛠️ **Gadget story** - a small problem, then sillier and bigger inventions, each with its name sign, a counter
  that climbs, and a twist at the end that flips who's in charge.
- 🌧️ **Deep theory** - a slow, serious explainer of a big idea (simulation theory, déjà vu, quantum immortality):
  a calmer, slower voice, longer shots, rain and night, no gasps or jokes, and the last line goes back to the opening
  place and framing so the replay loops.
- 🎴 **POV** - "POV: you're a scared puppy in a thunderstorm": you are someone in the story and she looks after you.
  A POV card opens it (instead of the title), the camera is your eyes from start to end (low, she looks down at
  you; only a `[cutaway:]`, `[show:]` or `[frame:]` you write leaves them), she leans in and pats your head, and a battery ("YOU 12%") fills up as she helps.
- 🎙️ **Talk show** - she hosts a tiny late-night show with you as the guest: a game with silly stakes, puns, an
  awkward "...okay, that was bad" with a sweat drop, and a creepy-cute last line. Dark stage, a spotlight on her.
- 🚶 **Walk and talk** - a stroll towards the camera: best with a co-star walking beside her, one telling funny
  "history" of how humans used to live, the other reacting in a cute way. Subtitles in a box.
- 🖥️ **Desktop meme** - she lives in a window on a made-up computer desktop ("PurrOS": pastel wallpaper, a paw
  start button): a dialog pops up (`[dialog: Shut down? / All open windows will be closed.]`, OK and Cancel, a cursor
  heading for OK), the cursor drags her window around (`[drag]`), and in the end she steps out of the screen
  (`[step_out]` - the full picture again from that line on; `[desktop: on]` puts her back). Any video can be a
  desktop video with `"desktop": true` in the episode file.
- 💞 **Duo vibe** - two friends in a trippy moving pattern world (it makes one if you have none): more dancing,
  hugging, cheek kisses and teasing than talking, short lines, gradient subtitles, and the last line as a fast
  montage of one-word shots from new angles. Needs a co-star (pick one under "Also in it"), so random videos never
  pick it. The two stand side by side and share the lines; sound effects only where the script names one. Close
  shots alternate with a profile two-shot (the two face to face) and a fisheye.
- 📜 **Fake lore** - the dead-serious made-up history of something silly ("Ancient scholars believed..."). It opens
  cold: she holds up a labelled thing (`[hold: bag of nuts]` - a snack bag with NUTS printed on it) before the
  title shows; once the lore names its big word a full-screen card flashes up (`[card: NOVEMBER]`, red on black);
  every line is in a new moody place (a lamp-lit study, a dark backstage, a ruin with sun shafts and dust, a neon
  tunnel - your own sets when one fits, else made at render); winks and blushes get the fisheye camera.
What if, Mini story and Conversation also end on a twist that flips the idea.

**Caption looks** (Settings → 💬 Captions & title → *Caption look*, or per video in ✏️ Edit → Text): *Phrase* (the
default: white sentence-case phrases of up to 5 words, each ending where she pauses), *Pixel* (the old classic: two
UPPERCASE words at a time, colour-cycled), *Boxed subtitles* (sentences on a dark see-through box) and
*Highlight* (a few words, one key word in yellow) and *Gradient* (small subtitles low in the frame, the letters going
cyan -> pink -> yellow). Duo vibe uses Gradient, POV and Talk show use Highlight and Walk and talk uses Boxed, unless
you change it.

**Cinematic bits** (any video): `[hold: jar of pickles]` puts a labelled package in her hand (bag, box, can, jar,
bottle - "a bag of nuts" in her own line does it too); `[card: WORD]` = a hard cut to one big red word on black for
about a second (Settings → 🎮 On-screen extras → Title cards); lights `[lamp]` (a dark room, a warm desk lamp beside her),
`[rays]` (a dim ruin, sun shafts and floating dust), `[backstage]` (dark red, a warm side spotlight); cameras
`[fisheye]` (right at her face, the picture bulges) and `[profile]` / `face_off` (the two face to face side-on - with
someone else in the shot). Sets page → Trippy pattern world: **Shape** Tunnel and **Colours** Neon rainbow.

**Signs and writing on things** (any video): `[sign: PRAGUE / 1601]` puts a wooden sign up beside her with those
words ("/" = a new line) for two lines, and she points at it (`[sign: off]` takes it away early). When a line moves the
story to a named place (`[@ Prague old town]`, `[@ Ancient Rome]`) a sign with the place's name - and the year, when
the line says one - goes up by itself (a few a video; "a busy market" names no place, so no sign).
`[hold: paper "ETIQUETTE"]` / `[show: permit "EIFFEL TOWER TEST"]` = she holds up a paper, letter, ticket, book,
bag... with the words in quotes written on it, and the camera pushes in so they can be read.

**Phone mode and texts from her** (any video): the picture becomes the viewer's phone (a made-up one: status bar with
11:47, battery and signal, made-up apps). `[phone: lock]` = her picture dimmed behind a lock screen with the date and a
big clock; `[phone: home]` = the home screen of apps (she isn't seen, her voice goes on); `[phone: call]` = she talks
to you in a call app (her name, "<name> is speaking" with a running timer, an End call button; the camera stays close);
`[phone: off]` = back to her. Each lasts until the next one. `[texts: hello?? / are u mad at me? / i saw the green
dot]` = her messages pop up one by one while she says the line - stacked as notifications on the lock screen, a banner
at the top anywhere else. Write `texts:` last in the brackets. The AI writer is told about it when the title is about
phones, texts, calls, being left on read...

### Game overlays and sound stickers
Write these in a line's brackets (the AI writer uses them too, sparingly); they're drawn in the same pixel style as
the captions (Settings → 🎮 On-screen extras → *Game overlays* / *Sound words as comic stickers*):
```
[meter: stress 99]          a bar with its name and %, written again later it slides to the new number (-39% pops up)
[count: cookies 0]          a counter - later [count: cookies 500] ticks up to it
[tag: BOSS: ME]             a corner tag until the next one ([tag: off] hides it) - flip it for a twist ending
[label: SNACK-O-MATIC 3000] a name sign for that shot
[bubble: in...]             a small speech bubble for that shot
[sticker: NOM NOM]          a comic sound word
[header: Step 2 / The big question]   a two-line section title at the top until the next one ([header: off] hides it)
[battery: you 12]           a big battery at the top; later [battery: you 100] fills it up
[meter: fear 140]           meters can go past 100 % - the bar runs out past its end
[arrow: Mika's house]       a label with an arrow pointing down at something, for that shot
[pov: you are a puppy / in a storm]   the POV card at the start, the part after "/" highlighted (instead of the title)
[emote: sweat]              a comic mark over her head: sweat, heart, anger, sparkle, question, exclaim (off = none)
```
Emotes also come by themselves on fitting lines (a sweat drop on "uh-oh", a heart on "I love you", "!" when she's
surprised, "?" when she thinks) - a few a video. `[do:pat]` = she reaches to the camera and pats your head; the
`stage` light (`[stage]` or the Light picker) = a dark room with a spotlight on her.
Every sound effect also shows its word by itself ("KABOOM!", "WHOOSH!"). Lines that start with a list label
("Number 5: the blue whale...", "Step 2:", "Clue 3:", "Myth:") get a header by themselves.

The AI writer plans every script as a **story loop**: the hook, why it matters to you (the stakes), a question you
now want answered, a turn that breaks what you expected ("but actually..."), and in longer videos a new question
right after an answer - then the punchline that echoes the hook.

**She shows what she talks about.** Every other line or so, the thing the line is about (a planet, a crater, a
volcano - your imported models first) appears beside her as a small model, she points at it and keeps talking to
you; now and then it's a cutaway instead. Words become gestures: "huge" = arms wide, "tiny" = hands together,
"first" = a finger up, "no" = a head shake, "imagine" = thinking. And she talks to the camera: shots from the side or
from above are rare (about one in six), and on those she turns her head to the lens. (Write `[show_big]`,
`[show_small]` or `[count_off]` in a script to ask for those gestures yourself.)

**Hugs.** Write `[hug]` (or `[hug mom]`) on a line, or let her say "come here for a hug": the person she's talking
with walks over and they hug (a co-star or anyone brought in with `+name`). With nobody else there she opens her
arms to you and hugs the viewer.

### Big sentence text
✏️ Edit → Text → **Big sentence text** (one tick per video; off in videos you make, on in about every second auto-made one) swaps the captions for whole sentences that
build up word by word as she says them:
- key words in colour, and one big last word that slams in; on the twist it's a red stamp;
- a quick silent transition after every sentence: a smear through dark, or falling blocks into a new place;
- a soft sparkle once per line (Settings → 🔊 Sound & timing → Story sound cues → *Sparkle sound*). Pictures that pop up get the
  same sparkle and flying squares, in every video.

The text is centred and sits as near the middle as it can without covering a face: below her chin, or just above her
ears when she's small in the picture. (Faces in a crowd aren't looked at, and a video rendered before this only gets its
text moved by the kind of camera until you render it again.) It stays put for the whole sentence. The title card, the sound words and most on-screen extras
are left out of such a video. Untick it and the old caption look is back. The 3D frames are reused, so switching is quick.

**Status tags** go with it: a small dark tag that fills in while she says the line.
```
[status: night 1 ok / night 2 ok / night 3 ok]   up to 3 rows, one after another; "ok" becomes a green tick
[status: kiss 77 / 168]                          counts up from 0 to 77
```
Keep each row short (24 letters at most) and without commas. They show only with Big sentence text, and have
their own switch (Settings → 🎮 On-screen extras → *Status tags*, and per video in ✏️ Edit → Text); *Game overlays* doesn't
touch them. No tag is drawn on phone screens, beside a dialog box or while a text message drops in.

### Random videos
🌙 **Auto-make** (Settings) makes random videos on its own - a kind, a topic (Reddit and trending ideas first), a place,
a vibe, sometimes a guest or a co-star - and queues them to render. (Series were removed on 2026-12-13; old series
videos keep their 📺 tag.)

## Props the studio makes
First your imported models and the stock props (Assets -> 🧱 Stock props). When nothing there fits, the studio makes
the prop on demand from simple shapes (animals, insects and vehicles start from a body template), or as a real 3D
model with TRELLIS 2 when that's switched on. Every new one is rendered and checked by the picture model, which
judges whether it looks like what it should; if not, the AI rebuilds it once. A cutaway is skipped rather than
showing shapes that don't look like the thing. If a model file is removed later, sets and videos that used it fall
back to the library's shapes, else a stock prop, else a simple stand-in.

## Sets the studio makes
New sets are filled so the wide shot isn't an empty room: after the layout, more of the set's own small things
(chairs, plants, crates, the AI's props...) are added where the camera looks, until it shows about 9 things
inside or 11 outside. Rooms also get see-through front and right walls: invisible from the usual camera, but a
camera that turns round inside the room sees a wall instead of the open edge.

A new set from an idea is checked before it's finished: the picture model looks at a quick preview and scores how
well it shows the place. If it doesn't (a "haunted library" that looks like a classroom), the AI adds what's
missing and removes what doesn't belong, and tries once more (the better try is kept). This can make
a new set take several minutes longer. Props that came out absurdly wide are squeezed to their real width.
Both checks (sets and props) can be turned off in Settings → 🏠 Sets, props & her room when you're in a hurry.

## Your own animations
An animation can be a small file in `assets/anims/<name>.json` that strings together ready-made poses
(`pipeline/animlib.py` lists them: hand_to_chin, hand_at_mouth, palm_up_out, wave_up, hand_on_hip, and for both
arms hands_on_head, praying_hands, arms_crossed, cover_ears, hug_self...). Its name
then works like any action: `[shrug] Who knows?`. Example:
```
{"name": "shrug", "description": "Shrugs - who knows?", "length": 1.4,
 "keys": [{"t": 0, "both": "rest"}, {"t": 0.35, "both": "palm_up_out", "head": "head_tilt", "body": "shoulders_up"},
          {"t": 1.1, "both": "palm_up_out", "head": "head_tilt"}, {"t": 1.4, "both": "rest"}]}
```
When a script asks for something she can't do yet - `[salute]`, `[yawn]` or `[do:salute]` - the AI makes it while
the video renders (from poses that are known to look right), renders a quick check and has the picture model rate
it; it's saved for every later video. That takes about half a minute to two minutes per new action. Assets →
**🕺 Animations** shows them with their check picture and score, makes one on request, and deletes (to the trash).

### Light and time of day
`[sunset]`, `[night]`, `[dawn]` or `[day]` changes the light from that line on (until the next change) - for a
story that goes from day to night. `dusk`, `evening`, `sunrise` and `morning` work too.
```
Hello! What a sunny day in the cafe.
[sunset] Oh, the sun is going down already.
[night] And now it's night time!
```

### Changing scenes, and effects
```
Today I'm finally going skydiving!
[@ falling through the clouds, wide] So I jumped out of the plane.
[@ on the moon, surprised] Then I somehow landed on the moon?!
[@ park, celebrate, confetti] But I made it home!
It started raining though.
```
- `@ place` changes the scene until the next `@`. If one of your sets fits (by name/description) it's reused;
  otherwise a new set is made when the video renders, saved to **Sets**, and remembered by the episode.
- Places with no ground (sky, space, under the sea, falling to the earth's core) are "in the air": no floor, clouds
  or rocks stream past while she falls (skydiving pose) or floats.
- Effects: `rain`, `snow`, `droplets`, `bubbles`, `dust`, `specks`, `sparkles`, `embers`, `petals`, `leaves`,
  `confetti`, `beams`, `stars`, `speed_lines`, `fireflies`, `hearts`, `music_notes`, `coins`, `candy`, `puffs`,
  `sprinkles`, `pixels`, `bolts`, `bats`, `paws`, or `no_fx`. Words in the line ("it's raining", "confetti!") switch
  them on too, and every set has a default (falling = speed lines, lava = embers…).
- **🗺 Let the AI change scenes & add weather/effects** (with *Reuse my sets when they fit* or *Always make new
  sets*). Each shot also has a **Scene** and **Effects** picker.

### Other people and things
Add **ghost** or **shadow** after the verb for a pale see-through ghost (a spirit, a memory, another you) or a dark
faceless silhouette: `[+mom enter ghost]`, `[+stranger appear shadow]`. Names like `+ghost`, `+spirit`,
`+past_self`, `+shadow_figure` do it by themselves; `+crowd appear shadow` makes a whole crowd of silhouettes.
(Words written in CAPITALS for emphasis are said as normal words; abbreviations like TV or NASA are still spelled.)
`+past_self`, `+future_me`, `+evil_self` are played by **her own model** with her own voice (a ghost version of her
with `ghost`). A label like "Past Lavender:" is understood as that person.

**Poses:** `[lie_down]` (on her side, facing the camera), `[lie_down bed]` / "I lay down on the bed" (on the set's
bed or sofa), `[kneel]` ("at her grave", praying) and `[kneel_place]` ("I placed some roses").

**Fire:** `[fire: window]` sets the set's windows burning (any prop name works: bed, table, tree...), `[fire: car]`
a cast thing, `[fire]` a fire beside her; it keeps burning until `[fire: off]` (`[fire: car off]` = just that one).
Lines like "The house is on fire!" or "the burning car" do it by themselves. `+campfire appear`, `+bonfire`, `+fire`
bring a fire in. Embers rise while anything burns.

**Things that happen in the words:** a line saying something on screen grows or shrinks ("the shadow has grown to
fill the room", "then it shrinks") makes it grow / shrink (`[+dragon grow]` works too). "A giant wave engulfed the
city" sends a wave through and floods the street; "a meteor crashed down", "the car explodes", "an earthquake", "the
lights went out" do what they say (a meteor, a blast, a shaking camera with dust, the lights off until the next line).
"Could explode" / "not an earthquake" don't count. Three waves / meteors / blasts a video at most.
```
[+mom enter] Mom?! What are you doing here?
Mom: You forgot your lunch again.
[+car crash_in from_left, surprised] WHY IS THERE A CAR IN MY CAFE?!
[+meteor fall, scared] Is that... a meteor?
```
- **People** (mom, boss, robot, kid…) get a low-poly body coloured from the description in the 🎭 Cast panel
  ("tall man, grey hair, blue suit"), or an actor from Assets → Actors. They can `enter`, `exit`, `appear`,
  `vanish`, or do any action. They speak lines written as `Name: …` (like `Mom:` above), in their actor's voice.
- **Things** are designed by the AI prop maker when the video renders (and kept in the prop library): `enter`,
  `exit`, `crash_in` (debris + shake + boom), `fall`, `fly_by`, `appear`, `vanish`, `bounce`, `spin`, `shake`,
  `grow`, `shrink`, `hold` (she holds it). Add `from_left` / `from_right` / `from_back` / `from_top`. Things can't talk.
- No `+` in a hand-written script? Tick **🎭 Let the AI add other people & things** before *Direct shots*. Each
  shot also has a **🎭 Others in this shot** field (`mom enter, car crash_in`).
- **Crowds**: `[+crowd enter]`, `+audience`, `+soldiers`, `[cutaway: a herd of cows]` bring in a group made from your
  imported models - posed people (cheering, walking, running... picked from the words) or several of the animal or
  thing it names. With nothing to build it from (an "army of cats" without a cat model) the group is left out.

### Explaining how something works
She can present a model of a thing and show how it works - its parts move when she names them:
```
[show: toilet] When you flush a toilet, here's what happens.
[show: toilet open] Inside the tank, a chain lifts a rubber flap.
[show: toilet flap] The flap opens and the water drains into the bowl.
[show: off] And that's how a toilet works!
```
`[show: thing]` brings the model on beside her (she points at it), `open` takes its front off so you see inside,
a part name (`flap`) gives a close-up of that part, `[show: off]` puts it away. The AI builds the model while the
video renders, from what the script says about it (sections, the parts inside, and what each part does: turns,
slides, spins, fills, drains, beats or rattles), and each part moves on the word that names its action. Models are
kept in the prop library and reused. With ComfyUI on, a closed model shows as a drawn picture of the real thing,
and turns into the cut-open diagram when she says `open` (or looks at a part). The diagrams are simple shapes in the
same low-poly look - round things (a volcano, a heart) are cut in half like a cross-section drawing. Settings →
🧠 AI models → *Big model server* can send this to a stronger computer's Ollama (with *Use the big server for* →
"All the AI's writing too", scripts, titles, sets, translations and captions go there as well). Picture checks,
drawings and voices always run on this PC, and if the big server is off or lacks the model, your own Ollama and
model take over.

### Cutaways
Show something instead of her while she keeps talking (voice-over):
```
[cutaway: a plane flying past] The plane was already 4000 metres up.
[cut: ants marching] There are about twenty quadrillion of them.
```
The subject moves to match the words (flying = flies across, falling = drops in, marching/walking = comes in,
otherwise it appears). Each shot has a **📷 Cutaway** field, and the AI scene option can suggest a couple.
**Framed pictures**: `[frame: the printing press / 1440]` cuts to a painting of it on an easel with a brass plate
saying "1440". A line that says a year ("In 1477 the first book...") gets one by itself (3 a video at most). The
painting is drawn once by ComfyUI (kept in `assets/frames/`); without ComfyUI it's one of the stock paintings.
The things a video talks about are now mostly shown full screen like this (as cutaways) rather than standing beside
her. Her usual talking shot is waist-up (camera `waist`).

### Floating (balloons!)
`[+balloons hold]` gives her balloons (they stay in her hand), `[float_up]` lifts her off the ground - legs dangling
- until `[land]`. The director also does it from the words: a line about balloons hands them to her, "look at me go
up" / "I'm floating" lifts her, "it popped" / "back down" brings her down.


## 🔎 Logs: see everything that happens
The **Logs** page (top bar, or "🔎 Everything" on a job in the jobs panel) shows, for every video, set, prop,
animation, music or other job - live while it runs:
- every **AI prompt and answer** (which model, on this PC / the big server / the cloud, why it fell back, how long),
  including the **pictures the AI was shown** when it judged a prop, an animation or a set;
- the **picture prompts** sent to ComfyUI (Z-Image, TRELLIS 3D, music), each **voice line** (new take or cached),
  the **shots sent to Blender** as a table, what **Blender** decided, the **ffmpeg** filters;
- the **steps** with how long each took, warnings, errors and every log line.
Filter by kind, search everything, copy any prompt. "The app itself" lists the AI calls the Create page makes
(titles, scripts, directing). Spot something odd? Tell Claude what you saw there.

## Sending videos to Postiz (as drafts)
1. **Settings → 📤 Postiz**: your Postiz address and API key (Postiz → Settings → Developers). Save, then
   **🔄 Load channels** and tick where drafts should go. For Discord paste the channel ID (Discord: Developer Mode
   on → right-click the channel → Copy Channel ID).
2. **Videos → 📤 Postiz**: the AI writes a caption per platform (topic hashtags + trending ones like #fyp, #reels,
   #shorts; YouTube/TikTok get a title; Discord a short announcement). Edit anything, **Create drafts**.
   - The texts (and the titles of auto-made videos) **don't tell the ending**: the AI is kept off it,
     and a sentence or hashtag with a name, number or thing from the rest is left out. What you type yourself stays.
   - At most **5 hashtags** at the end (yours from "Always add these hashtags" first; change the number in Settings).
   - **Thumbnail**: the video's cover picture goes along - Instagram uses it as the Reel's cover, YouTube as the
     thumbnail (YouTube needs a phone-verified channel for custom thumbnails), TikTok gets the cover's moment in the
     video. Settings -> Thumbnail: cover A, cover B, just the frame, or let the platform pick.
   - **When**: the box is filled with the next free time slot of your channels (set them in Postiz: a channel's
     ⋯ menu → Edit Time Slots; without any it's tomorrow). Change it to any date and time you like. Videos sent
     one after another (the weekly plan) get the next day's slot, not the same one twice.
   - Facebook drafts get the video's title.
   - **Discord + Zipline**: with your Zipline address and token in Settings → 📤 Postiz (Zipline: your avatar → Copy
     token), Discord drafts get a link to the video on your Zipline (it plays in Discord) instead of an attachment.
     Every video also gets a **🔗 Link** button (uploads once, copies the link). Uploaded links are remembered in
     `output/zipline.json`, so a video isn't uploaded twice.
   - **Videos page filters**: All · 📤 Sent to Postiz · ✅ Posted · 📭 Not sent yet · 🔗 On Zipline · ✓ Checked, all
     fine · ⚠️ Has issues (the check after the render), each with its count; the choice is remembered. Cards show
     📤 draft / scheduled / posted and a 🔗 Zipline link. Postiz state updates when 📊 Stats fetches the numbers;
     videos sent before 2026-11-30 aren't known as sent.
   - **📊 Stats from Postiz**: the studio remembers the posts it made; once you've posted them, 🔄 Get the numbers
     on the Stats page fetches their Instagram, Facebook and YouTube numbers from Postiz - no Instagram token or
     YouTube key needed. Postiz limits how many calls an hour, so a big catch-up can take two or three fetches.
   - **First comment** (Instagram, Facebook, LinkedIn, Threads, Bluesky): the AI asks the viewers a question about
     the video, or your own text from Settings ({title} = the title). Editable or blank in the drafts box.
3. In Postiz the drafts show on the calendar as "Draft:" - set the times there. **Nothing is ever posted from the
   studio.**

## 📸 Instagram: comment keywords and trial reels

The "Comment WORD and I'll send you…" trick from growth Reels, built in. Settings → 📸 Instagram:

1. **Your account**: the Instagram account id and a long-lived token from your own Meta app (Instagram API). For
   the auto-reply the token needs comments + messages (`instagram_business_manage_comments`,
   `instagram_business_manage_messages`); Stats only needs insights. 🔄 checks it.
2. **Give a video a keyword**: the video editor's 🔤 Text panel → 💬 Comment keyword (the word, what they get, your
   message), or switch on "Give new videos a keyword" for random videos,
   batches and auto-make (one word from the title) - only "How many of them" % get one (30 % to start: the
   same video goes to TikTok and YouTube, where nobody answers the keyword). The last line says it, the end card shows
   "COMMENT WORD", and the Postiz Instagram caption says it too.
   Such a video also gets a **copy without the keyword** (💬 + copy without keyword on its card): no "Comment
   WORD..." line, no "COMMENT WORD" end card - made from the same frames in a few seconds after the render.
   Instagram gets the full video; Facebook, YouTube, TikTok and Postiz drafts get the copy, and their descriptions
   never ask for the keyword.
3. **Answer keyword comments** (switch): while the studio runs it reads your recent posts' comments every few
   minutes and DMs everyone who commented the word (Instagram allows one private reply per comment, within 7 days),
   plus a short "Sent! Check your DMs 📩" under their comment (optional). What they get: your message, the video's
   facts with sources, the cover as a phone wallpaper or the video as a GIF (the last two need Zipline for the link).
   Nobody gets two DMs for one comment; your own comments are skipped. Replies under a comment count too
   (someone answering MONEY under your first comment). Instagram never shows apps comments from accounts you've
   restricted (and holds back some others): when it counts more comments than it lets the studio read, the status
   line says so in red - those people get no DM. ▶ Check comments now runs it at once.
4. **📸 Instagram** (Videos page, every video): Instagram is posted from the studio itself, not through Postiz (the Postiz
   drafts box leaves Instagram out). The box shows the AI's caption (with the keyword line and hashtags) and first
   comment to edit, 🧪 Trial reel (ticked by default: shown to people who don't follow you first; Instagram shares a
   winner with your followers by itself, or you do it in the app), "Also show it on my profile grid" and the cover.
   📸 Post now asks once more, then a job: a Reel-ready copy (moov atom first, no edit lists, AAC 48 kHz; the picture
   is only encoded again if it's over 24 Mbps; 3 s - 15 min, 23-60 fps, <= 300 MB checked first), uploaded to your
   **Zipline** (Instagram fetches the video from a public link - an Instagram-login token can't send the file
   itself, and Instagram refused direct uploads of bigger Reels from a Facebook-login "EAA" token; without Zipline an
   EAA token sends the file straight to Instagram) with cover A/B as the cover, published, the first comment added, and the post linked in Stats so the
   numbers and the keyword auto-reply find it. Cards show "📸 trial reel" / "📸 posted" (opens the post) and a
   "📸 On Instagram" filter. Defaults in Settings → 📸 Instagram → Posting. The token needs
   `instagram_business_content_publish` too. Instagram allows about 50 API posts a day.
   🎵 **Songs**: Settings → 📸 Instagram → Posting → Your songs: search Instagram's own music, ▶ listen, ➕ add. Every
   Reel then gets one of them (the one used longest ago), quiet under the voice; pick another or none in the post box.
   It needs the Facebook-login token (EAA...), and Instagram only offers songs it has cleared for other apps.
5. **📅 Schedule** (in the same box): pick a day and time (it starts at the next free **time slot** - Settings →
   📸 Instagram → Post calendar: times of day and weekdays, like Postiz's) and the studio posts it then, with the
   caption and options you set. The **📅 Calendar** page (top bar) shows the month: waiting, posted (also the ones you
   posted straight away), failed and missed posts; click one to change its time or caption, post it now, cancel it (kept, greyed) or 🗑 delete it (off the calendar; a waiting post also has a 🗑
   in the Coming up list; a posted one stays on the platform).
   **📤 Post** (Videos cards; it was 🚀 Post everywhere): posts it to the places you tick at once - TikTok only when you tick it - with
   🚀 Post now, or 📅 Schedule at one time for all of them (the box starts at the next free slot). It first lists which
   go and which are skipped (not set up, already posted, being posted); a post already waiting on the calendar moves
   to that time with its own caption, the others get the AI's captions and your posting defaults. Instagram goes
   as a normal Reel unless you tick "🧪 Instagram as a trial reel" in the box (unticked every time). They show
   on the calendar like any post.
   Cards show "📅 9 Dec, 18:00". The studio has to be running at that time; a post up to 12 hours late still goes
   out when it starts again, an older one is marked missed so you pick a new time. Other platforms join this calendar
   when the studio posts to them itself (Postiz drafts keep their own calendar in Postiz).

**The token stays alive by itself**: a token from Meta's dashboard lasts 60 days. While the studio runs it renews an
Instagram-login token ("IG…") every week (Settings → 📸 Instagram shows "good until …" and 🔁 Renew now). A
Facebook-login token ("EAA…") is renewed too once you fill in your Meta app's **App ID** and **App secret** (Meta →
your app → App settings → Basic) in Settings → 📸 Instagram: once a day the studio asks Meta when the token really
runs out, and with under 45 days left it swaps it for a fresh 60-day one. Tokens that never run out are left alone.
Under 10 days left, Settings and the status dot warn you. If the studio is off for the whole 60 days, make a new
token in Meta.

**Cover**: the Reel's cover is your cover A/B picture (with the title) for every kind of token, sent through Zipline;
without Zipline Instagram gets the cover's frame instead (no title on it). The first comment is posted right after.

**Music**: Instagram's own music library can't be added through the API (only the app can). The studio's music is
already mixed into the video.

📊 Stats shows how many people commented a keyword and got their DM, per video. With an Instagram-login token
("IG…") Stats reads graph.instagram.com, otherwise graph.facebook.com. **Views and reach need the insights
permission** (`instagram_manage_insights` with Facebook login, `instagram_business_manage_insights` with Instagram
login): tick it, make a NEW token (a token keeps the permissions it was made with) and paste it in. Without it
Stats says so once and still takes likes and comments.

**Auto-made videos onto the calendar**: Settings → 🌙 Auto-make → "📅 Put finished videos on the post calendar"
(for idle auto-make and the weekly plan, each its own switch): every finished video gets an Instagram post, a Facebook
Page post or both (one per platform) at the next free time slot, with the AI's caption and your posting defaults. With "Not when the check found a problem" a
video whose check warns stays off it, for you to look at first. Change or cancel any of them on 📅 Calendar.

## 📘 Facebook Page posting

Your Facebook Page is posted from the studio too, like Instagram (Postiz is still there for the other platforms).
- **Set it up once** (Settings → 📘 Facebook): Facebook uses the Facebook-login token (it starts with EAA) from
  Settings → 📸 Instagram. In your Meta app add the permissions **pages_show_list**, **pages_manage_posts** and
  **pages_read_engagement**, make a new token with them and paste it in. The Page box then lists the Pages the token
  can reach - pick yours (with one Page it's picked by itself) and 💾 Save. Once a Page is picked, Facebook leaves
  the 📤 Postiz drafts box.
- **📘 Facebook** on every video (Videos page): title, text (the AI's, with your hashtag settings), first comment,
  cover A / B, and **Post it as**: *a video post* (what Postiz sent - it shows in your Page's feed) or *a Reel*
  (Facebook's Reels feed, 3-90 s, vertical). Then 📅 Schedule (the next free time slot, the same times as Instagram,
  counted separately) or 📘 Post now. A "📘 posted" chip links to the post; filter "📘 On Facebook".
- **Stats** reads the Page's numbers for these posts itself (plays, reactions, comments, shares); Postiz's Facebook
  numbers are used only for posts sent through Postiz.

## ▶ YouTube uploads

Your YouTube channel is uploaded to from the studio too (a vertical video up to 3 minutes becomes a Short by itself).
- **Set it up once** (Google Cloud, the project you already use for the YouTube key / Stats):
  1. APIs & Services → Library: enable **YouTube Data API v3** (and **YouTube Analytics API** for Stats' retention numbers).
  2. OAuth consent screen: add the scopes youtube.upload, youtube.force-ssl, youtube.readonly and
     yt-analytics.readonly, then **Publish app** (in "Testing" Google throws the connection away after 7 days) - or
     keep it in Testing and add your Google account as a test user.
  3. Credentials: an OAuth client of type **Desktop app** (the one you made for Stats is fine). A *Web* client
     needs the redirect URI `http://127.0.0.1:8765/api/youtube/callback` added to it.
  4. Settings → ▶ YouTube: paste the client id and secret, 💾 Save, then **🔑 Connect YouTube** on the PC the studio
     runs on (Google sends you back to 127.0.0.1). Pick the channel and allow it; the page says "Connected".
  5. Optional: verify the channel (youtube.com/verify) so the cover picture can be the thumbnail.
- **▶ YouTube** on every video (Videos page): title, description, tags (the AI's, from your hashtag settings), first
  comment, who can see it, made for kids, category, cover. Then 📅 Schedule or ▶ Upload now. A "▶ posted" chip links to
  it; filter "▶ On YouTube". Once connected, YouTube leaves the 📤 Postiz drafts box.
- YouTube's free allowance is about **6 uploads a day** (it resets at midnight Pacific time); the box says how many
  are left.
- Auto-made videos can go on the calendar for YouTube too (Settings → 🌙 Auto-make → calendar).
- **💬 Link on Discord**: after each upload (now or from the 📅 Calendar) the studio posts the YouTube link with a short
  AI-written message in a Discord channel. Set it up once: in Discord, Server settings → Integrations → Webhooks → New
  Webhook → pick the channel → Copy Webhook URL; paste it in Settings → ▶ YouTube → Discord webhook URL, 💾 Save,
  then 📨 Send a test message. The upload box shows the message to edit (`{title}` = the video's title) and a tick to
  skip Discord for one video. Private videos aren't announced; it never pings @everyone.

## 🎵 TikTok drafts

The studio sends a finished video to your **TikTok inbox as a draft**; TikTok shows a notification in the app, and
there you add the caption, pick a sound and post it. (TikTok doesn't let apps fill in a draft's caption, so the box
gives you the AI's caption to copy.)
- **Set it up once** at developers.tiktok.com:
  1. Manage apps → create an app; add the products **Login Kit** (platform **Desktop**) and **Content Posting API**,
     scopes **user.info.basic** and **video.upload**.
  2. Login Kit → redirect URI: exactly what Settings → 🎵 TikTok shows, e.g. `http://127.0.0.1:8765/api/tiktok/callback/`.
  3. Until TikTok approves the app (App Review) it runs in **Sandbox**: add your TikTok account as a sandbox
     **target user**. Only those accounts can connect; the drafts still arrive in your real TikTok app.
  4. Settings → 🎵 TikTok: paste the client key and secret, 💾 Save, then **🔑 Connect TikTok** on the PC the studio
     runs on; the page says "Connected".
- **🎵 TikTok** on every video (Videos page): the caption to copy (📋), then 📅 Schedule or 🎵 Send now. A
  "🎵 in inbox" chip shows it went; filter "🎵 Sent to TikTok". Once connected, TikTok leaves the 📤 Postiz drafts box.
- TikTok lets **5 drafts wait in your inbox per day** - post or delete them in the app to send more.
- Auto-made videos can go on the calendar for TikTok too (Settings → 🌙 Auto-make → calendar).
- **🔌 Disconnect** (Settings → 🎵 TikTok) asks TikTok to take the studio's access back and forgets the login - then
  🔑 Connect TikTok again (e.g. to record the connect step for App Review).

## Fewer things on screen, real furniture to sit and lie on

- A video brings on **at most 3 things** (balloons, drinks, smokes, magnifiers, signs, labelled papers and
  actors don't count). The same thing twice ("snowflake", "snowflake melts") is one thing, and names that say nothing
  ("tiny", "five tools", "counter reads 6", "grimy pub") are never brought on. A "bed with a speaker" is matched as
  a bed, not a speaker.
- **Sitting and lying** happen on the set's own furniture: she sits ON a chair / sofa / bench and lies ON a bed or
  sofa (along it, filmed from the side). A set without any keeps her standing - unless the line says the floor
  ("lying on the grass", "on the rug"). Pet beds and cat trees don't count. "Tired" / "the rest of the day" no longer
  make her sit. A couch date in a set with no sofa moves to the Living Room.

- Things shown beside her **stay at least two lines** and never pop in and out on the same shot; one that would
  leave and come back a moment later just stays. Rooms and places ("school hallway") and walls / ceilings are never
  shown as props.
- Things in her hand are **hand-sized: at most 30 cm** on their biggest side (signs and papers 42 cm, so they can be
  read). Balloons stay full size.
- A **hug** (or any action) that runs over several quick shots of one line plays once, not again on every cut, and
  the AI plan no longer adds a hug to a line that doesn't talk about one.
- **Guests walk round** her and the co-stars instead of through them, and never land on top of a co-star.
- **Co-stars walk in** when the script says `[+rosie enter]`: not in the picture before, then in from the side, before
  their own line. Who already spoke is there from the start. A saved video gets it when its script is directed again.
  No walk in walk-and-talk and POV videos, and where a couch has no free way to it.

## 🔁 After a restart or reboot

The studio remembers the jobs that are waiting or running. If it's restarted (a reboot, a crash, the app's Restart)
while some were open, the web app asks next time you open it: **▶ Resume ticked** / Later / Dismiss all. Renders,
previews and set jobs come ticked; posting (Instagram, Facebook, YouTube, TikTok, Postiz) and batches come unticked
(a post may already be up, and a batch queues its own renders) - check those first. A render that carries on **keeps
the frames it already made** and renders only the rest. Nothing starts again without you saying so.

### 🧠 Learning from the numbers
📊 Stats → **🧠 What works on your account** scores each video with numbers by how its views rank among yours
(70 %) and its likes / comments / shares / saves per view (30 %), and shows how each kind of video, hook style,
length, brain rot, comment keyword and guest does compared to your average ("+35 %"). A trait with only a few
videos stays near 0 % until there's more to go on. Once 6 videos have numbers (Settings → 🌙 Auto-make → 🧠 Learning
from your numbers), the videos made without you - idle auto-make, the weekly plan, random videos - pick the kinds and
hook styles that do better more often; 30 % of picks still try anything, so new kinds keep getting a chance. Your
own videos are never changed.

## Command line

```powershell
python pipeline/run_episode.py episodes/<id>.json
```
Output: `output/<episode>.mp4` plus `output/<episode>_shots.png` (one frame per shot). Work files (frames, audio,
`scene.blend` you can open in Blender) go to `build/<episode>/`. Options: `--fresh-voice` (regenerate voice lines
instead of using the cache), `--no-tts` (no voice), `--no-render` (re-encode existing frames).

```powershell
python pipeline/make_set.py --idea "haunted bakery" --where inside --light night
```
```powershell
python pipeline/music_gen.py --style "lofi chill" --seconds 60
```
```powershell
python pipeline/sfx.py
```
(`sfx.py` re-synthesises the built-in sounds.) Settings live in `config/settings.json` and characters in
`assets/characters/<id>.json`; the command line uses the same files as the web app.

## Episode format

(Comments are for explanation only; real episode files can't contain them.)

```jsonc
{
  "title": "WHAT IF ...?",            // shown at the top during the first shot
  "set": "cafe",                       // any set id from the Sets page
  "start": "door",                     // mark where the character starts
  "character": "catgirl",              // optional, default = the active character
  "co_stars": ["ethan"],               // optional, other main characters
  "voice": { "exaggeration": 0.6 },    // optional, on top of the character's voice
  "music": "assets/music/song.mp3",    // optional, "" = none
  "shots": [
    { "camera": "wide", "move": "orbit",
      "action": "walk_to", "to": "counter",
      "expression": "happy",
      "line": "Spoken + captioned text",
      "speaker": "ethan",              // optional, who says it
      "duration": 3 }                  // optional; shots stretch to fit the line
  ]
}
```

`idle` is a small dance from foot to foot (on her happy lines a playful sway); smaller in close-ups and calm kinds. She and her
guests just stand on sad, scared or angry lines, in selfie and eye close-up shots and in serious videos.
A shot can run several actions in a row: `"actions": [{ "anim": "jump", "duration": 1 }, { "anim": "dance" }]`.
Also: `"light": "night"` (day / sunset / night / dawn - the lighting changes from that shot on), `"both": true`
(everyone in the frame), `"listen": "wave"` (what the other main characters do), `"particles"`,
`"cutaway"`, `"set"`.

| Field | Options |
|---|---|
| `action` / `anim` | idle, turn, walk_to, run_to, sneak_to, jump, wave, surprised, sad, angry, think, laugh, dance, spin, celebrate, nod, shake_head, point, stretch, sit, look_around, scared, blow_kiss, clap, bow, sneeze, facepalm, shiver, float_up, land |
| action params | `to` (mark or `[x, y]`, for *_to), `face` (camera, left, right, away, or a mark), `times`/`height` (jump), `turns` (spin) |
| `expression` | neutral, happy, surprised, angry, sad, smug, scared |
| `camera` | wide, medium, closeup, side, low, high, dramatic, back, macro (eyes), tiny (small figure in a big scene), silhouette (+ `zoom`, e.g. 1.3 = further away) |
| `move` | static, push_in, pull_out, orbit, follow, shake |
| marks: Cafe | door, center, counter, table, front, machine |
| marks: Park | left, right, center, front, tree, bench, pond, far |

Generated sets list their own marks on the Sets page ("Starts at" / "To").

## Voice

The character's voice is in `assets/characters/<id>.json` (catgirl: the local engine cloning
`assets/voices/catgirl.wav`). An episode's `"voice"` overrides it, and a shot can override that with its own
`"voice"`. Other main characters and actors use their own voices.

| Engine | Example | Notes |
|---|---|---|
| `local` | `{ "engine": "local", "ref": "assets/voices/catgirl.wav", "shift": 1.12 }` | Free, offline (Chatterbox on the GPU). `ref` = 10–30 s clean wav of a voice you have rights to. Optional `exaggeration` (0.25–1, emotion), `cfg_weight`, `temperature`, `seed`. Emotional shots get more exaggeration automatically. Each line is checked with Whisper |
| `edge` | `{ "engine": "edge", "name": "en-US-AnaNeural", "rate": "+8%", "pitch": "+15Hz" }` | Free Microsoft neural voices, needs internet and `pip install edge-tts`. List voices: `python -m edge_tts --list-voices` |
| `elevenlabs` | `{ "engine": "elevenlabs", "voice_id": "...", "model": "eleven_multilingual_v2" }` | Paid. Set the `ELEVENLABS_API_KEY` environment variable. Never tested (no key) |
| `kokoro` | `{ "engine": "kokoro", "name": "af_heart", "speed": 1.0 }` | Free, offline, light: Kokoro-82M on the processor (no graphics card), 28 English voices, no cloning. Install it from any voice picker (⬇ Install Kokoro, ~1 GB) or `python pipeline/kokoro_setup.py`; until then it falls back to the Edge voice |
| `windows` | `{ "engine": "windows", "shift": 1.25 }` | Offline fallback, robotic |

Any engine also takes `"shift": 1.2` (pitch up without changing speed). Lines are cached in `build/tts_cache`, so
re-rendering after an animation tweak doesn't regenerate voices. Voices are levelled to -14 LUFS. The local engine
runs in its own Python 3.11 environment (`tools/voice-venv`: chatterbox-tts, CUDA PyTorch 2.6, faster-whisper).

## Look

Rendered at 216×384, 30 fps, then post-processed: limited colour depth, chunky nearest-neighbour upscale, soft blur,
red/blue fringing, lifted blacks and muted colour, faint scanlines, grain and a vignette. Captions are drawn at the
low resolution (so they're pixelated with the picture), a short white phrase at a time, each shown when she
actually says it (the voice engines report when every word is spoken); the title is two lines at the top, white then
yellow. Optional: a quick dark flash where a new line starts (Settings -> "Dark flash between lines", off by default -
it read as a glitch). **Soft light** (Settings -> Look, on by default): the sun shades her and the room and casts
soft shadows, like a lit low-poly scene; off = the old flat look with round blob shadows (also the **Classic** look).
Settings -> Look shows an example picture of every look; tick **🎲 Random** on the ones you like and each new video
gets one of them by chance (none ticked = your own look every time).
After changing a preset, `python pipeline/look_previews.py` redraws the pictures.

Two camera options (Settings -> Look, both off unless you switch them on; an episode's look can set them too):
**Background blur** (`"dof": true`) - the camera focuses on her and the background goes soft, most in close-ups and
hardly at all in wide shots. **Gliding camera** (`"glide": true`) - shots where the camera would stand still slowly
slide sideways instead (a script or shot can also ask for the move `glide`). Both change the rendered picture, so a
video re-renders when you switch them.

Ready places have their own light setup: a soft fill light from the other side, a rim light behind her that makes
her stand out from the background, and soft shadows under the furniture. Their floors and walls have small
textures drawn in code (wood planks, tiles with grout, brick, stone, grass, sand...) - soft and blurry like N64
textures, in the place's own colours. Sofas, beds, cushions and rugs get a woven fabric texture.
Each video sees a ready place in one of four versions (as built, mirrored with other furniture colours, other wall
colours, or both - Settings → Sets → "Vary the ready places"); a re-render keeps its version. Places whose colours
are the point (the pink suburb, the poolrooms, the stairwells...) are only mirrored, never recoloured. Made sets and game maps
get the same lights (and, for made sets, the shadows and textures) - Settings → "Ready-place finish for made sets".
The gliding camera slides less, or not at all, when a prop would come into the way, and cameras keep clear of tall
things right in front of the lens.

Presets: N64 Haze (default), Clean Retro, VHS Tape, PS1 Crunch, Dreamy Pastel, Spooky Night, Toy Box (crisp big pixels, full colour, none of the haze),
HD Anime (rendered at 540×960 with smooth edges and a soft glow - slower to render; her model's textures are still
small, so close-ups stay a little soft) - globally
(Settings) or per episode. Every value can be changed in Settings, and an episode can override any of them:

```jsonc
"look": { "blur": 1.0, "fringe": 2, "saturation": 0.9, "grain": 0, "scanlines": false, "vignette": false }
```

## Character (VRoid)

Easiest: Characters page → import a `.vrm`. By hand:

1. Export from VRoid Studio as VRM, e.g. `assets/characters/catgirl-v3.vrm`.
2. Convert it (needs Blender's VRM add-on):

   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python pipeline/prepare_character.py -- assets/characters/catgirl-v3.vrm --out assets/characters/catgirl.blend
   ```

   This makes `catgirl.blend` (fewer polygons, 128 px textures, fog-ready materials) and `catgirl.report.json`.
   `catgirl.blend` is always the active model; `catgirl-v1.blend` is the first version, kept as a backup.
3. Episodes use the character's `.blend` automatically, or the placeholder body if it's missing
   (`"character": { "model": "placeholder" }` forces it).

`assets/characters/catgirl.json` also holds `tail` (procedural tail on/off - off for the catgirl), `tail_color`,
`tail_tip` and `camera_scale` (camera distance for the character's size).

## Optional AI tools
- **Ollama** (http://127.0.0.1:11434) writes titles, scripts, set designs, props, sounds, cast and scene plans,
  translations and Postiz captions. Pick the model in Settings → 🧠 AI models. A vision model reads pictures for "scene
  from a picture".
- **ComfyUI** (ComfyUI Desktop uses http://127.0.0.1:8666; 8188 and other common ports are tried too) draws set
  textures and prop pictures with Z-Image Turbo, and composes music with ACE-Step 1.5.
- **Cloud AI (OpenRouter)**, optional and paid per use: one key from openrouter.ai gives Gemini, Claude, GPT and
  hundreds of other models (no separate Google key). Settings → 🧠 AI models → *Which AI to use* has two switches,
  🖥 **Local AI** (Ollama on this PC and the big model server) and ☁️ **Cloud AI**, and a summary of which one does
  each job. In *Cloud AI (OpenRouter)*: paste the key, then tick what the cloud does - **writing** (scripts, titles,
  ideas, sets, cast, translations, captions), **picture checks** (props, sets, covers, the check after each render)
  and **3D design** - each with its own model (search box; price per million tokens, 🆓 free, 👁 sees pictures).
  With both switches on, local AI takes over whenever the cloud fails (no credit, a rate limit, offline) and the
  cloud is left alone for 5 minutes. With only one on, only that one is used. What the cloud works on (script text,
  check pictures) is sent to OpenRouter and the model's company. Drawings (ComfyUI) and voices always stay on this
  PC. The status dot shows the key's state and the credit used. **Most to spend a day** (default $2, 0 = no limit)
  caps the cloud: once today's calls have cost that much, local AI does the work until midnight - idle auto-make
  included. Settings shows today's spending; you can also set a limit on the key itself at openrouter.ai.
- **Real 3D models made on this PC** (Settings → 🏠 Sets, props & her room → *🧊 Make real 3D models on this PC*): when a video needs a
  thing that isn't in your imported packs or the prop library, the studio draws it with ComfyUI and turns the drawing
  into a low-poly 3D model with **TRELLIS 2** (in ComfyUI, on your graphics card - a few minutes each). It's saved in
  Assets → Imported → **Made 3D** and reused in every later video. Needs the TRELLIS 2 files in ComfyUI's models
  folder (trellis_2_int8_convrot, dino_v3_L_naf_fp32, trellis_2_shape_vae_bf16, trellis_2_texture_vae_bf16,
  birefnet - ComfyUI's "Pixal3D & TRELLIS.2: Image to Model" template lists them). Without them, or switched off, the
  AI builds things from simple shapes as before. *3D model detail* sets how many faces (fewer = blockier).
  Each model is made blocky and crisp (about 500 flat faces), and the picture model looks at it first: one nobody would
  recognise is drawn once more, then left out. A bird, bat, butterfly or dragon that flies in a video gets its own
  flying version with beating wings, and a fish's tail sways.
  Props made earlier from simple shapes can be remade too: Assets → Props → 🧊 on a card, or **🧊 Make all real 3D**
  at the top. Every set and video using that prop gets the real model on its next render; *↩ Use the shapes again*
  (in the prop's dialog) switches one back.
Everything still works without them (except videos in other languages and ComfyUI "Required" mode), just with
simpler results.

## Video language
Write everything in English - title, script, directions. Pick the **video language** (Create → Look, the video
editor's 🔤 Text panel, or Settings → 📼 Video file & branding for every video): English or Lietuvių (Lithuanian). The finished
video is then fully in that language: the spoken lines, captions, title and end card are translated by Ollama when
it renders, and spoken by a voice of that language.
- **🌐 Check translation** (next to the language picker) shows every translated line next to its English. Fix
  anything - the local AI model's Lithuanian is good but not perfect - and save; the video uses exactly your words.
  Translations are also remembered, so rendering again says the same thing.
- Your cloned voice only speaks English, so other languages use a Microsoft voice of that language (Lithuanian: Ona,
  female, or Leonas, male, picked to match each character's English voice; a character's profile can say
  `"gender": "male"`). Your voice's pitch shift is kept.
- Sound effects still follow the English words. The watermark is not translated.
- More languages can be added later (one line each in `pipeline/catalog.py`: the language and its two voices).

## Logs
Every request (with IP and browser) goes to the terminal and to `logs/server-YYYY-MM-DD.log`; each job's output is
in `logs/jobs/`. What the 🔎 Logs page shows is kept for 30 days and cleaned up when the studio starts.

## Not tested yet
To try the newer features in one go, run this in the studio folder while the studio is running - it queues one short
test video per feature (`zz_test_<name>` on the Videos page, `_2`, `_3`... when there is one already: yours is never
overwritten; `list` shows what each one should show):
```powershell
python pipeline/feature_tests.py
```
- Resuming after a real reboot (checked in dev by stopping a render by hand).
- Her room's souvenirs in a real video, the weekly plan running by itself (and its Postiz drafts), and getting numbers from
  Instagram (📊 Stats) haven't been run for real yet.
- The ElevenLabs voice, MDL converters with real game files, and the app on a real phone (only checked at phone
  size in a browser).
- Facts and sources with the big server or the cloud and a long source.
- Starter sets and the regenerate popup from the browser; Postiz drafts of earlier versions; the 3D viewer beyond
  one scene.
- Walking round furniture in a generated set and the job lanes under heavy load haven't been seen in a render yet.
- Tested in renders: the language option (Lithuanian), people saying `Name: …` lines, co-stars, per-shot lighting,
  long encodes, holding things, reaction sounds, wink/blush/eye-roll, story weather, A/B covers, animated
  imported actors, a VRoid actor, and the check after every render.

## Uploads
Files with any name can be uploaded (accents and non-Latin letters included) - music, sounds, voices, VRM models,
pictures, model packs and clips.

## 🛟 Nothing lost, nothing posted twice

- **Leaving with unsaved changes** (the editor, a new video's script, Settings) asks first, also with the back button.
  **Ctrl+S** saves in the editor.
- **The same video open on the phone and the PC:** saving the older copy asks: Cancel / Open the other one / Keep mine
  ("Keep mine" puts the other version in `episodes/.trash`).
- **Settings** save only what you changed on that page, so an old tab can't undo a change made elsewhere.
- **"Maybe posted":** when Instagram, Facebook, YouTube or TikTok doesn't answer clearly, the post is marked maybe posted.
  Post everywhere and the calendar never post it again by themselves. Look on the platform; if it isn't there, press
  ▶ Post now (calendar) or ✏️ Caption & options in the 📤 Post popup. Pressing Post everywhere twice is refused while
  the first is still getting ready.
- **Auto-reply** saves each reply before sending it, so a comment never gets a second public reply. "Forget" leaves a mark
  without the name for 90 days so the comment isn't answered again. Server logs older than 90 days are deleted.
- **A damaged list file** (calendar, posting records, replies) is kept as a dated copy and the page says so.
- **A broken voice take** (the internet dropped mid-line) is made again at the next render.
