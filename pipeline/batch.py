"""A batch from the Ideas page: several picked ideas -> one video each (title, script, shots, saved, queued to render).

Run by the web app's /api/batch job: `python pipeline/batch.py <spec.json>`. It goes through the
studio's own API (the same steps as the editor: script with the set picked from the title, AI cast + scenes,
direct, save, render), so each video gets everything a single video gets; the renders wait in the render queue.
Each idea uses its own kind of video (template) and title (the first one it already has, else a new best one), and
is marked used when its episode is saved. One idea failing doesn't stop the others.
"""
import json
import os
import random
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import autopick  # noqa: E402
import awake  # noqa: E402
import case_file  # noqa: E402
import factcheck as FC  # noqa: E402
import grounded  # noqa: E402
import llm  # noqa: E402
import llm_lines  # noqa: E402
import randomvid  # noqa: E402
import settings as S  # noqa: E402
import story_editor  # noqa: E402
import templates  # noqa: E402
import title_forms  # noqa: E402
from progress import report  # noqa: E402

MAX_IDEAS = 10
IDEA_PAGES = ("nasa", "hackernews", "wikipedia")    # ideas whose link is a page with facts (= ideaPage in web/js/create.js)
OTHER_WIKI = re.compile(r"https?://(?!en\.wikipedia\.org\b)([\w.-]+\.)?wikipedia\.org(?![\w.-])", re.I)    # (the checks read English; same there)
ROOT = Path(__file__).resolve().parent.parent
LENGTHS = {"short": (4, 5), "long": (10, 13)}       # "medium" = the template's own


