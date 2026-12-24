# Props That Act Implementation Plan (part 7 of "one method")

**Status:** Built 2026-12-24. Not done: a real video with a prop or a dressed place, checked in production. Different from E1: a save is never refused with a 400, `episode_edit.mend` takes out what can't be shown and says so; there are no `/api/method/act` or `/dress` routes. Kept as a record: the code wins, old paths and boxes below aren't updated.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

## In plain words (for you, before anything is built)

Part 7 has two halves.

**1. Props that react.** A thing stands beside her and changes when she says its word:
- a **balance scale** tips to the heavier side when she compares two things ("cats sleep MORE than dogs");
- a **needle gauge** swings to a share ("80 % of people...", "it DROPS to almost nothing");
- a **row of numbered items** (3 to 5) for a list video: number 3 lifts and lights up when she says "number three".

Later, if you still want them: a **thermometer** that fills and a **globe** that spins. No **ballot box** (Question 3).
One reacting prop a video at most, beside her or a little behind her, never in front. Our own low-poly model built in
code, like the stock props; the words on it (names on the pans, numbers on the row) drawn by our code.

**2. Places dressed for the topic.** A method video filmed On location in a ready place gets up to four things its
script names, behind her: a video about losing socks in the Laundromat gets a pile of socks. A list video's row takes
the place's look where we have one (Laundromat: five numbered T-shirts on a clothes rail). The neon night stays as
part 4 made it. No new AI-made rooms.

Only method videos: the prop On location or on the Stage, the dressing On location. Old videos and method videos at
the Desk, Face to face or Together stay exactly as they are.

**Is it still worth doing? (the spec asks)** Partly. Much of it exists in 2D already: part 2's two bars and counting
numbers, the overlay gauge and meter, Case File's YES / NO signs, part 4's neon nights, and `[show: x]` models that move
on their words. Part 7 adds the 3D version: a real thing in the place she stands next to, so the picture changes, not
only the text over it. Production has only 3 method videos so far, none with a comparison: the scale may be rare, the
row (list videos) common.

**A smaller option** (Question 1): build A, B, C and the editor (E), which meets the spec's "done when", then decide
about the thermometer and globe (D) after three real videos.

Nothing else changes (the look, the stagings, old videos, Desk, Case File, auto-make). Nothing is built until you
answer the questions at the end.

---

**Goal:** one prop that reacts on its word in method videos On location or on the Stage, and up to four things from
the script in On location videos in a ready place; no other video changes.

