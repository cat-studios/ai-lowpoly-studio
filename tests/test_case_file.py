"""Part 6 Case File: which videos, how they end, a claim's two signs; no bar at the top any more (2027-01-01, the user).
python -m unittest discover tests"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web"), str(ROOT / "tests")]
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
from test_desk_draw import OLD_TIMING, ass, desk_ep, events, old_eps, plain  # noqa: E402

STYLES = ("pixel", "phrase", "boxed", "highlight", "gradient", "game", "build")


def busy_ep():
    """Everything that sits at the top at once: a status tag, a phone banner (her texts), a title."""
    ep = old_eps()[0]
    ep["shots"][1]["hud"] = [{"kind": "status", "parts": ["NIGHT 1 OK", "NIGHT 2"]}]
    ep["shots"][2]["texts"] = ["you up?"]
    return ep


BRANDS = [{"watermark": "@owl", "watermark_corner": "bottom-right", "end_text": "FOLLOW"},
          {"watermark": "@owl", "watermark_corner": "under-captions"}, {"watermark": "@owl", "watermark_corner": "top-left"},
          {"watermark": "@owl", "watermark_corner": "top-right"}]


def all_hashes():
    out = {}
    for i, (ep, brand) in enumerate(zip([*old_eps(), busy_ep()], BRANDS)):
        for st in STYLES:
            t, _ = ass(ep, style=st, brand=brand, timing=OLD_TIMING)
            out[f"{i}:{st}"] = hashlib.sha256(t.encode()).hexdigest()[:16]
    for i, brand in enumerate(BRANDS):
        t, _ = ass(desk_ep(), brand=brand)
        out[f"desk:{i}"] = hashlib.sha256(t.encode()).hexdigest()[:16]
    return out


# taken from the code before part 6 A (2026-12-19)
SNAPSHOT = {"0:pixel": "a01389a4f5e77914", "0:phrase": "55d1f0f81e3bc13f", "0:boxed": "8f6fd08afb88baa4", "0:highlight": "d5f8936fa86a2cd3", "0:gradient": "4f133f36c6316a85", "0:game": "d3471b17ad4be10f", "0:build": "72e825452237da43",
            "1:pixel": "f414665592e0fd08", "1:phrase": "3f7beea0064a0304", "1:boxed": "e3db21e821b953e5", "1:highlight": "05f57ff7876b7448", "1:gradient": "c70fed2be2a1b988", "1:game": "a1e1dd16951d4676", "1:build": "07ee2520df6ae5b6",
            "2:pixel": "70413bf7711c89e5", "2:phrase": "b6ba13e74be8c516", "2:boxed": "d4575cc675a4bf5e", "2:highlight": "ec54954cfbd88745", "2:gradient": "570039e4c7d9bde0", "2:game": "bd69bd45a90614d2", "2:build": "a9dea24de0790254",
            "3:pixel": "72d33a51d66a7b54", "3:phrase": "dafb1aea7729f6b0", "3:boxed": "58ab5d899ba8586d", "3:highlight": "093e00b8beadb5e8", "3:gradient": "2e02c7ac7f85c26c", "3:game": "dc04a5e38a34357c", "3:build": "101c12a701869cae",
            "desk:0": "1ef19a9c0af1b401", "desk:1": "e934bd636442fe14", "desk:2": "deca48f7ec4cefcc", "desk:3": "0bc6f39c3fc7b321"}


class Unchanged(unittest.TestCase):
    def test_every_style_and_the_desk_byte_for_byte(self):
        self.assertEqual(all_hashes(), SNAPSHOT)


import case_file  # noqa: E402
import server  # noqa: E402

CASE = {"kind": "claim", "no": 11, "chapters": ["THE CLAIM", "WHAT WE KNOW", "THE CATCH"], "ending": "signs",
        "signs": ["YES", "NO"]}


def pos_y(ln):
    return int(re.search(r"\\pos\((-?\d+),(-?\d+)\)", ln)[2])


def font_size(ln):
    return int(re.search(r"\\fs(\d+)", ln)[1])


def remember(ep, d):
    """server.remember_look on a file, settings fixed (no random look): -> the file's bytes after."""
    cfg = json.loads(json.dumps(S.DEFAULTS))
    cfg["looks_random"] = []
    p = Path(d) / f"e{len(list(Path(d).glob('e*.json')))}.json"
    p.write_text(json.dumps(ep), encoding="utf-8")
    with mock.patch.object(S, "load_settings", return_value=cfg):
        server.remember_look(p)
    return p


class NoBar(unittest.TestCase):
    def test_a_mystery_has_the_same_text_on_screen_as_any_video(self):
        """An old episode's number and chapters included: title, overlays, watermark, captions stand where they always do."""
        for brand in BRANDS:
            for st in STYLES:
                plain_ep = busy_ep()
                mystery = {**busy_ep(), "case_file": dict(CASE, kind="mystery", ending="scare", signs=None), "character": {"name": "Lavender"}}
                plain_ep["character"] = {"name": "Lavender"}
                self.assertEqual(ass(mystery, style=st, brand=brand, timing=OLD_TIMING), ass(plain_ep, style=st, brand=brand, timing=OLD_TIMING), st)

    def test_what_the_first_render_writes_is_as_before(self):
        """Bytes written by remember_look for an episode: hashes from the code before part 6 A."""
        with tempfile.TemporaryDirectory() as d:
            got = [hashlib.sha256(remember(ep, Path(d)).read_bytes()).hexdigest()[:16] for ep in (
                {"title": "Owls", "template": "method", "shots": [{"line": "Hi."}]},
                {"title": "Owls", "template": "method", "look": {}, "captions": {}, "branding": {}, "shots": [{"line": "Hi."}]})]
        self.assertEqual(got, ["4684522abe9bf9f7", "d46940f599892119"])

    def test_text_only(self):
        self.assertIn("case_file", R.PICTURE_SKIP)
        js = (ROOT / "web" / "js" / "vtimeline.js").read_text(encoding="utf-8")
        for name in ("VT_SKIP_TOP", "VT_DIRECTED"):
            self.assertIn('"case_file"', re.search(name + r" = \[[^\]]*\]", js)[0], name)


# ---- B1: which videos are a Case File, and their chapters ----

import method  # noqa: E402

# Production's ideas (2026-12-19) that a horror / mystery word or a horror subreddit brings near a Case File: topic,
# angle (the idea's own one-line summary, no post text), its subreddit (only horror and real-case ones), its old kind (a stand-in for the shape the method
# would pick: SHAPE_OF) and what kind_of must say (STORY_TOO: what a story shape must still say). Written before MYSTERY_RX. Real cases (r/UnresolvedMysteries), a real
# TV show, science and history are no Case File; nosleep / scarystories story prompts are.
SHAPE_OF = {"mini_story": "story", "what_if": "story", "guess_what": "story", "pov": "story", "gadget_story": "story",
            "conversation": "conversation"}          # every other kind: an explainer
PRODUCTION = [
    ("Nocturne Episodes", "Exploring the appeal of dark and suspenseful narratives.", "", "quick_facts", None),
    ("Cave Exploration Horror", "What terrifying discovery could drive a lifelong spelunker to quit?", "r/nosleep", "mini_story", "mystery"),
    ("Missing Person Returns", "Explore the unsettling implications of someone returning drastically changed.", "r/nosleep", "mini_story", "mystery"),
    ("Estate Cleanout Note", "The mystery behind a cryptic note found during a house cleanout.", "r/nosleep", "mini_story", "mystery"),
    ("Sleeping Wrong", "The unsettling feeling of waking up and questioning your reality.", "r/scarystories", "mini_story", "mystery"),
    ("John Lennon & League of Legends", "Exploring the surprising connections between a music legend and a game character.", "", "mini_story", None),
    ("Fiber Optic Cable Installation", "Demonstrate the correct way to install fiber optic cables to avoid damage.", "", "how_it_works", None),
    ("Rolls-Royce Silver Ghost", "How did the last Silver Ghost change automotive design?", "", "how_it_works", None),
    ("Creepy oil painting", "What secrets does this unsettling painting hide?", "r/creepy", "quick_facts", None),
    ("Mysterious forest trail", "What's the story behind a trail that shouldn't exist?", "r/nosleep", "mini_story", "mystery"),
    ("Demon King's misunderstanding", "What if a powerful character was just misunderstood?", "", "mini_story", None),
    ("Forests and global heating", "How do tree rings reveal forest responses to climate change?", "", "how_it_works", None),
    ("Self-Moving Lip Balm", "Could everyday objects spontaneously move on their own?", "r/Glitch_in_the_Matrix", "what_if", None),
    ("Dog Teleportation", "Could a dog genuinely teleport, or is something else at play?", "r/Glitch_in_the_Matrix", "what_if", None),
    ("Forbidden Shed Mystery", "What secrets lie hidden within a landlord's off-limits shed?", "r/nosleep", "mini_story", "mystery"),
    ("Bra wearing and sagging", "Debunking myths about bra wearing and long-term effects.", "", "myth_or_fact", None),
    ("Boombox Xbox Series X Cooling", "Demonstrating how a unique design prevents overheating.", "", "how_it_works", None),
    ("Primus' Beaver Costumes", "The bizarre and unsettling story behind a band's music video.", "r/creepy", "quick_facts", None),
    ("Biblical Star of Bethlehem", "Could astronomy explain the legendary Star of Bethlehem?", "", "myth_or_fact", None),
    ("Open D&D World", "Explain the process of worldbuilding for a tabletop RPG campaign.", "", "how_it_works", None),
    ("Vanishing Ring", "Explore the physics behind a sudden, inexplicable disappearance.", "r/Glitch_in_the_Matrix", "what_if", "mystery"),
    ("Shadow libraries: how they work", "A simplified look at how these digital archives function.", "", "how_it_works", None),
    ("Forgotten Mr. Pickles", "Explore the unsettling mystery of a forgotten, possibly supernatural, pet.", "r/nosleep", "mini_story", "mystery"),
    ("Cast Iron Pizza", "Demonstrate the surprisingly simple method of making pizza in a cast iron skillet.", "", "how_it_works", None),
    ("Unexplained Creepy Experiences", "Investigate a personal, unsettling experience that defies logical explanation.", "r/creepy", "mini_story", "mystery"),
    ("Impossible Animals", "Visually demonstrate the challenges of combining animal features.", "", "quick_facts", None),
    ("Creepy Appalachian Mountains", "Present common folklore and unexplained phenomena of the region.", "r/creepy", "mini_story", "mystery"),
    ("Oscar Isaac's Frankenstein", "Discuss the legacy of Frankenstein and its recurring themes in modern art.", "", "quick_facts", None),
    ("Shared childhood memory gaps", "What if your family history feels incomplete?", "r/Glitch_in_the_Matrix", "what_if", None),
    ("Voice from Under Bed", "Explore the psychological phenomenon of auditory hallucinations and their potential causes", "r/scarystories", "deep_theory", None),
    ("Vanishing Attic", "What if a room simply disappeared from reality?", "", "what_if", None),
    ("Hitchhiking Adventure", "What dangers did hitchhikers face?", "r/scarystories", "mini_story", None),
    ("Gentoo Installation", "Humorously depict the chaotic experience of setting up a complex operating system.", "", "mini_story", None),
    ("Reappearing sticker", "Explore a strange, unexplained glitch in reality.", "r/Glitch_in_the_Matrix", "quick_facts", None),
    ("Camp Nocturne story", "A chilling first-person account of a summer camp experience.", "r/nosleep", "mini_story", "mystery"),
    ("A horror TV show from the nineties", "Recalling a bizarre reality show with a spooky twist.", "", "mini_story", None),
    ("Strange radio signal from star", "Exploring the possibility of an alien world and the mystery of the signal.", "", "quick_facts", None),
    ("Project Blue Book UFOs", "How the US government investigated UFOs.", "", "how_it_works", None),
    ("Creepy Screw Sculptures", "What inspires unsettling artistic creations?", "r/creepy", "quick_facts", None),
    ("High School Friendships", "What qualities define a true friend?", "r/scarystories", "mini_story", None),
    ("Mysterious radio station", "What happens when a soothing radio broadcast starts playing on a seemingly random frequency?", "r/nosleep", "mini_story", "mystery"),
    ("Chicken and broccoli stir fry", "A simple cooking demonstration with a focus on the delicious sauce.", "", "quick_facts", None),
    ("Haunting Meow", "A short, unsettling story about a persistent, inexplicable sound.", "r/scarystories", "mini_story", "mystery"),
    ("Adirondack Mural", "Uncover the story behind a unique mural created in a U.S. government work camp.", "", "quick_facts", None),
    ("Roof crisis", "The unexpected kindness during a moment of despair.", "r/nosleep", "mini_story", None),
    ("Creepy path", "What's at the end of that unsettling trail?", "r/creepy", "mini_story", "mystery"),
    ("Missing Ranger", "A mysterious encounter in the woods reveals a hidden secret.", "r/nosleep", "mini_story", "mystery"),
    ("Crucifixion darkness", "Could the darkness at Jesus' crucifixion have been a solar eclipse?", "", "myth_or_fact", None),
    ("Village that locks its doors", "What if your Minecraft world was real?", "r/scarystories", "what_if", None),
    ("Unexplored Earth's depths", "Present intriguing mysteries hidden beneath our feet.", "", "quick_facts", None),
    ("Vitamin supplements", "Debunk common myths about the effectiveness of vitamin pills.", "", "myth_or_fact", None),
    ("Skeletal Remains Mystery", "Investigate the puzzling case of a man found with surgical history.", "r/UnresolvedMysteries", "mini_story", None),
    ("Office Christmas Party", "A spooky mystery unfolds at a corporate holiday event.", "r/nosleep", "mini_story", "mystery"),
    ("AI brain implants", "What if you couldn't disconnect from an AI brain implant?", "r/nosleep", "what_if", None),
    ("The fountain game", "A darkly humorous exploration of repetitive actions and observation.", "", "mini_story", None),
    ("Match of the Century", "Recount the historical significance of a legendary rugby game.", "", "quick_facts", None),
    ("Spider Strength Dynamics", "Debunk the myth about spider strength in a humorous way.", "", "myth_or_fact", None),
    ("The Red Scarf Rule", "Why wearing red makes her look angry instead of cute.", "", "myth_or_fact", None),
    ("The D-D Fuel Mix-Up", "She demonstrates the right fuel mix.", "", "how_it_works", None),
    ("The Coolant Leak Mystery", "A catgirl investigates why her house always smells like burnt metal.", "", "mini_story", None),
    ("space mysteries", "how exactly does the human body survive getting hit by invisible waves from space?", "", "how_it_works", None),
    ("Hellsing Versions", "does reading the manga actually matter more than watching the anime?", "", "conversation", None),
    ("The Moving Chair", "A spooky mystery about an invisible guest who only rearranges furniture.", "r/scarystories", "guess_what", "mystery"),
    ("Chased from Milwaukee", "What if a local chase became the most legendary event in town?", "", "quick_facts", None),
    ("the stealth jet", "how a plane can fly silently and disappear from radar instantly", "", "mini_story", None),
    ("The Electric Dolphin", "A spooky tale of a patient who felt like he was made of static electricity.", "r/scarystories", "mini_story", "mystery"),
    ("Spooky Silence", "Exploring the unnerving physics of a room where sound disappears.", "r/scarystories", "what_if", "mystery"),
    ("The Rental Car Radio", "A spooky dialogue between a driver and his mysterious radio static.", "r/nosleep", "conversation", None),
    ("Construction Workers", "The strange physics and psychology of building things from scratch.", "", "how_it_works", None),
    ("Cookie Cake", "the weird science of baking a giant cookie cake", "", "gadget_story", None),
    ("Mystery Virus", "why your nose runs when you least expect it", "", "quick_facts", None),
    ("Cow Dating Horse", "A weird love story between two very different species.", "", "mini_story", None),
    ("gotham chess bot", "is the new chess bot actually terrifying?", "", "deep_theory", None),
    ("the carina nebula", "why webb sees heavyweight stars as misty ghosts", "", "how_it_works", None),
    ("minecraft", "a creeper sent to test your patience", "", "pov", None),
]
# the AI may tell anything as a story: these stay out then too (and real cases, with or without a year)
STORY_TOO = [("Rolls-Royce Silver Ghost", "How did the last Silver Ghost change automotive design?", ""),
             ("Mystery Virus", "why your nose runs when you least expect it", ""),
             ("space mysteries", "how exactly does the human body survive getting hit by invisible waves from space?", ""),
             ("Primus' Beaver Costumes", "The bizarre and unsettling story behind a band's music video.", "r/creepy"),
             ("The Disappearance of the Sodder Children", "", ""), ("The Dyatlov Pass mystery", "", ""),
             ("The vanishing of Flight 19", "", ""), ("The haunted Lizzie Borden house", "", ""),
             ("Amelia Earhart's disappearance", "", ""), ("The death of the lighthouse keeper", "eerie", "r/nosleep")]