def call(base, method, path, body=None, timeout=12 * 3600):     # (an answer waits while you play: gaming mode)
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 method=method, headers={"Content-Type": "application/json", "X-Studio-Batch": os.environ.get("STUDIO_JOB_ID") or "-"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")[:44] or "episode"


PAIR_KINDS = {"couch_date", "duo_vibe"}      # need a co-star (a main character), a regular guest isn't enough

def wait_job(base, jid, limit=40 * 60):
    """A studio job (the scene) through the API: its finished job, or an error."""
    t0 = awake.clock()
    while awake.clock() - t0 < limit:
        j = call(base, "GET", f"/api/jobs/{jid}?from=0")
        if j["status"] == "done":
            return j
        if j["status"] == "failed":
            raise RuntimeError("the scene didn't come out - see the log")
        time.sleep(5)
    raise RuntimeError("the scene took too long")


def page_of(idea, base):
    """What the script is written from: the source a part 2 was handed, or the idea's own page, or None. A made-up kind
    only has one the user gave: a page the studio found would "correct" its jokes."""
    given, made_up = idea.get("given"), idea.get("template") in templates.MADE_UP
    if given:
        return None if made_up and (given.get("how") == "found" or given.get("idea")) else given
    if made_up or idea.get("source") not in IDEA_PAGES or not idea.get("url") or OTHER_WIKI.match(idea["url"]):
        return None
    try:
        got = call(base, "POST", "/api/ai/source", {"given": idea["url"]}, timeout=60)
        if not got.get("error"):
            return {**{k: got[k] for k in ("url", "title", "text")}, "idea": True}
        why = got["error"]
    except Exception as exc:
        why = exc.__class__.__name__
    print(f"  (the idea's own page couldn't be read, so it isn't used: {why})")
    return None


def title_ok(title, idea, src=None, was="", log=print):
    """A title fit for a video made without you: no company brand or model number, not about the catgirl
    herself, not "a magnet or a magnet" (all in auto-made videos, 2026-12-03), no number that isn't in its
    source or the title it had (was). The idea's own words don't count: they may be wrong."""
    import ideas as IDB
    why = IDB.name_problem(title, idea.get("trend") or "") or ("both sides are the same" if IDB.same_sides(title) else "") \
        or ("not in its source" if src and grounded.problems([title], src["text"], was) else "")
    if why:
        log(f"  (title skipped: {title} - {why})")
    return not why


def last_titles(n=30, folder=None):
    """The titles of the newest videos, newest first, yours too."""
    out = []
    for f in sorted((folder or ROOT / "episodes").glob("*.json"), key=autopick._made, reverse=True)[:n]:
        try:
            out.append(str(json.loads(f.read_text(encoding="utf-8-sig"))["title"]))
        except Exception:                # no title, or no video
            continue
    return out


def title_for(idea, o, model, char, src=None):
    """The idea's first fitting title if it has some, else the best new one for its kind of video."""
    for t in idea.get("titles") or []:
        if title_ok(t, idea):
            return t
    tpl = templates.get(idea.get("template"))
    theme = idea["topic"] + (f" - {idea['angle']}" if idea.get("angle") else "")
    starts = title_forms.starts(tpl, last_titles())
    got = [t for t in llm.generate_titles(o["url"], model, char, theme, 4, starts=starts,
                                          hint=tpl["title_hint"]) or [] if title_ok(t, idea, src)]
    # a title must keep the idea's subject: "Exoplanet Atmosphere - a giant hydrogen bubble" became "What happens
    # when your fur gets wet?" (2026-11-28) - the first title sharing a word with the idea, else the idea itself
    for t in got or []:
        if on_topic(t, theme):
            return t
    # none says the topic's word ("What If Three Hearts Pumped at Once?" for octopuses): ask once more, plainly -
    # the fallback "What is octopuses?" was worse than any of them (2026-11-28)
    topic = str(idea.get("topic") or "").strip()
    try:
        again = llm.generate_titles(o["url"], model, char, f"{theme}. EVERY title must name {topic} in its words.", 4,
                                    starts=starts, hint=tpl["title_hint"])
    except Exception:
        again = []
    again = [t for t in again or [] if title_ok(t, idea, src)]
    for t in again:
        if on_topic(t, theme):
            return t
    if got or again:
        print(f"  (no title named '{topic}' - keeping the best one: {(got or again)[0]})")
        return (got or again)[0]
    for part in (idea, {"topic": topic}, {}):         # the last one names nothing: it can't be wrong
        t = idea_title(part, tpl)
        if not (src and grounded.problems([t], src["text"])):
            return t


STOP = set("what when where which would could should about their there these those with from into your youre have "
           "this that does how why who the and for are was were will just like feels feel looks look happens happen "
           "catgirl imagines inside giant you are was its his her our can did get got out too all one two new big "
           "day way any now has had not but may own off".split())


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-z]{3,}", str(text or "").lower()) if w not in STOP}


