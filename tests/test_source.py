"""A link or pasted text as a script's source (pipeline/source.py).  python -m unittest discover tests"""
import io
import socket
import ssl
import sys
import textwrap
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import factcheck  # noqa: E402
import llm_writer  # noqa: E402
import source  # noqa: E402

PUBLIC = "93.184.216.34"
CATS = "Cats sleep about thirteen hours a day, and older cats sleep even longer than that. "
ARTICLE = f"<p>{CATS * 3}</p>"


class FakeSocket:
    """One connection: who is at the other end, what it answers, and what was sent to it."""
    def __init__(self, peer, answer=b""):
        self.peer, self.answer, self.sent = peer, answer, b""

    def getpeername(self):
        return (self.peer, 80)

    def sendall(self, data):
        self.sent += data

    def makefile(self, *a, **k):
        return io.BytesIO(self.answer)

    def setsockopt(self, *a):
        pass

    shutdown = settimeout = setsockopt

    def close(self):
        pass


def answer(body="", status="200 OK", kind="text/html; charset=utf-8", **headers):
    body = body if isinstance(body, bytes) else body.encode("utf-8")
    head = {"Content-Type": kind, "Content-Length": len(body), **headers}
    lines = "".join(f"{k.replace('_', '-')}: {v}\r\n" for k, v in head.items() if v is not None)
    return f"HTTP/1.1 {status}\r\n{lines}\r\n".encode("latin-1") + body


def moved(to):
    return answer(status="302 Found", Location=to)


class Base(unittest.TestCase):
    def open(self, url, *socks):
        """read(url) through the real connection classes; every connection gets the next fake socket."""
        self.dialled = []
        left = list(socks)

        def dial(address, *a, **k):
            self.dialled.append(address)
            return left.pop(0)
        with mock.patch.object(socket, "create_connection", dial):
            return source.read(url)

    def page(self, body, **k):
        return self.open("http://example.com/cats", FakeSocket(PUBLIC, answer(body, **k)))

    def refused(self, url, *socks):
        with self.assertRaises(source.Unreadable) as got:
            self.open(url, *socks)
        msg = str(got.exception)
        self.assertRegex(msg, r"[Pp]aste the text( instead)?\.$")
        self.assertNotRegex(msg, r"Error|Exception|\d{3}")
        return msg


