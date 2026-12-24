"""A Cosy explainer's HP bar and risk dial only when the topic is a danger to her own body (the user, 2026-12-24), and code
decides that (body_danger.to_her). Made-up titles, judged by hand before the rules ran."""
import sys
import unittest
from pathlib import Path
from unittest import mock

for _d in ("pipeline", "web"):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / _d))
import autodirect
import body_danger
import templates

PLANTS, GUM = "Is it bad to overwater houseplants?", "Is it bad to swallow gum?"
BARS = r"(?i)\b(hp|risk|gauge|health)\b"

YES = """Is it bad to sleep with wet hair?
What happens if you swallow gum?
What happens if you stop sleeping?
How much coffee is too much?
What happens if you eat mould?
Is it safe to eat moldy bread?
How bad is a sunburn really?
How long can you hold your breath?
What happens if you hold in a sneeze?
Is it bad to crack your knuckles?
How dirty is your pillow?
How dirty is your phone?
How dirty is your kitchen sponge?
How dirty are your hands?
How many germs are on your toothbrush?
How dangerous are germs on your phone?
What happens if you never brush your teeth?
Is it bad to drink coffee every day?
Is it safe to eat raw cookie dough?
Is it safe to eat old leftovers?
Is it bad to shower every day?
Is it bad to eat before bed?
Can you drink too much water?
What happens if you only eat noodles?
Should you skip breakfast?
Is it bad to sit all day?
Can reading in the dark hurt your eyes?
What happens if you stare at the sun?
Is it safe to sleep with contact lenses in?
What happens if you don't drink water for a day?
How long can you survive without water?
Can your cat make you sick?
Is blue light bad for your eyes?
Are energy drinks bad for your heart?
Is it bad to bite your nails?
Should you use cotton buds in your ears?
What happens if you pull an all-nighter?
Is it bad to hold your pee?
What happens if you drink sea water?
Can you eat snow?
What happens if you overdo vitamins?
Is it bad to sleep with a fan on?
Can loud music damage your hearing?
What happens when you are dehydrated?
Is it bad to pop a pimple?
Is it safe to swallow toothpaste?
What happens if you eat too much sugar?
Is it bad to sleep on your stomach?
Do dust mites live in your bed?
Is it bad to nap too long?
How many energy drinks are too many?
Can you eat expired yoghurt?
How long can you stay awake?""".split("\n")

NO = """Is it bad to overwater houseplants?
Why do cats sleep so much?
Can your phone overheat?
Is chocolate bad for dogs?
Is your heart broken?
Should you feed your cat every day?
Do plants get sunburn?
What happens if you feed your dog grapes?
Is it safe to let your cat drink milk?
Can your laptop get a virus?
Is it bad to charge your phone all night?
Is it bad to leave your computer on all night?
What happens if you never update your phone?
How dirty is your bank account?
How dirty is your heart?
How dirty is your mind?
How dirty is your browser history?
How dirty is your dog's bed?
Is it safe to deal with a toxic boss?
Should you eat your feelings?
What happens if you swallow your pride?
Is it bad to compare yourself online?
Should you sleep on a decision?
What happens to the heart when you say goodbye?
What happens if you fall in love?
Is it bad to wash jeans too often?
How much money is too much?
Is it safe to keep money at home?
What happens if you never pay your debt?
Why did the Romans drink from lead cups?
What did medieval people drink instead of water?
How do astronauts sleep in space?
What happens if two black holes collide?
What happens if the moon disappears?
Is it bad to stretch the dough too far?
Is it bad to put hot food in the fridge?
Should you wash your car every week?
Is it bad to idle your engine?
How does a dishwasher clean?
Is it safe to use hand sanitizer on your phone?
What happens if you eat the golden apple in Minecraft?
What happens if you stay in Minecraft for a week?
Why do dogs look guilty?
How do cats wiggle before jumping?
Can goldfish get dehydrated?
Is it bad to repot a cactus in winter?
Can robots get sick?
Should you wear shorts in winter?
Is it safe to rent an empty hotel room?
Why do dreams feel so real?
Are you holding your breath for the next season?
Is it rude to eat with your hands?
How do you cook rice without a cooker?
Why does bread rise?
What happens if you lie about your age?
Is it bad to skip the tutorial?
Is it bad to buy a used mattress?
How do bees make honey?
Should you sleep on a big decision?
Is it bad to nap at work?
What if I fall asleep during a movie?
Should you smoke a brisket overnight?
How long should you sleep train a baby?
What if a vampire drank coffee?
How much coffee does Finland drink?
Should I eat at the restaurant alone?
How many people can sleep in a van?
Can you sleep on a train in Japan?
Should you drink from the good glasses?
What if your toaster never slept?""".split("\n")