**Architecture:** `pipeline/act.py` (which prop, its states, the word of each: code, no AI, from part 2's `visual`) and
`pipeline/dress.py` (things from the script, free spots in the ready place), both pure Python. The props are stock props
with named parts (`pipeline/stock_act.py`) riding the **explainer path that already exists** (Decision 1). The dressing
goes into the recipe in `run_episode.embed_set`, beside `ready_sets.add_neon`. Everything is gated on fields old
episodes don't have (shot `act`, cast `act`, episode `dress`).

**Tech Stack:** Python 3.15 stdlib, Blender 5.3, vanilla JS. No AI calls, no ComfyUI, no new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-15-one-method-design.md`, "Part 7" (and part 4's "later the tipping scale",
"Risks" 3: one big thing at a time). Pattern: `2026-12-19-desk.md`, `2026-12-19-case-file.md`.

## Decisions (where the spec and the code meet)

1. **Reuse the explainer machinery.** An explainer def has named `parts`, `explainer: True` and `moves: [{part, do,
   word, axis, amount, dir, pivot}]` (`propgen.MOVES` = turn slide spin fill drain pulse shake). `blender_sets.p_explainer`
   hangs each name's parts under one empty at its pivot; `blender_cast.explain_moves` starts each move at the frame its
   word is said (`word_frames` from `word_t`, `_word_match`, first hit while the thing is on stage), eases over 0.7 s,
   and moves add up (two turns of the beam = it tips, then tips back). Shots whose `show.who` is the thing frame it
   with her (`FOCUS`). So a reacting prop = a hand-built def plus moves from `act.py`. Two changes to `explain_moves`,
   only when a move says so (old explainers unchanged): `"shot": k` = its word counts only in shot k, and `"strict":
   True` = a word never said means no move (today it plays anyway in the first shot). Not reusable as is: a `pulse`
   only bounces a part's size, it lights nothing; and `p_explainer` thickens every part to 2 cm (the AI floor) - for
   `by: "stock"` defs it takes the stock 1.5 mm floor, as the plain path does (old explainers are AI-made: unchanged).
2. **The props are stock props with named parts.** New `pipeline/stock_act.py`, registered in `_merge_more` like the
   other thirteen files, category "Science", words `tipping scale`, `needle gauge`, `number row` (**not** "balance
   scale": that is `scales_of_justice`'s, stock_work.py:589, and stays). Stock helpers (`box`, `cyl`, `sph`, `PAL`);
   `stock_def` copies parts with `dict(p, ...)`, so `name` survives. `stock_def` re-centres and rescales to `height`:
   each prop is built centred at real height on z=0, so nothing shifts (tested) and `stock_act.PIVOTS` are plain metres.
   - `balance_scale` (0.95 m): base + post (`body`), beam + pans + hangers (`beam`, pivot at the post's top). States
     `level`, `left` (left pan down as the camera sees it), `right`: `turn` about y by 16 degrees; in Blender a positive
     y turn lowers the +x (right) pan, so "left down" is -16.
   - `needle_gauge` (1.1 m with stand): dial with green / yellow / red bands and ticks (`body`), `needle` (pivot at the
     dial's middle, built at 0 % = -80 degrees). Share s = one `turn` about y of 160·s degrees.
   - `number_row` (items 0.45 m): N = 3-5 blocks `item1`..`item5` with their number in front. State k = `slide` of item
     k up 0.12 m (it stays up); a lit panel `glowk` (`glow: True`) waits 2 cm inside the block's front and slides out
     with it ([0, -0.03, 0.12]). The row slants back beside her (each item 0.35 m further back and 0.3 m further out;
     `def_for` mirrors x when it stands on her left), so a straight-on camera never has her body over it.
3. **Writing on a prop.** `p_explainer` returns before the code that draws `d["sign"]`, so explainers have no writing.
   New: a part with `text` (short, capitals) gets `sign_text` (blender_sets.py:689) on its front, 2 cm out, parented
   to the part's group empty (not the root) so the number rises with its item and the names tip with the pans. Used
   for the row's numbers and the scale's names (Question 4).
4. **Which prop, which lines, which word: code only** (`act.plan(shots, jobs, shape, staging)` -> `{"prop", "who",
   "lines": [k], "states": [(k, state, word)]}` or None). At most one prop a video, in this order:
   - **Row:** shape `list`, 3-5 entries found by `method.ORDINAL_RX` ("Number 3: ...") or, failing that, the title's
     count (`method.LIST_RX`) with exactly that many lines starting with an ordinal word (`act.ITEM_RX`: first /
     second / third... / next / finally). State k on its number word ("three", "3", "third"), else its first word.
   - **Scale:** a `comparison` line whose `visual` is `kind: "bars"` with exactly two bars (part 2's `visuals.choose`:
     labels and numbers are words she says). Bigger first value or `relation: "more"` = left pan down, `"less"` =
     right, `"equal"` = a `shake`, it stays level. Word = the visual's `word`. A later comparison tips it again.
   - **Gauge:** a `number` line whose `visual` has a share: unit `%` / "percent" (value / 100), or "a out of b" /
     "a in b" in the line (`act.share_of`). Or a fall / rise verb with no figure (`DROP_RX`: drops, falls, crashes,
     plummets / `RISE_RX`: rises, spikes, doubles, maxes out): it points low (0.1) or high (0.9), no number (Q11).
     Any other figure (4,000 years, $5) = no gauge: never a made-up share.
   - Nothing fits = no prop. Prop lines lose their 2D `visual` (one big thing a sentence); a line with `visuals.BUSY`
     (cutaway, show, texts, hud) or a held thing is never a prop line.
5. **Where it stands: beside her, never in front.** As `autodirect` does for `[show: x]` (autodirect.py ~281-416), the
   method writes cast `act_<prop>` = `{"type": "thing", "explainer": True, "act": prop, "demo": True}`, an `appear`
   on its first line with `to` = her x ± 1.4 towards the middle, y + 0.4 (behind her shoulder line; `place_objects`
   uses 1.15 / 0.3, `[show:]` 1.5 / 0.35), a `vanish` two lines after its last state line, and shot `show = {"who":
   "act_<prop>"}` on its state lines only (only they frame it with her). `blender_cast.demo_spot` checks the spot;
   its fallbacks are all behind her shoulder line already (dy 0.3-1.8). New: on the Stage `demo_spot` also skips
   spots in front of the screen (`blender_visuals.in_front`, as `spot` does). `limit_things` keeps it already
   (`"explainer"` is in `KEEP_THINGS`). Size: `thing_size` would make an explainer ~1.5 m; `run_episode` sets
   `info["scale"] = min(1, ACT_H / height)` (`ACT_H` 1.1 m), and a set `scale` skips every size rule.
6. **Cameras on a prop line.** The staging's own camera stays (part 4: calm, one camera a line, one drift), except that a
   prop line never uses `side` or `back` from the prop's side (the prop would come between the lens and her) and never a
   close camera (`method.CLOSE_CAMS`: it isn't seen). Those become `wide` On location and `low` on the Stage. `method._fixed`
   shots (a camera the script asked for) keep theirs and lose the prop instead.
7. **Run_episode: the def comes from `act.py`, not `show_def`.** A new cast-loop branch **before** the `[show:]` one
   (run_episode.py ~2706): a member with `act` gets `info["def"] = act.def_for(prop, ep["shots"], who)` =
   `stock_def(...)` + `explainer: True` + moves from the shots' `act` states (with `shot`, `strict`), then `continue`,
   so it skips `propgen.fix_def` (~2852), whose `stock_props.refresh` would drop `explainer` and `moves`. No Ollama,
   no look check.
8. **Field names and frame reuse.** Shot `act = {"state": str, "word": str}` and cast `act` are 3D: they stay in the
   picture key (not in `SHOT_SKIP`). Episode `dress` (Decision 10) is 3D too: it is not in `PICTURE_SKIP`, and
   `run_episode.place_recipe` must copy it into the per-place recipe it builds for the key (today it copies only
   `title`, `set_variant`, `neon`: run_episode.py:828). Directed keys: `dress` joins the lists in `batch.py` ~346,
   `create.js` ~283 and `VT_DIRECTED` (vtimeline.js:14); cast and shots are already copied.
9. **Story mode.** Method videos direct with `simple=True`; the prop and the dressing are the method's own choices in
   `method.finish` (like the neon night, Desk, Case File), not `auto_fx` extras, so they happen. Non-method videos
   never get them. No new bracket word; a written `[show: ...]` works as today (Question 6).
10. **Dressed places** (`dress.plan(lines, set_id, title, cast)` -> `{"place": set_id, "things": [{"kind": stock id,
    "v": variant, "pos": [x, y], "rot": deg, "on_table": bool}]}` or None). Only for staging `on_location` (Question 7)
    in a ready place, indoors (75 of 116), not `home`, not your edited copy (`setgen.recipe_path(...).parent ==
    setgen.READY_DIR`, as `method.neon_for` checks).
    **Things** = stock props named in the spoken lines (phrases of `STOCK[sid]["words"]` as whole words, longest
    first, one prop a phrase, as `stock_props.match`), left out when: `visual_plan.is_junk`, `propwords.not_a_thing`,
    `visual_plan.is_metaphor(line, name)`, a real animal (`propgen.real_animal`: a cast thing), already in the place
    (same stock id), brought on by the cast, taller than 2.2 m, or it doesn't belong (11). At most `MAX_DRESS` 4, in
    script order.
11. **"Belongs" by code, no AI:** the place has a stock thing of the same `category`, or its `words` name it, or it is
    small (`on: "table"`, at most 0.6 m) and comes on its own `side_table` (one spot). Else left out, with a log line.
12. **Spots by code, behind her.** `dress.spots(rec)` on `ready_sets.recipe(pid)`: a 0.5 m grid, y 1.6 to 3.5 (her
    marks `center` / `front` are at y 0 / -2.5, camera on -y), |x| < 0.36 (y + 6) - radius (the wide view), clear of
    every recipe prop (radius x scale, built-ins `setgen._radius`, + 0.25 m), of every mark and the straight path from
    `center` to it by 0.9 m (all indoor places have `back` at (0, 2.2)), and of the neon spot. (`around_*` things come
    later in `full_rooms.furnish`, at the side and front walls: outside this zone.) Wall things (`on: "wall"`) take
    free back-wall x. Free spots left and right of the middle in turn; none free = left out.
13. **Into the recipe.** `ready_sets.dress(rec, dress)` = `place_things(rec, things, tag="dressed")` (`T` / `W`
    entries, as `home.py` tags), in `run_episode.embed_set` after `add_neon`, before `vary` (which mirrors it), only
    when `dress["place"] == sid` (`segment_episode` copies top-level keys to every place, as with `neon`). Recipe
    props: cameras swing round them (`OBST`), marks are pushed out of them; nothing moves.
14. **The row takes the place's look.** `act.ROW_LOOK = {"r_laundromat": "tshirt"}` (more only by hand, Question 5):
    numbered T-shirts on one rail made from `stock_home.b_clothes_rail`'s parts; elsewhere plain stands. Same part
    names and moves.

## Global Constraints

- The N64 / VHS look never changes. Anything without `act` / `dress` directs, resolves and builds byte for byte as
  before (`test_act.Unchanged`, snapshots taken before the change).
- A thing only appears when its line names it: the prop comes on with its first state line (it shows what she says,
  like part 2's bars; she never names "a scale"), dressing is there from shot 1 - both bend the rule: Question 2.
  Better nothing than wrong: no share = no gauge, no two bars = no scale, a word never said = no move.
- She never holds a reacting prop; nothing stands between the camera and her (Decisions 5, 6, 12). One big thing a
  sentence: a prop line has no picture, card, screen or held thing.
- Our own content: props built in code, no logos, brands, parties or ballots, no outside assets. Stdlib only.
- Part 4's rules: approvals (`method_ok.json`, 3), Story mode `simple=True`, one camera a line + one drift. Silent
  transitions, dry voices, no music by default (unchanged).
- Dev: no renders or long encodes (540x960 single-frame stills, `_no_render` builds, storyboards); never touch
  `%USERPROFILE%\ai-lowpoly-studio` or port 8765. [production] = a real render there, only when the user asks.
- CLAUDE.md is at 49,993 of 50,000 characters: updates replace text, net zero or shorter.
- Each sub-part: tests, a second agent reviews, `python -m unittest discover tests`, push to `main`, the user updates.

## Review Focus

1. Without `act` / `dress` (an old episode, a `[show: toilet]` one, a method episode of each staging): identical
   directing, `resolved.json` and Blender build (`test_act.Unchanged`).
2. Never in front of her: for every staging camera on a prop line (`lead` and `back` look from behind her), the prop
   is at least its radius + 0.3 m off the line from the lens to her body (`test_act.not_in_front`, geometry from `CAMS`).
3. A move only on its word in its own shot: not when said earlier, in another shot, or never (`test_act.word_rules`).
4. Dressing: never on a mark or its path, never before y 1.6, never in your copy or her room, never two on one spot,
   mirrored with the place (`test_dress`).
5. Frame reuse: a changed prop state or dressed thing makes new frames, a changed caption doesn't (`picture_key`).

---

## Sub-part A: the three props

Ships alone: nothing uses them yet except a hand-made test episode.

### Task A1: `stock_act.py` [dev: tests + stills]

**Files:** Create `pipeline/stock_act.py`; Modify `pipeline/stock_props.py` (`_merge_more` list); Test
`tests/test_act.py`

**Interfaces:** Produces stock ids `balance_scale`, `needle_gauge`, `number_row` (variant = item count "3" / "4" / "5";
C2 adds `tshirt_3`..`tshirt_5`), each part with `name`; `stock_act.PIVOTS = {sid: {part: [x, y, z]}}` in metres.

- [ ] **Step 1: failing tests:** each id is in `STOCK`, category "Science"; `stock_def` keeps `name` on every part
  and moves no part (built centred at real height: every `pos` equals the build's); the scale's `beam` group holds
  both pans; the row variant "4" has `item1`..`item4`, `glow1`..`glow4` and `text` "1".."4"; no part thinner than
  1.5 mm; heights 0.95 / 1.1 / 0.45 m; `match("balance scale") == "scales_of_justice"` still; `match` of every
  existing prop's words is unchanged (a table before and after); `match("needle gauge") == "needle_gauge"`.
- [ ] **Step 2-4:** fail, implement, pass. Stills (a scratch Blender script): each prop in each state at 540x960,
  beside her stand-in, in the theatre and the laundromat.
- [ ] **Step 5:** commit `⚖️ Three props that can act: scale, gauge, numbered row`.

### Task A2: Moves on their word, writing on parts [dev: tests + `_no_render` build + stills]

**Files:** Modify `pipeline/blender_cast.py` (`explain_moves`: `shot`, `strict`; the schedule as a pure function
`move_frames(moves, said, t_on, spare)`, `said` = `[(stem, frame, shot index)]`, for the test), `pipeline/blender_sets.py`
(`p_explainer`: `text` parts with `sign_text` under their group, the 1.5 mm floor for stock defs),
`pipeline/run_episode.py` (cast loop: `act.def_for`, `scale` from `ACT_H`, Decision 7), create `pipeline/act.py`
(`def_for`, states -> moves, `ACT_H = 1.1`); Test `tests/test_act.py`

- [ ] **Step 1: failing tests:** Review Focus 3; `def_for` of a scale with states level -> left -> right gives no move
  for `level`, then turns of -16 and +32 about y on `beam`, each with its `shot`, `word` and `strict: True`; a gauge
  0.8 gives one `turn` of +128 on `needle` (from -80 to +48); a row's state 2 gives `slide` [0, 0, 0.12] on `item2` and
  [0, -0.03, 0.12] on `glow2`; on her left the row's part x are mirrored; the act cast member gets `scale` 1.0
  (all three are 1.1 m or less) and a made-up 2.2 m def gets 0.5; its def keeps `explainer` and `moves` after the
  cast loop (no `fix_def`); an old explainer's moves schedule exactly as before (no `shot` / `strict`).
- [ ] **Step 2-4:** fail, implement, pass. A hand-made 4-line test episode with a scale (Stage) and one with a row (On
  location), `_no_render` build, then single-frame stills at the frame before and after each state word: the beam has
  tipped, item 2 is up and lit, the numbers readable at 216x384 upscaled.
- [ ] **Step 5:** commit `🎚 Props move on their word, and only then`.

**Sub-part A ships** (review, suite, push, update).

## Sub-part B: the method uses them

### Task B1: Choosing the prop and its states [dev: tests]

**Files:** Modify `pipeline/act.py` (`plan`, `ITEM_RX`, `DROP_RX`, `RISE_RX`, `share_of`), `pipeline/method.py`
(`finish` calls `act.plan` after `visuals.choose` and `apply`, writes cast, events, `show`, `act`; drops the prop lines'
`visual`); Test `tests/test_act.py` (`limit_things` keeping the prop: a test only, `"explainer"` is in `KEEP_THINGS`)

- [ ] **Step 1: failing tests:** `plan` on a table written before the code (checked by the second agent): "Top 5
  fastest animals" list with "Number 5: ..." lines -> row of 5; "3 habits..." with lines "First, ...", "Second, ...",
  "Finally, ..." -> row of 3; a list of 7 -> none; "Cats sleep more than dogs" with a
  two-bar visual -> scale left; with `relation: "equal"` -> level; "80 % of people..." -> gauge 0.8; "3 in 10" -> 0.3;
  "it drops" with no figure -> 0.1; "It's about 4,000 years old" -> none (no share); Desk, Face to face, Together, a
  Void video and a mystery Case File -> none; a line with a held thing, a cutaway or texts is never a prop line; only
  one prop a video; the prop lines' 2D visuals are gone and the others' kept.
- [ ] **Step 2-4:** fail, implement, pass. Commit `🧪 The method puts one prop on, and it reacts`.

### Task B2: Where it stands and the cameras [dev: tests + `_no_render` builds + stills]

**Files:** Modify `pipeline/method.py` (`apply`: Decision 6 on prop lines), `pipeline/act.py` (the `to` spot),
`pipeline/blender_cast.py` (`demo_spot`: the screen check on the Stage), `pipeline/review.py` (`act_issues`: a planned
state whose word never came = info, read from a new `timing.json` key `act_fired` that `explain_moves` writes; the
existing vision question "is a big object in front of her" already warns); Test `tests/test_act.py`

- [ ] **Step 1: failing tests:** Review Focus 2; a prop line never gets `side` / `back` from the prop's side nor a
  close camera; a `_fixed` shot keeps its camera and the line has no prop; the `appear` spot is beside her towards the
  middle of the set; it vanishes two lines after its last state; `act_issues` of a timing with one planned state
  missing from `act_fired` = one info finding, with all of them = none.
- [ ] **Step 2-4:** fail, implement, pass. `_no_render` builds through the method (part 4's kept storyboard scripts,
  no new AI writing): "How a phone chip works like a laptop's" (Stage; no comparison or share in it = add the B1
  "cats sleep more than dogs" lines by hand), a hand-made "Top 5 sounds that scare cats" (On location), "Someone keeps
  moving my chair" (no prop). Stills of every prop line: her whole face, the prop beside her, nothing in front.
- [ ] **Step 5:** commit `📐 The prop stands beside her, the camera sees both`.

**Sub-part B ships** (review, suite, push, update).

## Sub-part C: dressed places

### Task C1: Things from the script and their spots [dev: tests + stills of ten places]

**Files:** Create `pipeline/dress.py` (`things`, `belongs`, `spots`, `plan`, `MAX_DRESS = 4`); Modify
`pipeline/ready_sets.py` (`dress(rec, dress)`), `pipeline/run_episode.py` (`embed_set` after `add_neon`;
`place_recipe` copies `dress`), `pipeline/method.py` (`finish` writes `res["dress"]` for `on_location`),
`pipeline/batch.py`, `web/js/create.js`, `web/js/vtimeline.js` (`VT_DIRECTED`); Test `tests/test_dress.py`

- [ ] **Step 1: failing tests:** Review Focus 4 and 5; `things` of "I lost a sock in the laundry basket again, my
  detergent is gone" in the Laundromat -> only `sock_pile` ("socks" is in the place's words; the basket is there
  already; no stock detergent); "I left my guitar there" -> nothing (Music: not in the place); a volcano -> nothing
  (12 m); "her hair looks like a pile of socks" -> nothing (`is_metaphor`; it misses "walking time bomb": don't use
  that); five named things -> four;
  an outdoor place, her room, your copy -> None; a mirrored variant mirrors the dressing; a globe (`on: "table"`,
  0.5 m) comes with a `side_table` on one spot; every spot is free of props, marks, their paths and the neon sign.
- [ ] **Step 2-4:** fail, implement, pass. Stills at 540x960 (wide and waist from `center`) of ten indoor ready places
  with four things each: nothing in front of her, cut by the frame edge or inside furniture. A place whose spots come
  out wrong gets a hand list (`DRESS_SPOTS`, like `NEON_SPOTS`).
- [ ] **Step 5:** commit `🧺 On location: the place gets what the script talks about`.

### Task C2: The row in the place's look [dev: tests + stills]

**Files:** Modify `pipeline/stock_act.py` (`tshirt_N` variants on a rail), `pipeline/act.py` (`ROW_LOOK`; `plan` gets
the set id), `pipeline/method.py` (passes `st["set"]`); Test `tests/test_act.py`

- [ ] **Step 1: failing tests:** a list video in the Laundromat gets `tshirt_5`, elsewhere `5`; same part names and
  moves either way.
- [ ] **Step 2-4:** fail, implement, pass. Stills: the five shirts, number 3 lifted and lit, beside her.
- [ ] **Step 5:** commit `👕 The Laundromat's list hangs on a clothes rail`.

**Sub-part C ships** (review, suite, push, update). The spec's "done when" can be checked here (production, when you
ask): a Stage video with a scale or gauge, an On location list video in a ready place.