class Text(Base):
    def test_pasted_text_is_kept_and_tidied(self):
        got = source.read("  Cats sleep   13 hours a day.\r\n\r\n\r\n They\tdream [a lot]. ")
        self.assertEqual(got, {"url": "", "title": "", "text": "Cats sleep 13 hours a day.\nThey dream (a lot)."})

    def test_text_with_a_link_in_it_is_text(self):
        got = self.open("Read this: https://example.com/cats it is good")
        self.assertEqual((got["url"], self.dialled), ("", []))

    def test_nothing_or_half_a_link_is_no_source(self):
        for given in ("", None, "  ", "www.example.com/cats", "https://example.com/a b", "https://example.com/My cat page.html",
                      "https://example.com/a https://example.com/b", "https://example.com/a\nwww.example.com/b\n"):
            self.refused(given)
            self.assertEqual(self.dialled, [])

    def test_long_text_is_cut_on_a_paragraph(self):
        para = "word " * 59 + "stop."
        text = source.read("\n".join([para] * 100))["text"]
        self.assertTrue(source.MAX_TEXT - 301 <= len(text) <= source.MAX_TEXT)
        self.assertEqual(set(text.split("\n")), {para})

    def test_it_tells_when_it_cut(self):
        for given, cut in (("word " * 9000, True), ("word " * 3999 + "end." + "[3]" * 10, False), ("word" + " " * 200_000 + "two three", True),
                           ("Cats sleep a lot.", False)):
            self.assertIs(source.read(given).get("cut", False), cut)

    def test_a_title_over_one_endless_paragraph_keeps_the_paragraph(self):
        text = source.read("Cats\n" + "word " * 9000)["text"]
        self.assertTrue(source.MAX_TEXT - 10 < len(text) <= source.MAX_TEXT)
        self.assertTrue(text.endswith("word"))

    def test_footnote_marks_go_and_other_brackets_stay(self):
        for given, want in (("It has 3 hearts.[4][12] Yes", "It has 3 hearts. Yes"), ("Blue blood [1, 2\u20134], too", "Blue blood, too"),
                            ("So they say[citation needed] here[a] now[note 2].", "So they say here now."),
                            ("In [2019] they [sic] left", "In (2019) they (sic) left"), ("[T]he end, and [a] cat", "(T)he end, and (a) cat"),
                            ("It cost [100,000] crowns, not [1,200] [5-10].", "It cost (100,000) crowns, not (1,200)."),
                            ("Three hearts.\n[1] Smith", "Three hearts.\nSmith")):
            self.assertEqual(source.read(given)["text"], want)

    def test_printed_lines_become_paragraphs_again(self):
        self.assertEqual(source.read("""Octopus hearts
An octopus is a soft animal with a total number of hearts equal
to 3, which pump blue blood around its body. It lives in the
Pacific Ocean, where the water is cold, and it has eight-
limbed friends. A big one weighs 3.5 kg, others weigh up to
50 kg.
Second paragraph of the same text, which starts with a capital
letter and goes on.""")["text"].split("\n"), [
            "Octopus hearts",
            "An octopus is a soft animal with a total number of hearts equal to 3, which pump blue blood around its body. It "
            "lives in the Pacific Ocean, where the water is cold, and it has eight-limbed friends. A big one weighs 3.5 kg, "
            "others weigh up to 50 kg.",
            "Second paragraph of the same text, which starts with a capital letter and goes on."])

    def test_mail_quotes_and_narrow_columns_are_joined(self):
        prose = ("An octopus has three hearts and blue blood. Two of them pump it through the gills and the third one sends it "
                 "around the body of the animal. It lives in the Pacific Ocean and weighs about 15 kg when it is grown up.")
        for width in (35, 38, 42, 60):
            lines = textwrap.wrap(prose, width)
            for mark in ("", "> ", ">> ", ">"):
                got = source.read("\n".join(mark + ln for ln in lines))["text"]
                self.assertEqual(got.replace("\n", " "), prose)
                self.assertTrue(all(p.endswith(".") for p in got.split("\n")), (width, mark, got))
        self.assertEqual(source.read("> One two.\n>\n> Three four.")["text"], "One two.\nThree four.")

    def test_a_huge_paste_is_quick(self):
        t = time.monotonic()
        text = source.read("the sea was cold and dark that night so nobody slept\n" * 40000)["text"]
        self.assertLess(time.monotonic() - t, 2)
        self.assertGreater(len(text), source.MAX_TEXT - 100)

    def test_lists_poems_and_headings_keep_their_lines(self):
        for text in ("milk\neggs\nbread and butter", "Facts about the octopus and its many hearts:\nthree hearts\nnine brains",
                     "- Octopuses have three hearts and nine brains inside\n- octopuses have blue blood and eight arms in all\n- x",
                     "1. Octopuses have three hearts and nine brains\n2. octopuses have blue blood and eight arms\n3. They hide",
                     "Octopuses have three hearts and nine brains inside\nCuttlefish have green blood and eight arms in all\n"
                     "Nautiluses have a shell and up to ninety arms",
                     "octopuses have three hearts and nine brains inside\ncuttlefish have green blood and eight arms in all\n"
                     "nautiluses have a shell and up to ninety arms",
                     "the cat sat down,\nthe moon came up,\nand nobody said a word\nuntil the milk was gone",
                     "Two roads went off into a yellow wood,\nAnd nobody could ever travel both\nAnd be one cat, so long she stood",
                     "Things to bring to the party tonight\nthree litres of cold milk and tea\ntwo boxes of very small fishes",
                     "three litres of cold milk and tea\ntwo boxes of very small fishes\na ball of wool for all the cats",
                     "THE OCTOPUS\nHearts\nAn octopus has three hearts and all of them pump blue blood, even at night."):
            self.assertEqual(source.read(text)["text"], text)

    def test_a_fact_late_in_one_long_paragraph_is_found(self):
        story = "Dr. Smith of the U.S. went by boat, e.g. at night, and paid 3.5 million for it. " * 60
        text = source.read(story + "An octopus has 9 brains.")["text"]
        paras = text.split("\n")
        self.assertEqual(" ".join(paras), story + "An octopus has 9 brains.")
        self.assertTrue(all(p.startswith("Dr. Smith of the U.S. went") and 40 < len(p) < 1000 for p in paras), paras)
        self.assertIn("9 brains", factcheck.relevant(text, "octopus brains"))

    def test_a_number_on_the_next_printed_line_is_found(self):
        line = "The boat went out again and the sea was cold and dark that\nnight, so nobody slept at all. "
        text = source.read(line.replace(". ", ".\n") * 60 + "An octopus has a total number of hearts that is equal\nto 3.")["text"]
        self.assertIn("equal to 3.", factcheck.relevant(text, "octopus hearts"))

    def test_the_name_says_what_was_read(self):
        self.assertEqual(source.name({"url": "", "title": "", "text": "x"}), "your text")
        self.assertEqual(source.name({"url": "https://www.example.com/a", "title": "Cats", "text": "x"}),
                         "Cats (example.com)")
        self.assertEqual(source.name({"url": "https://example.com/a", "title": "", "text": "x"}), "example.com")