# part 4's ten topics, as the method should stage them (spec): none is a mystery, the bra question is a claim
TEN = [("The first moons found outside our solar system", "explainer", "desk", None),
       ("New euro banknotes", "explainer", "desk", None),
       ("Does skipping the bra change your chest?", "explainer", "stage", "claim"),
       ("Why is the Roman telescope called that?", "explainer", "stage", None),
       ("How a phone chip works like a laptop's", "explainer", "stage", None),
       ("Someone keeps moving my chair", "story", "on_location", None),
       ("How the first underground train worked", "explainer", "on_location", None),
       ("A room so quiet it scares you", "story", "on_location", None),
       ("What is a tsundere?", "explainer", "together", None),
       ("A bird killed my controller", "fakeout", "face_to_face", None)]


def kind_for(topic, angle, where, kind):
    shape = SHAPE_OF.get(kind, "explainer")
    staging = "stage" if shape == "explainer" else "on_location"
    return case_file.kind_of(topic, f"{topic} - {angle}", shape, staging, where)


class Choosing(unittest.TestCase):
    def test_production_ideas(self):
        got = [(t, kind_for(t, a, w, k)) for t, a, w, k, _ in PRODUCTION]
        self.assertEqual(got, [(t, want) for t, *_, want in PRODUCTION])

    def test_story_shape_false_mysteries_and_real_cases(self):
        for t, angle, where in STORY_TOO:
            for staging in ("on_location", "face_to_face"):
                self.assertIsNone(case_file.kind_of(t, f"{t} - {angle}" if angle else t, "story", staging, where), t)

    def test_disappearances_only_from_a_horror_subreddit(self):
        self.assertIsNone(case_file.kind_of("The vanishing hiker", "", "story", "on_location"))
        self.assertIsNone(case_file.kind_of("A mystery at sea", "", "story", "on_location"))
        self.assertEqual(case_file.kind_of("The vanishing hiker", "", "story", "on_location", "r/nosleep"), "mystery")
        self.assertEqual(case_file.kind_of("The vanishing hiker", "", "story", "on_location", was="mystery"), "mystery")

    def test_horrified_terrified_and_doubles_only_from_a_horror_subreddit(self):
        for t in ("What I saw horrified me", "A horrific smell", "The terrifying neighbour", "It terrified my cat", "My doppelganger waved", "Two Doppelgängers"):
            self.assertIsNone(case_file.kind_of(t, "", "story", "on_location"), t)
            self.assertEqual(case_file.kind_of(t, "", "story", "on_location", "r/nosleep"), "mystery", t)
        for t in ("A terrific day", "It went terrifically"):
            self.assertIsNone(case_file.kind_of(t, "", "story", "on_location", "r/nosleep"), t)

    def test_title_case_titles_are_no_names(self):
        for t in ("The Haunting of the Old Mill", "The Ghost in the Attic Window", "Who Keeps Knocking at the Door?",
                  "Something Under the Bed Moves"):
            self.assertEqual(case_file.kind_of(t, "", "story", "on_location"), "mystery", t)
        self.assertEqual(case_file.kind_of("Voice from Under Bed", "Voice from Under Bed - Explore the psychological "
                                           "phenomenon of auditory hallucinations", "story", "on_location",
                                           "r/scarystories"), "mystery")
        self.assertEqual(case_file.kind_of("The Haunted Lizzie Borden House", "", "story", "on_location"), "mystery")  # (the cost)
        self.assertIsNone(case_file.kind_of("The haunted Lizzie Borden house", "", "story", "on_location"))

    def test_dates_are_no_names(self):
        for t in ("I heard eerie knocking on Christmas Eve", "The ghost that comes every Friday Night",
                  "A creepy call in late October"):
            self.assertEqual(case_file.kind_of(t, "", "story", "on_location"), "mystery", t)

    def test_media_words_in_the_idea_only_when_clear(self):
        for angle in ("An eerie series of knocks at 3am", "a creepy band of light under the door"):
            self.assertEqual(case_file.kind_of("The knocking", f"The knocking - {angle}", "story", "on_location",
                                               "r/nosleep"), "mystery", angle)
        self.assertIsNone(case_file.kind_of("The knocking", "The knocking - an eerie tv show", "story", "on_location",
                                            "r/nosleep"))
        self.assertIsNone(case_file.kind_of("The creepy band", "", "story", "on_location"))

    def test_the_idea_topic_counts_like_the_title(self):
        """batch.py asks with the topic as title, the writer with the real title: both see the topic."""
        idea = "Haunting Meow - A short story about a persistent sound."
        self.assertEqual(case_file.kind_of("Haunting Meow", idea, "story", "on_location"), "mystery")
        self.assertEqual(case_file.kind_of("What is that sound at 3 am?", idea, "story", "on_location"), "mystery")
        self.assertIsNone(case_file.kind_of("What is that sound at 3 am?", "Cats - a sound", "story", "on_location"))

    def test_the_ten_topics(self):
        for title, shape, staging, want in TEN:
            self.assertEqual(case_file.kind_of(title, "", shape, staging), want, title)

    def test_claims(self):
        for t in ("Is coffee bad for cats?", "Can cats see in the dark?", "True or false: cats hate water",
                  "Myth or fact: goldfish forget", "Do onions make you cry for real?"):
            self.assertEqual(case_file.kind_of(t, "", "explainer", "stage"), "claim", t)
            self.assertIsNone(case_file.kind_of(t, "", "explainer", "on_location"), t)     # only on the Stage
            self.assertIsNone(case_file.kind_of(t, "", "story", "stage"), t)               # only an explainer
        for t in ("Why is the sky blue?", "How do cats purr", "Is it true", "Coffee is bad?",
                  "Did you know octopuses have three hearts?", "Do you know how magnets work?", "Can we talk about socks?",
                  "Can someone explain taxes?"):
            self.assertIsNone(case_file.kind_of(t, "", "explainer", "stage"), t)

    def test_mysteries(self):
        for t in ("The haunted bakery", "Who keeps knocking at 3 am?", "Something under my bed", "A strange noise in the attic"):
            self.assertEqual(case_file.kind_of(t, "", "story", "on_location"), "mystery", t)
            self.assertEqual(case_file.kind_of(t, "", "story", "face_to_face"), "mystery", t)
            for shape in ("fakeout", "list", "conversation", "explainer"):
                self.assertIsNone(case_file.kind_of(t, "", shape, "on_location"), (t, shape))
            self.assertIsNone(case_file.kind_of(t, "", "story", "stage"), t)

    def test_a_horror_subreddit_alone_is_not_enough(self):
        self.assertIsNone(case_file.kind_of("Roof crisis", "Roof crisis - kindness in despair", "story", "on_location", "r/nosleep"))
        self.assertEqual(case_file.kind_of("Roof crisis", "Roof crisis - an eerie stranger", "story", "on_location", "r/nosleep"),
                         "mystery")
        self.assertIsNone(case_file.kind_of("Roof crisis", "Roof crisis - an eerie stranger", "story", "on_location", ""))

    def test_real_cases_never(self):
        for where in ("r/UnresolvedMysteries", "r/LetsNotMeet", "r/unresolvedmysteries"):
            self.assertIsNone(case_file.kind_of("The haunted cabin", "creepy", "story", "on_location", where), where)
        for t in ("The hikers who vanished in 1959", "The 1987 lake murders mystery", "Who killed them in 2003? A mystery"):
            self.assertIsNone(case_file.kind_of(t, "", "story", "on_location"), t)

    def test_never_at_the_desk_or_together(self):
        for staging in ("desk", "together"):
            self.assertIsNone(case_file.kind_of("The haunted bakery", "", "story", staging))
            self.assertIsNone(case_file.kind_of("Is coffee bad for cats?", "", "explainer", staging))

    def test_kept_when_directed_again(self):
        # the idea that made it a mystery is gone in a later session: the saved kind stays while shape and staging allow it
        self.assertEqual(case_file.kind_of("The note in the drawer", "", "story", "on_location", was="mystery"), "mystery")
        self.assertIsNone(case_file.kind_of("The note in the drawer", "", "story", "stage", was="mystery"))
        self.assertIsNone(case_file.kind_of("The note in the drawer", "", "explainer", "stage", was="mystery"))
        self.assertIsNone(case_file.kind_of("The note in the drawer", "", "story", "on_location", was="claim"))