## Sub-part D (only if you say yes after C): thermometer and globe

### Task D1: Thermometer [dev: tests + stills]

- [ ] `thermometer` in `stock_act.py`: a tube on a stand with a red column (`column`, `fill` from the bottom: the
  existing fill move) and a scale. `act.plan`: a `number` line with a temperature (`°`, "degrees") or a hot / cold verb
  ("heats up", "freezes"): level by a fixed range (-20 to 50 °C, Fahrenheit converted), or 0.9 / 0.1. Tests as B1.
  Commit `🌡 A thermometer that fills`.

### Task D2: Globe [dev: tests + stills]

- [ ] `act_globe` in `stock_act.py` (the stock `globe` look with named parts): it spins once on a `place` line that
  names a country or "the world"; lights that count the places named only if Question 8 says so. Tests as B1.
  Commit `🌍 A globe that spins when she goes somewhere`.

**Sub-part D ships** (review, suite, push, update).

## Sub-part E: editor, auto-make, papers

### Task E1: The editor [dev: tests + browser :8767, desktop and 375 px, AI and fetches blocked]

**Files:** Modify `web/js/method.js` (`actHtml`, `dressHtml` beside `deskHtml` / `caseHtml`), `web/method_web.py`
(`act_edit`, `dress_edit`); Test `tests/test_method_web.py`

