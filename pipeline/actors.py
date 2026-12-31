"""
Actors: the extra people (and things with people's shapes) that appear in scenes - a store clerk, a customer,
Generic male / female. They are NOT main characters: those live in assets/characters (the catgirl and co-stars).

An actor is one JSON file in assets/actors/<id>.json:
    name        "Store clerk"
    role        "store clerk"             what they are - matched against cast names (+clerk, +store_clerk)
    description "behind the counter, polo shirt, tired smile"   (fed to the script AI and shown on the page)
    kind        "generic"  - the studio's own body, dressed with `look` (hair, skin, dress, pants, shoes...)
                "rigged"   - a rigged .blend (e.g. one made with prepare_character.py); animated like a character
                "imported" - a real model from an imported pack (assets/imported); without a skeleton it moves as a whole
    look        {...}      generic only: colours, see blender_build.DEFAULT_LOOK
    model       rigged only: path relative to the project, e.g. assets/characters/pokemon.blend
    model_id    imported only: the imported model's id (assets/imported/index.json)
    height      metres (generic: the body's height factor, 1.0 = average adult)
    personality how they talk and act ("grumpy, says 'back in my day'") - the script writer reads it
    regular     true = a recurring cast member: offered in Custom Video's Idea step, and the writer knows them
    catchphrase what they always say ("Back in my day...") - the writer has them say it once
    gag         a running gag ("always losing her glasses") - the writer works it in
    history     what they said in their last videos, kept by the render (remember) - the writer may call back
    voice       their own voice (kept when the actor is edited, so a regular always sounds the same)
    builtin     true for Generic male / female, which always exist (not stored as a file)

Deleting an actor moves its file to assets/actors/.trash - nothing is hard-deleted.
"""
import json
import re
import time
from pathlib import Path

import shown  # noqa: E402
import imported as IMP

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "assets" / "actors"
TRASH = DIR / ".trash"
KINDS = ("generic", "rigged", "imported")
GENERIC_ID = "generic_human"
# every actor speaks with this cheap generic voice unless their file names another one
ACTOR_VOICE = {"engine": "edge", "name": "en-US-EricNeural", "rate": "+0%", "pitch": "+0Hz"}
NOISE = {"the", "a", "an", "of", "and", "with", "in", "on", "at", "one", "some", "person", "people", "actor"}

# role words -> which kind of voice a generic actor gets (a voice set on the actor always wins)
FEMALE_WORDS = set("""mom mum mother mama mommy grandma granny grandmother nana sister sis aunt auntie woman women lady
girl girls wife bride daughter queen princess witch waitress actress nun mrs miss ms she her female girlfriend
""".split())
MALE_WORDS = set("""dad father papa daddy grandpa grandfather brother bro uncle man men guy gentleman boy boys husband
groom son king prince wizard waiter actor mr sir he him male boyfriend dude lad fella mister""".split())
# first names that say it too: the coin toss gave Mark a woman's voice and Noelle a man's (2026-12-16)
FEMALE_NAMES = set("""alice alyson amy anna anne barbara becky betty brenda carol chloe clara debbie diane donna dorothy ella emily emma
fiona gina hannah helen jane janet jen jennifer jenny jess jessica julia julie karen kate katie kelly laura linda
lisa lucy luna maria martha mary megan mia mina molly nancy nina olivia pam rachel rosie sally sandra sara sarah
sharon sophie stacy susan tina vicky wendy zoe noelle susie
""".split())
MALE_NAMES = set("""adam andrew ben bernard bjorn bob brian carl dan daniel dave david eli elias ethan finn frank fred gary george
greg harry henry jack jake james jasper jeff jim joe john josh kenji kevin leo liam luke marco marcus mark matt mathew
matthew merlin mike nick oliver oscar paul pete peter phil remy rob robert ryan sean simon steve ted tim toby tom tony
victor walter will
""".split())
CHILD_WORDS = set("kid kids child children baby toddler little tiny boy girl son daughter".split())
OLD_WORDS = set("grandma granny grandmother nana grandpa grandfather old elderly".split())
ROLE_VOICES = {   # many per kind (+ a little pitch / speed of their own): cast people rarely sound alike
    "female": ["en-US-JennyNeural", "en-US-AriaNeural", "en-US-MichelleNeural", "en-GB-SoniaNeural", "en-US-AvaNeural",
               "en-US-EmmaNeural", "en-GB-LibbyNeural", "en-AU-NatashaNeural", "en-CA-ClaraNeural", "en-IE-EmilyNeural",
               "en-NZ-MollyNeural"],
    "male": ["en-US-EricNeural", "en-US-GuyNeural", "en-US-ChristopherNeural", "en-GB-RyanNeural", "en-US-AndrewNeural",
             "en-US-BrianNeural", "en-US-SteffanNeural", "en-GB-ThomasNeural", "en-IE-ConnorNeural",
             "en-NZ-MitchellNeural", "en-CA-LiamNeural"],
    "old_female": ["en-GB-SoniaNeural"], "old_male": ["en-US-RogerNeural"],
    "girl": ["en-GB-MaisieNeural"], "boy": ["en-GB-MaisieNeural"],
}