CLAIM_LINES = ["Does skipping the bra change your chest?", "People say it makes things sag.", "Some say it is healthier.",
               "Doctors looked at this in small studies.", "But the studies were tiny and short.",
               "Skin and age matter much more.", "Gravity wins either way.", "My verdict: it changes nothing.",
               "So what do you think, yes or no?"]
MYSTERY_LINES = ["They say the old mill still hums at night.", "A girl named Wren went there alone.",
                 "The door was open and the lights were on.", "She heard knocking in the walls.",
                 "Then the knocking followed her home.", "It came from under her floor each night.",
                 "But the knocking was coming from inside her own room.", "She moved away the next day.",
                 "The new owners hear it too.", "And they say it is still knocking..."]


def shots_of(lines, cta_line=None):
    shots = [{"line": ln, "camera": "waist"} for ln in lines]
    if cta_line:
        shots.append({"line": cta_line})
    return shots


class Ending(unittest.TestCase):
    def test_how_it_ends(self):
        shut = MYSTERY_LINES[:-1] + ["She never went back."]
        for kind, lines, keyword, want in (("claim", CLAIM_LINES, None, ("signs", ["YES", "NO"])), ("claim", CLAIM_LINES, "GRAVITY", ("keyword", ["YES", "NO"])),
                                           ("mystery", MYSTERY_LINES, None, ("open", None)), ("mystery", shut, None, ("scare", None)),
                                           ("mystery", shut, "MILL", ("open", None)), ("mystery", [], None, ("scare", None))):
            cf = case_file.plan(kind, shots_of(lines, keyword and f"Comment {keyword} for more!"), {"word": keyword} if keyword else {})
            self.assertEqual(cf, {"kind": kind, "ending": want[0], "signs": want[1]}, (kind, keyword))


def direct(script, title, staging, shape="story", **b):
    """make_web.direct_script for a method video with the idea it came from (b: idea, idea_where, cta, case_file)."""
    import make_web
    import test_method_direct as TM
    req = {"script": script, "set": "auto", "title": title, "template": "method", "shape": shape, "cast": {}, **b}
    with mock.patch("llm.chat_json", TM.fake_ai(jobs=["her"] * 12, picks={})), \
            mock.patch.object(method, "last_staging", return_value=""), \
            mock.patch.object(make_web.S, "load_character", return_value={"name": "Mika"}), \
            mock.patch.object(method, "pick_staging", return_value=staging), mock.patch("builtins.print"):
        return make_web.direct_script(req, "reuse", True)[:2]


class Finish(unittest.TestCase):
    # make_web.direct_script of method videos that aren't a Case File, taken before part 6 B (0bd05a3), and on
    # 2026-12-25 with the staging's own cameras first (cams_first; without it they are still the same)
    SNAPSHOT = {"stage|story|My lazy cat": "cd2e30869fefeb74",
                "stage|story|Why is the night so dark?": "cd2e30869fefeb74",
                "stage|explainer|How my cat sleeps 16 hours": "0b8d0f28cf64a079",
                "on_location|story|My lazy cat": "3bced64bbd03decf",
                "on_location|explainer|Does my cat sleep 16 hours?": "9be05b211c238938",
                "on_location|story|Why is the night so dark?": "b5a3082a46004ad6",
                "on_location|explainer|How my cat sleeps 16 hours": "9be05b211c238938",
                "face_to_face|story|My lazy cat": "fde3b7780e5da6b2",
                "face_to_face|explainer|Does my cat sleep 16 hours?": "66456b98fbb928e8",
                "face_to_face|story|Why is the night so dark?": "fde3b7780e5da6b2",
                "together|story|My lazy cat": "8fe77d45102eda93",
                "together|explainer|Does my cat sleep 16 hours?": "a0fd1aa1616f0164",
                "desk|story|My lazy cat": "7d459aeffe01d26b",
                "desk|explainer|Does my cat sleep 16 hours?": "4f6d187b1ae1d254"}

    def test_no_case_file_unchanged(self):
        import test_method_direct as TM
        for key, want in self.SNAPSHOT.items():
            st, shape, title = key.split("|")
            with TM.moods_as_before():
                res, pace = TM.run(staging=st, shape=shape, title=title)
            pace.pop("avoid")                        # (how the last videos on this PC opened)
            self.assertNotIn("case_file", res)
            res.pop("dress", None)                   # (part 7: things in her room On location, all else stays: test_dress.py)
            got = hashlib.sha256(json.dumps([res, pace], sort_keys=True, default=str).encode()).hexdigest()[:16]
            self.assertEqual(got, want, key)

    def test_a_claim_on_the_stage(self):
        res, _ = direct("\n".join(CLAIM_LINES), "Does skipping the bra change your chest?", "stage", "explainer")
        self.assertEqual(res["case_file"]["kind"], "claim")
        self.assertNotEqual(res.get("captions"), {"style": "phrase"})       # a claim keeps its look

    def test_the_idea_and_its_subreddit_reach_directing(self):
        script = "\n".join(MYSTERY_LINES[:6])
        res, _ = direct(script, "The old mill", "on_location", idea="The old mill - an eerie hum at night",
                        idea_where="r/nosleep")
        self.assertEqual(res["case_file"]["kind"], "mystery")
        res, _ = direct(script, "The old mill", "on_location", idea="The old mill - an eerie hum at night",
                        idea_where="r/LetsNotMeet")
        self.assertNotIn("case_file", res)
        res, _ = direct(script, "The old mill", "on_location")
        self.assertNotIn("case_file", res)
        res, _ = direct(script, "The old mill", "on_location", case_file={"kind": "mystery", "no": 4})   # directed again
        self.assertEqual(res["case_file"]["kind"], "mystery")
        res, _ = direct(script, "The old mill", "on_location", idea="The old mill - an eerie hum at night",
                        idea_where="r/nosleep", case_file=False)            # taken off in the editor: stays off
        self.assertIn("case_file", res)
        self.assertIsNone(res["case_file"])
        self.assertFalse(case_file.on({"case_file": None}))
        self.assertNotEqual(res.get("captions"), {"style": "phrase"})       # (and no mystery look)

    def test_desk_and_together_never(self):
        for st in ("desk", "together"):
            res, _ = direct("\n".join(CLAIM_LINES), "Does skipping the bra change your chest?", st, "explainer")
            self.assertNotIn("case_file", res, st)
            res, _ = direct("\n".join(MYSTERY_LINES), "The haunted mill", st)
            self.assertNotIn("case_file", res, st)

    def test_a_keyword_video_ends_on_its_keyword(self):
        script = "\n".join(CLAIM_LINES + ["Comment GRAVITY and I'll send you the facts!"])
        res, _ = direct(script, "Does skipping the bra change your chest?", "stage", "explainer", cta={"word": "GRAVITY"})
        self.assertEqual(res["case_file"]["ending"], "keyword")


class Copied(unittest.TestCase):
    """case_file goes wherever desk_news goes."""
    def test_text_only_and_copied(self):
        self.assertIn("case_file", R.PICTURE_SKIP)
        js = (ROOT / "web" / "js" / "create.js").read_text(encoding="utf-8")
        self.assertRegex(js, r'"desk_news", "case_file"\]')
        src = (ROOT / "pipeline" / "batch.py").read_text(encoding="utf-8")
        self.assertIn('"desk_news", "case_file")', src)


# ---- B2: mysteries are told as stories, with our own names, quiet and dark ----

class StripNames(unittest.TestCase):
    def test_strip_names(self):
        cases = {
            "Forgotten Mr. Pickles": "Forgotten",
            'The "Red Room" on the third floor': "The on the third floor",
            "Camp Nocturne story": "the camp story",
            "A night at Lake Wobegone": "A night at the lake",
            "Ghosts of Mount Hollow": "Ghosts of the mountain",
            "Ella's diary was still warm": "the diary was still warm",
            "Primus' Beaver Costumes": "the Beaver Costumes",
            "Explore the unsettling mystery of Dr. Hale's clinic": "Explore the unsettling mystery of the clinic",
            "Ella's Lake Doom": "the lake",                              # (no "the the")
            "Cave Exploration Horror": "Cave Exploration Horror",            # plain Title Case words stay
            "Mysterious forest trail": "Mysterious forest trail",
            "What's the story behind a trail that shouldn't exist?": "What's the story behind a trail that shouldn't exist?",
        }
        for text, want in cases.items():
            self.assertEqual(case_file.strip_names(text), want, text)

    def test_the_editors_dice_titles_never_carry_a_mysterys_names(self):     # (sub-part D: ideas_web)
        import ideas
        import ideas_web
        import llm
        spooky = {"id": "a", "topic": "Haunted Camp Nocturne", "angle": "Mr. Pickles walks at night", "where": "r/nosleep",
                  "titles": ["Who saw Mr. Pickles?"], "template": "what_if"}
        plain = {"id": "b", "topic": "Camp Nocturne prices", "angle": "", "titles": ["Is Camp Nocturne worth it?"],
                 "template": "what_if"}
        db = {"ideas": [spooky, plain]}
        self.assertEqual(case_file.unnamed(spooky)["titles"], [])                  # a named title is dropped
        self.assertEqual(case_file.unnamed({"topic": "Haunted house", "angle": "",
                                            "titles": ["Mr. Pickles?", "Mr. Pickles", "Who knocks at night?"]})["titles"],
                         ["Who knocks at night?"])
        self.assertIsNone(case_file.unnamed(plain))

        class H:
            path, sent = "/api/ideas/fresh?n=6", []

            def body_json(self):
                return {}

            def send_json(self, d, status=200):
                self.sent.append(d)
        seen = []
        with mock.patch.object(ideas, "load", return_value=db), mock.patch.object(ideas, "save"), \
                mock.patch.object(ideas, "fresh", return_value=[spooky, plain]), mock.patch.object(ideas, "stale", return_value=False), \
                mock.patch.object(llm, "generate_titles", lambda u, m, c, theme, n, **k: seen.append(theme) or [f"Mr. Pickles: {theme}"]):
            ideas_web.handle(H(), "GET", ["fresh"], submit=None, Job=None, root=ROOT, jobs={})
            ideas_web.handle(H(), "POST", ["a", "titles"], submit=None, Job=None, root=ROOT, jobs={})
            ideas_web.handle(H(), "POST", ["b", "titles"], submit=None, Job=None, root=ROOT, jobs={})
        fresh, a, b = H.sent
        self.assertEqual([it["titles"] for it in fresh["ideas"]], [[], plain["titles"]])
        self.assertEqual(seen, ["Haunted the camp - walks at night", "Camp Nocturne prices"])
        self.assertEqual(a["titles"], [])                                               # (a named one: dropped)
        self.assertEqual(b["titles"], ["Mr. Pickles: Camp Nocturne prices"])
        self.assertEqual(spooky["titles"], a["titles"])                                 # (kept with the idea as made)


def write_mystery(title, idea="", where="", shape="story", tone="funny"):
    import test_method_writer as TW
    return TW.write(title, shape, idea=idea, idea_where=where, tone=tone)