- [ ] The method panel shows the prop ("Balance scale"), each of its clips with its state (scale: level / left down /
  right down; gauge: 0-100 %; row: which number) and Remove (the prop goes; its lines get back a 2D picture they had);
  a dressed video's things, each with Remove; both say "Full re-render". `POST /api/method/act` and `/api/method/dress`
  like `/api/method/case`: check and return, write nothing. Tests: scale state "up" -> 400; share 120 -> 400; a thing
  not in the episode -> 400; Remove on the prop -> no `act_*` cast, no shot `act` / `show`, the old `visual` back.
  Browser: no sideways scroll at 375 px, console clean, job list empty. Commit `🧭 Editor: the prop and the dressed place`.

### Task E2: Auto-make [dev: simulation]

- [ ] Auto-make needs nothing new (the method decides). A 50-round simulation on production's ideas (read only) with
  canned scripts reports how many got a prop (which) and a dressed place; no code change unless it shows none at all.
  Commit (only if code changed) `🌙 Auto-make: props and dressed places in the mix`.

### Task E3: Papers

**Files:** `CLAUDE.md` (replacements only: "Props and models" one bullet and the stock count (1,010 + the new
props), "Sets and lights" one bullet, "Next" line),
`README.md` (a paragraph in the method section), the `EGM.md` maps, `docs/claude-history.md` ("Part 7 Props that act").

