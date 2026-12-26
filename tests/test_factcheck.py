"""Fact check (pipeline/factcheck.py), its report in review.py, and the writer's hooks/endings.  python -m unittest discover tests"""
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import factcheck  # noqa: E402
import grounded  # noqa: E402
import igreply  # noqa: E402
import llm  # noqa: E402
import review  # noqa: E402

EP = {"template": "quick_facts", "shots": [{"line": "Octopuses have three hearts."}, {"line": "Bananas are berries."},
                                             {"line": "Wow, you didn't know that!"}]}
SETTINGS = {"ollama": {"url": "http://x", "model": "m"}}


class FactCheck(unittest.TestCase):
    def run_check(self, extracted, verdicts, articles):
        build = Path(tempfile.mkdtemp())
        chat = mock.Mock(side_effect=[extracted] + verdicts)
        with mock.patch.object(factcheck.S, "load_settings", lambda: SETTINGS), \
                mock.patch.object(factcheck.llm, "chat_json", chat), \
                mock.patch.object(factcheck, "article", lambda q, claim="", whole=False: articles.get(q, (None, ""))):
            res = factcheck.check_episode(EP, build, log=lambda *a: None)
        return res, build

    def test_claims_are_judged_against_the_article_and_saved(self):
        extracted = {"claims": [{"n": 1, "claim": "Octopuses have three hearts.", "search": "octopus heart"},
                                {"n": 2, "claim": "Bananas are berries.", "search": "banana"}]}
        articles = {"octopus heart": ("https://en.wikipedia.org/wiki/Octopus", "An octopus has three hearts."),
                    "banana": ("https://en.wikipedia.org/wiki/Banana", "A banana is an elongated, edible fruit.")}
        verdicts = [{"verdict": "supported", "note": "the article says so"},
                    {"verdict": "contradicted", "note": "bananas are not berries in the botanical sense"}]
        verdicts.append(verdicts[1])                                   # asked twice
        res, build = self.run_check(extracted, verdicts, articles)
        self.assertEqual(res["status"], "done")
        by_claim = {c["claim"]: c for c in res["claims"]}
        self.assertEqual(by_claim["Octopuses have three hearts."]["verdict"], "supported")
        self.assertEqual(by_claim["Bananas are berries."]["verdict"], "contradicted")
        self.assertEqual(by_claim["Bananas are berries."]["shot"], 2)
        self.assertEqual(by_claim["Octopuses have three hearts."]["source"], "https://en.wikipedia.org/wiki/Octopus")
        saved = json.loads((build / "facts.json").read_text(encoding="utf-8"))
        self.assertEqual(len(saved["claims"]), 2)

    def test_no_article_means_unknown_without_a_judging_call(self):
        extracted = {"claims": [{"n": 1, "claim": "Octopuses have three hearts.", "search": "nothing"}]}
        res, _ = self.run_check(extracted, [], {})
        self.assertEqual(res["claims"][0]["verdict"], "unknown")

    def test_a_model_that_cannot_run_never_fails_the_render(self):
        build = Path(tempfile.mkdtemp())
        with mock.patch.object(factcheck.S, "load_settings", lambda: SETTINGS), \
                mock.patch.object(factcheck.llm, "chat_json", mock.Mock(side_effect=OSError("refused"))):
            res = factcheck.check_episode(EP, build, log=lambda *a: None)
        self.assertEqual(res["status"], "error")
        self.assertTrue((build / "facts.json").exists())

    def test_the_judge_reads_the_paragraphs_about_the_claim(self):
        text = ("The octopus is a soft-bodied mollusc with eight limbs and no skeleton at all.\n"
                "== Anatomy ==\n"
                "Octopuses live in every ocean, and many species live on the sea floor near the coast.\n"
                "They have three hearts: one pumps blood round the body, two pump it through the gills.\n")
        got = factcheck.relevant(text, "Octopuses have three hearts")
        self.assertIn("three hearts", got)
        self.assertTrue(got.startswith("The octopus is"))           # the intro always comes first
        self.assertNotIn("== Anatomy ==", got)

    def test_a_claim_its_line_never_made_is_dropped(self):
        extracted = {"claims": [{"n": 3, "claim": "It is a secret.", "search": "secret"},      # line 3: "Wow, you didn't..."
                                {"n": 1, "claim": "Octopuses possess three hearts.", "search": "nothing"}]}
        res, _ = self.run_check(extracted, [], {})
        self.assertEqual([c["claim"] for c in res["claims"]], ["Octopuses possess three hearts."])

    def test_a_claim_about_the_speaker_is_not_a_fact(self):
        extracted = {"claims": [{"n": 3, "claim": "You didn't know that.", "search": "know"},
                                {"n": 1, "claim": "Octopuses possess three hearts.", "search": "nothing"}]}
        res, _ = self.run_check(extracted, [], {})
        self.assertEqual([c["claim"] for c in res["claims"]], ["Octopuses possess three hearts."])

    def test_an_article_about_something_else_is_no_source(self):
        pages = {"query": {"search": [{"title": "Jackie - Public, Private, Secret"}], "pages": [
            {"extract": "Jackie - Public, Private, Secret is a 2008 documentary film about a famous woman's life."}]}}
        with mock.patch.object(factcheck, "_wiki", lambda params: pages):
            self.assertEqual(factcheck.article("bananas", "Bananas grow on trees"), (None, ""))

    def test_the_same_script_reuses_the_last_check(self):
        extracted = {"claims": [{"n": 1, "claim": "Octopuses have three hearts.", "search": "nothing"}]}
        res, build = self.run_check(extracted, [], {})
        chat = mock.Mock(side_effect=AssertionError("the model was asked again"))
        with mock.patch.object(factcheck.S, "load_settings", lambda: SETTINGS), \
                mock.patch.object(factcheck.llm, "chat_json", chat):
            again = factcheck.check_episode(EP, build, log=lambda *a: None)
        self.assertEqual(again["claims"], res["claims"])

    def test_only_fact_kinds_are_checked(self):
        self.assertTrue(factcheck.applies({"template": "myth_or_fact"}, {}))
        self.assertFalse(factcheck.applies({"template": "what_if"}, {}))
        self.assertFalse(factcheck.applies({"template": "quick_facts"}, {"facts": {"check": False}}))