class Writer(unittest.TestCase):
    IDEA = "Forgotten Mr. Pickles - Explore the unsettling mystery of a forgotten, possibly supernatural, pet."

    def test_a_mystery_gets_the_rules_and_never_the_names(self):
        out, sent, report = write_mystery("Something under the stairs",
                                          f"{self.IDEA}", "r/nosleep")
        said = "\n".join(s + u for s, u in sent)
        self.assertIn(method.CASE_RULES, said)
        self.assertNotIn("Pickles", said)
        self.assertNotIn("Tone: funny", said)
        self.assertIn("Tone: quiet and eerie", said)

    def test_the_angle_in_the_notes_loses_its_names(self):
        import templates
        import test_method_writer as TW
        with mock.patch.dict(templates.TEMPLATES["method"], {"script": f"The video's angle: {self.IDEA}. She hates spiders."}):
            out, sent, report = TW.write("Something under the stairs", "story", idea=self.IDEA, idea_where="r/nosleep")
        said = "\n".join(s + u for s, u in sent)
        self.assertNotIn("Pickles", said)
        self.assertIn("She hates spiders.", said)              # your own note stays

    def test_a_scary_idea_is_never_a_joke(self):
        out, sent, report = write_mystery("Something under the stairs", self.IDEA, "r/nosleep", "fakeout")      # (what the AI would pick)
        self.assertTrue(any(method.CASE_RULES in s + u for s, u in sent))
        import test_method_writer as TW
        out, sent, _ = TW.write("The thing under the stairs", "fakeout", case="mystery")         # (opened again: the idea isn't known any more)
        self.assertTrue(any(method.CASE_RULES in s + u for s, u in sent))

    def test_an_old_kind_leaves_a_scary_idea_to_the_method(self):
        import random
        import weekly
        idea = {"id": "a", "topic": "The thing under the stairs", "angle": "something creepy waits there every night", "where": "r/nosleep", "source": "reddit"}
        for seed in range(30):
            with mock.patch.object(weekly, "unused", return_value=[dict(idea)]):
                got = weekly.pick({}, 1, rng=random.Random(seed), style="old")[0]
                self.assertNotEqual(got["topic"], idea["topic"], got["template"])
                self.assertEqual(weekly.pick({}, 1, rng=random.Random(seed), style="method", stagings=[])[0]["topic"], idea["topic"])

    def test_not_a_mystery_no_rules(self):
        for title, shape, idea, where in (("My lazy cat", "story", "", ""), ("My lazy cat", "fakeout", "", ""),
                                          ("A cosy bakery", "story", "A cosy bakery - warm bread", "r/nosleep")):
            out, sent, report = write_mystery(title, idea, where, shape)
            self.assertNotIn(method.CASE_RULES, "\n".join(s + u for s, u in sent), title)

    def test_writer_unchanged_without_a_mystery(self):
        import test_method_writer as TW
        # generate_script's prompts and lines, taken before part 6 B (0bd05a3), on 2026-12-25 without [medium] / [closeup],
        # and on 2027-01-01 with wink and eyeroll
        want = {"My lazy cat": ("story", "72722567ff040229"),
                "A room so quiet it scares you": ("story", "9967df1e2ee4e488"),
                "Why is the sky blue?": ("explainer", "320020c14699c16a"),      # (a claim has its rule: ClaimWriter)
                "The haunted bakery": ("fakeout", "8c0847c6aa15d98b")}
        for title, (shape, h) in want.items():
            out, sent, _ = TW.write(title, shape)
            self.assertEqual(hashlib.sha256(json.dumps([out, sent], sort_keys=True).encode()).hexdigest()[:16], h, title)


class ClaimWriter(unittest.TestCase):
    """A claim's writer is told to end on a question the signs can read."""
    def test_only_a_claim_gets_the_rule(self):
        import test_method_writer as TW
        src = {"url": "", "title": "Cats", "text": "Cats sleep a lot."}
        for title, shape, want in (("Is coffee bad for cats?", "explainer", True), ("Myth or fact: cats hate water", "explainer", True),
                                   ("Why is the sky blue?", "explainer", False), ("Is coffee bad for cats?", "story", False),
                                   ("Is coffee bad for cats?", "fakeout", False), ("The haunted bakery", "story", False)):
            for kw in ({}, {"src": src}, {"story": False}):  # (nothing found: a guess; a page; Story mode off)
                _, sent, _ = TW.write(title, shape, **kw)
                self.assertEqual(any(method.CLAIM_RULE in u for _, u in sent), want, (title, shape, kw))

    def test_the_words_it_asks_for_are_read_as_signs(self):
        asked = re.search(r'"([^"]+\?)"', method.CLAIM_RULE)[1]
        self.assertEqual(case_file.signs_of(asked), ["YES", "NO"])
        lines = CLAIM_LINES[:-1] + ["Did you believe that, " + asked]
        for cta_line, cta in ((None, {}), ("Comment GRAVITY and I'll send you the facts!", {"word": "GRAVITY"})):
            cf = case_file.plan("claim", shots_of(lines, cta_line), cta)
            self.assertEqual((cf["signs"], cf["ending"]), (["YES", "NO"], "keyword" if cta else "signs"))
        self.assertNotRegex(method.CLAIM_RULE, r"(?i)comment")       # (igreply.keyword_shots: "comment" + the word = the keyword line)


    def test_the_question_keeps_its_own_line(self):
        ask = "Did you believe it, yes or no?"
        for last, want in ((f"[medium] It isn't so. {ask}", ["[medium] It isn't so.", ask]), (f"[happy] {ask}", [f"[happy] {ask}"]),
                           ("[sad] It's a fruit. Were you wrong? Yes or no?", ["[sad] It's a fruit.", "Were you wrong? Yes or no?"]),
                           ("Coffee is bad for cats.", ["Coffee is bad for cats."])):
            self.assertEqual(method.own_question(["One.", last]), ["One."] + want)
            self.assertEqual(method.own_question(method.own_question(["One.", last])), ["One."] + want)
        self.assertEqual(method.own_question(["One.", ask, "So, yes or no?"]), ["One.", "So, yes or no?"])      # never two
        self.assertFalse(method.asks(["Why are bananas that yellow, yes or no?"]))

    def test_a_title_with_its_own_answers_has_no_yes_or_no(self):
        for t in ("Is a tomato a fruit or a vegetable?", "Are cats or dogs smarter?"):
            self.assertEqual(method.claim_rule(t), "", t)
        for t in ("Is coffee bad for cats?", "Myth or fact: cats hate water", "Is Pluto a planet or not?"):
            self.assertEqual(method.claim_rule(t), method.CLAIM_RULE, t)

    def test_a_draft_that_forgot_the_question_loses(self):
        import test_method_writer as TW
        verdict, ask = "So coffee is bad for cats.", "Did you think coffee is bad for cats, yes or no?"      # (its words again: no repeat)
        forgot, good = TW.DRAFT, ["[closeup] Is coffee bad for cats?", *TW.DRAFT[1:4], f"[sad] {verdict} {ask}"]
        for story in (True, False):
            for title, want in (("Is coffee bad for cats?", [f"[sad] {verdict}", ask]), ("Why is coffee brown?", None)):
                drafts = iter([forgot, good, forgot, forgot] if story and want else [good] * 9)
                src = {"url": "", "title": "Coffee", "text": "Coffee is bad for cats."}

                def chat(*a, **k):
                    return "\n".join(next(drafts, forgot))
                real = TW.mock.patch.object
                with real(TW.examples, "note", return_value=""):
                    out = self._write(TW, title, src, story, chat)
                if want:
                    self.assertEqual(out[-2:], want, story)
                else:
                    self.assertNotEqual(out[-1], ask)              # (not a claim: the line stays as it was written)

    def _write(self, TW, title, src, story, chat):
        import llm_writer as W
        cj = lambda url, model, system, user, *a, **k: {"shape": "explainer"} if system == method.PICK else dict(TW.PLAN)  # noqa: E731
        with TW.mock.patch.object(W.llm, "chat", chat), TW.mock.patch.object(W.llm, "chat_json", cj), \
                TW.mock.patch.object(W, "off_overlays", return_value=set()):
            return W.generate_script("u", "m", title, {"name": "Lavender", "about": ""}, {"name": "Cafe"}, extra="", kind="method",
                                     hook_style="question", story=story, source=src, log=lambda *a: None)

    def test_the_checker_never_takes_the_question_out(self):
        import llm_writer as W
        lines = ["Is coffee bad for cats?", "It is bad.", "Did you know that, yes or no?"]
        fixes = {"fixes": [{"n": 3, "line": "Coffee is for me, not my cat."}]}
        with mock.patch.object(W.llm, "chat_json", return_value=fixes):
            self.assertEqual(W.review_script("u", "m", "t", lines, claim=True), (lines, 0))
            self.assertEqual(W.review_script("u", "m", "t", lines)[1], 1)

    def test_the_old_way_plans_the_question_too(self):
        import test_method_writer as TW
        for src in (None, {"url": "", "title": "Cats", "text": "Cats sleep."}):          # (no page: the guess rules fill the 900 characters)
            for title, want in (("Is coffee bad for cats?", True), ("Why is the sky blue?", False)):
                _, sent, _ = TW.write(title, "explainer", story=False, src=src)
                plans = [u for s, u in sent if s.startswith("You plan the story")]
                self.assertTrue(plans)
                self.assertEqual({u.count(method.CLAIM_RULE) for u in plans}, {int(want)}, (title, src))

    def test_make_it_better_twice_keeps_one_question(self):
        import script_fix
        ask = "Did you believe it, yes or no?"
        lines = ["Is coffee bad for cats?", "My cat licked my mug.", "He ran all night.", "Coffee is bad for cats.", ask,
                 "Comment COFFEE and I'll send you the facts!"]
        for _ in range(2):
            now = lines[:-1] + [f"It's bad. {ask}"]
            with mock.patch.object(script_fix.LW, "_draft", return_value=(now, 0)):
                lines = script_fix.improve("u", "m", "Is coffee bad for cats?", lines, "funnier", {"name": "Lavender"},
                                           rules=method.CLAIM_RULE, log=lambda *a: None)
            self.assertEqual(lines[-3:], ["It's bad.", ask, "Comment COFFEE and I'll send you the facts!"])
            self.assertEqual(sum("yes or no" in ln for ln in lines), 1, lines)