class Page(Base):
    def test_the_article_is_kept_and_the_rest_is_not(self):
        got = self.page(f"""<!doctype html><html><head><title>Cats &amp; [sleep]</title><style>.no1{{}}</style>
            <script>var no2 = "<p>no2</p>";</script></head><body><header>no3</header><nav><ul><li>no4</ul></nav>
            <h1>Why cats
            sleep</h1>{ARTICLE}<!-- no5 --><ul><li>Lions &mdash; 20&nbsp;hours</li><li>H<sub>2</sub>O [1]</li></ul>
            <table><tr><th>Weight</th><td>4 kg</td></tr></table><form>no6</form><aside><p>no7</p></aside>
            <svg><title>no8</title></svg><footer>no9</footer></body></html>""")
        self.assertEqual(got, {"url": "http://example.com/cats", "title": "Cats & (sleep)", "text": "\n".join(
            ["Why cats sleep", (CATS * 3).strip(), "Lions \u2014 20 hours", "H2O", "Weight 4 kg"])})

    def test_unclosed_paragraphs_and_stray_end_tags(self):
        got = self.page(f"</div></nav><p>One.<p>Two.</aside><ul><li>Three<li>Four</ul></section>{ARTICLE}</p></p>")
        self.assertEqual(got["text"].split("\n"), ["One.", "Two.", "Three", "Four", (CATS * 3).strip()])

    def test_a_menu_that_never_closes_does_not_swallow_the_article(self):
        for tag in ("nav", "header", "aside", "form", "footer"):
            got = self.page(f"<body><{tag}><a>Home</a><div>{ARTICLE}</div><nav>no1</nav><footer>no2</footer></body>")
            self.assertIn(CATS.strip(), got["text"])
            self.assertNotIn("no", got["text"].split("\n")[-1].split())
            self.assertNotRegex(got["text"], "no[12]")

    def test_a_menu_left_open_inside_a_closed_header(self):
        got = self.page(f"<header><nav>no1</header>{ARTICLE}</nav>")
        self.assertEqual(got["text"], (CATS * 3).strip())

    def test_only_the_main_part_when_there_is_one(self):
        self.assertEqual(self.page(f"<form><div>no1</div><main>{ARTICLE}</main><p>no2</p></form>")["text"],
                         (CATS * 3).strip())
        for broken in (f"<main></main>{ARTICLE}", f"{ARTICLE}</main>", f"<main>{ARTICLE}",
                       f"<nav>Home<main><p>Hi</main>{ARTICLE}</main>"):
            self.assertIn((CATS * 3).strip(), self.page(broken)["text"])

    def test_a_script_that_never_closes_is_not_read_as_text(self):
        self.assertNotIn("no1", self.page(f"{ARTICLE}<script>var no1 = 'no1 no1';")["text"])

    def test_text_right_in_a_div_and_double_line_breaks(self):
        got = self.page(f"<div>{CATS}<br>{CATS}<br> <br>Second <b>part</b>.<div>Third.</div>{CATS}</div>")
        self.assertEqual(got["text"].split("\n"), [(CATS * 2).strip(), "Second part.", "Third.", CATS.strip()])

    def test_raised_numbers_and_footnotes(self):
        for body, want in (("In 2019<sup>3</sup> 10<sup>6</sup> cells, 10<sup>\u221212</sup> m", "In 2019^3 10^6 cells, 10^\u221212 m"),
                           ("In 2019<sup><a href=#1>3</a></sup> it", "In 2019 it"), ("In 2019<a href=#1><sup>3,4</sup></a> it", "In 2019 it"),
                           ("<a>5 km<sup>2</sup></a> big", "5 km^2 big"), ("the 21<sup>st</sup> day", "the 21st day"),
                           ("for years<sup>11,12</sup> now", "for years^11,12 now"), ("left open<sup>2<p>New 3", "left open2\nNew 3")):
            self.assertEqual(self.page(f"<p>{body}</p>{ARTICLE}")["text"], f"{want}\n{(CATS * 3).strip()}")

    def test_a_long_paragraph_on_a_page_is_broken_too(self):
        self.assertTrue(all(len(p) < 1000 for p in self.page(f"<p>{CATS * 50}</p>")["text"].split("\n")))

    def test_the_character_set_comes_from_the_header_then_the_page_then_utf8(self):
        word = "caf\u00e9 \u2019 "
        for kind, meta, code in (("text/html; charset=windows-1252", '<meta charset="utf-8">', "cp1252"),
                                 ("text/html", '<meta charset="windows-1252">', "cp1252"),
                                 ("text/html", '<meta http-equiv=x content="text/html; charset=iso-8859-1">', "cp1252"),
                                 ("text/html", "", "utf-8"), ("text/html; charset=nonsense", "", "utf-8")):
            self.assertIn(word.strip(), self.page((meta + f"<p>{word}</p>" + ARTICLE).encode(code), kind=kind)["text"])
        self.assertIn("caf\ufffd", self.page(b"<p>caf\xe9</p>" + ARTICLE.encode(), kind="text/html")["text"])

    def test_a_plain_text_page(self):
        self.assertEqual(self.page("a <b> c\n" + CATS.replace("and ", "and\n") * 3, kind="text/plain")["text"],
                         "a <b> c\n" + (CATS * 3).strip())

    def test_only_the_generic_name_is_sent(self):
        sock = FakeSocket(PUBLIC, answer(ARTICLE))
        self.open("http://example.com/caf\u00e9 s?q=1#part".replace(" ", "%20"), sock)
        self.assertEqual(sorted(sock.sent.decode("ascii").strip().split("\r\n")), [
            "Accept-Encoding: identity", "GET /caf%C3%A9%20s?q=1 HTTP/1.1", "Host: example.com",
            "User-Agent: LowPolyStudio/1.0"])

    def test_english_wikipedia_is_read_through_its_own_text(self):
        with mock.patch.object(llm_writer, "_article_text", return_value=(
                "https://en.wikipedia.org/wiki/House_cat", CATS * 2 + "\n\n\n== Sleep ==\n" + CATS * 2)) as ask:
            got = self.open("https://en.wikipedia.org/wiki/Caf%C3%A9_cat#Sleep")
        ask.assert_called_once_with("Caf\u00e9 cat")
        self.assertEqual((got["url"], got["title"], self.dialled),
                         ("https://en.wikipedia.org/wiki/House_cat", "House cat", []))
        self.assertIn("== Sleep ==\nCats", got["text"])

    def test_wikipedia_without_an_article_or_offline(self):
        for what in ({"return_value": (None, "")}, {"side_effect": OSError("down")}):
            with mock.patch.object(llm_writer, "_article_text", **what):
                self.refused("https://en.wikipedia.org/wiki/Nope")


