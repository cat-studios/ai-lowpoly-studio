# Varied drafts: four different ideas instead of one idea four times

> For agentic workers: task by task, each with its own tests, a second agent checks each task. The user asked for this plan (2026-12-31). It is a plan
> only: show the result of task 1 and wait for the user's yes before task 2.

**Why (the critic test, 2026-12-31, 8 made-up topics):** the four drafts come from one story plan and one prompt, only the temperature differs. They share
jokes and endings; one topic gave nearly the same script four times. The judge then took the script it read second in 83 of 96 questions, so in 7 of 8 videos
the last draft won. The user called two of three pairs "the same". A second model as judge did not help.

**Goal:** the drafts differ in idea and ending, so there is something to choose, and the choice does not depend on the order.

## How
1. **Four plans, not one.** `story_editor.plan` is asked once for four short plans that differ in problem, turn and ending; one draft is written from each.
   Fewer usable plans: the rest are written as today. Draft, plan and prompt stay one piece all the way (the `claim` and `talk` filters drop drafts, so a
   number is not enough): `stage` takes the winner's object, and the editor's `rewrite` uses the winner's prompt.
2. **Too alike = written once more.** Code compares the drafts (`difflib`, no AI). The first draft nearly the same as an earlier one is written again once, with "end it in
   another way" and that draft's last line. Whatever is still nearly the same is left out.
3. **Marks instead of pairs.** Each draft is read on its own and gets four marks from 1 to 10: title, flow, funny, ending. The highest sum wins; a tie goes to
   `score_script`, then to the longer text, so never to the order. An unreadable answer counts as no marks; no marks at all: today's pairs.

## Rules
- Facts, a claim's last question, a co-star's lines, mysteries and list kinds keep their rules: a list kind has no plan, so only 2 and 3 apply.
- No example thing or joke in a prompt (small models copy it). `llm.NUM_CTX` and the routing stay. `script_key` and the picture key don't change.
- About as fast as today: at most two more short calls and one more draft a video. A model is not changed for it.
- Behind `story.varied`, off by default until the user has seen that it helps.

## Tasks
**1. Does it help? (first, on its own)** The critic test's 8 topics, outside production, writer `gemma3:12b`: today's way against four plans + marks.
Measured: how alike the four drafts are, how often marks tie, seconds a video. The user reads at most 6 pairs blind, today's winner against the new one.
The new way wins fewer than 4 of 6: say so and stop. "The same" counts as no win.

**2. Four plans and the check for alike drafts** in `story_editor` / `llm_writer.story_script`. Tests: off = today's calls exactly; two plans the same; a plan missing; the
winner's object is the one on screen; a rewritten draft that is still the same is left out.

**3. Marks** in `llm_writer.best_draft`. Tests: the order of the drafts never changes the winner; a tie; words instead of numbers; no answer at all.

**4. Together.** All tests, docs, push, then one real video in production by the user.

**State (2026-12-31), task 1 done:** the user read 6 pairs blind: the new way won 3, today's way 0, 3 were "the same". That misses the bar of 4; the user
chose to build it all the same, off by default (`story.varied`). 2 and 3 done; 4: their own video is still to do. Two drafts were less alike (0.36 instead of 0.56, 1 = the same text), none nearly the same (6 of 48 pairs before), four plans came in 7 of 7
kinds that have a plan, one tie in the marks, about 31 s a video instead of 38 s. The bath-or-shower pair had no plans on either side (a list kind).
Also seen: all four of today's elevator drafts hold the same 7 lines of an example script (`starters.json`); none of the new drafts copied a line.

## Not in it
More drafts than four, a second model, marks for finished videos, changes to skits or gameplay.