def _seed(name):
    import hashlib
    return int(hashlib.md5(str(name).lower().encode()).hexdigest()[:8], 16)


NOT_MAN = {"human", "humans", "german", "germans", "shaman", "roman", "romans", "caiman", "ottoman", "talisman",
           "superhuman", "cayman", "doberman", "batman", "pacman", "walkman", "omen", "amen", "ramen", "semen", "women"}


def person_gender(name, looks="", look=None):
    """"female" / "male" for a cast person the studio body plays: their words ("mom", "dude"), else the look they
    were dressed in (trousers = a man), else a fixed coin toss by name - so the same person always gets the same
    clothes, hair and voice (the user, 2026-12-14: generic people all sounded alike and many looked feminine)."""
    ws = set(re.split(r"[^a-z]+", f"{name} {looks}".lower().replace("_", " ")))
    female, male = ws & FEMALE_WORDS, ws & MALE_WORDS
    female |= {w for w in ws if re.fullmatch(r"\w+wom[ae]n", w)}                  # policewoman
    male |= {w for w in ws if re.fullmatch(r"\w+m[ae]n", w) and not w.endswith(("woman", "women"))   # mailman
             and w not in NOT_MAN}
    if female or male:
        return "female" if len(female) >= len(male) else "male"
    called = set(re.split(r"[^a-z]+", str(name).lower()))        # (not the looks: "a mark on his chin")
    if called & (FEMALE_NAMES | MALE_NAMES):
        return "female" if called & FEMALE_NAMES else "male"
    if look:
        return "male" if look.get("pants") else "female"
    return ("female", "male")[_seed(name) % 2]


def role_voice(name, looks="", voice=None, look=None):
    """The voice a cast person speaks with. An actor's own voice (anything but the generic default) wins; otherwise
    their name and description pick a female/male/child/elderly Edge voice ("mom" no longer sounds like a man).
    `look` = they're the studio body in that look (a generic actor): no gender words -> the look's / a coin toss's,
    and each gets their own voice from the pool with a little pitch and speed of their own."""
    voice = dict(voice or ACTOR_VOICE)
    if voice != ACTOR_VOICE:
        return voice
    ws = set(re.split(r"[^a-z]+", f"{name} {looks}".lower().replace("_", " ")))
    female, male = ws & FEMALE_WORDS, ws & MALE_WORDS
    if not female and not male and look is None:
        return voice                                 # an imported / rigged model: its voice isn't guessed
    kind = person_gender(name, looks, look)
    if ws & OLD_WORDS:
        kind = "old_" + kind
    elif ws & CHILD_WORDS:
        kind = "girl" if kind == "female" else "boy"
    pool = ROLE_VOICES[kind]
    if look is None:
        pick = pool[sum(map(ord, str(name))) % len(pool)]
        return {**voice, "name": pick, "pitch": "+10Hz" if kind == "boy" else "+0Hz"}
    k = _seed(name)
    pitch = (k >> 8) % 13 - 6 + (10 if kind == "boy" else 0)          # -6..+6 Hz
    rate = (k >> 16) % 13 - 6                                          # -6..+6 %
    return {**voice, "name": pool[k % len(pool)], "pitch": f"{pitch:+d}Hz", "rate": f"{rate:+d}%"}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text or "").lower()).strip("_")[:48]


def words(text):
    return {w for w in re.split(r"[^a-z0-9]+", str(text or "").lower()) if w and w not in NOISE and len(w) > 1}