class ToHer(unittest.TestCase):
    def test_titles(self):
        self.assertGreater(len(YES) + len(NO), 100)
        self.assertEqual([t for t in YES if not body_danger.to_her(t)], [])
        self.assertEqual([t for t in NO if body_danger.to_her(t)], [])

    def test_idea_and_source_when_the_title_does_not_say(self):
        t = "What happens if you ignore your sponge?"
        self.assertFalse(body_danger.to_her(t))
        self.assertTrue(body_danger.to_her(t, "the kitchen sponge - full of bacteria"))
        self.assertTrue(body_danger.to_her(t, "", "Food poisoning"))

    def test_the_title_wins(self):
        self.assertFalse(body_danger.to_her("Is it bad to overwater houseplants?", "mould in the bedroom", "Mold health issues"))

    def test_nothing_given(self):
        self.assertFalse(body_danger.to_her(None))


class Writer(unittest.TestCase):
    def test_her_bars_only_for_her_own_body(self):
        rules, extras, tools = templates.for_writer("cosy_explainer", GUM)
        self.assertIn("[hp:]", tools)
        self.assertRegex(rules, r"\[hp: 100\].*\[risk: high\]")
        self.assertEqual(extras, {"hp", "gauge"})
        rules, extras, tools = templates.for_writer("cosy_explainer", PLANTS)
        self.assertEqual(tools, "")
        self.assertNotRegex(rules, BARS)                    # no example left to copy
        self.assertIn("[hat: propeller]", rules)
        self.assertIn("[magnify: germs]", rules)
        self.assertEqual(extras, set())

    def test_every_other_kind_as_it_was(self):
        for kind, t in templates.TEMPLATES.items():
            if kind != "cosy_explainer":
                for title in (GUM, PLANTS):
                    self.assertEqual(templates.for_writer(kind, title), (t["script"], templates.extras(kind), t.get("story_tools") or ""))
        self.assertEqual(templates.for_writer(None, GUM), templates.for_writer(templates.DEFAULT, GUM))

    def test_what_the_writer_adds_anyway_goes(self):
        from test_grounded import write
        draft = ["[hat: propeller, hp: 100] Too much water drowns the roots.", "[risk: high] The leaves turn yellow first.",
                 "[gauge: water 90, sad] Then the soil smells like a swamp.", "[hp: 40, risk: low] My fern forgave me on a Sunday."]
        for story in (True, False):
            for title, there in ((PLANTS, False), (GUM, True)):
                rules, extras, _ = templates.for_writer("cosy_explainer", title)
                with mock.patch("llm_writer.research", return_value=("", "")):
                    out, sent = write(story, "cosy_explainer", title, draft=draft, extra=rules, extras=extras)
                (self.assertRegex if there else self.assertNotRegex)("\n".join(out), r"hp: 100")
                (self.assertRegex if there else self.assertNotRegex)("\n".join(out), r"risk: high")
                self.assertIn("hat: propeller", out[0])
                self.assertEqual("[hp: 60]" in str(sent), there)

    def test_the_page_asks_with_the_title(self):
        import make_web
        for title, idea, extras in ((PLANTS, "", set()), (GUM, "", {"hp", "gauge"}),
                                    ("What happens if you ignore your sponge?", "sponge - full of bacteria", {"hp", "gauge"})):
            h = mock.Mock()
            h.body_json.return_value = {"title": title, "idea": idea, "template": "cosy_explainer", "set": "cafe"}
            with mock.patch.object(make_web.llm, "generate_script", return_value=["Hi."]) as made, \
                    mock.patch.object(make_web.S, "load_character", return_value={"name": "Lavender"}):
                make_web.handle(h, "POST", ["ai", "script"])
            self.assertEqual(made.call_args.kwargs["extras"], extras)
            self.assertEqual("[hp: 60]" in made.call_args.kwargs["extra"], bool(extras))

    def test_typed_by_hand_it_always_works(self):
        r = autodirect.direct("[hp: 100] My plant.\n[risk: high] Too wet.", set_name="cafe", title=PLANTS,
                              **templates.pacing("cosy_explainer"))
        self.assertEqual({h["kind"] for s in r["shots"] for h in s.get("hud") or []}, {"hp", "gauge"})


if __name__ == "__main__":
    unittest.main()