class Alone(unittest.TestCase):
    """A mystery is told by her alone: a guest's lines are hers, the guest never comes on."""
    TITLE = "Something under the stairs"
    TWO = ["[scared] They say the old road hums at night.", "[+driver enter] Driver: I keep hearing voices through the radio.",
           "The story goes that nobody ever drove back.", "[+mom enter, @ place: dusty library] Mom: It's a map, Lavender. To the west wing.",
           "[+mom shake, closeup] The paper was still warm.", "[+ghost appear ghost] And something was behind me..."]
    HERS = ["[scared] They say the old road hums at night.", "I keep hearing voices through the radio.",
            "The story goes that nobody ever drove back.", "[@ place: dusty library] It's a map. To the west wing.",
            "[closeup] The paper was still warm.", "[+ghost appear ghost] And something was behind me..."]

    def alone(self, *lines):
        import llm_writer
        return llm_writer.told_alone(list(lines), {"name": "Lavender", "id": "lavender"})

    def test_the_real_lines_and_a_silent_ghost(self):
        self.assertEqual(self.alone(*self.TWO), self.HERS)

    def test_both_writers_and_the_staging(self):
        import test_method_writer as TW
        for story in (True, False):
            # (the other writer's plan and check work on the lines too: here only its last step matters)
            with mock.patch.object(TW.W, "tidy_writer_lines", side_effect=lambda lines, *a, **k: (list(lines), 0)), \
                    mock.patch.object(TW.W, "review_script", side_effect=lambda u, m, t, lines, *a, **k: (lines, 0)):
                out, sent, _ = TW.write(self.TITLE, "story", draft=self.TWO, story=story, idea=Writer.IDEA,
                                        idea_where="r/nosleep", visual=False)
            said = "\n".join(out)
            self.assertNotRegex(said, r"(?i)\+(?:mom|driver)|mom:|driver:|Lavender")
            self.assertIn("It's a map. To the west wing.", said)
            self.assertIn("+ghost appear", said)
            b = {"script": said, "title": self.TITLE, "shape": "story", "idea": Writer.IDEA, "idea_where": "r/nosleep"}
            with mock.patch("llm.chat_json", return_value={}), mock.patch.object(method, "last_staging", return_value=""):
                st = method.stage(b, {}, {"url": "", "model": ""}, log=lambda *a: None)
            self.assertIn(st["staging"], case_file.STORY_STAGINGS)
            self.assertEqual(st["case"], "mystery")

    def test_a_scary_story_is_never_told_on_the_stage(self):
        # the real one (2027-01-02): a number and things, the stage scored 8 and there was no dark, no knock and no scare
        b = {"script": "They say three knocks at the cellar door.\nIt is a rumour.\nOne\u2026 two\u2026 three.\nA black rose.", "title": "Three knocks at the cellar door", "shape": "story",
             "idea": "The knocking from the cellar door - every night something creepy knocks three times", "idea_where": "r/nosleep", "want_staging": "stage"}

        def staged(last="", **more):
            with mock.patch.object(method, "label", return_value=["thing", "number", "thing", "thing"]), mock.patch.object(method, "last_staging", return_value=last):
                st = method.stage({**b, **more}, {}, {"url": "", "model": ""}, log=lambda *a: None)
            return st["staging"], st.get("case")
        self.assertEqual(staged()[1], "mystery")
        self.assertEqual({staged(last)[0] for last in case_file.STORY_STAGINGS}, set(case_file.STORY_STAGINGS))       # (still never twice in a row)
        self.assertEqual(staged(idea_where="r/aww", idea="A rose"), ("stage", None))
        self.assertEqual(staged(case_file=False)[0], "stage")                     # taken off by hand

    def test_a_colon_that_is_no_speaker(self):
        same = ["They say: run.", "Number 3: the cellar door.", "[sfx: creak] One rule: never look back.",
                "[+ghost appear ghost] Lavender: It knew my name.", "Lavender, the plant, was gone."]
        self.assertEqual(self.alone(*same), same)

    def test_names_and_addresses(self):
        for line, want in (("[+old_man enter] Old man: Lavender, don't go in.", "Don't go in."),
                           ("[+old_man enter, sad] old_man: Hey Lavender, look!", "[sad] Hey, look!"),
                           ("[+mom enter] Mom: Look, Lavender, it moved.", "Look, it moved."),
                           ("[+mom enter] Mom: Run! Lavender! It's here.", "Run! It's here."),
                           ('[+mom enter] Mom: "Lavender, come here."', "Come here."),
                           ("[+mom enter] Mom: That is Lavender's room.", "That is Lavender's room.")):
            self.assertEqual(self.alone(line), [want])

    def test_somebody_who_never_came_on_is_quoted(self):
        for line, want in (("[sad] Mom: never go down there.", '[sad] Mom said, "Never go down there."'),
                           ("Mom: Lavender!", "Mom said my name..."),
                           ("The old man: stop.", 'The old man said, "Stop."'),
                           ("Mark: me too.", 'Mark said, "Me too."'),
                           ('Mom: He said "run" and I ran.', "Mom said, \"He said 'run' and I ran.\""),
                           ("Old Man: turn back now.", 'The old man said, "Turn back now."')):
            got = self.alone(line)
            self.assertEqual(got, [want])
            self.assertEqual(self.alone(*got), got)
            self.assertFalse(method._speaker(got[0], {"mom", "old man", "old_man"}))        # one voice: hers

    def test_more_tellers(self):
        self.assertEqual(self.alone("The radio: static.", "The radio: my name."), ['The radio said, "Static."', 'The radio said, "My name."'])
        self.assertEqual(self.alone("Mom's voice: don't come down.", "Mom's voice: run.")[0], 'Mom\'s voice said, "Don\'t come down."')
        self.assertEqual(self.alone("[+man enter] The man: who's there?"), ["Who's there?"])
        for who, teller in (("Evelyn", "Evelyn"), ("Aunt Rosie", "Aunt Rosie"), ("My grandma", "My grandma"), ("A neighbor", "A neighbor"),
                            ("Mr Finch", "Mr Finch"), ("Driver", "The driver"), ("Grandma", "Grandma")):
            self.assertEqual(self.alone(f"{who}: go home.", f"{who}: now.")[0], f'{teller} said, "Go home."')
        self.assertEqual(self.alone("[+shadow_man enter] Shadow Man: Lavender, come closer."), ["[+shadow_man enter] Come closer."])

    def test_a_ghost_the_tidying_gave_words_stays(self):
        import llm_lines
        her = {"name": "Lavender", "id": "lavender"}
        for last, want in (("[+ghost appear ghost] Something was behind me.", "Something was behind me."),
                           ("[+ghost appear ghost] Lavender...", "Someone said my name...")):          # (tidy: "Ghost: ...")
            lines, _ = llm_lines.tidy_writer_lines(["They say the road hums.", last], her)
            self.assertEqual(self.alone(*lines), ["They say the road hums.", f"[+ghost appear ghost] {want}"])

    def test_only_a_mystery_and_not_with_a_picked_regular(self):
        import actors
        import templates
        import test_method_writer as TW
        out, sent, _ = TW.write("My lazy cat", "story", draft=self.TWO)
        self.assertIn("Mom: It's a map, Lavender.", "\n".join(out))
        with mock.patch.object(actors, "get", return_value={"id": "mom", "name": "Mom"}):
            note = actors.writer_note(["mom"])
        with mock.patch.dict(templates.TEMPLATES["method"], {"script": note}):
            out, sent, _ = TW.write(self.TITLE, "story", draft=self.TWO, idea=Writer.IDEA, idea_where="r/nosleep")
        self.assertIn("Mom: It's a map, Lavender.", "\n".join(out))
        said = "\n".join(s + u for s, u in sent)
        self.assertNotIn(method.SOLO, said)
        self.assertIn("This is a mystery", said)


class Editor(unittest.TestCase):
    def test_an_open_ending_counts_for_a_mystery(self):
        import story_editor as SE
        sent = []

        def chat_json(url, model, system, user, *a, **k):
            sent.append((system, user))
            return {"problem": "a hum", "worse": "it follows", "turn": "it's inside", "ending": "none",
                    "about": "a hum", "lines": [1, 1, 1], "objects": []}
        with mock.patch.object(SE.llm, "chat_json", chat_json), mock.patch.object(SE, "in_library", return_value=""), \
                mock.patch("builtins.print"):
            SE.plan("u", "m", "The old mill", method.CASE_RULES + " more")
            v = SE.read("u", "m", "The old mill", ["a", "b", "c"], open_end=True)
            SE.plan("u", "m", "The old mill", "a plain note")
            plain = SE.read("u", "m", "The old mill", ["a", "b", "c"])
        self.assertIn(SE.OPEN_END, sent[0][0])
        self.assertIn(SE.OPEN_END, sent[1][0] + sent[1][1])
        self.assertNotIn("ending", v["lost"])
        self.assertNotIn(SE.OPEN_END, sent[2][0] + sent[3][0] + sent[3][1])
        self.assertIn("ending", plain["lost"])
        self.assertIn(SE.OPEN_END, method.CASE_RULES)


