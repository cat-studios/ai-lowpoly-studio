# Skits part 2: new stories, made with a button

> For agentic workers: task by task, each with its own tests, a second agent checks each task. Replaces "Part 2" and the page of "Part 3" in
> `2026-12-30-skits.md`; its Global constraints (look, voice, sound, modesty, privacy, no `blender_*` name) still hold, but a thing may carry a short text.
> Checked by a second agent, whose findings are worked in.

**Goal (the user, 2026-12-30):** "I want the studio to make these types of videos not the same exact video", and they make the test video themselves.
So: open Skits, write an idea or leave it empty, press one button, get a skit with its own story, pictures, jokes and sound.

**Architecture:** AI -> **story** (JSON of known words) -> `skit_story.mend` (code: always filmable) -> part 1's engine (`clock`, voices, film, sound, encode).
A scene is a gag built from its words. Cake heist stays a hand-made shape and must come out as before. New rooms, bodies, lights and music are
**ported from the handmade kit** (`common/stage.py`, `kit.py`, `snd.py` of the videos made by hand), written as readable code, not invented again.

## The words (`skit_story.py` owns them; stdlib only, Python 3.11 syntax: three Pythons read it)

    STORY = {"title", "idea", "song", "seed": int, "characters": [id, id], "cover": scene number, "scenes": [SCENE], "weak", "why"}
    SCENE = {"place", "light", "view", "a": {"pose","mood","act"} | None, "b": the same | None,
             "things": [up to 2 {"name","looks","size","alive","at","text"}], "event", "beyond": place | None, "lines": [{"who": "a"|"b", "say"}]}

- `PLACES`: living_room, bedroom, kitchen, office, hallway (has the door), street, garden, space. Each: hint, `poses`, `inside`.
- `LIGHTS`: day, cosy, evening, night, dark. `VIEWS`: both, close_a, close_b, one_a, one_b (the whole person), thing (nobody, or a voice from off screen).
- `POSES`: stand, sit (blanket round the legs), bed, counter (behind a table), in_box. `CAN[pose] = {"acts", "views"}`: only what makes sense.
- `MOODS`: flat, soft, happy, pleading, cuddly, huffy, shocked, asleep, amazed, scared.
- `ACTS`: talk, wave, point, hands_up, hop, nod, shake_head, think, shrug, hold (thing 1), look_away, walk_in, walk_off.
- `EVENTS` (one a scene, mostly `none`): appear, drop, grow, shrink, multiply, shake, roll_in, fly_off, vanish, pop_up, swallow (thing 1 takes thing 2), open, close (the door;
  `beyond` = what is behind it), lights_off, lights_on, rain, snow, confetti, hearts.
- `SPOTS` (`at`): beside, between, table, floor, hands, behind, window. `SIZES` = metres of the LARGEST side: hand .22, small .35, normal .7, big 1.3, giant 2.4.
- `SONGS`: sneaky, happy, dreamy, silly, grand.
- `STORY_SOUNDS`: s_appear, s_drop, s_thud, s_grow, s_shrink, s_pop, s_shake, s_roll, s_fly, s_vanish, s_swallow, s_door_open, s_door_close, s_switch, s_rain, s_wind,
  s_confetti, s_hearts, s_wave, s_point, s_hop, s_land, s_step, s_shock, s_turn, s_end. What each one sounds like stands beside its name.

## Interfaces

    # skit_story.py (B)
    guess_seconds(say) -> float
    mend(story, characters, find) -> (story, notes)          # find(name, looks) -> definition | None; pure; never raises on what an AI may send
    shape_of(story) -> part 1's shape                        # name, place, roles, cover, lines {"a1": {say, show, seed}}, gags [{"id": "s01", lines, tail, least, scene}]
    moments(shot, at) -> {"event", "event_end", "act"}       # the only place for these times; shot has "scene"
    scene_cues(shot, at) -> like skit_beats.cues ; scene_cuts(shot, at) -> [seconds]
    turn_of(shots) -> seconds | None                         # when the song gets warmer
    # skit_rooms.py (C, Blender)
    lights(stage) -> light(name, face=.35)                   # the lamps are made once
    build(stage, name, seed) -> Room: show(on), spots {spot: (x, y, z)}, table_top, door(open 0..1), beyond(place | None), window
    # skit_things.py (D)
    find(name, looks="") -> definition | None                # plain Python, no bpy at import: an imported model that really is it > stock > None
    Thing(definition, size, alive=False, text="", seed=0): place(spot xyz, t), event(name, t, start, end, other=None), hide()
    # skit_people.py (A first, then E): Person.body(x, y, t, yaw, ph, m, z, L, R, ...) from the handmade `body`, with seat and lie
    # skit_scene.py (E): scene(stage, shot) -> step(t, dur, v)   # stage.rooms, stage.light, stage.a / b, stage.at, stage.things
    # skit_sound.py (F): makes every STORY_SOUNDS name; SONGS[name](seconds, turn | None, seed) in the mixer's way
    # skit_writer.py (G): write(idea, people [{"name","about"}], avoid, find, log) -> STORY without characters and seed
    # skit.py (H): write_story(key, root) (nothing when the file has scenes); make(key, shape=None, other=None, root=ROOT, stills=False, story=None)
    # film.json: shots get "scene", plus "things" (definitions by name) and "seed"; skit_film: scene(stage, shot) if "scene" in shot else GAGS[...]