# the built-in stand-ins (the user, 2026-12-14: "Generic Male and Female instead [of Generic human] ... randomize how
# they look"): anyone no actor of yours plays is one of these two, in colours of their own (run_episode.person_look,
# by name) and a voice of their own (role_voice). "generic_human" (older videos) still resolves - to the male one.
GENERIC_MALE, GENERIC_FEMALE = "generic_male", "generic_female"
BUILTINS = [
    {"id": GENERIC_MALE, "name": "Generic male", "role": "man", "kind": "generic", "builtin": True,
     "description": "The studio's own body as a man, in random colours. Plays any man nobody else matches.",
     "look": {}, "card_look": {"dress": "#4a6fa5", "pants": "#2b2f3a", "hair": "#3a2d2a"},
     "height": 1.0, "voice": dict(ACTOR_VOICE)},
    {"id": GENERIC_FEMALE, "name": "Generic female", "role": "woman", "kind": "generic", "builtin": True,
     "description": "The studio's own body as a woman, in random colours. Plays any woman nobody else matches.",
     "look": {}, "card_look": {"dress": "#c4577a", "skirt": True, "hair": "#6a3a2a"},
     "height": 1.0, "voice": dict(ACTOR_VOICE)},
]
BUILTIN = BUILTINS[0]          # (older callers)
BUILTIN_IDS = {GENERIC_ID, GENERIC_MALE, GENERIC_FEMALE}


def _load(path):
    try:
        rec = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    rec["id"] = path.stem
    rec.setdefault("kind", "generic")
    rec.setdefault("name", path.stem.replace("_", " ").title())
    rec.setdefault("role", "")
    rec.setdefault("description", "")
    rec.setdefault("look", {})
    rec.setdefault("height", 1.0)
    rec.setdefault("voice", dict(ACTOR_VOICE))
    rec.setdefault("personality", "")
    rec.setdefault("regular", False)
    rec.setdefault("catchphrase", "")
    rec.setdefault("gag", "")
    rec.setdefault("history", [])
    rec["builtin"] = False
    if rec.pop("clothes_at", None) != _made(rec.get("model")):
        rec.pop("clothes", None)                          # that answer was about another model in this place
    return rec


def _made(model):
    """When this .blend was made (ns), or None."""
    try:
        return (ROOT / model).stat().st_mtime_ns if model else None
    except OSError:
        return None


def said(model):
    """The user's answer for a rigged actor's .blend: it has clothes (True), it's a base (False), None = not said, or two actors differ."""
    path = str(model).replace("\\", "/")
    got = {a["clothes"] for a in all_actors() if a.get("model") == path and isinstance(a.get("clothes"), bool)}
    return got.pop() if len(got) == 1 else None


def all_actors():
    """Built-in first, then the saved actors by name."""
    out = [dict(b) for b in BUILTINS]
    if DIR.exists():
        saved = [a for a in (_load(p) for p in sorted(DIR.glob("*.json"))) if a]
        out += sorted(saved, key=lambda a: a["name"].lower())
    return out


def get(aid):
    if aid == GENERIC_ID:                              # the old single built-in
        return dict(BUILTINS[0])
    for a in all_actors():
        if a["id"] == aid:
            return a
    return None


# words that say "a person" and nothing about the role: never enough to cast one of your models ("+old_man" is not
# Paul the business man; "business_man" matches him by "business")
PLAIN_PEOPLE = {"man", "men", "woman", "women", "guy", "guys", "lady", "ladies", "boy", "girl", "kid", "dude", "person",
                "human", "someone", "somebody", "stranger", "worker", "workers", "employee", "staff"}


def _tags(a):
    """The words that cast an actor: its name and role, plus the other words for that role (autopick.GUEST_TOPICS'
    groups: "Construction" is also a worker / builder)."""
    import autopick
    own = words(a.get("name")) | words(a.get("role"))
    for group in autopick.GUEST_TOPICS:
        if own & set(group.split()):
            own |= set(group.split())
    return own - PLAIN_PEOPLE


def pick(who, explicit=None, looks="", person=False):
    """The actor for a cast name: the one named by `explicit`, else the one whose name or role matches the
    cast name (at least half its words), else Generic male / female when `person` is true, else None."""
    if explicit:
        return get(explicit)
    want = words(who) - PLAIN_PEOPLE
    head = [w for w in re.split(r"[^a-z0-9]+", str(who or "").lower()) if w in want][-1:]
    best, best_ratio = None, 0.0
    for a in all_actors():
        # the name's last word is the thing itself: "beach_towel" is a towel, never the Beach Dude (2026-12-12)
        if a.get("builtin") or not want or not set(head) & _tags(a):
            continue
        ratio = len(want & _tags(a)) / len(want)
        if ratio >= 0.5 and ratio > best_ratio:
            best, best_ratio = a, ratio
    if best:
        return best
    return side_character(who, looks) if person else None