def title_fits(title, script):
    """The script says most of the title's real words (Paris ... hug): keep it. "Every Character Was a Puppy" over a
    script about pickled gnomes shares one word of three - a new title from the script."""
    spoken = re.sub(r"\[[^\]]*\]", " ", str(script or ""))
    want = _stems(title_forms.subject(title)) - {"every", "thing", "thing", "maybe", "really"}
    have = want & _stems(spoken)
    return bool(want) and len(have) >= max(min(2, len(want)), -(-len(want) * 3 // 5))


def on_topic(title, theme):
    """A title keeps the idea's subject when they share a real word (5-letter stems: bubble ~ bubbles)."""
    return bool(_stems(title) & _stems(theme))


def idea_title(idea, tpl):
    """A plain title from the idea itself (only when no title came back at all): its angle when that's already a
    question, else "What's so special about <topic>?" (fits "octopuses" and "the sun" alike - "What is octopuses?")."""
    topic = str(idea.get("topic") or "this").strip().rstrip("?.!")
    angle = str(idea.get("angle") or "").strip()
    if angle.endswith("?") and len(angle) <= 90:
        return angle
    return f"What's so special about {topic}?"


ME = re.compile(r"\b(?:i|me|my|myself|we|our)\b")
OPINION = re.compile(r"\b(?:i|we)(?:'\w+)? (?:(?:just|really|always|never) )?(?:bet|guess|think|thought|know|knew|mean|read|heard|say|said|learned|"
                     r"wonder|believe|feel like|love|like|tell|send)\b|\bmy (?:verdict|guess|bet|opinion|theory|point|take)\b|\b(?:tell|ask|believe) me\b")


def playful(script):
    """The share of lines about herself (what she does, has or what happens to her), not counting her opinions ("I bet", "my
    verdict"): over 3,075 scripts mini stories and desktop memes come out highest, lists and facts lowest."""
    said = [x for x in re.sub(r"\[[^\]]*\]", " ", str(script or "").lower().replace("’", "'")).splitlines() if re.search(r"\w", x)]
    return sum(bool(ME.search(OPINION.sub(" ", x))) for x in said) / max(1, len(said))


def choose(written, n, base, o, model, recent=()):
    """The n written videos worth rendering. One the script editor still calls weak after its rewrites is skipped and its
    idea hidden (Ideas -> Hidden brings it back; a starred one only waits), so it isn't tried again every round.
    The judge picks the best story; between two it finds equally good the kind made least lately (recent: kinds) wins: on
    the story alone Talk show was written 26 times in a day and never won (2026-12-16); kinds made equally often: the more playful
    one (the method's three are all one kind, and about every second answer is "equally good"). A script the editor gave no verdict
    on ("read") could be a bad one: then the kinds have no say."""
    good = []
    for v in written:
        if not v["r"].get("weak"):
            good.append(v)
            continue
        print(f"  skipped '{v['title']}': the story doesn't hold together")
        if v["idea"].get("id") and not v["idea"].get("starred"):
            try:
                call(base, "PUT", f"/api/ideas/{v['idea']['id']}", {"hidden": True})
            except Exception as exc:
                print(f"  (couldn't hide the idea: {exc.__class__.__name__})")
    picked, recent = [], list(recent)
    while good and len(picked) < n:
        ties = all(v["r"].get("read") for v in good)
        if ties:
            good.sort(key=lambda v: (recent.count(v["tpl_id"]), -playful(v["r"]["script"])))
        v = good.pop(story_editor.best_of(o["url"], model, [(p["title"], p["r"]["script"]) for p in good], ties=ties, by_crew=True))
        picked.append(v)
        recent.append(v["tpl_id"])
    print(f"Picked {len(picked)} of {len(written)}: " + (", ".join(v["title"] for v in picked) or "none was good enough"))
    return picked


def main(spec_path):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8-sig"))
    base, ideas = spec["base"], spec["ideas"][:MAX_IDEAS]
    o = S.load_settings()["ollama"]
    model = spec.get("model") or o["model"]
    char = S.load_character(spec.get("character") or S.load_settings()["active_character"])
    stamp = time.strftime("%m%d%H%M")
    best = int(spec.get("best") or 0)                 # > 0: write every idea, render only the best ones
    print((f"Batch: {len(ideas)} scripts -> the best {best} rendered" if best else
           f"Batch: {len(ideas)} idea(s) -> one video each") + ("" if spec.get("render", True) else " (saved, not rendered)"))
    made, failed, renders = [], [], {}
    def write(i, idea):
        """One idea's title and script (+ what making it needs)."""
        step = lambda f, what: report(0.02 + 0.96 * ((i - 1) + f) / len(ideas), f"Video {i}/{len(ideas)}: {what}")  # noqa: E731
        tpl_id = idea.get("template") if idea.get("template") in templates.TEMPLATES else templates.DEFAULT
        tpl = templates.get(tpl_id)
        step(0.02, "picking the title")
        given = page_of(idea, base)
        # a mystery (part 6, case_file.kind_of before the shape is known): told with our own names, so its title never
        # has the idea's (the writer takes them out of the angle: llm_writer.generate_script); quiet, no brain rot
        named = case_file.unnamed(idea) if tpl_id == "method" else None
        mystery, named = bool(named), named or idea
        title = title_for(named, o, model, char, given)
        lo, hi = LENGTHS.get(spec.get("length"), tpl["lines"])
        rnd = idea.get("random")                     # a random video: its place, vibe and length (randomvid.py)
        if rnd:
            lo, hi = rnd["lines"]
        br_on = bool(spec.get("brainrot") or idea.get("brainrot")) and not mystery      # 🧠 brain rot mode (Settings tab)
        regs = list(idea.get("regulars") or spec.get("regulars") or [])  # a guest picked for this video (autopick)
        co = [str(c) for c in (idea.get("co_stars") or spec.get("co_stars") or []) if c]   # another main character
        if tpl_id in randomvid.NEEDS_CO_STAR and not co:     # a chat needs someone to talk to
            if tpl_id in PAIR_KINDS:                 # seated / dancing as a pair: another MAIN character only
                ids = autopick.co_star_ids(spec.get("character") or None)   # (a regular is a cast person - the
                if ids:                                                       # couch date sat her alone, 2026-12-06)
                    co = [random.choice(ids)]
                else:
                    tpl_id, tpl = templates.DEFAULT, templates.get(templates.DEFAULT)
            elif not regs:
                import weekly
                g = autopick.pick_guest(idea.get("topic", ""), weekly.regulars(), 100)
                if g:
                    regs = [g["id"]]
                else:
                    tpl_id, tpl = templates.DEFAULT, templates.get(templates.DEFAULT)
        reuse = idea.get("new_set") is False                             # auto-make: a fitting set, not a new one
        policy = "loose" if reuse else "reuse"
        set0 = "auto"
        if rnd:
            set0 = f"new:{rnd['scene']}"
            import autodirect
            import catalog
            # a ready-made place or a game map that fits is always used (match_set's "new" policy still
            # checks them); with reuse also any made set that fits loosely
            got = autodirect.match_set(rnd["scene"], catalog.all_sets(), "loose" if reuse else "new")
            set0 = got if not got.startswith("new:") else set0
            # the card's place was drawn at random, apart from the topic ("a busy train station" for a hair
            # video, production 2026-12-06): a place that fits the TITLE comes first when one exists
            try:
                fit, place = autodirect.auto_set(title, "loose", template=tpl_id)
            except Exception as exc:
                fit, place = "", ""
                print(f"  (no place from the title: {exc.__class__.__name__})")
            if fit and not str(fit).startswith("new:"):
                print(f"  place: {fit} fits '{title}' ({place}) - not the card's '{rnd['scene']}'")
                set0 = fit
                rnd = dict(rnd, scene=place or rnd["scene"])
        extra = (randomvid.extra(rnd) if rnd else
                 ((f"The video's angle: {idea['angle']}." if idea.get("angle") else "")
                  + (f" {spec['note']}" if spec.get("note") else "")))
        if regs and not co and tpl_id == "conversation":
            extra += f" The other character in the conversation is the regular +{regs[0]}."
        step(0.1, "writing the script")
        lines = random.randint(lo, hi)
        if best and not mystery:                     # made without you: another length only for a proven reason
            try:
                lines, why = autopick.learned_lines(tpl_id, lines, bool(co)) or (lines, "")
            except Exception as exc:
                why = f"the length stays as planned: your numbers couldn't be used ({exc.__class__.__name__}: {exc})"
            if why:
                print(f"[learn] {why}")
        r = call(base, "POST", "/api/ai/script", {
            "title": title, "set": set0, "scene_policy": policy,
            "character": spec.get("character") or "",
            "model": model, "lines": lines, "tone": rnd["tone"] if rnd else "", "co_stars": co,
            "template": tpl_id, "regulars": regs, "extra": extra.strip(),
            "source": given,
            "source_idea": bool(given and (given.get("idea") or given.get("how") == "found")),     # (a method story: not from it)
            "idea": case_file.idea_text(idea), "idea_where": idea.get("where") or "",     # (a mystery: case_file.kind_of)
            "brainrot": br_on,                       # the server picks the words from the bank
            **({"learn": True} if best else {}),     # your best scripts among its examples (examples.best)
            "cta": "auto"})                          # a comment keyword when Settings -> Posting -> 📸 Instagram says so
        if r.get("examples"):
            print("[learn] examples: " + ", ".join(r["examples"]))
        src = r.get("source")                        # what it was really written from; another one than given = found by the writer
        if src:
            same = given and (given.get("url") or "") == src["url"]
            src = r["source"] = {**(given if same else {"how": "found"}), **src}
        # the title is picked from the idea before the script; the script often goes its own (good) way - a
        # title that fits what's actually said (the user, 2026-12-15). The old one stays when nothing fits.
        # One that gives the ending away always goes (a part 2 keeps its video's title, which may be typed by hand).
        tells = not spec.get("variation_of") and llm.title_tells(title, r["script"])
        better = "" if title_fits(title, r["script"]) and not tells else llm.title_from_script(
            o["url"], model, char, r["script"], "" if tells else title, starts=title_forms.starts(tpl, last_titles()), hint=tpl.get("title_hint", ""))
        if better and not title_ok(better, idea, src, title):
            better = ""
        if tells and not better:                      # a plain title beats one that tells the ending
            better = next((t for t in llm.plain_titles(r["script"]) if title_ok(t, idea, src, title)), "What happens next?")
        if better and better != title:
            print(f"  title from the script: {better} (was: {title})")
            title = better
            if tells and r.get("cta"):                # the keyword came from the old title: "Comment NACHO..."
                import igreply
                old, new = igreply.cta_line(r["cta"]), {**r["cta"], "word": igreply.pick_word(title)}
                r = {**r, "cta": new, "script": r["script"].replace(old, igreply.cta_line(new))}
        print(f"\n== {i}. {title}  [{tpl['name']}, set {r.get('set')}"
              + (f", guest {', '.join(regs)}" if regs else "") + (f", with {', '.join(co)}" if co else "") + f"]\n{r['script']}")
        return {"i": i, "idea": idea, "title": title, "tpl_id": tpl_id, "rnd": rnd, "regs": regs, "co": co, "br_on": br_on,
                "policy": policy, "set0": set0, "r": r}

    def make(v):
        """The written video: its scene, shots, episode file and render."""
        i, idea, title, tpl_id, rnd, regs, co, br_on, policy, set0, r = (v[k] for k in (
            "i", "idea", "title", "tpl_id", "rnd", "regs", "co", "br_on", "policy", "set0", "r"))
        step = lambda f, what: report(0.02 + 0.96 * ((i - 1) + f) / len(ideas), f"Video {i}/{len(ideas)}: {what}")  # noqa: E731
        set_id, start = r["set"], None
        if rnd and set0.startswith("new:"):          # the set for the picked place, made from the title and the script
            step(0.3, "making the scene")
            idea_text = f"{rnd['scene']}. {title}. {' '.join((r.get('lines') or [])[:2])}"[:300]
            job = call(base, "POST", "/api/sets/generate", {"idea": idea_text, "where": "", "light": rnd["light"],
                                                             "style": rnd["style"]})
            set_id, start = (wait_job(base, job["id"]).get("result") or {}).get("set"), "front"
            if not set_id:
                raise RuntimeError("the scene was made but its id didn't come back - see the set job's log")
        step(0.5, "directing the shots")
        direct_req = {
            "script": r["script"], "set": set_id, "start": start, "cast": {}, "co_stars": co, "beat_words": 4,
            "brainrot": br_on,                       # the server uses brain rot mode's own cutting
            "beat_sets": [], "cast_ai": True, "scene_ai": True, "character": spec.get("character") or "",
            "title": title, "scene_policy": policy, "template": tpl_id, "shape": r.get("shape") or ""}
        if tpl_id == "method" and idea.get("staging"):
            direct_req["want_staging"] = idea["staging"]     # auto-make's spread (weekly.pick): taken when it fits
        if tpl_id == "method":                               # is it a Case File (case_file.kind_of), its keyword line
            direct_req.update(idea=case_file.idea_text(idea), idea_where=idea.get("where") or "", cta=r.get("cta"))
        if tpl_id == "method" and r.get("source"):           # its numbers may bring the desk (method.stage)
            direct_req["source"] = r["source"]
            direct_req["source_idea"] = bool(r["source"].get("idea") or r["source"].get("how") == "found")
        d = call(base, "POST", "/api/autodirect", direct_req)
        script = r["script"]
        # at most half of the titles ask (title_forms): changed only now, everything before and the fact check go by the question
        asked, last = title, last_titles()
        if title_forms.wanted(last) and tpl_id not in title_forms.ASKING_KINDS and not d.get("case_file") \
                and not autopick.by_hand(idea) and not spec.get("variation_of"):
            title = title_forms.restate(asked, last, lambda system, user: llm.chat(o["url"], model, system, user, 0.2, max_tokens=80),
                                        lambda t: title_ok(t, idea) and not llm.title_tells(t, script))
            if title != asked:
                title_forms.remember(title, asked)
                print(f"  title as a statement: {title} (was: {asked})")
        eid = f"{slug(title)[:40]}_{stamp}{i}"
        facts_cfg = S.load_settings()
        src = r.get("source")
        if spec.get("render", True) and FC.applies({"template": tpl_id, "source": src}, facts_cfg):
            # nobody reads the check before a video made without you renders: wrong facts are fixed first
            step(0.6, "checking the facts")
            res = FC.check_episode({"title": asked, "shots": d["shots"], "source": src}, FC.build_dir(ROOT / "episodes" / f"{eid}.json"))
            script2, n_fixed = FC.fix_lines(script, res, o, model, ep={"title": asked, "source": src})
            script2, n_guess = FC.guess_lines(script2, res, o, model, {"title": asked, "source": src})
            n_fixed += n_guess
            if n_fixed:
                script = "\n".join(llm_lines.drop_flat_bars(script2.split("\n")))      # (a line with a value may be gone)
                d = call(base, "POST", "/api/autodirect", {**direct_req, "script": script})
        ep = {"title": title, "set": d["set"], "start": d["start"], "shots": d["shots"], "script": script,
              "template": tpl_id, "idea": idea.get("id"),
              "set_style": rnd["style"] if rnd else (spec.get("set_style") or "base"),
              "batch": {"id": stamp, "part": v.get("part", i), "of": best or len(ideas), "topic": idea.get("topic"),
                        **({"auto": True} if best else {}),
                        **({"examples": r["examples"]} if r.get("examples") else {})}}      # the Videos page's 🎬 Batch pill
        if src:
            ep["source"] = src
        ep.update({k: d[k] for k in ("shape", "staging", "staging_scores", "drift", "dress", "neon", "desk_news", "case_file") if k in d})     # a method video's
        co = d.get("co_stars") or co             # + your characters the script names ("Rosie: ...")
        if co:
            ep["co_stars"] = co                    # run_episode loads their profiles (resolve_co_stars)
        if br_on:
            ep["brainrot"] = True                  # one-word captions at render (run_episode.py)
        if best and not br_on and facts_cfg["captions"].get("mode") != "off" \
                and autopick.wants_sentences(tpl_id, autopick.recent_videos(auto=True)):
            ep["captions"] = {**facts_cfg["captions"], "style": "build"}   # all of them: server.remember_look leaves a video's own alone
        if d.get("captions"):                       # the Void (method.void): quiet, plain captions
            ep["captions"] = {**facts_cfg["captions"], **d["captions"]}
        if spec.get("calendar"):                    # auto-make: on the post calendar once it's rendered
            ep["to_calendar"] = spec["calendar"]    # (schedule_web.after_render, the next free time slot)
            ep["calendar_skip_warn"] = bool(spec.get("calendar_skip_warn", True))
        if r.get("hook_style"):
            ep["hook_style"] = r["hook_style"]      # the writer's opening (Stats: which hooks work)
        if r.get("cta"):
            ep["cta"] = dict(r["cta"])              # the comment keyword (igreply answers it)
        if spec.get("variation_of"):              # 🔁 a part 2 / another kind of video of an earlier one
            ep.pop("batch")
            ep["variation_of"] = spec["variation_of"]
        if not idea.get("id"):
            ep.pop("idea")
        if spec.get("character"):
            ep["character"] = spec["character"]
        cast = d.get("cast") or {}
        for rid in regs:                                # regulars are played by their own actor
            if rid in cast:
                cast[rid].update(type="person", actor=rid)
        if cast:
            ep["cast"] = cast
        if ep.get("cta") and ep["cta"]["gift"] == "text" and not ep["cta"]["message"]:
            import dm_secret
            ep["cta"].update(message=dm_secret.write(ep, eid), ai=True)     # what the DM tells, written from the final script
        call(base, "PUT", f"/api/episodes/{eid}", ep)
        if spec.get("render", True):
            job = call(base, "POST", "/api/render", {"id": eid, "fresh_voice": False, "reuse_frames": False})
            renders[eid] = job.get("id")
            print(f"  saved as {eid}, render job {job.get('id')} queued")
        else:
            print(f"  saved as {eid} (open it from the Videos page's ✏️ Edit after a render, or Custom Video)")
        made.append(eid)
        step(1.0, "done")

    def tried(fn, *a):
        """fn(*a), or None when it failed: the next idea still gets its video."""
        idea = a[0]["idea"] if isinstance(a[0], dict) else a[1]
        try:
            return fn(*a)
        except Exception as exc:
            failed.append(idea.get("topic", "?"))
            print(f"  !! '{idea.get('topic')}' failed: {exc.__class__.__name__}: {str(exc)[:200]}")

    if best:
        written = [v for v in (tried(write, i, idea) for i, idea in enumerate(ideas, 1)) if v]
        for part, v in enumerate(choose(written, best, base, o, model, autopick.recent_kinds()), 1):
            tried(make, dict(v, part=part))
    else:
        for i, idea in enumerate(ideas, 1):
            v = tried(write, i, idea)
            if v:
                tried(make, v)
    report(1.0, "All videos queued" if spec.get("render", True) else "All videos saved")
    print(f"\nDone: {len(made)} video(s) " + ("queued to render - they appear on the Videos page as they finish."
                                             if spec.get("render", True) else "saved.")
          + (f" Failed: {', '.join(failed)}." if failed else ""))
    if spec.get("drafts") and renders:
        drafts(base, renders)
    if failed and not made:
        sys.exit("No video could be made - see above.")


def drafts(base, renders, wait=4 * 3600):
    """The weekly plan: as each render finishes, a Postiz draft for it (captions written by the studio, as on the
    Videos page). Drafts only - nothing is scheduled or published."""
    print(f"\nWaiting for {len(renders)} render(s) to make the Postiz drafts...")
    left, t0 = dict(renders), awake.clock()
    while left and awake.clock() - t0 < wait:
        for eid, jid in list(left.items()):
            try:
                st = call(base, "GET", f"/api/jobs/{jid}?from=0")["status"]
            except Exception:
                continue
            if st in ("done", "failed"):
                left.pop(eid)
                if st == "failed":
                    print(f"  {eid}: the render failed - no draft")
                    continue
                try:
                    call(base, "POST", "/api/postiz/draft", {"video": eid_key(eid)})
                    print(f"  {eid}: Postiz draft queued")
                except Exception as exc:
                    print(f"  {eid}: couldn't make the draft ({exc.__class__.__name__}: {str(exc)[:120]})")
        if left:
            time.sleep(20)
    if left:
        print(f"  gave up waiting for: {', '.join(left)}")


def eid_key(eid):
    """The Videos page key of an episode (its slug, like run_episode names the mp4)."""
    import re
    return re.sub(r"[^a-z0-9]+", "_", eid.lower()).strip("_") or "episode"     # = run_episode.slug


if __name__ == "__main__":
    main(sys.argv[1])