class QuietAndDark(unittest.TestCase):
    def test_a_mystery_on_location(self):
        script = "\n".join(MYSTERY_LINES[:5] + ["[happy, emote: heart] But the hum was inside the walls.",
                                                "And they say it hums still..."])
        res, pace = direct(script, "The haunted mill", "on_location")
        self.assertEqual(res["case_file"]["kind"], "mystery")
        self.assertEqual(res["captions"], {"style": "phrase"})
        self.assertFalse(any(s.get("emote") for s in res["shots"]))
        import catalog
        sets = catalog.all_sets()
        for s in res["shots"]:
            dark = "lamp" if sets.get(s.get("set") or res["set"], {}).get("indoor") else "night"
            self.assertEqual(s.get("light"), dark, s.get("line"))     # the twist too: no sunset
        self.assertTrue(pace.get("calm"))
        self.assertEqual(pace["line_voice"], method.CALM_VOICE)

    def test_an_indoor_place_is_lamp_lit(self):
        import catalog
        indoor = next(sid for sid, s in catalog.all_sets().items() if s.get("indoor") and s.get("kind") == "ready")
        script = "\n".join(f"[@ {indoor}] " + ln if i == 0 else ln for i, ln in enumerate(MYSTERY_LINES[:4]))
        with mock.patch("direct_places.match_set", return_value=indoor):
            res, _ = direct(script, "The haunted mill", "on_location")
        self.assertEqual(res["set"], indoor)
        self.assertEqual({s.get("light") for s in res["shots"]}, {"lamp"})

    def test_a_light_the_script_asks_for_carries_on_in_its_place(self):
        shots = [{"line": "a"}, {"line": "b", "light": "sunset"}, {"line": "c"}, {"line": "d", "set": "cafe"}, {"line": "e"}]
        with mock.patch("catalog.all_sets", return_value={"park": {"indoor": False}, "cafe": {"indoor": True}}):
            method.dark(shots, "park")
        self.assertEqual([s["light"] for s in shots], ["night", "sunset", "sunset", "lamp", "night"])
        self.assertEqual([bool(s.get("dark_windows")) for s in shots], [True, False, False, True, True])
        import run_episode
        self.assertNotIn("dark_windows", run_episode.SHOT_SKIP)             # (it changes the picture)

    def test_after_a_blackout_it_is_dark_again(self):
        shots = [{"line": "a"}, {"line": "b", "light": "blackout"}, {"line": "c", "light": "lights_on"}, {"line": "d"}]
        with mock.patch("catalog.all_sets", return_value={"attic": {"indoor": True}}):
            method.dark(shots, "attic")
        self.assertEqual([s["light"] for s in shots], ["lamp", "blackout", "lamp", "lamp"])      # (never the place's daylight)

    NOTE = ["[surprised] Wait, what does this note say, nya?", "[hold: note] [medium, think] This note was inside a clock.",
            "[medium, angry] I spent hours on these symbols.", "It is no code, it is a map.",
            "[hold: note] [wide, scared] Another note sits on the table."]

    def evs(self, shots):
        return [[(e["who"], e["do"]) for e in s.get("events") or []] for s in shots]

    def test_a_scare_has_no_comic_sound_and_keeps_her_count(self):
        lines = "They say someone keeps knocking, nya.\nIt started last week.\n[scared] But then it got louder, one\u2026 two\u2026 three knocks.\nI looked.\n[surprised] And now it is right behind me."
        res, _ = direct(lines, "Who keeps knocking?", "on_location")
        shots = res["shots"]
        self.assertEqual(shots[-1]["action"], "surprised")
        self.assertFalse([s["sfx"] for s in shots if s.get("sfx") in ("boing", "tada")])
        ball = direct(lines.replace("I looked.", "I heard a ball bounce down the stairs."), "Who keeps knocking?", "on_location")[0]["shots"]
        self.assertEqual(ball[3]["sfx"], "boing")                # (the word's own sound, not her move's)
        shots[2]["visual"] = {"kind": "number", "word": "one", "where": "auto", "value": 3, "aloud": True}
        for job in ("twist", "her"):
            method.apply(shots, ["her", "her", job, "her", "her"], "on_location", "Who keeps knocking?")
            self.assertTrue(shots[2].get("visual"), job)

    def test_a_scared_line_is_filmed_near(self):
        scared = lambda **x: {"line": "It moved.", "camera": "wide", "action": "scared", "expression": "scared", **x}      # noqa: E731
        shots = [scared(), scared(), scared(), scared(camera="waist"), scared(expression="neutral"), scared(cutaway="box"), scared(action="walk_to"),
                 scared(events=[{"who": "box", "do": "appear"}]), scared()]
        method.near_scares(shots, {8})
        self.assertEqual([s["camera"] for s in shots], ["wide", "dramatic", "wide", "waist", "wide", "wide", "wide", "wide", "wide"])      # (3rd: both near views are beside it)
        method.clear_face(shots)
        self.assertEqual([shots[k]["action"] for k in (1, 3)], ["shiver", "shiver"])        # (no hands before her mouth)
        near = lambda *s: (method.near_scares(s), [(x["camera"], x["action"]) for x in s])[1]             # noqa: E731
        calm = scared(expression="neutral", action="idle")
        self.assertEqual(near(dict(calm), scared(), {**calm, "camera": "dramatic"})[1][0], "waist")
        self.assertEqual(near(dict(calm), scared(visual={"kind": "number"}))[1][0], "waist")
        self.assertEqual(near({**calm, "events": [{"who": "note", "do": "hold"}]}, dict(calm), scared())[2][0], "waist")
        self.assertEqual(near(dict(calm), scared(action="overwhelmed"))[1], ("dramatic", "shiver"))
        res, _ = direct("They say it knocks.\n[scared] It came back.\nI looked.\n[wide, scared] It was open.\nAnd then it was quiet.", "Who keeps knocking?", "on_location")
        self.assertIn(res["shots"][1]["camera"], method.NEAR_CAMS)
        self.assertEqual(res["shots"][3]["camera"], "wide")

    def test_the_object_fills_the_screen_once(self):
        res, _ = direct("\n".join(self.NOTE), "The haunted clock", "on_location")
        shots = res["shots"]
        self.assertEqual([s.get("cutaway") for s in shots], [None, "note", None, None, None])
        self.assertTrue(shots[1]["cut_close"])
        self.assertNotIn("visual", shots[1])
        # not in her hand on its close-up, back in it on the next line
        self.assertEqual(self.evs(shots), [[], [], [("note", "hold")], [], [("note", "hold")]])
        self.assertEqual(shots[2]["camera"], "medium")
        again = json.dumps(shots, sort_keys=True)
        method.show_object(shots, res["cast"], lambda *a: None)
        method.clear_face(shots)
        self.assertEqual(json.dumps(shots, sort_keys=True), again)
        import run_episode
        ep = {"title": "The haunted clock", "shots": shots, "cast": res["cast"]}
        run_episode.resolve_cutaways(ep, lambda *a: None)
        self.assertEqual(shots[1]["events"], [{"who": "note", "do": "appear", "cutaway": True}])
        self.assertEqual(list(ep["cast"]), ["note"])

    def show(self, shots, **cast):
        method.show_object(shots, cast or {"box": {"type": "thing"}}, lambda *a: None)
        return [s.get("cutaway") for s in shots]

    def test_no_close_up_where_it_does_not_fit(self):
        hold = {"events": [{"who": "box", "do": "hold"}]}
        self.assertEqual(self.show([{"line": "This box hums."}, {"line": "It is old.", **hold}]), [None, None])
        for busy in ({"speaker": "mom"}, {"phone": "lock"}, {"show": {"who": "x"}}, {"action": "walk_to"}, {"kiss": "mom"},
                     {"events": [{"who": "box", "do": "hold"}, {"who": "mom", "do": "enter"}]}):
            self.assertEqual(self.show([{"line": "Hi."}, {"line": "This box hums.", **hold, **busy}]),
                             [None, None], busy)
        mine = [{"line": "Hi."}, {"line": "This box hums.", **hold}, {"line": "The box again.", "cutaway": "an old box"}]
        self.assertEqual(self.show(mine), [None, None, "an old box"])       # the script's (or your) own stays the only one
        for info in ({"type": "person"}, {"type": "thing", "style": "ghost"}):
            self.assertEqual(self.show([{"line": "Hi."}, {"line": "This box hums.", **hold}], box=info), [None, None])

    def test_nothing_is_put_away_that_is_gone(self):
        ev = lambda do: {"events": [{"who": "box", "do": do}]}                  # noqa: E731
        shots = [{"line": "Look.", **ev("hold")}, {"line": "This box hums."}, {"line": "Mom came.", "speaker": "mom"},
                 {"line": "Bye.", **ev("vanish")}]
        self.show(shots)
        self.assertEqual(self.evs(shots), [[("box", "hold")], [], [], []])
        shots = [{"line": "Look.", **ev("appear")}, {"line": "This box hums."}, {"line": "Odd."}, {"line": "Bye.", **ev("vanish")}]
        self.show(shots)                                                  # it stood beside her: back there
        self.assertEqual(self.evs(shots), [[("box", "appear")], [], [("box", "appear")], [("box", "vanish")]])
        shots = [{"line": "Look."}, {"line": "This box hums.", **ev("hold")}]
        self.assertEqual(self.show(shots), [None, "box"])                   # the last line
        self.assertEqual(self.evs(shots), [[], []])

    def told(self, *lines, title="The haunted clock", **b):
        res, _ = direct("\n".join(("Wait, look at this.", *lines)), title, "on_location", **b)
        import run_episode
        ep = {"title": title, "shots": res["shots"], "cast": res["cast"]}
        run_episode.resolve_cutaways(ep, lambda *a: None)
        return ep["shots"]

    def test_the_close_up_is_never_lost_at_the_render(self):
        for lines in (("[hold: box] The boxes were empty.",), ("[hold: watch] Both watches stopped.",),
                      ('[hold: paper "RUN NOW"] This paper hums.',)):
            shots = self.told(*lines, "It was so quiet.", "The end came.")
            self.assertTrue(shots[1].get("cutaway") and shots[1]["events"][0].get("cutaway"), lines)
        for lines in (("[hold: doll] It cost one dollar.",), ("[hold: note] I noted the time.",)):      # not its name: she holds it
            shots = self.told(*lines, "It was so quiet.", "The end came.")
            self.assertFalse(any(s.get("cutaway") for s in shots), lines)
            self.assertEqual([e["do"] for e in shots[1]["events"]], ["hold"], lines)

    def test_what_comes_after_the_close_up(self):
        shots = self.told("[hold: note] This note was inside a clock.", "[hold: key] Then I found a rusty key.", "It fits nothing.")
        self.assertEqual([w for w, do in self.evs(shots)[2] if do == "hold"], ["key"])                # one thing in her hand
        shots = self.told("[hold: note] This note hums.", "[+note vanish] The note was gone.", "The end came.")
        self.assertNotIn(("note", "hold"), sum(self.evs(shots)[2:], []))                              # gone when she says so
        ev = lambda do: {"events": [{"who": "box", "do": do}]}                  # noqa: E731
        for do in ("fly_by", "fall", "enter"):                                  # seen as the script says, no still picture
            self.assertEqual(self.show([{"line": "Hi."}, {"line": "A box came.", **ev(do)}, {"line": "Odd."}]), [None] * 3)
        shots = [{"line": "Hi.", **ev("fly_by")}, {"line": "That box."}, {"line": "Odd."}]
        self.assertEqual(self.show(shots), [None, "box", None])
        self.assertEqual(self.evs(shots)[2], [])                                # flew past: it doesn't come back

        shots = [{"line": "Hi.", **ev("hold")}, {"line": "Away with it.", **ev("fling")}, {"line": "That box."}, {"line": "Odd."}]
        self.show(shots)
        self.assertEqual(self.evs(shots)[3], [])                                # thrown away: not back in her hand

    def test_a_cutaway_typed_over_the_close_up_still_finds_its_line(self):
        import run_episode
        ep = {"title": "x", "cast": {"note": {"type": "thing"}},
              "shots": [{"line": "This note hums.", "cutaway": "an old clock", "cut_close": True}, {"line": "The old clock stopped."}]}
        run_episode.relocate_cutaways(ep, lambda *a: None)
        self.assertEqual([s.get("cutaway") for s in ep["shots"]], [None, "an old clock"])
        ep["shots"] = [{"line": "It hums.", "cutaway": "note", "cut_close": True}, {"line": "This note is old."}]
        run_episode.relocate_cutaways(ep, lambda *a: None)
        self.assertEqual([s.get("cutaway") for s in ep["shots"]], ["note", None])

    def test_the_keyword_line(self):
        cta = {"word": "CLOCK"}
        shots = self.told("[hold: note] It hums.", "[think] It was so quiet.", "[think] Comment CLOCK and I send you the note.", cta=cta)
        self.assertFalse(any(s.get("cutaway") for s in shots))
        self.assertNotIn("think", [s.get("action") for s in shots[2:]])         # the last shot of both copies

    def test_her_hands_with_another_cutaway_and_made_animations(self):
        shots = [{"line": "a", "events": [{"who": "lantern", "do": "hold"}]}, {"line": "b", "cutaway": "an old clock"},
                 {"line": "c", "action": "think"}, {"line": "d", "action": "cover_eyes_made", "want": "cover_eyes"}]
        method.clear_face(shots)
        self.assertEqual([s.get("action") for s in shots[2:]], ["idle", "idle"])
        self.assertNotIn("want", shots[3])

    def test_no_hand_before_her_face(self):
        import catalog
        self.assertLessEqual({"think", "scared"}, catalog.FACE_HANDS)
        self.assertFalse({"idle", "shiver"} & catalog.FACE_HANDS)
        self.assertLessEqual(catalog.FACE_HANDS, set(catalog.ANIMS))
        shots = [{"line": "a", "action": "think"}, {"line": "b", "action": "think", "expression": "smug", "events": [{"who": "x", "do": "hold"}]},
                 {"line": "c", "action": "idle", "actions": [{"anim": "nod"}, {"anim": "scared"}]},
                 {"line": "d", "action": "scared", "speaker": "mom"}, {"line": "e", "action": "think", "events": [{"who": "x", "do": "vanish"}]},
                 {"line": "f", "action": "think"}, {"line": "g", "action": "scared", "expression": "scared"}, {"line": ""}]
        method.clear_face(shots)
        self.assertEqual([s.get("action") for s in shots], ["idle", "idle", "idle", "scared", "idle", "think", "shiver", None])
        self.assertEqual(shots[2]["actions"], [{"anim": "nod"}, {"anim": "shiver"}])
        self.assertEqual((shots[1]["expression"], shots[6]["expression"]), ("smug", "scared"))

    def test_her_eyes_are_free_on_the_opening_and_in_every_near_view(self):
        script = ["[closeup, scared] They say the mill hums.", "[think] I heard it too.", "[wide, think] It came from below.",
                  "[medium] Then it stopped."]
        shots = direct("\n".join(script), "The haunted mill", "on_location")[0]["shots"]
        self.assertEqual((shots[0]["action"], shots[0]["expression"]), ("shiver", "scared"))
        shots = [{"line": "a"}, {"line": "b", "camera": "waist", "action": "think"}, {"line": "c", "camera": "wide", "action": "think"},
                 {"line": "d", "camera": "medium", "action": "kneel"}, {"line": "e", "camera": "closeup", "action": "kneel", "expression": "scared"},
                 {"line": "f"}]
        method.clear_face(shots)
        self.assertEqual([s.get("action") for s in shots], [None, "idle", "think", "kneel", "shiver", None])

    def test_a_building_is_full_screen_or_not_there(self):
        import direct_story
        script = ["[medium] The old barn hums.", "[+barn appear object] It comes from the barn, they say.", "[think] What is it?",
                  "[point] I went to that barn.", "[wide] It was empty."]
        res, _ = direct("\n".join(script), "The haunted barn", "on_location")
        self.assertEqual([bool(s.get("cutaway")) for s in res["shots"]], [False, True, False, False, False])
        self.assertEqual(self.evs(res["shots"]), [[]] * 5)
        self.assertFalse(any(s.get("at") for s in res["shots"]))
        self.assertIn("barn", res["cast"])                                      # (its close-up needs it)
        on = {"do": "appear", "to": [1.15, -2.2]}
        shots = [{"line": "Hi.", "events": [{"who": w, **on} for w in ("old_house", "doll_house", "house_key", "box")]}]
        cast = {w: {"type": "thing"} for w in ("old_house", "doll_house", "house_key", "box")}
        direct_story.only_full_screen(shots, cast)
        self.assertEqual([e["who"] for e in shots[0]["events"]], ["doll_house", "house_key", "box"])
        self.assertEqual((shots[0]["cutaway"], shots[0]["cut_close"]), ("old house", True))      # (its line doesn't name it: still there)
        names = ("mill", "old_manor", "chapel", "house_of_cards", "sand_castle", "coffee_mill")
        shots = [{"line": "Hi.", "events": [{"who": w, **on} for w in names]}]
        direct_story.only_full_screen(shots, {w: {"type": "thing"} for w in names})
        self.assertEqual([e["who"] for e in shots[0]["events"]], list(names[3:]))
        res, _ = direct("They say it hums.\n[show: barn] This is the barn, they say.\nIt was empty.", "The haunted barn", "on_location")
        self.assertEqual([s.get("cutaway") for s in res["shots"]], [None, "barn", None])
        self.assertIn("barn", res["cast"])
        self.assertFalse(any(s.get("show") for s in res["shots"]))              # (its shots waited for a thing that never came)
        self.assertEqual(res["shots"][-1]["camera"], "closeup")                 # (nor could the scare come close)
        for last in ("[+barn appear object] It came from the barn.", "[show: barn] It came from the barn."):      # the scare ends on her
            res, _ = direct(f"They say it hums.\nIt was cold.\n{last}", "The haunted barn", "on_location")
            self.assertEqual((res["shots"][-1]["camera"], res["shots"][-1].get("cutaway"), list(res["cast"])), ("closeup", None, []), last)

    def test_a_zoom_goes_with_its_camera(self):
        root = Path(__file__).resolve().parent.parent
        for file, after in (("web/js/videos.js", 'if (k === "camera") delete s.zoom'), ("web/js/method.js", "got.camera !== s.camera) delete s.zoom"),
                            ("pipeline/run_episode.py", 'ep["shots"][k].pop("zoom", None)')):
            self.assertIn(after, (root / file).read_text(encoding="utf-8"), file)

    def test_only_a_mystery(self):
        res, _ = direct("\n".join(self.NOTE), "My lazy cat", "on_location")
        self.assertNotIn("case_file", res)
        self.assertFalse(any(s.get("cutaway") or s.get("dark_windows") for s in res["shots"]))
        self.assertEqual(res["shots"][1]["action"], "think")

    def test_a_claim_keeps_its_light_and_extras(self):
        res, pace = direct("\n".join(CLAIM_LINES), "Does skipping the bra change your chest?", "stage", "explainer")
        self.assertFalse(pace.get("calm"))
        self.assertFalse(any(s.get("light") == "night" for s in res["shots"]))

    def end(self, *shots, **cast):
        """The last shot after method.scare_end."""
        shots = [{"line": "Hi.", "camera": "medium"}, *shots]
        method.scare_end(shots, cast)
        return shots[-1]

    def test_a_scare_ends_close_on_her_scared_face(self):
        res, _ = direct("\n".join(self.NOTE), "The haunted clock", "on_location")
        last = res["shots"][-1]
        self.assertEqual(res["case_file"]["ending"], "scare")
        self.assertEqual((last["camera"], last["move"], last["expression"]), ("closeup", "push_in", "scared"))   # (asked: wide)
        self.assertEqual((last["zoom"], last["action"]), (method.SCARE_ZOOM, "idle"))
        self.assertEqual(last["events"], [{"who": "note", "do": "hold"}])
        calm = "\n".join(self.NOTE[:-1] + ["[hold: note] [wide] Another note sits on the table."])
        self.assertEqual(direct(calm, "The haunted clock", "on_location")[0]["shots"][-1]["expression"], "scared")

    def test_only_a_scare_changes_its_end(self):
        with mock.patch("method.scare_end") as scare:
            res, _ = direct("\n".join(self.NOTE[:-1] + ["[wide] Another note sits on the table..."]), "The haunted clock", "on_location")
            self.assertEqual((res["case_file"]["ending"], res["shots"][-1]["camera"]), ("open", "wide"))
            direct("\n".join(self.NOTE), "My lazy cat", "on_location")
            direct("\n".join(CLAIM_LINES[:-1] + ["So that is the end."]), "Does skipping the bra change your chest?", "stage", "explainer")
            direct("\n".join(self.NOTE), "The haunted clock", "on_location", cta={"word": "CLOCK"})
        scare.assert_not_called()

    def test_the_scares_face_and_gesture(self):
        self.assertEqual(self.end({"line": "It moved.", "expression": "neutral"})["expression"], "scared")
        self.assertEqual(self.end({"line": "It moved.", "expression": "sad", "zoom": 2}),
                         {"line": "It moved.", "expression": "sad", "camera": "closeup", "zoom": method.SCARE_ZOOM, "move": "push_in"})
        for gesture in ("point", "shiver"):
            self.assertEqual(self.end({"line": "It moved.", "action": gesture})["action"], "idle")
        self.assertEqual(self.end({"line": "It moved.", "action": "idle", "actions": [{"anim": "wave"}, {"anim": "nod"}]})["actions"],
                         [{"anim": "idle"}, {"anim": "nod"}])
        self.assertNotIn("visual", self.end({"line": "Two notes.", "visual": {"kind": "number"}}))

    def test_a_guessed_face_is_scared_an_asked_one_stays(self):
        import catalog
        self.assertLessEqual(set(method.CHEERFUL), set(catalog.ANIMS))
        for face in ("happy", "smug", "wink", "blush", "eyeroll", None):
            self.assertEqual(self.end({"line": "It moved!", "expression": face, "action": "laugh"})["expression"], "scared", face)
        self.assertEqual(self.end({"line": "It moved!", "expression": "happy", "action": "laugh"})["action"], "idle")
        self.assertEqual(self.end({"line": "It moved.", "action": "doze"})["action"], "idle")
        for face in ("sad", "angry", "surprised"):
            self.assertEqual(self.end({"line": "It moved.", "expression": face})["expression"], face)
        last = lambda ln: direct("\n".join(self.NOTE[:-1] + [ln]), "The haunted clock", "on_location")[0]["shots"][-1]      # noqa: E731
        for ln, face in (("It was still in my house!", "scared"), ("It knew my name, nya.", "scared"),
                         ("[happy] It was behind me!", "happy"), ("[wide, smug, laugh] It was me.", "smug")):
            s = last(ln)
            self.assertEqual((s["camera"], s["expression"]), ("closeup", face), ln)
        self.assertEqual(s["action"], "laugh")                                   # (asked with its face)

    def test_a_new_place_or_a_fire_is_seen(self):
        s = {"line": "It burned.", "camera": "wide", "expression": "happy", "fire": ["window"]}
        self.assertEqual(self.end(dict(s)), s)
        s = {"line": "It followed me.", "camera": "wide", "set": "park"}
        self.assertEqual(self.end(dict(s)), s)
        for first, second in (("park", "park"), (None, "cafe")):                 # (cafe: the video's own place)
            shots = [{"line": "Hi.", "set": first}, {"line": "It moved.", "camera": "wide", "set": second}]
            method.scare_end(shots, {}, "cafe")
            self.assertEqual(shots[1]["camera"], "closeup")

    def test_the_last_line_over_several_shots(self):
        shots = [{"line": "Hi.", "camera": "wide"}, {"line": "It was", "camera": "closeup", "beat_group": 1},
                 {"line": "behind me.", "camera": "waist", "beat_group": 1}, {"line": "", "camera": "wide"}]
        method.scare_end(shots, {})
        self.assertEqual([s["camera"] for s in shots], ["wide", "closeup", "closeup", "wide"])
        self.assertEqual([s.get("zoom") for s in shots], [None, None, method.SCARE_ZOOM, None])      # (nearer: no jump cut)
        shots = [{"line": "The box.", "cutaway": "box", "camera": "closeup"}, {"line": "It moved.", "camera": "wide"}]
        method.scare_end(shots, {})
        self.assertEqual(shots[1]["camera"], "closeup")

    def test_a_nearer_head_camera_keeps_its_height(self):
        import ast
        src = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        ns = {}
        exec(compile(ast.Module([n for n in ast.parse(src).body if getattr(n, "name", "") == "zoomed"], []), "b", "exec"), ns)
        self.assertEqual(ns["zoomed"]((0.0, -2.0, 1.5), "head", 0.5), (0.0, -1.0, 1.5))      # (at 0.75 m it filmed her from below)
        self.assertEqual(ns["zoomed"]((0.0, -6.0, 2.0), "body", 0.5), (0.0, -3.0, 1.0))      # (a prop's wide view: as before)

    def test_a_busy_last_shot_keeps_its_own_view(self):
        ev = lambda who, do: {"events": [{"who": who, "do": do}]}                # noqa: E731
        for busy in ({"speaker": "mom"}, {"cutaway": "box"}, {"show": {"who": "x"}}, {"action": "walk_to"}, {"action": "trip"},
                     {"action": "jump"}, {"action": "sit"}, {"action": "lie_down"}, {"action": "kneel"}, {"seat": "chair"},
                     {"actions": [{"anim": "sit"}]}, {"arrive": "mom"}, {"big": "blackout"}, {"phone": "lock"}, {"desk": True},
                     {"both": True}, {"hug": "mom"}, {"kiss": "mom"}, {"touch": "pat"}, {"walk_in": True},
                     ev("mom", "enter"), ev("mom", "exit"), ev("box", "appear"), ev("her", "trip"), ev("glass", "hold")):
            s = {"line": "It moved.", "camera": "medium", "move": "glide", "expression": "neutral", **busy}
            self.assertEqual(self.end(dict(s), glass={"type": "thing", "magnifier": True}), s, busy)
        shots = [{"line": "Hi.", **ev("box", "hold")}, {"line": "It moved.", **ev("box", "vanish")}]      # put out of her hand
        method.scare_end(shots, {})
        self.assertEqual(shots[1]["camera"], "closeup")

    def test_no_stickers_for_the_method(self):
        import templates
        self.assertNotIn("method", templates.EXTRAS)

    def test_calm_voice_for_every_mystery(self):
        self.assertEqual(method.direct_kwargs("on_location", "The old mill", mystery=True)["line_voice"], method.CALM_VOICE)
        self.assertEqual(method.direct_kwargs("on_location", "The old mill", mystery=True)["weather"], ["rain"])
        self.assertNotIn("weather", method.direct_kwargs("face_to_face", "The old mill", mystery=True))