- [ ] Full suite, whole-branch review by a second agent, push, the user updates. **[production]** The done-when: a
  reacting prop used correctly and a dressed place, nothing in front of her, rendered in your studio when you ask.

## Left out on purpose

The ballot box (Q3); a bracket word like `[act: scale]` (Q6); props at the Desk, Face to face, Together, in the Void
and in mystery Case Files; dressing outdoors, her room, your edited copies, made sets, game maps and Together videos
(Q7); things on existing tables and shelves (a small thing brings its own side table); new neon spots beyond the 12;
AI-made props or rooms, AI deciding what belongs; globe lights on real countries (Q8).

## Questions only you can answer

1. **How much of part 7.** The smaller option: scale, gauge, numbered row and dressed places (A, B, C, E), then you watch
   three real videos and say whether the thermometer and globe (D) are worth it. *Recommendation: the smaller option
   first.*
2. **Two things that bend your rule "a thing only appears when its line names it".**
   a) A dressed thing (the pile of socks) is part of the room, so it is there from the first shot, before she says
   "sock". b) The scale, gauge or row comes on with its line but she never says "scale": it shows what she says, like
   part 2's bars. The other way for a): a dressed thing pops in at its word, which looks odd for furniture.
   *Recommendation: allow both, and only add things that belong in that place.*
