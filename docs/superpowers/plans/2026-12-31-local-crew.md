# The local crew: every part of a video has an agent of its own

> For agentic workers: task by task, each with its own tests, a second agent checks each task. The user asked for the plan and for work to start on it
> (2026-12-31). Task 1 decides whether tasks 2 to 4 are worth it: show its result and wait for the user's yes before going on.

**Goal (the user, 2026-12-31):** "for the auto made videos and anything generated on demand in the studio. Does each part, script, prop making, etc have an
agent of their own with my local ollama server?"

## Today
Every part has its own prompt, but there are no agents: single questions through `llm.chat_json(url, model, system, user)`, without memory. One model, `ollama.model`,
plans (`story_editor.plan`), drafts, judges its own drafts (`llm_writer.judge_pair`, `story_editor.best_of`), edits, checks facts, writes titles and, with no
`design_model`, designs props and animations. `ollama.vision_model` looks at pictures.

## The crew
| Role | Does | Model |
|---|---|---|
| Writer | plan, drafts, rewrite, title | `ollama.model` |
| Critic | picks between drafts, cold read, the best of several scripts | another one, already on the PC |
| Prop maker | props, explainer models, animations | `ollama.design_model`, as today |
| Director | kind, place, moods, touches: what the AI chooses today; the rest stays in code | `ollama.model` |
| Checker | looks at pictures | `ollama.vision_model`, as today |

A role = a name, a short character and taste, a model, and notes on what the user liked. Not a framework: one table and one function that turns a role into the
model and the text put before the prompt. No agent decides which agent runs; the order stays in code. Everything still works without Ollama, as today.

## Rules
- Models already on this PC only. Never install or pull one, never load one on the big server, nothing new goes to the cloud. Never pick an uncensored one.
- The graphics card holds about one of these models: all work of one role together, then the next, so a video changes models as few times as possible.
- `llm.NUM_CTX` with every call to this PC's Ollama. Routing stays in `llm._chat`. `script_key` and the picture key don't change.
- No lines, ideas or notes of the user in logs beyond what is logged today; skits and gameplay keep their stricter rules.
- Off by default until the user has seen that it helps. No Series, no Random or Batch buttons.

## Tasks
**1. The critic test (first, on its own).** Does a second model pick better scripts than the writer does?
- A script outside the studio's settings: 8 topics of different kinds, made up for the test, 4 drafts each by the writer, the same drafts for both judges. The judges: the writer's model as today,
  and `qwen3:8b`. Each pair is judged both ways round, since small models like the first one.
- Measured: how often a judge sticks to its choice when the order is swapped, how often the two differ, seconds for a video, times the model changed.
- **The user decides what is better:** where the two differ, at most 6 pairs, shown without saying who picked which. Result in plain words.
- Uses the graphics card, about as long as writing 8 scripts: only while no job runs in production, and stop when one starts. Nothing is written to production.
- The critic wins fewer than 4 of 6: say so, stop here, and propose what else the test showed.

**2. Roles in code.** `crew.py`: the table, `crew.model(role)`, `crew.brief(role)`. Setting `ollama.critic_model` ("" = as today). `judge_pair`, `best_of` and `read` ask the critic; drafts are all
written before the critic is asked. Tests: "" gives exactly today's calls; with a critic its model is used for judging and only there; a missing model falls back and says so once.

**3. Taste and memory.** A short character for each role, and notes from what the user already does: good method videos, best scripts (`examples.best`), findings that are `sure` (`learn.py`, only while
learning is on). At most 5 short notes a role, kept in a gitignored file, readable and removable by the user. No new questions to the user, no notes from videos of others.

**4. See them work.** The job panel says who is working ("The critic is reading 4 drafts"), and Settings lists the crew with name, role and model. The redesign session
owns the web pages: agree with it before touching `web/`.

**5. Together.** All tests, docs, push, then one real auto-made video in production by the user, compared with one without the crew.

**State (2026-12-31):** 1 done: the critic did not win, so it stays off. 2 to 4 built because the user asked for them after seeing that. 5: their own video is still to do.

## Not in it
Agents that talk to each other or plan by themselves, more than one model at once, training a model, a crew for skits (their files are being worked on) or gameplay.