class Batch(unittest.TestCase):
    def run_batch(self, idea, d_extra=None, brainrot=False):
        import autopick
        import batch
        calls = []

        def fake_call(base, verb, path, body=None, timeout=0):
            calls.append((verb, path, body))
            if path == "/api/ai/script":
                return {"script": "They say the mill hums.\nIt still does...", "set": "auto", "shape": "story"}
            if path == "/api/autodirect":
                return {"set": "r_lab", "start": "front", "shots": [{"line": "They say the mill hums."}],
                        "shape": "story", "staging": "on_location", "staging_scores": {}, "drift": True, **(d_extra or {})}
            return {"id": "job1"}
        themes = []

        def titles(url, model, char, theme, *a, **k):
            themes.append(theme)
            return ["The thing in the old mill"]
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "spec.json"
            spec.write_text(json.dumps({"base": "http://x", "ideas": [idea], "best": 1, "brainrot": brainrot}),
                            encoding="utf-8")
            with mock.patch.object(batch, "call", fake_call), mock.patch.object(batch, "report", lambda *a: None), \
                    mock.patch.object(batch, "choose", lambda written, *a, **k: written), \
                    mock.patch.object(batch.FC, "applies", return_value=False), \
                    mock.patch.object(batch.llm, "title_tells", return_value=False), \
                    mock.patch.object(batch.llm, "generate_titles", titles), \
                    mock.patch.object(batch, "title_fits", return_value=True), \
                    mock.patch.object(autopick, "wants_sentences", return_value=False), mock.patch("builtins.print"):
                batch.main(spec)
        get = lambda p: next(c[2] for c in calls if c[1] == p)            # noqa: E731
        return get("/api/ai/script"), get("/api/autodirect"), next(c[2] for c in calls if c[0] == "PUT"), themes

    IDEA = {"id": "a", "topic": "Forgotten Mr. Pickles", "angle": "The unsettling mystery of Mr. Pickles' old cage.",
            "template": "method", "source": "reddit", "where": "r/nosleep"}

    def test_a_mystery_idea(self):
        cf = {"kind": "mystery", "no": None, "chapters": ["THE STORY"], "ending": "open", "signs": None}
        write, direct_req, ep, themes = self.run_batch(self.IDEA, {"case_file": cf, "captions": {"style": "phrase"}}, True)
        self.assertTrue(themes and not any("Pickles" in t for t in themes))          # the title never has the names
        self.assertNotIn("Pickles", write["title"])
        self.assertEqual((write["idea_where"], direct_req["idea_where"]), ("r/nosleep", "r/nosleep"))
        self.assertIn("Forgotten", direct_req["idea"])
        self.assertEqual(ep["case_file"], cf)
        self.assertNotIn("brainrot", ep)                                             # quiet: no brain rot
        self.assertEqual(ep["captions"]["style"], "phrase")

    def test_any_other_idea_as_before(self):
        idea = {**self.IDEA, "topic": "Mr. Pickles bakes bread", "angle": "A cosy baking day.", "where": ""}
        write, direct_req, ep, themes = self.run_batch(idea, brainrot=True)
        self.assertTrue(any("Pickles" in t for t in themes))
        self.assertNotIn("case_file", ep)
        self.assertTrue(ep["brainrot"])

    def test_the_ideas_where_reaches_the_batch(self):
        import weekly
        src = (ROOT / "web" / "make_web.py").read_text(encoding="utf-8")
        self.assertIn('"template", "titles", "source", "url", "where")', src)
        self.assertIn('"where"', (ROOT / "pipeline" / "weekly.py").read_text(encoding="utf-8").split("def ")[0]
                      + "".join(l for l in (ROOT / "pipeline" / "weekly.py").read_text(encoding="utf-8").splitlines()
                                if '"titles", "trend"' in l))
        self.assertTrue(weekly)


# ---- C: the two signs and the comment box ----

QUESTION = "So what do you think, yes or no?"
Q_TIMES = [0.0, 0.2, 0.4, 0.5, 0.7, 1.2, 1.5, 1.8]                  # YES at 1.2 s, NO at 1.8 s into the line


def claim_ep(question=QUESTION, cta=False, camera="waist", **cf):
    """A claim on the stage: the question is line 3 (shot 2, from 6 s), a line after it, maybe the keyword line."""
    shots = [{"line": "Does coffee stunt your growth?", "camera": "closeup", "talk": 2.0, "lead": 0.2, "beat_group": 0},
             {"line": "Doctors looked at this for years.", "camera": "waist", "talk": 2.0, "lead": 0.2, "beat_group": 1},
             {"line": question, "camera": camera, "talk": 2.5, "lead": 0.2, "beat_group": 2},
             {"line": "Tell me below.", "camera": "waist", "talk": 1.5, "lead": 0.2, "beat_group": 3}]
    if len(question.split()) == len(Q_TIMES):
        shots[2]["word_t"] = list(Q_TIMES)
    ep = {"title": "Does coffee stunt your growth?", "staging": "stage", "character": {"name": "Lavender"}, "shots": shots}
    if cta:
        shots.append({"line": "Comment COFFEE and I'll send you the study!", "camera": "waist", "talk": 2.0, "lead": 0.2,
                      "beat_group": 4})
        ep["cta"] = {"word": "COFFEE"}
    ep["case_file"] = {**case_file.plan("claim", shots, ep.get("cta")), "no": 3, **cf}
    return ep