3. **The ballot box.** It means elections, and politics stays out of your videos, even with no names on it. Case
   File's YES / NO signs already do "vote in the comments". *Recommendation: leave it out.*
4. **Names on the scale's pans.** The two things compared, written small on the pans ("CATS" / "DOGS", 1-2 words each,
   the words she says), so the scale reads with the sound off. *Recommendation: yes.*
5. **The row's look per place.** Only the Laundromat gets its own (T-shirts on a rail), the rest plain numbered stands.
   More places later, one at a time, by hand. *Recommendation: yes.*
6. **No new bracket word.** Your own scripts can't ask for a reacting prop with a bracket; the method chooses and you
   change or remove it in the editor. A `[show: ...]` you write works as today. *Recommendation: yes for now.*
7. **Which videos get dressed.** Only On location, only indoor ready places (75 of 116), not Together.
   *Recommendation: yes; outdoors later if you like the indoor ones.*
8. **The globe's lights.** Our globe has no real continents, so lights can't sit on the real countries; they could
   only count the places she names. *Recommendation: if you want the globe (Question 1), it only spins.*
9. **One prop a video.** Never two (a scale and a gauge in one video), even when both fit. The row wins in list videos,
   then the scale, then the gauge. *Recommendation: yes.*
10. **Prop size.** Real size, at most 1.1 m (she is about 1.66 m tall), so she stays the star. Explainer models stay
    about her height as now. *Recommendation: yes; the B2 stills will show it.*
11. **A gauge without a number.** "Prices dropped" says no figure. Should the needle still swing low (or high for
    "rises"), with no number on it, or should such a line get no gauge? *Recommendation: swing it; it only shows the
    direction she says.*
