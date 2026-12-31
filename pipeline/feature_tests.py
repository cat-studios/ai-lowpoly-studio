"""One short test video per feature that has only been checked on dev storyboards (2026-12-05: the user said "do all
of those" to "a test batch of one video per feature would show which ones need work").

Run it in the PRODUCTION folder while the studio is running (it uses the studio's own API, like a batch):
    python pipeline/feature_tests.py                 # every test
    python pipeline/feature_tests.py list            # what there is
    python pipeline/feature_tests.py hug phone       # just those
    (--save-only: direct and save, don't render; --port N: another studio than :8765)
Each test is a hand-written script (no AI writer: the point is the feature, not the story), directed by the studio
(/api/autodirect), saved as episodes/zz_test_<name>.json (_2, _3... when there is one already) and queued for rendering. Look at them on the Videos page;
each one's `feature_test` says what to look for.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sentence_text  # noqa: E402
import settings as S  # noqa: E402
import visuals  # noqa: E402
from batch import call  # noqa: E402

CO = "{co}"        # replaced by one of your other characters (tests that need a co-star are skipped without one)

TESTS = {
    "show_it": {
        "title": "What is inside a volcano?", "template": "what_if", "set": "park",
        "look": "she points at things that appear beside her (a volcano, a rock), shows big / small with her arms, "
                "counts on her fingers, and looks at you - no side / high shots on her lines",
        "script": "Ever wondered what is inside a volcano?\n"
                  "A volcano is a mountain with a hot heart of melted rock.\n"
                  "First, the magma sits deep down in a huge chamber.\n"
                  "Second, the pressure builds and builds like a shaken soda.\n"
                  "The rock that comes out is so tiny you could hold it.\n"
                  "But the cloud it makes is enormous, bigger than a city!\n"
                  "So yes, a volcano is a mountain with a hot heart."},
    "headers": {
        "title": "Top 3 weirdest animals", "template": "top_five", "set": "park",
        "look": "a 'NUMBER 3 / the axolotl' style header at the top for each entry, the big question / head fake",
        "script": "These three animals should not exist.\n"
                  "Number 3: the axolotl, a salamander that never grows up.\n"
                  "Number 2: the platypus, a mammal that lays eggs.\n"
                  "Number 1: the mantis shrimp, it punches like a bullet.\n"
                  "Which one would you keep as a pet?"},
    "pov": {
        "title": "POV: you had a long day", "template": "pov", "set": "home",
        "look": "the viewer's low camera, a POV card at the top, a battery that fills up, head pats, emotes",
        "script": "[pov: you had a long day / and she noticed] Hey, you look exhausted.\n"
                  "[battery: you 12] Your battery is almost empty, huh?\n"
                  "[pat] Come here, let me fix that.\n"
                  "[battery: you 60] See? Already better.\n"
                  "[battery: you 100] All charged. Go get some sleep, okay?"},
    "talk_show": {
        "title": "Late night with a catgirl", "template": "talk_show", "set": "r_talk_show",
        "look": "the stage spotlight in a dark room, puns, a sweat / sparkle emote",
        "script": "Good evening and welcome to the show!\n"
                  "[emote: sweat] Tonight's guest cancelled, so it's just me.\n"
                  "[emote: sparkle] Which means I get all the snacks.\n"
                  "Stay tuned, I might even sing."},
    "walk_talk": {
        "title": "What will people say about 2025 in 100 years?", "template": "walk_talk", "set": "park",
        "co_star": True,
        "look": "both walking towards the camera side by side, cameras cycling, boxed sentence captions",
        "script": "In a hundred years, people will study us.\n"
                  f"{CO}: They'll say we talked to our fridges.\n"
                  "And we paid to watch other people play games.\n"
                  f"{CO}: Honestly? Fair.\n"
                  "History is going to roast us."},
    "hug": {
        "title": "When your friend comes back from a trip", "template": "what_if", "set": "home",
        "co_star": True,
        "look": "the co-star walks over and the two hug, arms behind each other's backs, then a solo hug to the camera",
        "script": "My best friend is finally back!\n"
                  f"{CO}: I missed you so much.\n"
                  "[hug] Come here, you!\n"
                  "[hug] And you too, watching this. Group hug."},
    "couch_date": {
        "title": "Movie night on the sofa", "template": "couch_date", "set": "r_living_room",
        "co_star": True,
        "look": "both sitting on the sofa, a pat / poke / cuddle, a kiss with silent close shots, then a tag scene",
        "script": "Okay, movie night. You pick.\n"
                  f"{CO}: [poke] The scary one.\n"
                  "[cuddle] Fine, but I'm hiding behind you.\n"
                  f"{CO}: [pat] Good girl.\n"
                  "[kiss] Thank you for tonight.\n"
                  "[@ kitchen] Tea afterwards, obviously."},
    "phone": {
        "title": "When he doesn't text back", "template": "what_if", "set": "home",
        "look": "the lock screen with her texts stacking, the home screen of made-up apps, then a call screen",
        "script": "[phone: lock, texts: hey / u up? / hellooo??] He still hasn't answered.\n"
                  "[phone: home] Maybe I check every app. Again.\n"
                  "[phone: call] Fine, I'm calling him.\n"
                  "[phone: off] Voicemail. Typical."},
    "desktop": {
        "title": "When your computer has feelings", "template": "desktop", "set": "home",
        "look": "her picture in a window on a made-up desktop, dragged around, an alert box with OK / Cancel",
        "script": "Hi, I live in your computer now.\n"
                  "[drag] Hey! Don't move my window!\n"
                  "[dialog: Warning / Catgirl is feeling ignored] See? Even the computer agrees.\n"
                  "[step_out] Okay, I'm coming out."},
    "signs": {
        "title": "I time travelled to Prague", "template": "what_if", "set": "park",
        "look": "a wooden PRAGUE / 1601 signpost beside her, a paper with 'ETIQUETTE' written on it in her hand",
        "script": "Time travel is real and I tried it.\n"
                  "[sign: PRAGUE / 1601] It is 1601 and the streets smell of soup.\n"
                  "[hold: paper \"ETIQUETTE\"] Rule one, bow to everyone.\n"
                  "So I bowed to a horse. It bowed back."},
    "her_room": {
        "title": "Welcome to my room", "template": "what_if", "set": "home", "home_bookend": "end",
        "look": "the hand-built room (souvenir shelf, desk, cat tree), this season's decorations, a wave at the end",
        "script": "Welcome to my room!\n"
                  "That's my desk where the magic happens.\n"
                  "And that shelf? Souvenirs from every video.\n"
                  "Okay, that's the tour. Bye!"},
    "cosy_game": {
        "title": "How dangerous are germs on your phone?", "template": "cosy_explainer", "set": "r_kitchen",
        "look": "yellow one-word game captions, an HP bar over her head that drops and refills, a risk dial, the "
                "magnifying glass full of germs, a propeller hat, pickup rings under things",
        "script": "[hat: propeller, hp: 100] Your phone is dirtier than you think.\n"
                  "[magnify: germs] Look at all these germs on the screen!\n"
                  "[risk: high, hp: 40] Touching your face after? Risky.\n"
                  "[hp: 100] Wipe it once a day and you're fine."},
    "things_beside": {
        "title": "What I keep on my desk", "template": "what_if", "set": "r_talk_show",
        "look": "things that appear beside her stand on free spots - never on her, on the desk or on each other",
        "script": "[+globe appear object] This globe reminds me to travel.\n"
                  "[+cactus appear object] And this cactus judges me.\n"
                  "[+trophy appear object, +globe vanish] And this is my trophy for best catgirl."},
    # round 2 (2026-12-09): features from 12-05 on that only ran as dev storyboards
    "pet": {
        "title": "Meet my cat", "template": "what_if", "set": "home",
        "look": "her cat (Characters -> Her room and cat) sits beside her in her room, gets its own shot with a meow when named, "
                "sits in her arms when she picks it up, bounces when patted",
        "script": "Okay, I have to introduce someone very important.\n"
                  "This is my cat, the real boss of this room.\n"
                  "Let me pick my cat up for a second.\n"
                  "Good kitty, yes you are, my cat.\n"
                  "Anyway, that's the boss. Bye!"},
    "frames": {
        "title": "Three inventions that changed everything", "template": "quick_facts", "set": "r_museum",
        "look": "framed pictures on an easel with a brass year plate, shown full screen when the year is said",
        "script": "Some inventions changed everything.\n"
                  "[frame: the printing press / 1440] Around 1440 books could suddenly be copied fast.\n"
                  "In 1876 the first telephone call was made.\n"
                  "And in 1969 people walked on the moon.\n"
                  "What will be next?"},
    "places": {
        "title": "I visited every dream I ever had", "template": "what_if", "set": "r_pink_suburb",
        "look": "ready places (pink suburb, pastel poolrooms, endless hills, cloud road) keep their colours, soft "
                "contact shadows under things, a whoosh before each place change",
        "script": "Last night I walked through every dream I ever had.\n"
                  "First a pink street where every house was the same.\n"
                  "[@ r_pastel_poolrooms] Then pools that went on forever.\n"
                  "[@ r_endless_hills] Then green hills with nobody on them.\n"
                  "[@ r_cloud_road] And a road above the clouds.\n"
                  "I woke up and my feet were wet."},
    "night": {
        "title": "My living room at night", "template": "what_if", "set": "r_living_room",
        "look": "day, then sunset, then night: the sky darkens, lamps glow and light the room, windows turn dark blue",
        "script": "It's a lazy afternoon in here.\n"
                  "[sunset] The sun is going down already.\n"
                  "[night] Now it's night and the lamps are on.\n"
                  "This is my favourite time of day."},
    "furniture": {
        "title": "My perfect lazy day", "template": "what_if", "set": "home",
        "look": "she sits on a chair facing the room (not her back to you), lies on the bed (on top, not inside it), "
                "and faces the camera again after",
        "script": "Today I'm doing absolutely nothing.\n"
                  "[sit] I sit down on my chair and stare at the wall.\n"
                  "Then I lie down on the bed for a nap.\n"
                  "Okay, I'm up. Productivity!"},
    "holding": {
        "title": "Things I carry everywhere", "template": "what_if", "set": "r_kitchen",
        "look": "held things stay hand-sized (about her head at most) and in her hand below her face, even a big one",
        "script": "These are the things I carry everywhere.\n"
                  "[hold: coffee mug] Coffee, obviously.\n"
                  "[hold: umbrella] An umbrella, just in case.\n"
                  "[hold: school bus] And a tiny school bus. Don't ask."},
    # round 3 (2026-12-14): generic people, Kokoro, others' actions out of her mouth
    "generic_people": {
        "title": "Who keeps stealing my mail?", "template": "mini_story", "set": "r_suburb_street",
        "look": "the mailman reads as a man and the policewoman as a woman, each in their own colours with their OWN "
                "voice; the construction worker is your Harry; the stranger is a generic person, not one of your models",
        "script": "Someone keeps stealing my mail.\n"
                  "[+mailman enter] Mailman: I delivered it, I swear!\n"
                  "[+policewoman enter] Policewoman: Ma'am, we're on the case.\n"
                  "[+construction_worker enter] Construction Worker: Wasn't me, I was pouring concrete.\n"
                  "[+stranger enter] Stranger: I'm just here for the drama.\n"
                  "Okay. Everyone is a suspect now."},
    "kokoro": {
        "title": "My new voice", "template": "what_if", "set": "home",
        "voice": {"engine": "kokoro", "name": "af_heart", "speed": 1.0},
        "look": "she speaks with the Kokoro voice af_heart (not Edge, not her clone), captions in time with the words",
        "script": "Hey, do I sound different today?\n"
                  "I'm trying out a brand new voice.\n"
                  "It runs on the computer, no internet needed.\n"
                  "Tell me if you like it."},
    "others_act": {
        "title": "Tiny pokes my nose", "template": "mini_story", "set": "home", "tidy": True,
        "look": "Tiny pokes her (not her reading 'Then Tiny pokes my nose' aloud); 'Lavender, did you just...' is "
                "Tiny's line in his voice; no purple / green slab over the floor",
        "script": "[+tiny enter] Something is poking me.\n"
                  "Then Tiny with a snicker pokes my nose.\n"
                  "{her}, did you just sneeze on me?\n"
                  "Tiny: Maybe.\n"
                  "I'm never sitting next to you again."},
    # round 4 (2026-12-17): pictures on cue. visuals = {the script's line, from 1: its shot's `visual`}
    "pictures": {
        "title": "The sea is stranger than you think", "template": "what_if", "set": "r_kitchen",
        "look": "beside her, each as she says its word and never over a face: 71 % counting up, a drawn whale, a seahorse cut "
                "out, the words NO BONES, two bars (8 and 5), a plant with a red X. A drawing that failed = its word instead",
        "script": "The sea is stranger than you think.\n"
                  "Water covers about 71 percent of our planet.\n"
                  "A blue whale is the biggest animal we know of.\n"
                  "With seahorses, the dads carry the babies.\n"
                  "And a shark has no bones at all.\n"
                  "An octopus has eight arms and most starfish have five.\n"
                  "Sea sponges look like plants, but they are animals.\n"
                  "So which one surprised you most?",
        "visuals": {
            2: {"kind": "number", "word": "71", "where": "float", "value": 71, "unit": "percent", "count": True},
            3: {"kind": "picture", "word": "whale", "where": "float", "subject": "a blue whale swimming in the sea"},
            4: {"kind": "icon", "word": "seahorses", "where": "float", "subject": "a yellow seahorse"},
            5: {"kind": "words", "word": "bones", "where": "float", "text": "no bones"},
            6: {"kind": "bars", "word": "eight", "where": "float",
                "bars": [{"label": "octopus", "value": 8}, {"label": "starfish", "value": 5}]},
            7: {"kind": "icon", "word": "plants", "where": "float", "subject": "a green plant in a flower pot", "cross": True}}},
    "board": {
        "title": "Spiders in two minutes", "template": "what_if", "set": "r_classroom",
        "look": "all of it on the blackboard, wiped clean first, in chalk: INSECT with a red X, two bars (6 and 8), a web, 50000 "
                "counting up, HARMLESS. She stands beside the board and points, both are in the picture",
        "script": "Okay class, today it is all about spiders.\n"
                  "[waist] A spider is not an insect, it is an arachnid.\n"
                  "[waist] Insects have six legs and spiders have eight.\n"
                  "[waist] Many of them build a web from silk.\n"
                  "[waist] We know more than 50,000 kinds of them.\n"
                  "[waist] Nearly all of them are harmless to people.\n"
                  "Class is over, be nice to the next one.",
        "visuals": {
            2: {"kind": "words", "word": "insect", "where": "surface", "text": "insect", "cross": True},
            3: {"kind": "bars", "word": "six", "where": "surface",
                "bars": [{"label": "insects", "value": 6}, {"label": "spiders", "value": 8}]},
            4: {"kind": "icon", "word": "web", "where": "surface", "subject": "a round spider web"},
            5: {"kind": "number", "word": "50,000", "where": "surface", "value": 50000, "unit": "kinds", "count": True},
            6: {"kind": "words", "word": "harmless", "where": "surface", "text": "harmless"}}},
    "stage": {
        "title": "The moon is leaving us", "template": "what_if", "set": "r_theatre_stage", "sentences": True,
        "look": "on the big screen behind her: 4 centimetres, the moon, GOODBYE; she stands under it and points. Big sentence "
                "text: only the lines without a picture have one big word",
        "script": "The moon is slowly leaving us.\n"
                  "[waist] Every year it drifts almost 4 centimetres away.\n"
                  "That is about as fast as your fingernails grow.\n"
                  "[waist] People walked on the moon, and their footprints are still there.\n"
                  "There is no wind that could blow them away.\n"
                  "[waist] So look up tonight and say goodbye.",
        "visuals": {
            2: {"kind": "number", "word": "4", "where": "surface", "value": 4, "unit": "centimetres", "count": True},
            4: {"kind": "picture", "word": "moon", "where": "surface", "subject": "a grey full moon with craters"},
            6: {"kind": "words", "word": "goodbye", "where": "surface", "text": "goodbye"}}},
}


def co_star(active):
    """One of your other characters that has a model (for the tests with two characters)."""
    for cid in S.character_ids():
        if cid == active:
            continue
        prof = S.load_character(cid)
        if prof.get("model") and (S.ROOT / prof["model"]).exists():
            return cid, prof.get("name") or cid
    return None, None


def test_captions(t):
    """The test's own captions: your global ones with every game overlay switched on (a test is there to show
    them - your Settings may have them off) and the kind's own caption look."""
    import templates
    cap = json.loads(json.dumps(S.load_settings().get("captions") or {}))
    cap["hud"] = True
    cap["stickers"] = True
    cap["hud_kinds"] = {k: True for k in list((cap.get("hud_kinds") or {})) + list(HUD_KINDS)}
    style = templates.TEMPLATES.get(t.get("template") or "", {}).get("caption_style")
    if style:
        cap["style"] = style
    if t.get("sentences"):                  # Big sentence text
        cap["style"] = sentence_text.STYLE
    return cap