class Refused(Base):
    def test_addresses_that_are_never_dialled(self):
        for url in ("file:///C:/secret.txt", "ftp://example.com/a", "http://me:pw@example.com/", "http://me@example.com/",
                    "http://example.com:8765/", "http://example.com:99999/", "http:///a", "http://[::1/"):
            self.refused(url)
            self.assertEqual(self.dialled, [], url)

    def test_private_addresses_get_no_request(self):
        for peer in ("127.0.0.1", "10.1.2.3", "192.168.1.1", "172.16.0.1", "169.254.1.1", "100.64.0.1", "0.0.0.0",
                     "::1", "fec0::1", "fe80::1%4", "fd00::1", "::ffff:10.0.0.1", "64:ff9b::a00:1", "224.0.0.1"):
            sock = FakeSocket(peer, answer(ARTICLE))
            self.refused("http://example.com/", sock)
            self.assertEqual(sock.sent, b"", peer)

    def test_a_private_address_gets_no_tls_handshake(self):
        sock = FakeSocket("10.1.2.3")
        with mock.patch.object(ssl.SSLContext, "wrap_socket") as wrap:
            self.refused("https://example.com/", sock)
        wrap.assert_not_called()
        self.assertEqual(sock.sent, b"")

    def test_https_checks_the_certificate(self):
        seen = []

        def wrap(ctx, sock, server_hostname=None, **k):
            seen.append((ctx.verify_mode, ctx.check_hostname, server_hostname))
            return sock
        with mock.patch.object(ssl.SSLContext, "wrap_socket", wrap):
            self.open("https://example.com/", FakeSocket(PUBLIC, answer(ARTICLE)))
        self.assertEqual(seen, [(ssl.CERT_REQUIRED, True, "example.com")])

    def test_a_redirect_is_checked_like_the_first_address(self):
        inside = FakeSocket("192.168.1.1", answer(ARTICLE))
        self.refused("http://example.com/", FakeSocket(PUBLIC, moved("http://router.example/")), inside)
        self.assertEqual(inside.sent, b"")
        for to in ("file:///C:/secret.txt", "ftp://example.com/", "http://example.com:8765/", "http://a@example.com/"):
            self.refused("http://example.com/", FakeSocket(PUBLIC, moved(to)))
            self.assertEqual(len(self.dialled), 1)

    def test_a_name_that_changes_its_address(self):
        """Public when looked up, private once connected: only the connection itself knows."""
        sock = FakeSocket("127.0.0.1", answer(ARTICLE))
        with mock.patch.object(socket, "getaddrinfo", return_value=[(2, 1, 6, "", (PUBLIC, 80))]):
            self.refused("http://example.com/", sock)
        self.assertEqual(sock.sent, b"")

    def test_redirects_are_followed_at_most_five_times(self):
        hops = [FakeSocket(PUBLIC, moved(f"/{n}")) for n in range(5)]
        got = self.open("http://example.com/", *hops, FakeSocket(PUBLIC, answer(ARTICLE)))
        self.assertEqual(got["url"], "http://example.com/4")
        msg = self.refused("http://example.com/", *[FakeSocket(PUBLIC, moved(f"/{n}")) for n in range(50)])
        self.assertEqual(len(self.dialled), 6)
        self.assertIn("other links", msg)

    def test_pages_without_a_text_to_read(self):
        menu = "".join(f"<div>Menu item {n}</div>" for n in range(90))
        for reply in (answer(ARTICLE, kind="application/pdf"), answer(ARTICLE, kind=None), answer("<p>Too short.</p>"),
                      answer(menu), answer(ARTICLE + " " * 2_000_000), answer(ARTICLE, Content_Encoding="gzip"),
                      answer(ARTICLE, status="403 Forbidden"), answer(ARTICLE, status="404 Not Found"),
                      answer(ARTICLE, status="302 Found"), b"", b"nonsense"):
            self.refused("http://example.com/", FakeSocket(PUBLIC, reply))


