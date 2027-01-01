# Low Poly Studio (ai-low-poly)

Turn a short "What if…?" idea into a finished vertical Instagram Reel (1080×1920) in an N64 / VHS low-poly style,
starring your own VRoid character. You write the script, or let the AI write it. The studio does the rest: directing,
voice, 3D animation, cameras, look, captions and sound.

This page is the user's guide. The **[wiki](../../wiki)** has the full lists: [every bracket word](../../wiki/Script-Brackets),
[every settings tab](../../wiki/Settings), [the 21 kinds of video](../../wiki/Kinds-of-Video-and-the-Method),
[fixing problems](../../wiki/Troubleshooting) and [how it works inside](../../wiki/How-It-Works).

**From idea to video**

1. **Idea**: type one on the **Create** page or pick a fresh one there, then press **She talks**.
2. **Script**: write it yourself, or press ✨ Write the script.
3. **Make the shots**: the lines become shots with cameras, actions, faces and places. `[closeup, angry, boom]` in front of a
   line decides it yourself.
4. **Render**: voices, 3D pictures, captions, sound, a cover and an automatic check.
5. **Post**: to Instagram, Facebook and YouTube, or as a draft to TikTok and Postiz.

🌙 **Auto-make** can do steps 1-4 by itself.

**On this page:** [Install](#installing-on-a-new-pc-windows-1011) · [Start and update](#starting-it) ·
[Create](#create) · [Ideas](#ideas) · [Auto-make](#auto-make) · [Sets](#sets) · [Assets](#assets) · [Gameplay](#gameplay) · [Videos](#videos) ·
[Characters](#characters) · [Settings](#settings) · [Writing scripts](#writing-scripts) · [Kinds of video](#kinds-of-video) ·
[Words in brackets](#words-in-brackets) · [Look, captions, sound](#look) · [Posting](#posting) · [AI tools](#optional-ai-tools) ·
[Command line](#command-line) · [Licence](#licence)

## Installing on a new PC (Windows 10/11)

1. **Python 3.12 or newer** (python.org; tick "Add to PATH"), then the one package the app needs:
   ```powershell
   python -m pip install edge-tts
   ```
2. **ffmpeg** (a full build with libass):
   ```powershell
   winget install Gyan.FFmpeg
   ```
3. **Blender 5.3** at `C:\Program Files\Blender Foundation\Blender 5.3\` (or set the `BLENDER` environment variable to
   your `blender.exe`), and its VRM add-on:
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --online-mode -c extension install -s -e vrm
   ```
4. **Optional: your own cloned voice** (Chatterbox, needs an NVIDIA card and Python 3.11):
   ```powershell
   py -3.11 -m venv tools\voice-venv
   ```
   ```powershell
   tools\voice-venv\Scripts\python -m pip install chatterbox-tts==0.1.7 faster-whisper==1.2.1 pillow
   ```
   ```powershell
   tools\voice-venv\Scripts\python -m pip install --force-reinstall torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124
   ```
   The last one replaces the PyTorch that only uses the processor. "Scene from a picture" and drawn props need this
   environment too. Without it the app uses the free Microsoft voices.
5. **Optional: AI helpers**: [Ollama](https://ollama.com) and ComfyUI, see [Optional AI tools](#optional-ai-tools).
   Without them everything still works, except other languages and ComfyUI's "Required" mode.
6. Start the app. Then **Characters → + New character** and import your VRoid `.vrm`. Until then a simple placeholder body plays the part.

## Starting it

Double-click `start-studio.bat`, or:

```powershell
python web/server.py --lan
```

Open http://127.0.0.1:8765 on this PC. `--lan` also opens it to phones and tablets on the same Wi-Fi: the window prints the
address (like `http://192.168.1.20:8765`). Without `--lan` only this PC can open it.

**On your phone:** open that address, then Share → *Add to Home Screen* (Android: ⋮ → *Install app*). Set a PIN in Settings → This PC →
📱 Phone & PIN so nobody else on the network can use it. This PC never needs the PIN. After 10 wrong PINs a device waits 10
minutes. If the phone can't connect: Windows Security → Firewall → *Allow an app through firewall* → Python.

**Updating:** Settings → This PC → 🛠 Maintenance → **⬇ Update and restart**. By hand: close the studio, run `git pull` in its folder and
start it again. Your characters, voices, sets, videos and settings are never touched. Don't change code files in that folder, and
never run `git clean` there: that WOULD delete your personal files.

**Jobs:** the bar at the top right shows what is being made. Click it: **Making now**, **Next** and **Finished**, with what didn't work and why. **Details** has the live log.
- Videos render one at a time, scenes build one at a time (also while a video renders), everything else has its own lane.
- **⏸ Pause / ▶ Go on** freezes a job and goes on from the same spot. **⏹ Stop** ends it. **Try again** starts it again; a post asks first, and one that may be there already says **Look on Instagram first**.
- Waiting jobs, under **More**: make it the next one, earlier, later, take it out.
- **After a restart or reboot** the app asks which open jobs should go on. A video keeps the frames it already made. Posts and batches come unticked, and a post that was going out has to be looked at first.

**The dot beside the menu:** yellow or red = something a video or a post needs doesn't work (only what you switched on). Click it to see what, with a button to the right setting.

## The pages

The menu has three dropdowns: **Library** (Characters, Sets, Assets), **Info** (Stats, Logs) and **Other** (GIF, TikTok drafts).

### Create

Every video starts here. Type an idea or tap one of the **Fresh ideas** (tap again to let it go), then pick what to make of it. You can also start without one.
- **Skit**: two characters, a joke story. See [Skits](#skits).
- **She talks**: she tells it, you can edit everything.
- **Gameplay**: drop in a recording. See [Gameplay](#gameplay). Your idea isn't used here, and not in Empty, but it waits for you on the start page.
- **Empty**: the editor with one empty shot, to build it shot by shot. Nothing is saved until you press Save.

Below the cards: **Go on with** your last video, and **📂 Open** for all the others. A set you pick on its page goes straight to She talks.
**Show others** shows five more ideas, **All ideas** opens the [Ideas](#ideas) page. The start page only shows ideas that are there already. When there are none, **Get ideas** fetches some.

**She talks** first shows only the title and the script. Write it, press **🎬 Make the shots**, and the page becomes the video editor.
- **Options** (closed until you change something in it): who stars, co-stars, regulars, length, places, vibe, brain rot, the kind of video.
- **More**: language, caption style, comment keyword.
- A set you picked shows as **Place**. It stays when you write and direct again, until you press its ✕ or close the video.

**The editor** has at the top: the title (🎲 Surprise me = a random fresh idea, ✨ Titles = suggestions), **＋ New** (back to the four choices),
**📂 Open**, **💾 Save** (Ctrl+S) and **🎬 Render**. Below it:
- **left** the tools: ✍ **Script**, ➕ **Add** (Cast, Places, Sound, Text) and 🎨 **Look** (Look, Watermark). Press one to open it, again to close it,
- **middle** the video, **right** the shot you tapped, **below** the toolbar and the timeline.

On a smaller screen the tool and the shot take turns beside the video. On a phone the tools are a row under the timeline, and a tapped shot opens in a popup.
At most about half of the titles the studio makes are questions, the others are statements like "I never knew why cats purr". A title you typed or picked never changes.

**✍ Script** has the script first, then **Change it**, and everything for a new one folded away under **Write a new one**.
- **Options → Force a kind of video** picks one of the 21 old kinds. Left alone, **the method** decides the style from the script.
- Who stars, **Also in it** (co-stars, they talk too), **⭐ Regulars**, length (about 20 seconds to a minute), places (one place, a little journey, or
  let the AI decide), vibe, a note, and **🧠 Brain rot mode** (very fast, one word at a time, with your own word bank).
- **What is this based on?**: a link or text for the facts, see [Facts and sources](#facts-and-sources).
- **✨ Write the script**, or type it yourself.
- **What's wrong with it?** + **🪄 Make it better** rewrites the script and makes the shots again. Without a note the AI looks for
  what doesn't follow. A direction you wrote is put back when the AI drops it.
- **🎬 Make the shots** turns the script into shots with cameras, actions and faces. **🔎 Check facts** compares the claims with your source and Wikipedia.

**The other tools:** **Cast** (who plays whom), **Places** (where each part plays, ✨ Make a new place), **Sound**, **Text** (captions,
language, on-screen extras, a shot in her room, comment keyword), **Look**, **Watermark** (and the end card).
Cast lists the main character and the co-stars too, with **what they wear**: press **Change** for another outfit from the [Closet](#characters) in this video only (that means a full render). "Fits this video" is there when an
outfit clearly fits the story, and after **Make the shots** the studio may suggest one. It never changes clothes by itself. Look, Watermark and Text have the same options as Settings. What you change there is only for this video: it gets a coloured line, and **↩ Back to**
returns that one to your usual setting.

**The timeline** has tracks for shots, voice, text, cast and sound.
- Tap a shot to change its words, who says them, place, camera, action, face and [picture](#pictures-on-cue). The rest is under **More** (length, sound, light, camera move, something shown
  instead of her, who comes on, 🧊 Open in Blender): it names what is set, and opens by itself for what is rarely set. A method video also has **🧭 The method** there.
  Everything has an everyday name; hold the mouse on one to see the word for the script's [brackets]. **🔎** beside Action searches all actions and shows both.
- Drag a shot to move it, drag its right edge to make it longer. **➕ Shot**, **↩ Undo** (Ctrl+Z). Space plays.
- For the shot you tapped: **✂ Split** cuts it at the playhead, or in the middle when that is elsewhere (one voice take stays one take; the S key cuts
  the shot under the playhead), **🔗 Merge** joins it with the next, **🗑 Delete**.
- Dashed shots have estimated timing: they changed since the render.
- **👀 Preview**: **Storyboard** (stills, no voice) and **Rough preview** (a small moving video) show it without a full render, **Choose pictures** adds [pictures](#pictures-on-cue).
- **🧊 3D** opens the picked shot in 3D, in the place of the video: everybody and everything stands where it stands in the video.
  - **▶** (or Space) plays it, the arrow keys go picture by picture, the small pictures jump. **👀 Look around** lets you walk round in it (drag; scroll or pinch
    to come nearer; two fingers or the right mouse button to slide; a tap picks somebody or something), **🎥 Through the camera** goes back. **✕** or Escape closes it.
  - **Move somebody or something**: drag the name, or the figure itself, over the floor. Tap one to pick it: **↻** beside the name turns it (drag sideways), **↕** lifts it (**Put down**
    sets it back on the floor), and the arrow keys move it in small steps. Nobody ends up inside furniture, a wall or somebody else. What stands on a table goes along with the table,
    and whoever sits on a sofa with the sofa. What somebody holds follows their hand.
  - **The change counts for**: *The whole shot* (the usual), *This moment* (a blink), *Softly around it*, or *From here to the end*. The line under the small pictures shows where it counts.
    Further than 30 cm in the middle of a shot, a person walks there.
  - **The camera**: tap **👀 Look around** and go where it should stand; the bright middle is what the video shows. Tap **Starts here**, look around for the end and tap **Ends here**
    (or leave it out: the camera stands still). **Play** shows its way. **Nearer** and **Further** change the whole way, **Follow** goes along with somebody who walks, and
    **The studio's own** takes your camera off again, like picking another camera for the clip. It stays 35 cm off the walls and never looks up a skirt, at any moment of the shot; when something holds it, the page says what.
  - The first piece of **furniture** you move asks: only this shot, or the whole video? You can change that later in the same list.
  - **Undo** takes back one change, **Back to the studio's own** everything about the one you picked, **This shot as the studio made it** the whole shot. **In the next shot too** moves them there as well.
    Your changes are saved with the video (**Save**), and you see them in the video after the next **Render**. Making the shots again from the script asks first, because it removes them.
  - The first time takes 10 to 40 seconds (Blender builds the shot, nothing is rendered), after that it opens at once. Closing it stops the building.
  - Light and colours are simpler than in the video. For a shot that was never rendered, or changed since, the timing is a guess and what isn't made yet has a stand-in; **Good to know** says so.
  - **Changed since** means the shot or the video was changed: **Open again** shows it as it is now. A shot that can't be shown exactly isn't shown.
- **🧊 Open in Blender** opens the picked shot in the Blender that is open on this PC (with the Blender MCP add-on).
- The page says what a render costs: **quick** (only text, sound or the look changed) or **full** (every frame again).

**Leaving with unsaved changes** asks first. If the same video was changed on another device, saving asks: Cancel / Open the other
one / Keep mine (the other version goes to `episodes/.trash`).

#### Pictures on cue

A picture, a number, bars or a few words appear exactly on the word she says. In a place with a board or a screen (classroom,
office, cinema, Theatre Stage...) they go on it and she points. Anywhere else they float beside her, never over a face.
- **👀 Preview → 🖼 Choose pictures** lets the AI pick, at most 8 a video. Method videos choose their own.
- In a clip: **➕ Add a picture**, **✏ Change** (one thing cut out, a whole picture, words, a number, bars, a red X over it),
  **⬆ Upload my own** (PNG or JPG, up to 20 MB), **🎨 Draw it now**, **🗑 Remove**. One sentence, one picture.
- **Appears on the word** sets when, **Where** sets the side, or the board. If that part is filmed from the side, from below or very close,
  or she walks or sits, it floats.
- In the first sentence it waits until the title is gone. It isn't shown under a phone screen, and a header, meter or counter in its way is hidden.
- ComfyUI draws them (now, or at the render: about 5-8 new ones a render) and the picture model looks at each one first. A bad one is
  drawn once more. If it is still bad, or ComfyUI is off, the word itself is shown. Without any AI, Choose pictures only finds numbers, bars and strong words.
- In another language its words are translated too. One without a translation is left out.
- A picture stays with its word when you split, merge or move shots. Changing one is a **full** re-render.

### Ideas

Open it with **All ideas** on the [Create](#create) page. Tap an idea to unfold it, then **Use this idea** (or one of its titles) takes it to the start page, where you choose Skit or She talks.

What's trending, turned into video ideas by your AI, plus your own ideas.
- **Sources:** Google Trends and News (US, UK, Lithuania), Wikipedia, NASA, holidays, Bluesky, Hacker News, YouTube (needs a free
  API key) and Reddit. Reddit is read through your own Redlib, or the free Arctic Shift archive. Adult posts are included. Switch
  sources and edit the subreddits in Settings → Making videos → 💡 Ideas & fact check.
- The list refreshes every 12 hours, or press **🔄 Get new ones**. **Get ideas from one place only** is folded below the list.
- Ideas about brands, films, games or real people are left out.
- **Per idea:** ✨ Suggest titles, Star, Hide (with Undo). New, Starred, Used, Yours and Hidden are lists of their own; two menus pick the source and the country.
- **Add your own, or let the AI make some up** (folded): **➕ Add**, **✨ Make up ideas** (8, about what you write or anything), and **✨ Make video ideas**, which
  turns a statement ("Mr. Fusion is possible in real life") into 5 whole ideas and says what is true about it.
- **Pick several** (up to 10) → **🎬 Make the videos**: each idea becomes its own video. One that fails doesn't stop the others.
- **More → 🗑 Clear all** empties the list (**Undo** brings it back, and a copy is kept).

### Gaming mode

Settings → This PC → **🎮 Gaming mode** gives your games the whole PC. It turns on by itself when a game starts, and off a minute after you close it.
- Everything being made freezes where it is and carries on later. Waiting jobs don't start.
- Ollama and ComfyUI on this PC give back the graphics card's memory. Posts from the calendar still go out.
- The switch works by hand too. A program taken for a game by mistake goes into *These are not games*.

### Auto-make

Settings → Making videos → **🌙 Auto-make** makes videos by itself while the PC has nothing else to do. It is a plain on / off switch. It waits
while less than 15 GB of disk is free or no AI can write, and goes on by itself.
- **Skits, in %** sets how many of the videos are [skits](#skits), half of them at first. The others are She talks videos. The second character, texting and
  how it ends take turns; a kiss only for two who may (Characters page). After two skits in a row that fail it makes only She talks videos. Skits never go on the calendar.
  They dress for the story (a rain coat when it rains), else the outfits with the word "everyday" take turns: only ones tried on that character in the Closet.
  Your own skits keep the usual clothes. Moving the slider also changes what is planned already.
- For every She talks video it writes three scripts and renders only the best. A script that doesn't hold together is skipped; its idea
  moves to Ideas → Hidden (a starred one stays).
- It plans three videos ahead and makes one at a time. Between the skits the new She talks style (the method) and the old kinds take turns.
- For an old kind it takes the one made least lately, then an unused idea that fits it (Reddit and starred ideas first). Your own ideas
  keep their kind and get the next turn of the old kinds. An idea you hide or delete drops out of the plan, and another takes its place. Serious topics never get a funny kind. Titles naming a brand, a game or a person in the news are skipped.
- A **regular** joins only when their role fits the topic. Another main character joins in the % you set: Duo vibe and
  Couch date need that above 0.
- About every second video uses Big sentence text.
- Facts are checked before rendering, and wrong lines are rewritten or left out.
- **📅 Put finished videos on the post calendar**: at the next free time slot, for the platforms you tick. With "Not when the check
  found a problem", those wait for you.

**📅 Weekly plan** (its button is under More on the Ideas page, its settings in 🌙 Auto-make): every week on the day and hour you pick, a few videos from fresh ideas,
each left as a Postiz draft. The PC and the studio must be on. **▶ Run it now** starts it at once.

**🧠 Learning:** once 6 videos have numbers, videos made without you lean towards the kinds, hook styles, lengths and guests that did better on
your account. 30 % of the picks still try anything. The planned length
(🌙 Auto-make → Weekly plan → Length) gives way only when your numbers clearly show it does worse or another does better. The writer may also see up to
two of your own best scripts as examples, once four of that kind fit. Your own videos are never changed. Stats → **What works best** shows it.

### Sets

Four tabs of places, each with a picture. **Use** starts a video there, everything else is under **More**.
- **Ready places**: 116 places built by hand, plus the Cafe and the Park: homes, shops, work and town, fun, fantasy and history,
  outdoors, suburbs and ten dreamcore places. Rooms are furnished on all four walls. A ready place or game map that fits is always
  used before a new set is made. Each video sees one of four versions (mirrored, other colours).
- **Made**, **Game maps** and **Patterns**: see below.

**More** on a card: name, light and sound, **Move the things in it** (move, turn, resize, swap, add and remove; closing with unsaved moves asks first),
**Look around in 3D** (needs internet), **New picture**, and Delete. Changing a ready place saves your own copy. A ready place is only hidden, and **More → Show hidden
places** at the top brings it back. Other sets go to the trash.

**Make a set** asks one thing first: from an idea, a picture, a game map, or a moving pattern.
- **From an idea** ("haunted bakery"), or empty for a surprise; **From a picture** builds a place like it. Three starter sets are under More.
- *How it's built* (under More): 🏛 **Hand-built base** (default: one of 12 rooms built by hand, the AI picks colours and things), 🎨 **Palette**,
  ⚖️ **Judged** (checked against the Cafe and Park) or 🎲 **Classic** (the free AI layout).
- You can also set the theme, inside / outside, time of day, textures and a name. **More → Build it again** changes a made set
  (also its room size, ground and seed); the old one goes to the trash.
- The picture model checks a new set, and the AI tries once more when it doesn't look like the place. Wall pictures are checked
  too. Switch the checks off in Settings → Making videos → 🏠 Sets & props to save time.
- **More → Places your videos wanted** lists what videos asked for that you don't have.
- **More → Move all made sets to the trash** cleans up. Videos made in them can't be rendered again until the files are moved back.

**A set from a game map**: pick a .bsp file (Garry's Mod / Source, version 19-21). Click a floor to put her spot and drag its arrow to
turn the camera. The cone turns red when a wall is too close. **📐 Fit** sizes the set to the room, **🎥 Camera's view** looks through
the camera, **➕ Another spot** adds more sets from the same map. Every surface gets one flat colour: the map's textures are never
copied. **Only use maps you made yourself, or whose licence allows reuse.**

**Patterns**: a dreamy void with a moving op-art floor and sky (swirls, rings, stripes, checkers, zebra), or a tunnel. Words like
"trippy" or "psychedelic" in an idea make one too.

#### Her room

A pink bed, her desk, a cat tree and a souvenir shelf. A script that says "my room" or "at home" goes there.
- After every video she keeps one thing from it, with a card naming the video (10 at most). **Sets → More → Her room and its souvenirs** lists them.
- The room dresses up for the time of year.
- **🐱 Her cat** lives there, and only there. Say its name for a shot of it; "hold" or "cuddle" + its name puts it in her arms; "pet" makes
  it bounce and meow. Change its name, coat, colours and size in Characters → **Her room and cat**.
- **Start or end every video in her room**: a short silent shot, for all videos (Characters → Her room and cat) or one (➕ Add → Text).

### Assets

Long lists come a page at a time; the search looks through all of it. Tap a card for everything about it.
- **Stock props**: 1,112 low-poly things built in code, from a kettle to a shy ghost and a goose in a top hat. Many have variants ("a sunset painting"). A colour word recolours one ("a blue
  mug") and tiny / small / giant change its size.
- **Props**: things made for a video. Tap one to fix its description, size or place, say **It looks right**, make it a
  real 3D model or delete it. A change counts for every set and video that uses it, from the next render.
- **Sprites**: flat pictures, only made when you ask for one.
- **Imported**: **Import a pack** takes a zip with OBJ, FBX, BLEND or MDL models. They are scaled to real size. New ones are **Unknown** and are never
  picked until you sort them: **Select**, tap them, **Move to** a kind (Building parts are never picked either). Tap a model to give it
  your own name, and scripts find it by that name. Under **More**: remove duplicates, remove a whole pack, and what can't be used and why.
- **Actors**: the people who join her, see [Characters](#characters).
- **Animations**: the built-in gestures and the ones made for videos. **Make an animation** makes a new one with the AI; a render does too when a script
  asks for one it doesn't know (`[do:juggle]`, one to two minutes). A made one can be renamed, marked **It looks right**, or deleted.
- **Effects**: change the colours, amount, speed and size of rain, sparkles and so on.

### Sound

Every sound and all music in five groups: **Places** (they lie under a whole video), **People**, **Things**, **Effects** and **Music**. Press play to hear one; only one plays at a time.
Backgrounds the studio made for one of your sets stand under **Made for your places**, by the name of the place.
- **Find a sound** looks through all five groups. Not there? **Look for** it among free recordings (Openverse, CC0), listen, then **Keep**. That site only answers a few searches
  a day; the page says when you can look again. What you keep is used by scripts and by auto-make.
- **More** beside a sound makes a new one, takes your own file, goes back to the built-in one or deletes yours. The old one goes to the trash, and **Undo** brings it back.
- **Add a sound** makes one that plays at the words you choose. **Add music** takes files, or the studio makes a track. No music is the default.
- **How loud everything is** opens the volumes in Settings. More at the top: what plays under new videos.

**Which thing is used?** When a line needs a thing, the studio takes the first that fits: your imported model of exactly that thing, a stock prop,
a close imported model (an ambulance for a van), a prop from the library, a new real 3D model, shapes made by the AI. New ones are looked at by the picture model.
Names that aren't one solid object ("rain", "an idea") show nothing: better nothing than something wrong.

### Gameplay

A recording of a game you played goes in, a vertical video (1080×1920) of its best parts comes out, with your character in the corner talking about it.
The game stays sharp: no VHS look on it.

1. Press **Gameplay** on the [Create](#create) page. **Drop a recording** on it, or press **📂 Choose a recording**. That's all: the video is made by itself. Any size works. If the connection
   breaks, it goes on by itself. If you closed the page, choose the same file again and it goes on where it stopped. Keep the studio open until the
   file is sent (on a phone the screen too), after that you can leave.
2. Or press **🎮 Pick a Steam recording** and tap one of the recordings and clips Steam saved on this PC. The studio works on its own copy, nothing in
   Steam's folder is changed. The game's name fills itself in.
3. The finished video is on this page and on the [Videos](#videos) page, with a cover, a name and the 📤 Post button like any other.

**The choices** (the video works without touching them; they stand above the field, because choosing a file starts at once)
- **Character**: one of your main characters, or **No one** for a video with only the game.
- **What the character does**: **Plays the game** = it's her own gameplay, she says "I", brags and makes excuses. **Teases you** = she watches you play and teases how you play.
- **Game (optional)**: the game's name. It helps the AI understand what it sees, and the studio knows where some games show names.
- **Length**: 15-30, 30-60 or 60-90 seconds. A shorter recording is used whole, but menus, black and lists of names are cut out of it too (at least half stays).
- **Game sound**: On, Quiet or Off. A recording with several sound tracks (from OBS, for example) shows a tick box for each: tick what you want and press
  **🎬 Make another video**. When a recording has no sound, the page says so at once, and you only hear the character.
- **More** (closed, never needed): a **Hint** for this one video, something true that is worth a comment ("my first try"). **Side**: right or left corner. **Size**: normal or small.

**Your character in the corner** is fully animated: she watches the game, and for each comment she looks at you with a gesture and a face that fit.
- The AI looks at the finished cut and writes a short comment about every 4 seconds. It may only talk about what it saw. A line that isn't sure, or that could hold somebody's
  name, becomes a reaction that fits any game.
- For example, Lavender says "I have a plan. It's a bad one." when she plays, and "Interesting choice. I'd never." when she teases you.
- The game gets quieter while she talks. What she says is shown above her head, in your caption style (Big sentence text and Desk use the normal style here).
- **Only voices on this PC speak here**, because her lines tell what is in your recording. A character with an online voice (Edge, ElevenLabs), or whose own voice isn't
  installed, gets the Windows voice, and the check on the video says so.
- **The AI is off, or its lines are no good:** she only says general reactions. **Her voice or Blender fails:** you get the video without her. The check says which one it was.
- If the job was stopped, it goes on where it was when you resume it.

**What the studio does:** it measures where it gets loud and where a lot moves. It listens for words like "no way" (English only, needs the voice tools from the
[installation](#installing-on-a-new-pc-windows-1011)). Then the AI looks at pictures of those moments and picks parts that tell a small story. Steam
achievements count first. Menus, lobbies, black screens and replays of other players are left out where possible. The picture is cropped to the player: the AI looks for the character
you play about once a second, and the crop moves along calmly when it has to. In a game seen through the character's eyes the middle stays, where you aim.
Without the AI the loudest and busiest parts are used, cropped to the middle, or to the side where clearly most of the movement is.

**Other players' names** are blurred in the places where games usually show them. Some well-known games have their own places (Minecraft, Roblox, Fortnite, Valorant,
Counter-Strike 2, Call of Duty), but most of those are a first guess. When the AI sees a list of names, that moment is left out, or the whole picture is blurred when it has to stay.
- **🙈 Hide players' names** on a recording: draw a box over each place where this game shows names, tap a box to remove it, **Save**. At most 12. They are kept for every new
  video of that game. For the same recording, make the video again.
- ⚠️ **Look at the video before you post it.** Names over players' heads aren't blurred, and the AI can miss a list.

**It stays on this PC.** Only the AI on this PC sees the recording, also when Cloud AI or the big model server is on. The pictures it looks at are never saved.
What it saw, what people said, your hint and her comments aren't in the Logs. What it saw, what people said and your last hint stay in the recording's own folder
(`recordings/<id>/`) until you remove the recording, her comments in the video's work folder (`build/<video>/`)
and, as sound, in the voice cache (`build/tts_cache`). Nothing is posted by itself.

**Disk space:** recordings are big, and the studio never deletes one by itself. **More → 🗑 Remove this recording** moves one to the trash (`recordings/.trash`). **Free up disk space** moves all of
them there; empty the trash to really free the space. Finished videos and your marked places stay. When there isn't enough room, the page says how much is needed.

**Steam recordings not found?** Settings → This PC → 🎮 Steam recordings → *Steam recordings folder*. Empty = Steam's own setting. It has to be a folder on this PC, not on the network.

### Skits

A skit is a short joke story told in pictures: your character and a second one, many quick scenes, short lines, music on the beat.

1. Press **Skit** on the [Create](#create) page. Type an idea ("our toaster wants a holiday") or leave it empty for a surprise.
2. Pick the second character.
3. Press **Make a skit**. The video lands on the Videos page.

- **Let me read the story first**: the studio stops after writing, so you can change the title and the lines or take lines out.
- **Where the jokes come from**: most are written by hand and come with the studio. The AI on your PC picks one and fits it to a thing or to your idea. If no joke fits your idea, it tells the idea as its own little story. Without an idea a joke stays away for 30 skits.
- **Other pictures** films the same story again with other rooms and poses. **New story** makes a new skit.
- **Hugs and kisses**: write it in your idea ("they hug at the end") and the last picture shows it: a hug, a kiss, a kiss on the cheek, a pat on the head, a nose boop, holding hands, a high
  five or leaning together. Kisses need **They may kiss** for the two on the [Characters](#characters) page, or an idea in which they kiss. An idea that says no to it ("she hates hugs") gets none.
- **They text each other**: with this box, or an idea about texting, the two are in different rooms and text. The messages are bubbles in the picture and are read aloud. At the end it
  comes out that they were close all along. Eight jokes come with the studio; for an idea of your own the AI on your PC writes the messages.
- **Length**: never under 30 seconds, and over 60 is fine.
- Both characters need their `.vrm` beside the model; the page says what is missing.
- Instagram gets no extra song on top of the skit's own music. Your idea and the lines stay in the skit's own files, not in the logs.

### Videos

Every video has **✏️ Edit**, **📤 Post** (see [Posting](#posting)) and **More**:
- **Make more of it**: **a part 2, or another kind of video**; **another place, look or language** with the same script, up to 3 at once, and **Compare the versions** plays them side by side;
  **this is a good method video** counts for the weekly plan (method videos only).
- **Look closer**: **Cover pictures**, two (A and B) with the title on top. Let the AI pick again, or tap a shot. Say which one went online, and Stats compares them. **One picture of every shot**.
  **Keep somebody from this video** makes a person in it an actor.
- **The file**: **Download**, **Rename** (only the name in the list), **Delete** (to the trash, `output/.trash`; **Undo** stands in the message for a few seconds).
- Below stands what else is known: when it was made, what it was made from, the copy without the comment word, Postiz and Zipline.

**The check after every render** looks for what goes wrong: she is missing or hidden, captions over a face, things too quick to see, props that don't look like
themselves, two sounds at once, silence, wrong facts, a broken file. The card says **N things to check** (tap it); nothing there = nothing found. For one-place videos the
flagged shots are rendered once more by themselves. Notes on the pace are only tips, under More.

Under its name a card says what is going on: made, goes out at a time, posted (tap a platform to open the post), or **didn't post** and **maybe posted** (tap for what to do). On top: **All**, **Not posted**, **Posted** and
**Needs a look** (a post that didn't go out or has no clear answer, or something the check found). **More filters** has each platform, Postiz, Zipline, what the check found, and **Made by Claude** (files in `output/` named `claude_...`,
which weren't made by the studio). **Select several** deletes more than one at once. The version before
a re-render is kept as "Earlier version". A video remembers the look it was made with.

### Calendar

First what didn't go out: **Try again** (asks, then posts at once) or **Pick another time**. When a platform gave no clear answer the post may already be there, so it says **Look on Instagram first**. Then answer **It's there** (it counts as posted) or **It isn't there** (you can try again).
Then **Coming up**, one line a video with its platforms: click one to change its text or time, post it now, or take it off the calendar (with Undo). Below that the month; on a phone it is folded, with a dot for each video.
The studio must be running at that time. A post up to 12 hours late still goes out, an older one is marked missed.

### Stats

**🔄 Get the numbers** reads views, likes and comments straight from Instagram, Facebook and YouTube (Facebook views need the permissions **read_insights** and **pages_manage_engagement**).

- On top: the views of all platforms together, then YouTube, Facebook and Instagram.
- **What works best** compares kinds, first lines, lengths, places and more with your usual video: right of the middle line is better, left is
  worse. One sentence says what stands out. A pale bar (**early hint** = fewer than 8 videos, or **not proven yet**) can still be luck. Behind a click: how this is worked out, how much people watch on YouTube, and the keyword comments per video.
- **Your videos**: the ones with numbers. Click one for its likes, comments and links, to type its views yourself or to link its Instagram post.
  **Show videos without numbers** lists the rest.

### Characters

The tab **Her room and cat** holds her room's options and how her cat looks. They are the same for all characters and have their own Save.

**Main characters** star in videos. Pick who at the top, then change their clothes, name, *about* text (the AI writer reads it), voice
(**🔊 Listen**) or body. **Replace model** takes a `.vrm` from VRoid Studio. You see the new one first (a base model dressed), then **Use this one** or
**Keep the old one**. When the studio can't tell whether a model wears clothes, it asks you once. The model from before is kept, and **Put an earlier model back** brings it back. Under **More**: camera distance, a simple tail, a new picture, model details and **🗑 Delete**
(to the trash; not for the main character). Leaving with unsaved changes asks first.

**Closet:** a character with a base model (one without clothes) is dressed from here, like a doll.
- Tap an outfit to try it on, turn them around, then **Wear this in videos**.
- You see what has been tried on this character. **Show all** adds the rest, and **Fit it** makes one fit them.
- Filter by women, men or a word. **✏ Edit** changes the name and the words. **Select** deletes several at once, after telling who wears them and
  which videos use them. **🗑 Trash** puts them back.
- A base model is never shown without clothes. A model with its own clothes stays as it is.

**Clothes** live apart from the characters. A main character can be a **base model**: a `.vrm` exported without clothes. The studio sees that
by itself and dresses them each time something is filmed:
- A video wears the outfit chosen for it, else the character's default, else a plain tee and shorts. What was worn is kept in the video.
- Outfits fit every character: they are sewn to the body, once per character (up to a minute). `python pipeline/closet.py list` shows them,
  `python pipeline/closet.py fit <outfit> <character>` sews one and takes its pictures.
- The clothes are your own: they live in `assets/closet/patterns/` and never go to GitHub. A new PC needs a copy of that folder.
- If the studio can't tell whether a model wears clothes, it asks you. Until you answer, a stand-in plays.
- A base model is never shown without clothes. If nothing can be sewn, a stand-in plays and the log says why.
- Skirts hang, swing and puff with each step, and lie on the lap when somebody sits.

**Actors** (Assets → Actors) are everybody else:
- **Generic body**: the studio's own body in colours you pick. Anyone without a fitting actor is a generic man or woman with a random look
  and voice. The same name always looks and sounds the same.
- **Rigged model**: a VRoid model. Walks, talks and makes faces like the main character. Best for regulars. When the studio can't tell whether it wears
  clothes, its card asks you; until then a stand-in plays.
- **Imported model**: one of your imported people. With a skeleton it moves like any guest, but its mouth can't.

An actor only plays people their role is about. Each has a voice: automatic, a Microsoft or Kokoro voice, or a cloned recording.

**⭐ Regulars** come back from video to video. Tick Regular and give them a personality, a catchphrase and a running gag. The writer uses
those and remembers what they said last time.
- **Who they are, what they're like**: pronouns, gender, sexuality, age, birthday, personality, likes, habits, their story. Pick a word or write your own; everything is optional. The writer reads it.
- **Relationships**: what a character is to each other one, in your own words, any number of them (wives, partners, metamours, best friends, it's complicated). **They may kiss** is a choice of its own for each pair.

### GIF

Turn a video (one of yours or an upload) into a GIF. Pick it, press **🎞 Make GIF**: it is always under 10 MB. Size, frame rate, colours and dithering are under **More**.

### Logs

Everything that happens in every job, live: AI prompts and answers with the pictures the AI saw, picture prompts, voice lines, the shots sent to Blender,
steps with their times, warnings. On top: the last thing that didn't work and why. **📋 Copy for Claude** shows a short text and copies it: how the job ended, its steps with
their times, how many things happened, and where in the studio's code it went wrong. No titles, texts, folders, names or addresses. Search in a log, **Filter** by kind. "Writing on the Create page" lists what that page asked the AI. Kept for 30 days.
The server's own log files are in `logs/` (90 days).

### Settings

Six sections, with *Find a setting* on top. A section's parts start folded; the page remembers which ones you left open. Press **💾 Save settings**; only what you changed is saved.
- **🎨 Look & text:** Look · Captions & title · On-screen extras · Watermark & end card
- **🔊 Sound & voice:** Sound & timing · Default voice
- **🎬 Making videos:** Story mode · Auto-make · Example scripts (the AI writer copies its voice from them) · Ideas & fact check · Sets & props · Brain rot mode
- **🧠 AI:** AI models · Cloud AI · ComfyUI
- **📤 Posting:** Times & hashtags (for every platform) · Instagram · Facebook · YouTube · TikTok · Postiz · Zipline. Accounts and keys are at the bottom of each part
- **🖥 This PC:** Gaming mode · Maintenance · Phone & PIN · Video language & file · Steam recordings

Her room and her cat are on the [Characters](#characters) page; the search finds them too.

*Try it on a video* re-applies your look, captions and branding to a finished video without a 3D render.

**Free up disk space** (🛠 Maintenance) deletes render frames (all, only of older videos, or only of removed ones), logs older than 7 days and the copies made for posting for good, moves earlier versions and [Gameplay](#gameplay) recordings to the trash, and empties the trash. **Everything the
AI made** moves generated sets and props to the trash. Finished videos and the voice cache are never touched. **↩ Reset** puts every
setting back, except your active character, logins, keys, AI addresses and PIN; a copy of the old settings is kept.

## Writing scripts

One line per thought. Long lines are cut into several shots. Put directions in square brackets at the start of a line:
```
[closeup, angry, boom] I said NO pineapple!
[@ park, celebrate, confetti] But I made it home!
[+mom enter] Mom?! What are you doing here?
Mom: You forgot your lunch again.
```
What you write in brackets wins. Everything else the studio picks: the first line is always a close-up with a slow push in, the cameras stay calm, she walks at
most twice, and people turn to whoever they talk to.

The writer writes for adults: swearing, drinks, smoking, dark humour, flirting and crude jokes are fine, nothing explicit. **Bleep swear
words** (Settings → 🔊 Sound & voice, off by default) puts a beep over them and f*** in the captions.

### Story mode

**Story mode** (Settings → Making videos, on by default) makes simple, calm videos.
- **The writer** plans one small story with one problem, writes 4 drafts (you choose how many), picks the best in pairs, reads it like a
  viewer who knows nothing, and fixes lines that don't follow. Your own ✍ Example scripts teach it your voice.
- **The director** adds only what the script asks for in brackets. Her moves and faces follow the mood of each line and vary, and a video
  opens with another move than the last ones when it can (your brackets, and words like "Hi!" = a wave, come first). One line about
  death, illness or an accident keeps the whole video calm.

**Make the versions really different** (same place, off by default): every draft gets a story idea of its own, and each one is marked on its own instead of in pairs. In a small blind test
it was picked 3 times out of 6, the usual way never, and 3 were the same.

**The crew** (Settings → AI → 🧠 AI models, off by default): five helpers share the work: Inky writes, Whiskers picks the best script, Domino builds props, Tango directs, Iris
checks the pictures. Give Whiskers a model of her own if you like (it didn't choose better in our small test, and changing models takes extra time, roughly 20 to 90 seconds a video). "Let the crew remember what you like" gives them
short notes on videos and props you marked as good; you can read and remove each note, and they never leave this PC.

**Story mode off** brings the automatic extras back (some only in kinds of video that use them): she holds up or stands next to what she talks about and points at it, words become
gestures ("huge" = arms wide), emotes, name and place signs, a framed picture when a line says a year, drinks and cigarettes in her hand, a magnifying glass for germs (your own `[magnify: germs]` always works),
step headers, a wink or blush close-up, her reaction sounds (gasp, giggle, "hmm"), the story sound cues, a cold open, and her cat's own shots.

These work in both:
- **Big events really happen**: "a giant wave engulfed the city", a meteor, an explosion, an earthquake, the lights go out. One a video; waves and meteors need a place outdoors. Questions and figures of speech don't count.
- **Growing and shrinking**, fire ("the house is on fire!"), hugs ("come here for a hug") and balloons ("look at me go up" lifts her, "it popped" brings her down).
- **Weather** that a line says ("it's raining").
- **Few things**: at most 3 things a video, and each stays at least two lines. Things in her hand are hand-sized.
- **Real furniture**: she sits on a chair or sofa and lies on a bed. Without any she stands, unless the line says the floor.
- **People walk round each other**, and co-stars walk in before their first line when the script brings them on (`[+robin enter]`).

### Facts and sources

A video about real facts can be written from a page you choose. Then its numbers are on that page.
- Paste a **link** or the **text itself** in **What is this based on?**. "✓ Read" shows what it got, **See the text** shows it, ✕ removes it. Left
  empty, the writer looks for a Wikipedia article.
- **Works:** normal public web pages, English Wikipedia, plain text. **Doesn't:** pages with a login, PDFs, videos, Google News links, pages on your own
  network. Paste the text instead. Only the first 20,000 characters are used.
- **Under the script** it says what it's based on, or **"No source: told as a story"**. Then nothing was found: paste a link if you want facts.
- A number or "a study found" that isn't in the source is written again or left out. The studio's own code checks that, not the AI. 🪄 Make it better keeps to it too.
- **Made-up kinds** (Mini story, POV, Talk show, Fake lore, Couch date...) only use a source you gave. Ideas from NASA, Hacker News and English
  Wikipedia bring their own page.
- **The fact check** starts by itself after 🎬 Make the shots (fact kinds, and every video with a source) and again before a render: your
  source first, then Wikipedia. **✏ Use the fixed lines** takes the corrections. Switch it off in Settings → Making videos → 💡 Ideas & fact check.
- **Honest limits:** the check makes mistakes (15 of 164 verdicts were wrong in the last test), and a false number on the page itself gets through.
  **Read important facts yourself and use pages you trust.**
- **Privacy:** your source goes to the AI that writes: Ollama on this PC, and the cloud or big server only if you switched those on for
  writing. Wikipedia only gets the claim and a few search words.

## Kinds of video

### The method (the default)

The script decides the style. The writer picks a **shape**: a little story, an explainer, a list, a chat between two characters, or a fake-out (a sweet
start, then she breaks it and teases you). Then every line gets a job, such as a number, a comparison, a thing or a feeling, and that decides what you
see. One slow camera a line.

Each video gets one **staging**, not the same as the method video before it:
- **Stage**: things, numbers and comparisons on the theatre stage.
- **On location**: where the story happens, at most two places.
- **Face to face**: feelings and jokes, straight to you.
- **Together**: two characters talk.
- **Desk**: she tells the news at her desk. Only when the script was written from a page and she says numbers that are on it. Numbers get a **fact card**
  with the source's name, a ticker runs along the bottom, and her label is at the top (all three are left out when you tick Big sentence text). Her mood is calm or gossipy; serious topics are always calm.

And some special touches:
- **Scary stories**: made-up mysteries are told by her alone, in the dark; a scary ending closes in on her frightened face.
- **Yes-or-no questions** on the Stage end with her verdict and then a question to
  the viewers, with two signs and a comment box (with a comment keyword only the copy for the other platforms gets them).
- **A prop that acts** (Stage and On location): when her lines fit, one big prop stands beside her and moves on the word she says. A scale tips, a
  gauge's needle turns, a thermometer rises, a globe spins, or a numbered row lights up (T-shirts in the Laundromat). At most one a video, and
  most videos have none: it only comes when it is right.
- **Dressed places** (On location): up to four things she talks about stand in the room from the start, when they belong there.
- **Neon nights**: 12 shops, cafés and streets can be at night with a neon sign with a made-up cat pun.
- **The Void**: on the twist of a fake-out everything goes black, with one spotlight on her. `[walk_off]` makes her leave the picture and come back.

In the editor each clip says its job, and you can change that, the staging, the Desk's mood, ticker (✏ Ticker) and cards, whether a story is scary, the two answer signs,
the prop that acts (what it shows, its word, 🗑 Remove) and the things in the room. If your change leaves a prop nothing to do, saving takes it out and tells you.
**Good method video** (editor, or **This is a good method video** under More on the Videos page) says you like it: after 3, the weekly plan uses the method for about half of its videos. Auto-make uses it every second time anyway.

### The 21 kinds

*Options → Force a kind of video* in the Script panel. A kind changes the content and the pace, never the look. Each also has its own home places.

- 💭 **What if…**: she imagines something silly and acts it out.
- 🔧 **How it works**: she opens up a model of one real thing and shows its parts.
- ⚡ **Quick facts**: a few surprising true facts, fast.
- 📖 **Mini story**: a problem, a twist, a second place and a visitor.
- 🏆 **Top 5**: a countdown to number 1.
- 🤔 **Myth or fact?**: three things people believe, then the truth.
- ⚖️ **This or that?**: two things compared; she asks for your pick.
- 🔍 **Guess what?**: clues, a moment to guess, the big reveal.
- 💬 **Conversation**: she and a co-star or regular talk with each other.
- 🤳 **Talk to you**: through her phone camera: comfort, a pep talk, a little challenge.
- 🎴 **POV**: "POV: you're a scared puppy". The camera is your eyes and she looks after you.
- 🎮 **Cosy explainer**: an everyday question as a cosy life-sim game: silly hats, an HP bar and risk dial when the topic is dangerous for her own body, pickup rings, one-word captions. Good with the Cosy Game look.
- 🎙️ **Talk show**: a tiny late-night show with you as the guest.
- 🚶 **Walk and talk**: a stroll towards the camera, best with a co-star.
- 🛠️ **Gadget story**: sillier and bigger inventions, a counter that climbs, a twist.
- 🌧️ **Deep theory**: a slow, serious look at a big idea, with rain, night and a calm voice. The end loops back to the start.
- 🖥️ **Desktop meme**: she lives in a window on a made-up computer, and steps out of it.
- 💞 **Duo vibe**: two friends dance and tease in a pattern world. Needs a co-star.
- 📜 **Fake lore**: the dead-serious made-up history of something silly.
- 🛋️ **Couch date**: two on a sofa trade silly, sweet lines, with pokes, head pats, cuddles and a kiss from several angles. Needs a co-star. Good with the Dreamy Pink look.
  Words make them touch: "boop" = a poke, "good girl" = a head pat, "come here" = a cuddle, "hold me" = an arm round the other, "lap" = sitting on it.
- 🎉 **Party chaos**: a get-together gets out of hand: everyone dances and things fly, while the real facts land as big text.

## Words in brackets

The full list of cameras, faces, 166 moves, lights, weather and on-screen texts is in the wiki: **[Script Brackets](../../wiki/Script-Brackets)**. In
the app: **📖 Words you can use in [brackets]** in the Script panel. The main ones:

| Write | What happens |
|---|---|
| `[closeup, push_in, happy, wave]` | camera, camera move, face, action |
| `[do:juggle]` | an action it doesn't know: the AI makes it |
| `[night]` `[sunset]` `[lamp]` `[rain]` `[confetti]` `[no_fx]` | light, weather and effects. After the first line, a time of day only counts on a line that talks about the time or the light |
| `[@ park]` / `[@ new:haunted bakery]` | the story moves there, until the next `@`. In the sky, in space or under the sea there is no floor: she falls or floats |
| `[+mom enter from_left]`, then `Mom: ...` | someone comes on and speaks. Also `exit`, `appear`, `vanish`, or any action |
| `[+car crash_in]` `[+meteor fall]` | things: also `fly_by`, `bounce`, `spin`, `shake`, `grow`, `shrink`, `rise`, `fling`, `tip_over` |
| `[+robot appear object]` | it is a thing, not a person |
| `[+mom enter ghost]` / `[+stranger appear shadow]` | a pale ghost, a dark silhouette |
| `[+past_self appear]` | another her: also `future_me`, `evil_self` |
| `[+crowd enter]` | a group made from your imported models |
| `[cutaway: a plane flying past]` | shown full screen while she keeps talking |
| `[hold: mug]` / `[hold: paper "I QUIT"]` / `[hold: bag of nuts]` | in her hand; with your words on it; a labelled package |
| `[sign: PRAGUE / 1601]` / `[frame: the printing press / 1440]` | a wooden sign, a painting with a year plate |
| `[hat: crown]` `[fire: window]` `[emote: heart]` `[pattern: rings]` | a hat, a fire, a mark over her head, another pattern. `off` ends the first three. `[fire]` burns beside her, `[fire: car]` burns that thing, `[fire: car off]` ends only that one |
| `[hug mom]` `[kiss]` `[pat]` `[poke]` `[cuddle]` `[arm_around]` `[lap_sit]` | with someone there; alone she hugs or blows a kiss to you |
| `[+balloons hold]`, `[float_up]`, `[land]` | she floats away and comes down |
| `[sfx: cat purr]` or just `[boom]` | a sound |
| `[card: NOVEMBER]` | one big red word on black for a second |

**Explaining how something works**: her model's parts move when she names them.
```
[show: toilet] When you flush a toilet, here's what happens.
[show: toilet open] Inside the tank, a chain lifts a rubber flap.
[show: toilet flap] The flap opens and the water drains into the bowl.
[show: off] And that's how a toilet works!
```

**Game overlays**: `[meter: stress 99]`, `[battery: you 12]`, `[count: cookies 500]`, `[label: SNACK-O-MATIC 3000]`, `[bubble: in...]`, `[sticker: NOM NOM]`,
`[header: Step 2 / The big question]`, `[arrow: Mika's house]`, `[pov: you are a puppy / in a storm]`, `[hp: ratboy 40]`, `[risk: high]`. Written again later, a meter or
counter slides to its new number. A bar the AI wrote that hardly changes is left out; yours always stay. Each has a switch in Settings → Look & text → 🎮 On-screen extras and per video in 🔤 Text, and most kinds only use the one or two that suit them.

**Phone mode**: `[phone: lock]`, `[phone: home]`, `[phone: call]` turn the picture into the viewer's phone until `[phone: off]`. `[texts: hello?? / are u mad at me?]`
drops in her messages while she speaks (write it last in the brackets).

**Desktop mode**: `[desktop: on]`, `[dialog: Shut down? / All open windows will be closed.]`, `[drag]`, `[step_out]`.

**Your own animations** are small files in `assets/anims/<name>.json` that string poses together (`pipeline/animlib.py` lists the poses):
```
{"name": "shrug", "description": "Shrugs - who knows?", "length": 1.4,
 "keys": [{"t": 0, "both": "rest"}, {"t": 0.35, "both": "palm_up_out", "head": "head_tilt", "body": "shoulders_up"},
          {"t": 1.1, "both": "palm_up_out", "head": "head_tilt"}, {"t": 1.4, "both": "rest"}]}
```

## Look

The picture is drawn very small (216×384) and blown up: that is where the pixels come from. Then come colour fringing, muted colours, scanlines and grain.

**11 presets:** N64 Haze (default), Clean Retro, VHS Tape, PS1 Crunch, Dreamy Pastel, Spooky Night, Toy Box, HD Anime (sharper, slower), Dreamy Pink, Cosy Game and
Classic (the old flat light). Settings → 🎨 Look & text shows a picture of each. Tick **🎲 Random** on the ones you like, and every new video gets one of them. The
editor's 🎨 Look tool changes one video. Every value can be changed.

**Camera and light:** Soft light and real shadows (on), Background blur, Gliding camera, Dark flash between lines (all three off).

## Captions

**Caption look** (Settings → Look & text → 💬 Captions & title, or 🔤 Text for one video):
- *Phrase* (default): short white phrases, shown when she says them.
- *Pixel*: two capital words at a time, changing colours. *Boxed*: sentences on a dark box. *Highlight*: one key word in yellow.
- *Gradient*: small, cyan to pink to yellow. *Game*: one yellow-orange word at a time.

Some kinds bring their own until you change it: Duo vibe, Fake lore and Couch date use Gradient; POV, Talk show and Desktop meme use Highlight; Walk and talk uses Boxed;
Cosy explainer uses Game. You can also set the font, size, height, colours, bigger key words, the hook word popping up, and no commas or dashes. The
watermark can sit in a corner or under the captions.

**Big sentence text** (one tick in 🔤 Text) builds up whole sentences word by word, with key words in colour, one big last word that slams in, a silent
transition after every sentence and one soft sparkle a video. It never covers a face. The title card, sound words and most extras are left out. Switching it is quick: the 3D
pictures are reused. Its **status tags** fill in while she talks: `[status: night 1 ok / night 2 ok]` or `[status: kiss 77 / 168]`
(up to 3 rows, 24 letters each, no commas).

**Video language:** write in English and pick English or Lithuanian in 🔤 Text, or for all videos in Settings → This PC → 📼 Video language & file. Lines, captions, title and end
card are translated by Ollama and spoken by a Microsoft voice. **🌐 Check translation** shows every line so you can fix it: have a Lithuanian speaker read it. The watermark isn't translated. The voice is a woman's or a
man's, like the English one; `"gender": "male"` in the character's file decides it yourself.

## Sound

- **Voices** are cloned from your own recording (Chatterbox), or Kokoro, Microsoft (Edge), ElevenLabs or Windows voices. No echo, always the same loudness. Lines are kept,
  so a new render doesn't change them.
- **Effects** play on trigger words ("BOOM") and actions, or with `[boom]`. Each can show its word as a comic sticker.
- **Background sound** fits the place. **Music** is off by default; when you add some it plays very quietly (5 %).
- **🎧 Real recorded sounds from Openverse** (Settings → 🔊 Sound & voice): a sound you ask for is a free CC0 recording when there is a good one, else the studio makes it.
- **Story sound cues** (Story mode off): a hit before her first word, a whoosh into a new place, a riser into the turn, a low boom after the punchline. Each has a
  switch.
- Pauses, intro, outro and fades are in the same tab.

### Voice

Set it on the Characters page. In a file, a shot's `"voice"` wins over the video's, and that over the character's.

| Voice engine | Example in a file | Notes |
|---|---|---|
| `local` | `{ "engine": "local", "ref": "assets/voices/catgirl.wav", "shift": 1.12 }` | Free, offline, NVIDIA card. `ref` = 10-30 s of a voice you have rights to. Optional `exaggeration` (emotion), `cfg_weight`, `temperature`, `seed`. Every line is checked with Whisper |
| `kokoro` | `{ "engine": "kokoro", "name": "af_heart", "speed": 1.0 }` | Free, offline, on the processor, 28 English voices. **⬇ Install Kokoro** in any voice picker (about 1 GB). Until then an Edge voice speaks |
| `edge` | `{ "engine": "edge", "name": "en-US-AnaNeural", "rate": "+8%", "pitch": "+15Hz" }` | Free, needs internet. `python -m edge_tts --list-voices` lists them |
| `elevenlabs` | `{ "engine": "elevenlabs", "voice_id": "...", "model": "eleven_multilingual_v2" }` | Paid. Set the `ELEVENLABS_API_KEY` environment variable. Never tested |
| `windows` | `{ "engine": "windows", "shift": 1.25 }` | Offline, robotic |

`"shift": 1.2` makes any voice higher without changing its speed.

## Posting

Everything is on the Videos page behind **📤 Post**. Tick where it goes, then the next free time (or any other), or **Now**. One button says what will happen: "Schedule for Fri 1 Jan, 18:00" or
"Post now to 3 places", and now asks once more. TikTok starts unticked. **Change the text** opens a place's own box: its text, first comment and choices (cover, song, tags... under More).
**Use this** brings you back with your ticks. A post that already waits on the Calendar moves to the new time with its own text. Under **More**: a trial reel, posting something again, drafts in Postiz and a Zipline link.

- The AI writes the captions, hashtags and first comment. They don't tell the ending. You can change everything first.
- A video can't be posted twice by accident. When a platform doesn't answer clearly, the post is marked **maybe posted** and never sent again by itself: look on the platform first.
  The Videos page has a filter for them.
- The time slots, the days and your own hashtags are in Settings → Posting → 📅 Times & hashtags.

### Instagram

Settings → Posting → 📸 Instagram: your account id and a token from your own Meta app, with these permissions (names for an "EAA…" Facebook-login token / an "IG…" Instagram-login one):
- posting: `instagram_content_publish` / `instagram_business_content_publish`
- the auto-reply: `instagram_manage_comments` and `instagram_manage_messages` / `instagram_business_manage_comments` and `instagram_business_manage_messages`
- views in Stats: `instagram_manage_insights` / `instagram_business_manage_insights`

A token keeps the permissions it was made with: add one = make a new token. It lasts 60 days and the studio renews it by itself (an "EAA…" token needs your Meta **app id** and
**app secret** for that). Under 10 days left, Settings warns you.

- **🧪 Trial reel** shows the Reel to people who don't follow you first. It is ticked by default in Instagram's own box, and unticked under More in 📤 Post. The place's line says it when it is one.
- **The cover** is your cover A or B. Instagram fetches the video from a public link, so set up **Zipline** (below). Without it only an "EAA…" token can post: it sends the file
  itself, big Reels were refused that way, and the cover is then a plain frame without the title.
- **🎵 Your songs**: search Instagram's music, listen, ➕ add. Every Reel then gets one, quiet under the voice. Needs the "EAA…" token.
- Limits: 3 seconds to 15 minutes, 300 MB.

**💬 Comment keyword** ("Comment WORD and I'll send you…"):
1. Give a video a word in 🔤 Text, or let 30 % of the new auto-made videos get one (Settings).
2. Switch on **Answer keyword comments**. While the studio runs it reads the comments every few minutes and sends one private message per comment: your text or a little secret, the facts with their
   sources (Wikipedia as a link, any other page only by name), the cover as a wallpaper, or the video as a GIF (the last two need Zipline). It can also reply under the comment.
3. **The little secret**: leave the message empty and the AI writes one that fits the video ("🤫 The secret: ..."). Everybody gets the same one. Read it, change it or ask
   for another with **✨ Write a secret** in 🔤 Text. When the AI is off, or the video is about a real person, a ready-made one is used.
4. The other platforms get a **copy without the keyword**, made by itself.

Nobody gets two messages for one comment. Instagram hides some comments from apps; the status line says so in red. Records are deleted after 90 days. **🗑 Delete someone's data** (Settings → Posting → 📸 Instagram)
removes one person at once. For Meta's app review see `docs/meta-app-review.md`.

### Facebook

It uses the "EAA…" token from the Instagram part. Add the permissions **pages_show_list**, **pages_manage_posts**, **pages_read_engagement** and, for the views in Stats, **read_insights** and **pages_manage_engagement** in your Meta app, make a new
token and paste it in. Then pick your Page in Settings → Posting → 📘 Facebook. Post it as a video or as a Reel (3-90 seconds).

### YouTube

1. Google Cloud → APIs & Services → Library: enable **YouTube Data API v3** (and **YouTube Analytics API** for Stats).
2. OAuth consent screen: add the scopes youtube.upload, youtube.force-ssl, youtube.readonly and yt-analytics.readonly, then **Publish app** (in "Testing" the connection stops after 7 days).
3. Credentials: an OAuth client of type **Desktop app**. (A *Web* client needs the redirect URI `http://127.0.0.1:8765/api/youtube/callback`.)
4. Settings → Posting → ▶ YouTube: paste the client id and secret, save, then **🔑 Connect YouTube** on the PC the studio runs on.
5. Optional: verify your channel (youtube.com/verify), so the cover can be the thumbnail.

You choose the title, text, tags, who can see it, made for kids and the category. Vertical videos up to 3 minutes become Shorts. About **6 uploads a day** are free. **💬 Post the link on
Discord**: paste a channel's webhook URL in the same part (Discord: Server settings → Integrations → Webhooks). It never pings everyone, and private videos aren't announced.

### TikTok

The video lands in your **TikTok inbox as a draft**. You paste the caption (📋 copies it), pick a sound and post it there.
1. developers.tiktok.com → create an app with **Login Kit** (Desktop) and **Content Posting API**, scopes **user.info.basic** and **video.upload**.
2. Use the redirect URI that Settings → Posting → 🎵 TikTok shows.
3. Until TikTok approves the app it runs in **Sandbox**: add your account as a target user.
4. Settings → Posting → 🎵 TikTok: paste the client key and secret, save, then **🔑 Connect TikTok** on this PC. **🔌 Disconnect** forgets the login.

At most 5 drafts can wait a day.

**Other → TikTok drafts** lists the drafts you sent. **Copy caption**, paste it in TikTok, post, then tap **I posted it**. You can change a caption there, or let the AI write a missing one.

**Post directly** (off by default): when your TikTok app has **Direct Post** and the scope **video.publish** (Sandbox or approved), switch on Settings → Posting → 🎵 TikTok → **Post straight to TikTok**,
save and connect again. A video's TikTok box then has **Post directly** beside the draft: you see the account and the video, choose who can see it and what's allowed, and post it now or
schedule it. Only a video you approve there is posted; auto-made videos and 📤 Post still make drafts. Until TikTok has audited your app, your account must be private and posts are "Only me".

### Postiz and Zipline

**Postiz** makes drafts for other networks. Settings → Posting → 📤 Postiz: your address and API key, **🔄 Load channels**, tick the channels (Discord also needs the channel ID). A draft gets a
caption per platform, at most 5 hashtags, a thumbnail, a first comment and your channel's next free time slot. Postiz posts are always drafts: you publish them there. A platform that the studio posts to
itself leaves this box.

**Zipline** is a file host you run yourself. Its address and token are in the same tab. Instagram should have it (an "IG…" token can't post without it), and Discord drafts use its links.

## Optional AI tools

- **Ollama** (http://127.0.0.1:11434) writes titles, scripts, sets, props, translations and captions, and a vision model checks pictures. A new install
  expects `ollama pull gemma3:12b` (writes; about 8 GB) and `ollama pull qwen3.5:4b` (looks at pictures). Pick others in Settings → AI → 🧠 AI models.
  A **big model server** (another PC with Ollama) can do the 3D design, and the writing too if you want. When it's off, this PC takes over.
- **☁️ Cloud AI** (OpenRouter, off by default, paid): one key for Gemini, Claude, GPT and many more. Tick what it does: writing, picture checks, 3D design. It stops at a daily limit ($2
  unless you change it, 0 = no limit), and local AI takes over when it fails. What it works on is sent to OpenRouter and the model's company. Drawings and voices always stay on this PC.
- **ComfyUI** (http://127.0.0.1:8666, other usual ports are tried too) draws textures and pictures (Z-Image Turbo) and makes music (ACE-Step 1.5). Settings → AI → 🖼 ComfyUI: **Required**
  (sets always get textures, fails when it's off), **Only when needed** (only pictures) or **Off**.
- **🧊 Real 3D models** (Settings → Making videos → 🏠 Sets & props): a missing thing is drawn and turned into a low-poly model with **TRELLIS 2**, a few minutes each, and kept in Assets → Imported
  → Made 3D. ComfyUI needs trellis_2_int8_convrot, dino_v3_L_naf_fp32, trellis_2_shape_vae_bf16, trellis_2_texture_vae_bf16 and birefnet (its "Pixal3D & TRELLIS.2: Image to Model" template
  lists them). A model nobody would recognise is drawn once more, then left out.
  *3D model detail* sets how blocky they are. Assets → Props can remake older props too (one or all), and **↩ Use the shapes again** switches one back. Birds and dragons get beating wings when they fly.

## Command line

```powershell
python pipeline/run_episode.py episodes/<id>.json
```
```powershell
python pipeline/make_set.py --idea "haunted bakery" --where inside --light night
```
```powershell
python pipeline/music_gen.py --style "lofi chill" --seconds 60
```
The video goes to `output/<id>.mp4`, work files to `build/<id>/`. Options of the first: `--fresh-voice` (new voice takes), `--no-tts` (no voice), `--no-render` (use the
existing pictures), `--full-render`, `--preview storyboard|rough|blender`. More: `python pipeline/review.py episodes/<id>.json` (the check), `python pipeline/sfx.py` (make the built-in sounds
again), `python pipeline/look_previews.py` (redraw the look pictures), `python pipeline/bsp_set.py map.bsp --name "My map"` (a set from a game map; `--spots` lists the places to centre on), `python pipeline/imported.py set-categories FILE.json --dry` (sort imported models from a file of `{"id", "category"}`; without `--dry` it saves) and the [wiki](../../wiki/How-It-Works).

A VRoid model by hand, without the Characters page:
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python pipeline/prepare_character.py -- model.vrm --out assets/characters/<id>.blend
```

## Episode format

(Comments are for explanation only; real files can't contain them.)

```jsonc
{
  "title": "WHAT IF ...?",            // shown during the first shot
  "set": "cafe",                       // a set id from the Sets page
  "start": "door",                     // where she starts
  "character": "catgirl",              // optional, default = the active character
  "co_stars": ["robin"],               // optional, other main characters
  "voice": { "exaggeration": 0.6 },    // optional, on top of the character's voice
  "music": "assets/music/song.mp3",    // optional, "" = none
  "look": { "blur": 1.0, "grain": 0 }, // optional, any look setting
  "shots": [
    { "camera": "wide", "move": "orbit",
      "action": "walk_to", "to": "counter",
      "expression": "happy",
      "line": "Spoken + captioned text",
      "speaker": "robin",              // optional, who says it
      "light": "night",                // optional, from this shot on
      "both": true,                    // optional, everyone in the frame
      "duration": 3 }                  // optional; shots stretch to fit the line
  ]
}
```

A shot can run several actions in a row: `"actions": [{ "anim": "jump", "duration": 1 }, { "anim": "dance" }]`. `to` is a spot of the set (its card lists them) or `[x, y]`; `face` is camera, left, right, away or
a spot. Also: `times` / `height` (jump), `turns` (spin), `zoom`, `listen` (what the others do), `particles`, `cutaway`, `set`. The words are the same as in the brackets. `"pet": false` leaves
her cat out and `"desktop": true` makes a desktop video. Settings are in `config/settings.json`, characters in `assets/characters/<id>.json`.

## Not tested yet

- In a real finished video: a prop that acts, a dressed place and the two signs of a yes-or-no question. And a little secret really sent on Instagram.
- Gameplay: a recording of several hours, an upload from a real phone, what is said in a real recording, and leaving out lists of names in a real run (only replayed with the real AI's answers so far).
- Instagram music and token renewal, the Discord message, YouTube Analytics numbers, the ElevenLabs voice, and MDL models and `.bsp` maps from real games.
- The weekly plan starting by itself, the starter sets and Build it again, and going on after a real reboot.

`python pipeline/feature_tests.py list` shows one short test video per feature. Run without `list`, while the studio is running, it renders them all as `zz_test_<name>`.

## Licence

The code is under the [MIT licence](LICENSE). Not under it:

- **The characters**: Lavender and the others, their models, voices and pictures (also the ones in this repository, like `web/looks`, `assets/looks` and
  the app icon), and the videos made with them. They belong to the owner. Their models and voices aren't in this repository.
- **Parts made by others** keep their own licence: the [pixel explosion](assets/fx_sprites/LICENSE-pixelfx.txt) (MIT), the fonts
  [Inter](web/fonts/inter.LICENSE), [JetBrains Mono](web/fonts/jetbrains-mono.LICENSE) and [VT323](web/fonts/vt323.LICENSE) (OFL), and the
  [Lucide line icons](web/js/icons.LICENSE) (ISC),
  [three.js](web/three/LICENSE) 0.160 (MIT, unchanged), which draws the 3D views.