HUD_KINDS = ("meter", "count", "tag", "label", "bubble", "header", "arrow", "pov", "dialog", "card", "hp", "gauge",
             "pickup")


def make(name, t, base, active, co, render=True):
    script = t["script"]
    co_stars = []
    if t.get("co_star"):
        if not co[0]:
            print(f"  {name}: skipped - it needs a second character (Characters page)")
            return None
        script = script.replace(CO, co[1])
        co_stars = [co[0]]
    if t.get("tidy"):        # run the writer's cleanup on it, as if the AI had written it
        import llm_lines
        her = S.load_character(active) if active else {}
        script = script.replace("{her}", her.get("name") or "Lavender")
        script = "\n".join(llm_lines.tidy_writer_lines(script.splitlines(), her)[0])
    d = call(base, "POST", "/api/autodirect", {
        "script": script, "set": t["set"], "start": "front", "cast": {}, "co_stars": co_stars, "beat_words": 4,
        "beat_sets": [], "cast_ai": False, "scene_ai": False, "character": "", "title": t["title"],
        "scene_policy": "reuse", "template": t["template"]})
    for n, (first, _, _) in enumerate(visuals.lines(d["shots"]), 1):
        if n in t.get("visuals", {}):
            d["shots"][first]["visual"] = t["visuals"][n]
    taken = {e["id"] for e in call(base, "GET", "/api/episodes")}      # never over an earlier one: you may have made it yours
    eid = base_id = f"zz_test_{name}"
    n = 1
    while eid in taken:
        n += 1
        eid = f"{base_id}_{n}"
    ep = {"title": t["title"], "set": d["set"], "start": d["start"], "shots": d["shots"], "script": script,
          "template": t["template"], "feature_test": t["look"], "captions": test_captions(t)}
    if t["template"] == "cosy_explainer" or "rings" in t.get("look", ""):
        ep["rings"] = True
    if co_stars:
        ep["co_stars"] = co_stars
    if d.get("cast"):
        ep["cast"] = d["cast"]
    if t.get("voice"):
        ep["voice"] = t["voice"]
    if t.get("home_bookend"):
        ep["home_bookend"] = t["home_bookend"]
    call(base, "PUT", f"/api/episodes/{eid}", ep)
    if not render:
        print(f"  {eid}: saved ({len(ep['shots'])} shots)")
        return eid
    job = call(base, "POST", "/api/render", {"id": eid, "fresh_voice": False, "reuse_frames": False})
    print(f"  {eid}: queued (render job {job.get('id')}) - look for: {t['look']}")
    return eid


