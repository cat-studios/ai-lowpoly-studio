"""The "little secret" a comment keyword promises (igreply's gift "text"): a few playful sentences the main character tells
in the DM, about that video's own story. `write` always answers: the AI's (llm routing), else one of SECRETS.
Only the video's title and script go to the AI, never anything of the person who commented."""
import hashlib
import re
from urllib.error import HTTPError

import catalog
import ideas
import llm
import settings as S
import templates
from llm_lines import is_explicit, is_hate

LIMIT = 90                      # seconds this PC's Ollama may take for one answer
SCRIPT = 3500                   # characters of the script the AI reads
SIZE = (60, 300)
LEAD = "🤫 The secret: "         # the DM starts with it, so nobody asks "is that the secret?"

SECRETS = """\
I said my first line to a completely empty room, waited for applause, and then clapped for myself. It was a standing ovation.
Before we filmed this I practised looking surprised in a spoon. The spoon has seen things it can never unsee.
I forgot my last line, so I just smiled until somebody turned the camera off. Everyone called it a brave artistic choice.
There was a snack just outside the picture the whole time. Every time I look thoughtful in this video, I am looking at the snack.
I did this whole video with one sock on. The other sock knows what it did.
I told everyone I did this in one take. The bin full of other takes has agreed to stay quiet.
Right after the video ended I took a bow, hit my head on the camera and apologised to it. We are still not speaking.
I wrote my lines on my hand and then washed my hands. Most of what you heard was pure panic with good posture.
The dramatic pause in this video was not acting. I was trying very hard not to sneeze.
When the camera stopped I kept talking for ages. Nobody told me. It was my best work and it is gone forever.
I waved goodbye to the camera when we finished. Then I felt bad for the lamp, so I waved at the lamp as well.
I have a lucky outfit for filming. It is this one, it is always this one, and it is starting to ask for days off.
My serious face in this video is just me trying to remember if I left the kettle on. I had. The kettle is fine, but it is disappointed.
After this video I gave myself an award. The ceremony was short, the speech was not, and I cried twice.
I asked for a stunt double for the part where I stand still. They said no, so I did all my own standing.
I blamed the wind for a noise in this video. We were nowhere near any wind. Please take this to your grave.
I watched this video back and got jealous of the girl in it. She looked like she knew what she was talking about.
Somebody shouted my name while we filmed and I hid behind the camera for no reason at all. I still do not know what I am guilty of.
I bribed myself with cake to finish this one. I ate the cake before we started, so I was basically working for free.
I was told to act natural, and I have never been so confused in my life. What you saw was my fourth best natural.
I keep a list of people who watched to the very end. It is a very short list and it has a little heart on it. You are on it.
The moment the camera was off I lay down on the floor and called it a meeting. It was my most productive one all week.
I promised to put everything back where I found it. I put everything back where I would have liked to find it.
My plan was to look mysterious for this whole video. I lasted one second, and I was blinking for most of it.
""".splitlines()

SYSTEM = """You are {name}, the star of short silly videos. {about}
At the end of a video you promised the viewers a little secret. Now you write that secret, a private message to somebody who has just watched the video.

A good secret is a confession about the main thing of THIS video that turns it around: it was your own fault all along, you secretly kept it, you did the opposite of what you said, or it came back to you right after the video ended.

Examples, for OTHER videos (never use their things):
- a video about a haunted toaster: "The toaster was never haunted. I hid in the cupboard and did the voice, and then I got too scared of my own voice to come out."
- a video about training a houseplant: "The plant won. After the video I noticed that I was the one who sits, stays and gets watered on Tuesdays."
- a video about a museum at night: "I did put the crown back, exactly like I said. I just didn't mention that I wore it to lunch first, and to the dentist."

Rules:
- 2 or 3 short sentences, 80 to 220 characters. "I" is you. Plain words, the way a friend texts, said dry and calm.
- It is about the video's main thing or person, by name, so it fits no other video.
- One idea only: the first sentence confesses, the last one is the funny consequence of exactly that. Somebody who reads it once gets it. Stop at the joke: nothing after it like oh dear, so silly or whoops.
- Keep to what is possible in the video's story. No new characters, no random props, no glitter, no hair, no costumes.
- It is only about you and your silly day. Never teach anything or say how the real world works: no facts, numbers, studies, history, prices or advice.
- No real people, no brands. Nothing sexual, cruel or sad.
- Never promise anything more: no next video, no other message, no link, no question.
- If the video teaches something, that stays true: never say you made it up or got it wrong, and leave its facts, names and places out. Confess something silly about yourself instead: why you really wanted to know, or what you did with it at home.
- You have hands and human skin, no paws and no fur.
- Don't repeat a line from the video. No "nya" or other cat noises, no emojis, hashtags, brackets, quotation marks or exclamation marks.{lang}

Write four different secrets, the funniest one first. Answer as JSON: {{"secrets": ["...", "...", "...", "..."]}}"""

CLAIMS = re.compile(r"(?i)\d|%|\b(?:stud(?:y|ies)|scientists?|researche?r?s?|experts?|statistics?|percent|hundreds?|thousands?|"
                    r"[mb]illions?|according to|did you know|proven|in fact|fun fact)\b")