def model_choices():
    """Everything an actor can be made from: rigged .blend files, and ready imported models."""
    import settings as S
    main = S.load_settings().get("active_character", "catgirl")   # the main character's models are not actors
    rigs = []
    for folder in (ROOT / "assets" / "characters", DIR / "rigs"):
        if folder.exists():
            for p in sorted(folder.glob("*.blend")):
                if folder.name == "characters" and (p.stem.startswith(main) or re.search(r"-\d{8}-\d{6}$", p.stem)):
                    continue                  # (the second: a model somebody had before, it may be a base without clothes)
                pic = folder / f"{p.stem}.preview.png"
                img = ("/charimg/" if folder.name == "characters" else "/actorimg/") + f"{p.stem}.preview.png"
                rigs.append({"path": str(p.relative_to(ROOT)).replace("\\", "/"), "name": p.stem.replace("_", " "),
                             "source": "character" if folder.name == "characters" else "actor rig",
                             "preview": f"{img}?v={int(pic.stat().st_mtime)}" if shown.own_picture(p, pic, ROOT, said(p.relative_to(ROOT))) else None})
    imported = []
    cats = IMP.category_map()                 # the same categories as Assets -> Imported (the picker's chips)
    for pack in IMP.packs():
        for m in pack.get("models", []):
            if m.get("status") == "ok":
                imported.append({"id": m["id"], "name": m["name"], "pack": pack["name"],
                                 "category": cats.get(m["id"], "Unknown"),
                                 "height": m.get("height"), "preview": m.get("preview")})
    return {"rigs": rigs, "imported": imported}


def imported_def(actor):
    """The prop definition for an imported actor (it is placed like a prop, so it goes through the set code)."""
    import imported
    d = imported.model_def(actor.get("model_id", ""), kind="actor_" + actor["id"], looks=actor.get("role", ""))
    if d:
        d["person"] = True                        # p_model lowers the arms of a T-posed person model
        d["still"] = imported.category_map().get(actor.get("model_id")) not in imported.LIVING    # a table, a wall
    return d


def save(data, aid=None):
    """Create or update an actor. The id comes from the name for new actors."""
    kind = str(data.get("kind") or "generic")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    name = str(data.get("name") or "").strip()[:60]
    if not name:
        raise ValueError("give the actor a name")
    if kind == "rigged" and not str(data.get("model") or "").endswith(".blend"):
        raise ValueError("pick a rigged .blend model for this actor")
    if kind == "imported" and not data.get("model_id"):
        raise ValueError("pick an imported model for this actor")
    aid = aid or slug(name) or f"actor_{int(time.time())}"
    if aid in BUILTIN_IDS:
        raise ValueError("that name is reserved for the built-in generic actors")
    rec = {"name": name, "role": str(data.get("role") or "").strip()[:60],
           "description": str(data.get("description") or "").strip()[:600], "kind": kind,
           "height": round(max(0.5, min(1.6, float(data.get("height") or 1.0))), 2),
           "personality": str(data.get("personality") or "").strip()[:300], "regular": bool(data.get("regular")),
           "catchphrase": str(data.get("catchphrase") or "").strip()[:120], "gag": str(data.get("gag") or "").strip()[:200]}
    for k in ("from_video",):
        if data.get(k):
            rec[k] = str(data[k])[:80]
    old = get(aid) if aid else None
    if old and old.get("history"):
        rec["history"] = old["history"]                   # the render keeps it - an edit doesn't wipe it
    v = data.get("voice")
    if isinstance(v, dict) and v.get("engine"):
        rec["voice"] = {**ACTOR_VOICE, **{k: str(x) for k, x in v.items()}}
    elif old and isinstance(old.get("voice"), dict):
        rec["voice"] = old["voice"]                       # the form doesn't send it: a regular keeps their voice
        if old.get("from_video") and "from_video" not in rec:
            rec["from_video"] = old["from_video"]
    else:
        rec["voice"] = dict(ACTOR_VOICE)
    if kind == "generic":
        rec["look"] = {k: str(v)[:9] for k, v in (data.get("look") or {}).items() if isinstance(v, str)}
    if kind == "rigged":
        rec["model"] = str(data["model"]).replace("\\", "/")
        if not (ROOT / rec["model"]).exists():
            raise ValueError(f"model not found: {rec['model']}")
        clothes = data["clothes"] if "clothes" in data else old.get("clothes") if old and old.get("model") == rec["model"] else None
        if isinstance(clothes, bool):                     # the user's answer, about the model as it is now (closet.base_of)
            rec["clothes"], rec["clothes_at"] = clothes, _made(rec["model"])
    if kind == "imported":
        rec["model_id"] = str(data["model_id"])
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f"{aid}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return {**rec, "id": aid, "builtin": False}


def side_character(who, looks=""):
    """The built-in Generic male / female for a cast person no actor's role matches ("a grumpy neighbour"): the
    gender from their words, else a coin toss by name (person_gender) - the same name always gets the same one.
    run_episode gives them random colours. (Until 2026-12-14 one of YOUR generic actors stood in - Customer, Store
    clerk; now those only play their own role.)"""
    return dict(BUILTINS[0] if person_gender(who, looks) == "male" else BUILTINS[1])