def main(args):
    if args[:1] == ["list"]:
        for k, t in TESTS.items():
            print(f"{k:14} {t['title']} - {t['look']}")
        return
    render = "--save-only" not in args
    port = 8765
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
        args = [a for i, a in enumerate(args) if a != "--port" and (i == 0 or args[i - 1] != "--port")]
    args = [a for a in args if a != "--save-only"]
    pick = [a for a in args if a in TESTS] or list(TESTS)
    unknown = [a for a in args if a not in TESTS]
    if unknown:
        sys.exit(f"unknown test(s): {', '.join(unknown)} - `python pipeline/feature_tests.py list` shows them")
    cfg = S.load_settings()
    base = f"http://127.0.0.1:{port}"
    try:
        call(base, "GET", "/api/jobs", timeout=10)
    except Exception as exc:
        sys.exit(f"The studio isn't answering at {base} ({exc.__class__.__name__}) - start it first")
    active = cfg.get("active_character")
    co = co_star(active)
    print(f"{len(pick)} feature test(s)" + (f", co-star {co[1]}" if co[0] else ", no co-star available"))
    made = []
    for name in pick:
        try:
            eid = make(name, TESTS[name], base, active, co, render)
            if eid:
                made.append(eid)
        except Exception as exc:
            print(f"  {name}: failed ({exc})")
        time.sleep(0.5)
    print(f"{len(made)} queued - they render one after another; see the Videos page." if render
          else f"{len(made)} saved (not rendered).")


if __name__ == "__main__":
    main(sys.argv[1:])