class RealSockets(unittest.TestCase):
    """The same, over a real server on this PC."""
    def setUp(self):
        test = self
        test.asked = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                test.asked.append(self.path)
                try:
                    test.reply(self)
                except OSError:
                    pass

            def log_message(self, *a):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        real = socket.create_connection
        p = mock.patch.object(socket, "create_connection",
                              lambda address, *a, **k: real(self.server.server_address, *a, **k))
        p.start()
        self.addCleanup(p.stop)

    def reply(self, h):
        h.wfile.write(answer(ARTICLE))

    def test_this_pc_is_never_asked(self):
        with self.assertRaises(source.Unreadable):
            source.read("http://example.com/")
        self.assertEqual(self.asked, [])

    def test_a_page_is_read(self):
        with mock.patch.object(source, "_public", return_value=True):
            self.assertEqual(source.read("http://example.com/")["text"], (CATS * 3).strip())

    def trickle(self, reply):
        self.reply = reply
        before = set(threading.enumerate())
        with mock.patch.object(source, "_public", return_value=True), mock.patch.object(source, "TIMEOUT", 0.5):
            t = time.monotonic()
            with self.assertRaises(source.Unreadable) as got:
                source.read("http://example.com/")
            self.assertLess(time.monotonic() - t, 5)
            self.assertIn("too long", str(got.exception))
            for th in set(threading.enumerate()) - before:          # nothing goes on reading behind its back
                th.join(10)
                self.assertFalse(th.is_alive())

    @staticmethod
    def drip(h, start, piece):
        h.wfile.write(start)
        for _ in range(300):
            h.wfile.write(piece)
            time.sleep(0.05)

    def test_a_page_that_trickles_stops_on_time(self):
        self.trickle(lambda h: self.drip(h, b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n", b"x"))

    def test_headers_that_trickle_stop_on_time(self):
        self.trickle(lambda h: self.drip(h, b"HTTP/1.1 200 OK\r\nX-Slow: ", b"x"))

    def test_a_page_that_is_slow_to_take_apart_stops_too(self):
        for end in ("</p>", "</nav>", "</header>"):
            with self.subTest(end), mock.patch.object(source, "MAX_BYTES", 5_000_000):
                p, t = source._Reader(), time.monotonic()
                p.feed("<nav>" * 200000)
                p.feed(end * 1000)                    # one piece, however much is open
                self.assertLess(time.monotonic() - t, 5)
                self.trickle(lambda h: h.wfile.write(answer("<nav>" * 200000 + end * 200000)))

    def test_slow_redirects_count_together(self):
        def hop(h):
            time.sleep(0.2)
            h.wfile.write(moved(f"/{len(self.asked)}"))
        self.trickle(hop)


if __name__ == "__main__":
    unittest.main()