## Task A: what the first real run showed (first and alone in its files)
Speckle in the fridge, glasses that fall apart, captions within 0.1 s of the voice, another take of "Can you be bribed?".

## Task B: `skit_story.py`, `tests/test_skit_story.py`, two hand-written stories as test data
`mend` promises: 8-13 scenes, 35-65 s by `guess_seconds`, 10-18 lines of at most 9 words; two scenes without a line, two with an event; no view three times in a row; at most
4 places; `CAN` and the place's poses kept; the thing view only with a thing; `hold` only for hand / small; who speaks is in the picture or it is a thing view; things on fixed spots;
alive carries **forward only** from the scene it starts in; a thing keeps its looks; `text` at most 10 letters; brackets, links, emoji out; HATE / EXPLICIT lines out;
a thing `find` doesn't know is replaced by nothing and noted. Typed words of the user stay as typed.

## Task C: `skit_rooms.py`
8 places from the handmade `room`, `couch`, `bed`, `house`, `bush`; colours by seed from palettes that fit together; the same story always looks the same. `beyond` = a painted backdrop and 3-5 shapes.

## Task D: `skit_things.py`
Definitions come from the job, never read in Blender. Stock parts: `pos` = centre, `rot` in degrees, oval cylinders, cone / pyramid / rock; joined to one mesh. Imported models: their GLB.
Eyes for `alive`: flat thing -> on top, a big front part -> on it, else `find` says it can't be alive. The events are pure functions of t; what grows or multiplies ends beside or behind people, never over a face.

## Task E: `skit_scene.py`, `Person.body`
pose x mood x act x view as `CAN` allows. Mouth and blinks always; who doesn't speak looks at who does or at the thing; soft starts and ends; a new angle each scene; blanket, box and table change by seed.
Modesty by construction: sitting only in a blanket, box, bed or behind a table; no camera under 1.0 m that looks up; hops small and from the waist up.

## Task F: `skit_sound.py`
The handmade `band`, five songs as small tables (their own tunes, key by seed), 120 beats a minute; the story's effects. Cake heist's sound stays the same to the sample.

## Task G: `skit_writer.py`, `assets/examples/skits.json`
1. Code picks three joke engines, the least used first: a thing treated as a person; a refusal and ever bigger offers; a wrong belief defended with logic; wants only the possibility;
   sees what the other can't; a small win that gets absurd. Each has its jobs: setup, three steps, turn, flip.
2. Per engine: 6 pairs of premise, thing, first line and **last line that changes the first**; a judge picks one. The thing must be found by `find`, else the premise is dropped.
3. The middle in plain text, a row a scene: `SEE: ... | a: ... | b: ...`, pictures before words, two rows without a word.
4. One small JSON call a scene that picks from the tables; missing = the default from code.
5. Code gates before any judge: every step names the thing or its he / she, at most 9 words, no line twice, the end speaks of the start.
6. The three stories against each other, both ways round (`story_editor.best_of`); a cold reader names broken lines, one rewrite. Still weak = `weak` + `why`, shown on the page.
Both characters' `about` (then `limit_nya`). What the last 30 skits were about is avoided by code. Three of eight example stories a run, as `{a}` / `{b}`; an example's line or thing never comes back.

## Task H: `skit.py`, `web/skits_web.py`, `web/js/skits.js`, `web/server.py`
- `finish` merges into `skits/<key>.json` (story kept, `shots` added). New files into `PICTURE_FILES`. `cuts`, `jumps`, `turn` know stories. `model3d.free_card` after writing.
- Jobs: `skit` in the render lane, `skit_write` in the other lane. A job that goes on after a restart never writes a second story. The idea stands in the story file, never in a command or log.
- Page: idea (may be empty), second character, **Make a skit**; a tick "Let me read the story first": title and lines to change, then **Make this one**. The list of skits: play, make again
  with other pictures (new seed). Phone size. Only characters checked in skits are offered as second character, the others with the reason.

## Order
A, B, C, D, F side by side -> E -> stills of the two hand-written stories, looked at -> G -> H -> whole check, all tests, push.
The user's yes is there for about 20 stories as text by the AI on this PC. No whole videos: the user makes the first one.
Later: riding, things worn, side people, editing scene by scene, auto-make, learning.