DENIES = re.compile(r"(?i)\b(?:ma[dk]e (?:\w+ ){0,4}up|made-up|invented|fake[ds]?|lied|gimmick|hoax|not true|isn'?t true|wasn'?t true|not real)\b")
MORE = re.compile(r"(?i)https?:|www\.|\.(?:com|net|org|io)\b|[@#]\w|\b(?:next (?:video|time|episode)|stay tuned|part (?:two|2)|"
                  r"follow me|subscribe|comment|link|i'?ll (?:tell|send|show) you|more secrets|coming soon|to be continued)\b")


def problem(text, script="", english=True):
    """Why this can't be sent as a secret ("" = fine)."""
    if not isinstance(text, str):
        return "not a text"
    if not SIZE[0] <= len(text) <= SIZE[1]:
        return f"{len(text)} characters"
    if len(re.findall(r"[.!?\u2026]+(?=\s|$)", text)) > 4:
        return "too many sentences"
    if re.search(r"[\[\]{}<>()*_]", text):
        return "brackets or formatting"
    if CLAIMS.search(text):
        return "sounds like a fact"
    if MORE.search(text):
        return "a link or a promise"
    if is_hate(text) or is_explicit(text):
        return "hate or explicit"
    if why := ideas.name_problem(text):
        return why
    if english and not re.search(r"\b(?:I|my|me)\b", re.split(r"(?<=[.!?])\s", text)[0]):
        return "not a confession"
    if re.search(r"(?i)\bmy (?:paws?|fur|whiskers|tail)\b", text):
        return "she isn't a real cat"
    said = " ".join(re.findall(r"\w+", script.lower()))
    if any(len(s.split()) > 4 and " ".join(re.findall(r"\w+", s.lower())) in said for s in re.split(r"(?<=[.!?])\s+", text)):
        return "a line of the video"
    return ""


def real_thing(text, ep):
    """Why a video with real facts can't have this secret: it takes a fact back, or names somebody or something real."""
    if not templates.wants_facts(ep.get("template")):
        return ""
    if DENIES.search(text):
        return "takes back what the video said"
    known = " ".join([*re.findall(r"(?m)^(?:\s*\[[^\]]*\])*\s*([\w' .-]{1,30}):\s", str(ep.get("script") or "")),
                      *(ep.get("cast") or {}), *(ep.get("co_stars") or []), "I Mom Dad"]).lower().split()
    names = re.findall(r"(?<=[a-z,;:'\u2018\u201c] )[A-Z]\w+", text) + re.findall(r"(?<=[a-z] ['\u2018\u201c\"])[A-Z]\w+", text)
    odd = next((n for n in names if n.lower() not in known), "")
    return f"a name in a fact video ({odd})" if odd else ""


def told(ep):
    """The script as the viewer heard it: names stay, [directions] and the keyword line go."""
    lines = str(ep.get("script") or "").splitlines() or [s.get("line_src") or s.get("line") or "" for s in ep.get("shots") or []]
    lines = [re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", " ", str(ln))).strip() for ln in lines]
    return "\n".join(ln for ln in lines if ln and not re.search(r"\bcomment [A-Z0-9]{2,}\b", ln, re.I))[:SCRIPT]


def fallback(key):
    """One of SECRETS, the same one for the same video."""
    return SECRETS[int(hashlib.sha1(str(key).encode()).hexdigest(), 16) % len(SECRETS)]


def write(ep, key, log=print):
    """The secret of a video. Never raises, never empty."""
    try:
        cfg = S.load_settings()
        lang = str(ep.get("language") or cfg.get("language") or "en")
        name = (catalog.LANGUAGES.get(lang) or {}).get("name")
        if (text := ask(ep, cfg, name if name != "English" else "", log)):
            return LEAD + text if lang == "en" else "🤫 " + text
    except (SystemExit, Exception) as exc:
        log(f"[secret] {key}: no AI ({exc.__class__.__name__}: {str(exc)[:100]}), one of the built-in secrets")
    return LEAD + fallback(key)


def ask(ep, cfg, lang="", log=print):
    script, o = told(ep), cfg["ollama"]
    if not script:
        return ""
    char = S.load_character(ep.get("character") or cfg["active_character"])
    system = SYSTEM.format(name=char["name"], about=str(char.get("about") or "").strip()[:400],
                           lang=f"\n- Write it in {lang}." if lang else "")
    video = f"The video: {ep.get('title') or ''}\n\n{script}"
    with llm.limit(LIMIT):
        for temperature in (0.9, 0.7):
            try:
                r = llm.chat_json(o["url"], o["model"], system, video, temperature, max_tokens=700)
            except (HTTPError, ValueError) as exc:           # broken JSON, or Ollama just busy with another model: once more
                log(f"[secret] {exc.__class__.__name__}: {str(exc)[:100]}")
                continue
            got = r.get("secrets") if isinstance(r, dict) else None
            for text in got if isinstance(got, list) else []:
                text = tidy(text) if isinstance(text, str) else text
                why = problem(text, script, not lang) or real_thing(text, ep)
                if not why:
                    return text
                log(f"[secret] not used, {why}")
    return ""


def tidy(text):
    """Without formatting, cat noises and the ", oh dear" the small model hangs on a joke."""
    text = re.sub(r"\*(\w[^*]*)\*", r"\1", re.sub(r"\s+", " ", text))
    text = re.sub(r"(?i),?\s*\bnya+h?\b", "", text).strip().strip('"\u201c\u201d')
    return re.sub(r"(?i),? (?:oh dear|oh my|w?oops|silly me|naturally|honestly|(?:it'?s )?so (?:silly|sparkly|embarrassing|funny|helpful))([.!]*)$", r"\1", text)