PAGE = {"url": "https://example.org/octopus", "title": "Octopus hearts",
        "text": "An octopus has three hearts and nine brains, says the aquarium on its page.\nBananas are sold at the gate >>> for 2 euros each."}
HEARTS = {"claims": [{"n": 1, "claim": "Octopuses have three hearts.", "search": "octopus heart"}]}
WIKI_HEARTS = ("https://en.wikipedia.org/wiki/Octopus", "An octopus has three hearts.")


class YourSource(unittest.TestCase):
    def check(self, ep, answers, article=None, build=None):
        self.chat = mock.Mock(side_effect=answers)
        self.article = mock.Mock(side_effect=article or AssertionError("Wikipedia was asked"))
        with mock.patch.object(factcheck.S, "load_settings", lambda: SETTINGS), \
                mock.patch.object(factcheck.llm, "chat_json", self.chat), mock.patch.object(factcheck, "article", self.article):
            return factcheck.check_episode(ep, build or Path(tempfile.mkdtemp()), log=lambda *a: None)

    def test_the_source_is_read_and_wikipedia_is_not_asked(self):
        for url in (PAGE["url"], ""):
            for verdict in ("supported", "contradicted"):
                res = self.check({**EP, "source": {**PAGE, "url": url}}, [HEARTS, *[{"verdict": verdict, "note": "n"}] * 2])
                c = res["claims"][0]
                self.assertEqual((c["verdict"], c["source"], c["from"], c["note"]), (verdict, url, "yours", "n"))
                self.article.assert_not_called()
        system, user = self.chat.call_args.args[2:4]
        self.assertNotIn("Wikipedia", system + user)
        self.assertIn("<<<SOURCE\nAn octopus has three hearts", user)
        self.assertEqual(user.count(">>>"), 1)                    # nothing in the text closes the marks

    def test_contradicted_only_when_the_bare_claim_is_too(self):
        long = {"claims": [{"n": 1, "claim": "Octopuses have three hearts, with two of them in the arms.", "search": "x"}]}
        for again, want in (("supported", "unknown"), ("contradicted", "contradicted")):      # (supported = only a part of it is)
            res = self.check({**EP, "source": PAGE}, [long, {"verdict": "contradicted", "note": "1"}, {"verdict": again, "note": "2"}],
                             [(None, "")])
            self.assertEqual(res["claims"][0]["verdict"], want)
            self.assertTrue(self.chat.call_args.args[3].endswith("\nFACT: Octopuses have three hearts"))
        for claim, bare in (("It is 8,848.86 m tall.", "It is 8,848.86 m tall."), ("In the year 2011, octopuses ran.", "In the year 2011, octopuses ran."),
                            ("Honey never spoils because it has little water.", "Honey never spoils"), ("In 1992, a moon was found, with a ring", "In 1992, a moon was found, with a ring")):
            self.assertEqual(factcheck.BARE.sub(r"\1", claim), bare)

    def test_myth_and_fact_are_claims_about_the_line_before(self):
        shots = [{"line": x} for x in ("Octopuses have blue blood. Myth or fact?", "Myth! It is copper.", "They also sing. Myth or fact?", "Fact! They sing.")]
        blue, sing = ({"claims": [{"n": n, "claim": c, "search": "x"}]} for n, c in ((1, "Octopuses have blue blood."), (4, "Octopuses sing.")))
        for found, said, want, text in ((blue, "supported", "contradicted", "It's a myth: Octopuses have blue blood."),
                                        (blue, "contradicted", "supported", "It's a myth: Octopuses have blue blood."),
                                        (sing, "supported", "supported", "Octopuses sing.")):
            found["claims"] += [{**found["claims"][0], "n": found["claims"][0]["n"] // 2 * 2 or 2}]             # given twice
            c = self.check({"template": "myth_or_fact", "title": "Octopus facts", "shots": shots, "source": PAGE},
                           [found, *[{"verdict": said, "note": "n"}] * 2])["claims"][0]
            self.assertEqual((c["verdict"], c["claim"]), (want, text))
            self.assertEqual(self.chat.call_count, 3 if want == "contradicted" else 2)
        self.assertTrue(self.chat.call_args_list[0].args[3].startswith("TITLE: Octopus facts\n1. Octopuses"))
        for before, her, right in (("Bats are blind.", "Myth! Bats see just fine.", "Bats can see."),                # her own answer, not the myth
                                   ("Humans only use ten percent of their brain.", "Myth! We use all of it.", "Humans use all of their brain."),
                                   ("Goldfish have a three-second memory.", "Myth! They remember for months.", "Goldfish have a good memory.")):
            for said in ("supported", "contradicted"):
                c = self.check({"shots": [{"line": before}, {"line": her}], "source": PAGE},
                               [{"claims": [{"n": 2, "claim": right, "search": "x"}]}, *[{"verdict": said, "note": "n"}] * 2], [(None, "")])["claims"][0]
                self.assertEqual(c["verdict"], "unknown", (right, said))
        for adds in ("The blood is blue from copper.", "Octopuses don't have blue blood."):           # not the statement itself
            c = self.check({"shots": shots, "source": PAGE}, [{"claims": [{"n": 2, "claim": adds, "search": "x"}]}, {"verdict": "supported"}])
            self.assertEqual((c["claims"][0]["claim"], c["claims"][0]["verdict"]), (adds, "supported"))

    def test_a_line_is_only_wrong_when_the_whole_page_says_so_too(self):
        long = {**PAGE, "text": "Octopuses have three hearts.\n" + "\n".join(f"Octopuses hide in hole {i}, all day long and all night too." for i in range(200)) + "\nThe end of it."}
        no, art = {"verdict": "contradicted", "note": "n"}, (WIKI_HEARTS[0], long["text"])
        for src, articles in (({"source": long}, None), ({}, [art])):
            for whole, want in (("contradicted", "contradicted"), ("supported", "unknown"), ("unknown", "unknown")):
                res = self.check({**EP, **src}, [HEARTS, no, no, {"verdict": whole, "note": "w"}], articles)         # (nothing else is looked up)
                self.assertEqual(res["claims"][0]["verdict"], want, (src and 1, whole))
                prompts = [c.args[3] for c in self.chat.call_args_list[1:]]
                self.assertEqual(["The end of it" in p for p in prompts], [False, False, True])
                self.assertLess(len(prompts[2]), 20500)
        self.assertTrue(self.article.call_args.kwargs["whole"])

    def test_a_question_is_never_fixed(self):
        for line, n in (("[sad] Do octopuses have two hearts?", 0), ("Wait. Two hearts?", 1), ("Two hearts? Really?!", 0), ("Two hearts? Wow!", 1)):
            res = {"claims": [{"line": line, "claim": "x", "verdict": "contradicted"}]}
            with mock.patch.object(factcheck.llm, "chat_json", return_value={"line": "Three hearts."}):
                self.assertEqual(factcheck.fix_lines(f"a\n{line}\nb", res, {"url": "u"}, "m", lambda *a: None)[1], n, line)

    def test_myth_and_fact_in_the_same_line(self):
        def verdict(line, claim, said):
            c = self.check({"shots": [{"line": "Tulips!"}, {"line": line}], "source": PAGE},
                           [{"claims": [{"n": 2, "claim": claim, "search": "x"}]}, *[{"verdict": said, "note": "n"}] * 3], [(None, "")] * 2)["claims"][0]
            return c["verdict"], c["claim"].startswith("It's a myth")
        line = "They say octopuses cost more than a mansion. Myth! Some did fetch crazy prices."
        self.assertEqual(verdict(line, "Octopuses cost more than a mansion.", "supported"), ("contradicted", True))
        self.assertEqual(verdict(line, "Octopuses cost more than a mansion.", "contradicted"), ("supported", True))
        self.assertEqual(verdict(line, "Some octopuses did fetch crazy prices.", "supported"), ("supported", False))
        self.assertEqual(verdict("Octopuses cost a mansion? Fact! They did.", "Octopuses cost a mansion.", "supported"), ("supported", False))

    def test_her_own_guess_is_not_a_claim(self):
        def claims(*lines, n=1, claim="Octopuses have three hearts."):
            got = self.check({"shots": [{"line": x} for x in lines], "source": PAGE},
                             [{"claims": [{"n": n, "claim": claim, "search": "x"}]}, {"verdict": "supported", "note": "n"}])["claims"]
            return len(got)
        for guess in ("I bet octopuses have three hearts!", "[smug] Maybe octopuses have three hearts.", "My guess is, octopuses have three hearts.",
                      "Wow. I guess octopuses have three hearts. Cute!", "Octopuses have three hearts, maybe?"):
            self.assertEqual(claims(guess), 0, guess)
        self.assertEqual(claims("I bet octopuses", "have three hearts."[:-1], n=2), 0)                  # one sentence in two shots
        for plain in ("Octopuses have three hearts.", "Maybe I'm dumb. Octopuses have three hearts.", "I bet you didn't know octopuses have three hearts!",
                      "Octopuses have three hearts. I bet they're tired."):
            self.assertEqual(claims(plain), 1, plain)
        self.assertEqual(claims("I bet it's cute.", "Octopuses have three hearts.", n=2), 1)
        self.assertIn("I bet", factcheck.EXTRACT)
        self.assertIn("a guest's", factcheck.EXTRACT)

    def test_what_it_does_not_cover_goes_to_wikipedia(self):
        res = self.check({**EP, "source": PAGE}, [HEARTS, {"verdict": "unknown"}, {"verdict": "supported", "note": "w"}],
                         [WIKI_HEARTS])
        c = res["claims"][0]
        self.assertEqual((c["verdict"], c["source"], c["from"], c["note"]), ("supported", WIKI_HEARTS[0], "wikipedia", "w"))

    def test_without_a_source_nothing_changes(self):
        build = Path(tempfile.mkdtemp())
        for bad in (None, "text", {}, {"text": None}, {"text": "  "}, {"url": "https://x.org"}, ["x"]):
            ep = {**EP, "source": bad}
            self.assertFalse(factcheck.applies({**ep, "template": "what_if"}))
            res = self.check(ep, [HEARTS, {"verdict": "supported"}], [WIKI_HEARTS], Path(tempfile.mkdtemp()))
            self.assertEqual(res["key"], "b3582e2528465e6d")
            self.assertEqual(self.chat.call_args.args[2:], (factcheck.JUDGE, "FACT: Octopuses have three hearts.\n\n"
                             "ARTICLE (https://en.wikipedia.org/wiki/Octopus):\nAn octopus has three hearts."))
            self.assertEqual(res["claims"][0]["from"], "wikipedia")
        old = {"key": res["key"], "status": "done", "claims": [{"claim": "x", "verdict": "supported"}]}      # before `from`
        (build / "facts.json").write_text(json.dumps(old), encoding="utf-8")
        self.assertEqual(self.check(EP, [], build=build), old)

    def test_another_source_is_another_check(self):
        build = Path(tempfile.mkdtemp())
        first = self.check({**EP, "source": PAGE}, [HEARTS, {"verdict": "supported"}], build=build)
        self.assertEqual(self.check({**EP, "source": PAGE}, [], build=build), first)               # reused
        keys = {first["key"], factcheck.script_key(factcheck.spoken_lines(EP))}
        for src in ({**PAGE, "text": PAGE["text"] + " More."}, {**PAGE, "url": ""}):
            keys.add(self.check({**EP, "source": src}, [{"claims": []}], build=build)["key"])
        self.assertEqual(len(keys), 4)

    def test_any_kind_with_a_source_is_checked(self):
        self.assertTrue(factcheck.applies({"template": "what_if", "source": PAGE}, {}))
        self.assertFalse(factcheck.applies({"source": PAGE}, {"facts": {"check": False}}))

    def test_the_judge_reads_short_facts_and_other_languages(self):
        for text, fact in (("The tower is a landmark that a lot of people visit every year.\nBuilt: 1980", "Built: 1980"),
                           ("Bokštas stovi didelio miesto parke ir yra labai aukštas.\nJis buvo pastatytas tik 1980 metais, po ilgų darbų.", "1980")):
            self.check({**EP, "source": {"url": "", "text": text}}, [HEARTS, {"verdict": "supported"}])
            self.assertIn(fact, self.chat.call_args.args[3])

    def test_a_judge_that_fails_is_not_wikipedia(self):
        res = self.check({**EP, "source": PAGE}, [HEARTS, OSError("x")])
        c = res["claims"][0]
        self.assertEqual((c["verdict"], c["source"], c["from"], c["note"]), ("unknown", PAGE["url"], "yours", "couldn't check it (OSError)"))
        self.assertTrue(c["unsure"])                                                     # (guess_lines leaves its line alone)
        with mock.patch.object(Path, "write_text", mock.Mock(side_effect=PermissionError("x"))):      # (can't be saved)
            self.assertEqual(self.check(EP, [{"claims": []}])["status"], "error")
        self.check({**EP, "source": {**PAGE, "url": "\ud83d"}}, [HEARTS, {"verdict": "supported"}])

    SCRIPT = "Hook line!\nIt swims.\n[closeup] Octopuses have 2 hearts.\nIt hides.\nIt naps.\nBye!"

    def fix(self, answers, whose="yours", ep=None, note="it has three", script=SCRIPT, line="Octopuses have 2 hearts."):
        res = {"claims": [{"verdict": "contradicted", "line": ln, "claim": ln, "note": note, "from": whose}
                          for ln in ([line] if isinstance(line, str) else line)]}
        answers = [answers] * 4 if isinstance(answers, str) else answers
        self.chat = mock.Mock(side_effect=[{"line": a} for a in answers])
        with mock.patch.object(factcheck.llm, "chat_json", self.chat):
            return factcheck.fix_lines(script, res, {"url": "x"}, "m", lambda *a: None,
                                       ep or {"title": "Octopus facts", "source": PAGE})[0].split("\n")

    def test_what_no_page_has_becomes_her_guess(self):
        line, page = "Octopuses taste with their knees.", {"title": "Octopus facts", "source": PAGE}
        script = f"Hook line!\n[closeup] {line}\nBye!"

        def told(new, script=script, ep=page, **more):
            chat = mock.Mock(side_effect=[{"line": new}] if isinstance(new, str) else new)
            res = {"claims": [{"verdict": "unknown", "line": line, "claim": line, "note": "", "from": "wikipedia", **more}]}
            with mock.patch.object(factcheck.llm, "chat_json", chat):
                return factcheck.guess_lines(script, res, {"url": "x"}, "m", ep, lambda *a: None)[0].split("\n")[1]
        self.assertEqual(told("I bet octopuses taste with their knees."), "[closeup] I bet octopuses taste with their knees.")
        was = f"[closeup] {line}"
        for bad in ("Octopuses taste with their knees!", "I bet octopuses taste with their elbows.", "I bet octopuses taste with their 8 knees.",
                    "I bet octopuses never taste with their knees.", "", OSError("off"), [ValueError("x")]):
            self.assertEqual(told([bad] if isinstance(bad, OSError) else bad), was, bad)
        self.assertEqual(told("I bet an octopus tastes with its knees.", script=script.replace(line, "So, no tongue, just... knees."),
                              line="So, no tongue, just... knees.", claim="An octopus tastes with its knees."),
                         "[closeup] I bet an octopus tastes with its knees.")           # its subject named
        self.assertEqual(told([], verdict="supported"), was)
        self.assertEqual(told([], unsure=True), was)                                     # nobody could look, or half right
        self.assertEqual(told([], ep={"title": "x"}), was)                               # no source: as before
        asks = f"Hook line!\n{line[:-1]}?\nBye!"
        self.assertEqual(told([], script=asks), asks.split("\n")[1])

    GONE = ["Hook line!", "It swims.", "It hides.", "It naps.", "Bye!"]

    def test_a_wrong_line_is_rewritten_from_the_source(self):
        self.assertEqual(self.fix("An octopus has three hearts!")[2], "[closeup] An octopus has three hearts!")
        self.assertEqual(self.chat.call_count, 1)
        system, user = self.chat.call_args.args[2:4]
        self.assertNotIn("wikipedia", (system + user).lower())
        self.assertIn("<<<SOURCE\nAn octopus has three hearts and nine brains", user)
        self.assertIn("it has three", user)
        self.assertIn("TITLE: Octopus facts", user)

    def test_a_fix_never_brings_something_the_source_does_not_have(self):
        for bad in ("An octopus has 12 hearts!", "Scientists found its hearts!", "Its hearts [+bomb enter] beat!", "..."):
            for whose in ("yours", "wikipedia"):
                self.assertEqual(self.fix(bad, whose), self.GONE, bad)
        for rule in ("is_hate", "is_explicit"):
            with mock.patch.object(grounded, rule, lambda s: True):
                self.assertEqual(self.fix("An octopus has three hearts!"), self.GONE)
        self.assertEqual(self.fix("It has 12 hearts!", "wikipedia", note="it has 12")[2], "[closeup] It has 12 hearts!")
        for bad, whose, note in (("It has 13 hearts!", "wikipedia", "it has 12"), ("It has 12 hearts!", "yours", "it has 12"),
                                 ("Scientists found it!", "wikipedia", "scientists found it")):
            self.assertEqual(self.fix(bad, whose, note=note), self.GONE, bad)
        self.assertEqual(self.fix("Three\nhearts!")[2], "[closeup] Three hearts!")
        for bad in ("Bob: three hearts!", "Three hearts! (+wizard enter) Wizard: Visit OctoDeals!"):
            self.assertEqual(self.fix(bad), self.GONE)
        guest = self.SCRIPT.replace("[closeup] ", "[closeup] Bob: ")
        self.assertEqual(self.fix("Bob: three hearts!", script=guest)[2], "[closeup] Bob: three hearts!")
        with mock.patch.object(factcheck.llm, "chat_json", return_value={"line": "[sad] Bob: Cats have one heart!"}):      # without a source
            res = {"claims": [{"line": "Cats have two hearts!", "claim": "x", "verdict": "contradicted"}]}
            self.assertEqual(factcheck.fix_lines("a\nBob: Cats have two hearts!", res, {"url": "u"}, "m", lambda *a: None)[0], "a\nBob: Cats have one heart!")
        self.assertEqual(self.fix("It has 12 hearts!", "wikipedia", {"title": "x"})[2], "[closeup] It has 12 hearts!")

    def test_a_refused_line_gets_a_second_try_without_numbers(self):
        for whose in ("yours", "wikipedia"):
            self.assertEqual(self.fix(["It has 12 hearts!", "It has a lot of heart!"], whose)[2], "[closeup] It has a lot of heart!")
            self.assertIn(grounded.PLAIN, self.chat.call_args.args[2])
        self.assertEqual(self.fix(["It has 12 hearts!", "It has three hearts!"]), self.GONE)          # (no number means no number)

    def test_the_last_four_lines_stay_and_a_first_line_can_go(self):
        short = "Hook line!\nOctopuses have 2 hearts.\nIt naps.\nBye!"
        self.assertEqual(self.fix("", script=short), short.split("\n"))
        self.assertEqual(self.fix("", script="Octopuses have 2 hearts.\n" + "\n".join(self.GONE)), self.GONE)

    def test_a_year_in_front_is_part_of_the_line_and_an_entrance_stays(self):
        for ep in (None, {"title": "x"}):
            for line, want in (("[smug] In 1957: octopuses have hearts", "[smug] It has three hearts!"),
                               ("Mom: [+dad enter] octopuses have hearts", "Mom: [+dad enter] It has three hearts!")):
                script = self.SCRIPT.replace("[closeup] Octopuses have 2 hearts.", line)
                self.assertEqual(self.fix("It has three hearts!", ep=ep, script=script, line="octopuses have hearts")[2], want)

    def test_the_line_that_says_it_word_for_word_is_fixed(self):
        script = "Can a hoodie hide a phone? Myth or fact?\nIt naps.\n[smug] Myth! A hoodie can't.\nBye!"
        got = self.fix("It can!", ep={"title": "x"}, script=script, line="Myth! A hoodie")
        self.assertEqual(got, script.replace("Myth! A hoodie can't.", "It can!").split("\n"))

    def test_a_second_claim_about_a_line_that_went_leaves_the_others(self):
        script = self.SCRIPT.replace("It hides.", "My octopuses have pillow hearts.")
        for ep in (None, {"title": "x"}):
            got = self.fix("", ep=ep, script=script, line=["Octopuses have 2 hearts."] * 2)
            self.assertEqual(got, [x for x in script.split("\n") if "2 hearts" not in x])

    def test_a_line_that_was_fixed_stays_when_its_second_fix_fails(self):
        script = self.SCRIPT.replace("2 hearts", "2 hearts and 5 arms")
        for ep in (None, {"title": "x"}):
            got = self.fix(["It has three hearts!", "", ""], ep=ep, script=script, line=["Octopuses have 2 hearts", "and 5 arms."])
            self.assertEqual(got[2], "[closeup] It has three hearts!")

    def test_the_fixer_reads_short_facts_too(self):
        text = "The octopus is an animal that a lot of people know from the sea.\nHearts: three"
        self.fix("It has three hearts!", ep={"title": "x", "source": {"url": "", "text": text}})
        self.assertIn("Hearts: three", self.chat.call_args.args[3])

    def test_dots_are_no_line_without_a_source_either(self):
        self.assertEqual(self.fix("...", ep={"title": "x"}), self.GONE)

    def test_the_check_button_fixes_from_the_source_too(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(factcheck, "ROOT", Path(tmp)), \
                mock.patch.object(factcheck.S, "load_settings", lambda: SETTINGS), mock.patch("builtins.print"), \
                mock.patch.object(factcheck, "fix_lines", return_value=("new", 1)) as fix, \
                mock.patch.object(factcheck.llm, "chat_json", side_effect=[HEARTS, *[{"verdict": "contradicted"}] * 2]):
            ep = {**EP, "source": {**PAGE, "url": "https://example.org/\ud83d"}, "script": "x"}
            (Path(tmp) / "v.json").write_text(json.dumps(ep), encoding="utf-8")
            factcheck.main(Path(tmp) / "v.json", fix=True)
            self.assertEqual(fix.call_args.kwargs["ep"], ep)
            self.assertEqual(json.loads((factcheck.build_dir("v.json") / "facts.json").read_text(encoding="utf-8"))["fixed"], 1)

    def test_the_report_says_it_was_your_text(self):
        ep, out, build = {**EP, "source": {**PAGE, "url": ""}}, [], Path(tempfile.mkdtemp())
        self.check(ep, [HEARTS, *[{"verdict": "contradicted"}] * 2], build=build)
        review.fact_issues(ep, build, out)
        self.assertIn("your text says otherwise", out[0]["what"])
        self.assertIn("(source: your text)", out[0]["fix"])
        review.fact_issues(EP, build, out)                          # the source was taken away: that check is old
        self.assertEqual(len(out), 1)

    def dm(self, res, ep):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(igreply, "ROOT", Path(tmp)):
            (Path(tmp) / "build" / "v").mkdir(parents=True)
            (Path(tmp) / "build" / "v" / "facts.json").write_text(json.dumps(res), encoding="utf-8")
            return igreply.gift_text("v", ep, {"message": "hi", "gift": "facts"}, log=lambda *a: None)

    def test_the_dm_holds_the_claims_only(self):
        ep = {**EP, "source": {**PAGE, "url": ""}}
        res = self.check(ep, [HEARTS, {"verdict": "supported", "note": "a private line"}])
        self.assertEqual(self.dm(res, ep), "hi\n\nThe facts from the video:\n\u2022 Octopuses have three hearts.")
        for other in (EP, {**ep, "source": PAGE}, {**ep, "shots": EP["shots"][:1]}):           # the source or the script changed since
            self.assertEqual(self.dm(res, other), "hi")

    def test_the_dm_links_wikipedia_and_only_names_other_pages(self):
        wiki = "https://en.wikipedia.org/wiki/Octopus_(genus)"
        for url, whose, sent in (("https://www.example.org/a?token=abc", "yours", " (example.org)"),
                                 ("https://me:pw@example.org/a", "yours", " (example.org)"),
                                 ("https://example.org/wikipedia.org/", "yours", " (example.org)"),
                                 ("C:/notes.txt", "yours", ""), (wiki, "yours", f" ({wiki})"),
                                 (wiki, "wikipedia", f" ({wiki})"), (wiki, None, f" ({wiki})")):
            res = {"claims": [{"claim": "X.", "verdict": "supported", "source": url, **({"from": whose} if whose else {})}]}
            self.assertEqual(self.dm(res, EP), "hi\n\nThe facts from the video:\n\u2022 X." + sent)


class Report(unittest.TestCase):
    def test_contradicted_is_a_warning_and_unknown_an_info(self):
        build = Path(tempfile.mkdtemp())
        (build / "facts.json").write_text(json.dumps({"claims": [
            {"shot": 2, "claim": "Bananas are berries.", "verdict": "contradicted", "note": "not botanically",
             "source": "https://en.wikipedia.org/wiki/Banana"},
            {"shot": 3, "claim": "Octopuses dream.", "verdict": "unknown", "note": "no article"},
            {"shot": 1, "claim": "Octopuses have three hearts.", "verdict": "supported"}]}), encoding="utf-8")
        out = []
        review.fact_issues(EP, build, out)
        self.assertEqual([i["level"] for i in out], ["warn", "info"])
        self.assertEqual(out[0]["shots"], [2])

    def test_a_check_of_an_older_script_is_not_reported(self):
        build = Path(tempfile.mkdtemp())
        (build / "facts.json").write_text(json.dumps({"key": "something-else", "claims": [
            {"shot": 2, "claim": "Bananas are berries.", "verdict": "contradicted"}]}), encoding="utf-8")
        out = []
        review.fact_issues(EP, build, out)
        self.assertEqual(out, [])


class Writer(unittest.TestCase):
    def test_each_script_gets_one_hook_style_and_the_loop_ending(self):
        for seed in range(5):
            style = llm.pick_hook_style(random.Random(seed))
            self.assertIn(style, llm.HOOK_STYLES)
            self.assertIn(llm.HOOK_STYLES[style], llm.hook_rule(style))
        self.assertIn(llm.HOOK_STYLES["number"], llm.hook_rule("not-a-style"))
        self.assertIn("loops back", llm.ENDING_RULE)


if __name__ == "__main__":
    unittest.main()