def timing_of(n, faces=None):
    out = {"fps": 30, "total_frames": 90 * n, "shots": [{"f0": 1 + 90 * k, "n": 90} for k in range(n)]}
    for k, chin in (faces or {}).items():                        # a measured face: (frame, left, ear top, top, right, chin)
        out["shots"][k]["face"] = {"her": [[0, 0.4, 0.2, 0.22, 0.6, chin]]}
    return out


def ass_case(ep, style="phrase", res=(216, 384), timing=None, brand=None):
    """write_captions -> (text, build/case.json or None)."""
    cap = S.deep_merge(S.DEFAULTS["captions"], {"style": style})
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "captions.ass"
        R.write_captions(p, ep, ep["shots"], timing or timing_of(len(ep["shots"])), list(res), cap, brand or {})
        rep = p.with_name("case.json")
        return p.read_text(encoding="utf-8"), json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else None


def sign_lines(t):
    return [ln for k in range(35, 40) for ln in events(t, k)]


def secs(stamp):
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def typed(t):
    """The comment box's typed texts, in order."""
    return [plain(ln) for ln in events(t, 36) if pos_y(ln) > 384 * case_file.BOX_AT[0] - 1]


class Signs(unittest.TestCase):
    def test_question_of_before_a_keyword_line(self):
        ep = claim_ep(cta=True)
        ep["shots"][4]["line"] = "Want the study? Just comment COFFEE, okay?"     # (a last line with a "?")
        self.assertEqual(case_file.question_of(ep, ep["shots"]), 2)
        self.assertEqual(ep["case_file"]["signs"], ["YES", "NO"])          # planned at directing, also with the keyword
        self.assertEqual(case_file.question_of({}, shots_of(["It is true.", "Nobody knows."])), None)

    def test_signs_of(self):
        for text, want in (("So what do you think, yes or no?", ["YES", "NO"]), ("Is it true or false?", ["TRUE", "FALSE"]),
                           ("Are you team cats or dogs?", ["CATS", "DOGS"]), ("Is it a bird or a plane?", ["BIRD", "PLANE"]),
                           ("Real or fake, you tell me?", ["REAL", "FAKE"]), ("Is it real?", None),
                           ("Is coffee bad or not?", None), ("Is it cats or dogs that sleep more?", None),
                           ("Ice cream or frozen yogurt?", ["ICE CREAM", "FROZEN YOGURT"])):
            self.assertEqual(case_file.signs_of(text), want, text)
        self.assertIsNone(case_file.plan("mystery", shots_of(MYSTERY_LINES), {})["signs"])
        self.assertIsNone(case_file.plan("claim", shots_of(["Is it true?", "Maybe it is?"]), {})["signs"])

    def test_two_signs_and_the_box(self):
        for q, want in ((QUESTION, "YES or NO?"), ("Are you team cats or dogs?", "CATS or DOGS?")):
            t, rep = ass_case(claim_ep(q))
            self.assertEqual(rep, {"signs": "shown"})
            words = {plain(ln) for ln in sign_lines(t) if "\\p1" not in ln}
            self.assertTrue(set(want[:-1].split(" or ")) <= words, words)
            self.assertEqual(typed(t)[-1], want)
        t, rep = ass_case(claim_ep("Is it real?"))
        self.assertFalse(sign_lines(t))
        self.assertIsNone(rep)                                         # none were planned

    def test_each_sign_lights_at_its_word(self):
        t, _ = ass_case(claim_ep())
        lit = {plain(ln): secs(ln.split(",")[1]) for ln in events(t, 39)}
        self.assertAlmostEqual(lit["YES"], 6.0 + 0.2 + 1.2, places=2)
        self.assertAlmostEqual(lit["NO"], 6.0 + 0.2 + 1.8, places=2)
        dark = [ln for ln in events(t, 36) if pos_y(ln) < 384 * case_file.BOX_AT[0]]
        self.assertTrue(dark and all(secs(ln.split(",")[1]) == 6.0 and secs(ln.split(",")[2]) == 12.0 for ln in dark))
        self.assertGreater(secs(events(t, 36)[-1].split(",")[1]), lit["NO"])        # the box types after both are lit
        self.assertTrue(all(secs(ln.split(",")[2]) <= 12.0 for ln in sign_lines(t)))  # the question line + the next
        ep = claim_ep()
        ep["shots"][2].pop("word_t")                                   # no word times: spread by length, in order
        t, _ = ass_case(ep)
        lit = {plain(ln): secs(ln.split(",")[1]) for ln in events(t, 39)}
        self.assertTrue(6.2 < lit["YES"] < lit["NO"] <= 8.7, lit)

    def test_signs_light_at_their_last_mention(self):
        q = "Yes, no one agrees. So yes or no?"                        # (an earlier "yes" and "no" in the line)
        ep = claim_ep(q)
        ep["shots"][2]["word_t"] = [0.2, 0.5, 0.7, 0.9, 1.3, 1.6, 1.9, 2.2]
        t, _ = ass_case(ep)
        lit = {plain(ln): secs(ln.split(",")[1]) for ln in events(t, 39)}
        self.assertAlmostEqual(lit["YES"], 6.2 + 1.6, places=2)
        self.assertAlmostEqual(lit["NO"], 6.2 + 2.2, places=2)

    def test_the_box_fits_its_words(self):
        """The pill is as wide as its mixed-case words (measured), the words in its middle."""
        import fonts
        t, _ = ass_case(claim_ep())
        pill = next(ln for ln in events(t, 35) if "\\fad(120,0)" in ln)
        x0 = int(re.search(r"\\pos\((\d+),", pill)[1])
        bw = 216 - 2 * x0
        last = events(t, 36)[-1]
        fs, x = font_size(last), int(re.search(r"\\pos\((\d+),", last)[1])
        tw = fonts.text_width("YES or NO?", "Arial Black", fs)
        self.assertLess(bw - tw, 384 * (case_file.BOX_AT[1] - case_file.BOX_AT[0]) * 1.6)
        self.assertLessEqual(abs((x - x0) - (x0 + bw - (x + tw))), 2)

    def test_never_over_captions_or_face(self):
        from test_desk_draw import y_range
        for res in ((216, 384), (1080, 1920)):
            W, H = res
            for style in ("pixel", "phrase", "boxed", "highlight", "gradient", "game"):
                for cam in ("waist", "closeup"):
                    t, rep = ass_case(claim_ep(camera=cam), style=style, res=res)
                    self.assertEqual(rep, {"signs": "shown"}, (style, cam))
                    signs = [y_range(ln, res) for ln in sign_lines(t)]
                    self.assertTrue(signs)
                    self.assertGreaterEqual(min(a for a, _ in signs), H * case_file.SIGNS_AT[0] - 1)
                    self.assertLessEqual(max(b for _, b in signs), H * case_file.BOX_AT[1] + 1)
                    self.assertFalse(events(t, 33))                # (no bar)
                    for ln in events(t, 0):                        # the captions while the signs are up: under the box
                        if ",Caption," in ln and secs(ln.split(",")[2]) > 6.0:
                            mv = int(ln.split(",")[7]) or int(next(x for x in t.splitlines()
                                                                  if x.startswith("Style: Caption,")).split(",")[21])
                            sizes = [int(v) for v in re.findall(r"\\fs(\d+)", ln)] or [0]
                            style_fs = int(next(x for x in t.splitlines() if x.startswith("Style: Caption,")).split(",")[2])
                            top = H - mv - max(style_fs, *sizes) - max(1, round(H * 0.006))
                            self.assertGreaterEqual(top, H * case_file.BOX_AT[1], (res, style, cam, ln))
        t, rep = ass_case(claim_ep(), timing=timing_of(4, {3: 0.64}))  # her chin comes down into them on the next line
        self.assertFalse(sign_lines(t))
        self.assertIn("chin", rep["signs"])
        t, _ = ass_case(claim_ep(), style="build")                    # Big sentence text keeps off them
        words = R.sentence_words(claim_ep(), claim_ep()["shots"], timing_of(4), [216, 384],
                                 R.episode_caption_look({}, S.deep_merge(S.DEFAULTS["captions"], {"style": "build"})), {})
        self.assertTrue(sign_lines(t) and words)
        for w in words:
            if w["t"] >= 6.0:
                self.assertFalse(384 * case_file.SIGNS_AT[0] - 2 < w["y"] < 384 * case_file.BOX_AT[1] + 2, w)

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_captions_drawn_under_the_box(self):
        """libass draws the captions of the question line (phrase and pixel styles, a close-up): no ink above the box's
        bottom."""
        W, H = 216, 384
        for style in ("phrase", "pixel"):
            t, _ = ass_case(claim_ep(camera="closeup"), style=style)
            head = t.split("[Events]")[0] + "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, " \
                "MarginV, Effect, Text\n"
            lns = [ln for ln in events(t, 0) if ",Caption," in ln and secs(ln.split(",")[1]) <= 7.6 < secs(ln.split(",")[2])]
            self.assertTrue(lns, style)
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / "c.ass").write_text(head + "\n".join(lns) + "\n", encoding="utf-8")
                raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i",
                                      f"color=black:s={W}x{H}:d=8", "-vf", "ass=c.ass", "-ss", "7.6", "-frames:v", "1",
                                      "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, cwd=d).stdout
            ink = [r for r in range(H) if max(raw[r * W:(r + 1) * W]) > 12]
            self.assertTrue(ink, style)
            self.assertGreater(ink[0], H * case_file.BOX_AT[1], (style, ink[0]))

    def test_one_request(self):
        """Review Focus 3: with the keyword the Instagram file has no signs and the _nokw copy has them on its question
        line; without one: signs, and no _nokw copy is made."""
        import igreply
        ep = claim_ep(cta=True)
        self.assertEqual(ep["case_file"]["ending"], "keyword")
        t, rep = ass_case(ep)
        self.assertFalse(sign_lines(t))
        self.assertIsNone(rep)
        drop = set(igreply.keyword_shots(ep))                          # what run_episode --no-keyword does
        self.assertEqual(drop, {4})
        nokw = dict(ep, shots=[s for k, s in enumerate(ep["shots"]) if k not in drop])
        nokw.pop("cta")
        t, rep = ass_case(nokw)
        self.assertEqual(rep, {"signs": "shown"})
        self.assertTrue(all(6.0 <= secs(ln.split(",")[1]) and secs(ln.split(",")[2]) <= 12.0 for ln in sign_lines(t)))
        plain_ep = claim_ep()
        t, _ = ass_case(plain_ep)
        self.assertTrue(sign_lines(t))
        with mock.patch.object(R.subprocess, "run") as run, mock.patch.object(R, "report"):
            self.assertIsNone(R.keyword_copy(Path("episodes/x.json"), plain_ep, "case_c_test_none"))
            run.assert_not_called()

    def test_never_for_a_mystery_another_language_or_an_old_video(self):
        lt, lt2, old = claim_ep(), claim_ep(), claim_ep()
        lt["language"] = "lt"
        lt2["_language"] = "lt"                                        # (the render's own language)
        old.pop("case_file")
        for ep in (lt, lt2, claim_ep(kind="mystery", ending="open"), old):
            t, rep = ass_case(ep)
            self.assertFalse(sign_lines(t))
            self.assertIsNone(rep)

    def test_no_room_no_signs(self):
        ep = claim_ep()
        ep["shots"][3]["hud"] = [{"kind": "label", "text": "COFFEE"}]
        t, rep = ass_case(ep)
        self.assertFalse(sign_lines(t))
        self.assertTrue(rep["signs"] != "shown")
        t, rep = ass_case(claim_ep("Is it the old lighthouse keeper or the old fishing boat?"))
        self.assertIsNone(rep)                                         # no two short answers: none planned

    def test_review_names_a_planned_sign_left_out(self):
        import review
        ep = claim_ep()
        with tempfile.TemporaryDirectory() as d:
            out = []
            review.case_issues(Path(d), out)
            self.assertEqual(out, [])
            (Path(d) / "case.json").write_text(json.dumps({"signs": "her chin comes down into them"}), encoding="utf-8")
            review.case_issues(Path(d), out)
            self.assertEqual(out[0]["level"], "info")
            self.assertIn("signs", out[0]["what"])
            out.clear()
            (Path(d) / "case.json").write_text(json.dumps({"signs": "shown"}), encoding="utf-8")
            review.case_issues(Path(d), out)
            self.assertEqual(out, [])
        self.assertIn("case_issues", review.check.__code__.co_names)


if __name__ == "__main__":
    if sys.argv[1:] == ["snap"]:
        print(json.dumps(all_hashes()))
    else:
        unittest.main()