def regulars():
    """The recurring cast: saved actors marked regular (Custom Video offers them, the writer knows them)."""
    return [a for a in all_actors() if a.get("regular") and not a.get("builtin")]


def writer_note(ids):
    """What the script writer is told about the regulars picked for a video ("" when none)."""
    picked = [a for a in (get(i) for i in ids or []) if a and not a.get("builtin")]
    if not picked:
        return ""
    def one(a):
        bits = [f"{a['name']} (+{a['id']})" + (f" - {a['role']}" if a.get("role") else "")
                + (f", {a['personality']}" if a.get("personality") else "")
                + (f" ({a['description'][:120]})" if a.get("description") else "")]
        if a.get("catchphrase"):
            bits.append(f"their catchphrase, said once: \"{a['catchphrase']}\"")
        if a.get("gag"):
            bits.append(f"running gag: {a['gag']}")
        last = (a.get("history") or [])[-1:]
        if last and last[0].get("title"):     # not their words: the writer copied them ("does it cut hair?" in 3 videos)
            bits.append(f"last seen in the video \"{last[0]['title']}\"")
        return "; ".join(bits)
    who = " | ".join(one(a) for a in picked)
    return ("Regulars of the show who come back in these videos - use ALL of them: " + who + ". Bring each one in "
            "with a + and their exact id ([+<their id> enter]) on their first line, give each at least one line of their own "
            "(every line they say starts with their name and a colon), and keep them in character.")


HISTORY_KEEP = 4


def remember(ep, log=print):
    """After a render: what each regular said in it (their own 'Name:' lines), kept on their actor (the last
    HISTORY_KEEP videos), so the next script can call back to it."""
    cast = ep.get("cast") or {}
    for who, info in cast.items():
        aid = (info or {}).get("actor")
        a = get(aid) if aid else None
        if not a or a.get("builtin") or not a.get("regular"):
            continue
        said = {}                               # beats of one script line are one line again
        for i, s in enumerate(ep.get("shots") or []):
            x = str(s.get("line_src") or s.get("line") or "").strip()
            if x and s.get("speaker") == who:
                g = s.get("beat_group")
                said.setdefault(("g", g) if g is not None else ("s", i), []).append(x)
        lines = [" ".join(v) for v in said.values()][:4]
        if not lines:
            continue
        path = DIR / f"{aid}.json"
        try:
            rec = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        hist = [h for h in rec.get("history") or [] if h.get("title") != ep.get("title")]
        hist.append({"title": str(ep.get("title") or "")[:80], "lines": lines, "time": int(time.time())})
        rec["history"] = hist[-HISTORY_KEEP:]
        path.write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
        log(f"  regular {a['name']}: remembered {len(lines)} line(s) for next time")


def from_cast(who, info, name="", episode=""):
    """An actor from a cast member of a rendered video (build/<name>/resolved.json): the same body, colours,
    height and voice next time. A person played by an imported model stays that model."""
    info = info or {}
    data = {"name": name or who.replace("_", " ").title(), "role": who.replace("_", " "),
            "description": str(info.get("looks") or "")[:600], "regular": True, "from_video": episode}
    d = info.get("def") or {}
    if info.get("actor") and info["actor"] not in BUILTIN_IDS and get(info["actor"]):
        base = get(info["actor"])                        # already played by one of your actors: copy it
        data.update(kind=base["kind"], look=base.get("look") or {}, height=base.get("height", 1.0))
        for k in ("model", "model_id"):
            if base.get(k):
                data[k] = base[k]
    elif isinstance(d.get("model"), dict) and d["model"].get("id"):
        data.update(kind="imported", model_id=d["model"]["id"])     # an imported person (or thing) played them
    else:                                                # the studio's own body: its colours and build
        data.update(kind="generic", look={k: v for k, v in (info.get("look") or {}).items() if isinstance(v, str)},
                    height=float(info.get("height") or 1.0))
    data["voice"] = role_voice(who, info.get("looks") or "", info.get("voice"))
    return save(data)


def remove(aid):
    if aid in BUILTIN_IDS:
        raise ValueError("the built-in generic actors can't be removed")
    src = DIR / f"{aid}.json"
    if not src.exists():
        raise ValueError("no such actor")
    TRASH.mkdir(parents=True, exist_ok=True)
    src.replace(TRASH / f"{aid}-{time.strftime('%Y%m%d-%H%M%S')}.json")
