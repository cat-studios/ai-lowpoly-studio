"""The GIF page (web/js/gif.js) run in Node with a stand-in page, and an upload's preview (web/gif_web.py).
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_pages_js import NODE, js

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
import gif_web  # noqa: E402


class Page(unittest.TestCase):
    @unittest.skipUnless(NODE, "needs Node")
    def test_an_upload_is_picked_wherever_you_were(self):
        """Stayed: added to the list. Left: only said. Came back: the page of now has it, not the old one."""
        got = js("""globalThis.stripEmoji = (s) => s; globalThis.URL = { createObjectURL: () => "blob:1", revokeObjectURL() {} }; location.hash = "#gif"; const out = [], kids = app.kids ||= {};
          const real = document.querySelector.bind(document); let go; api = (how, url) => (url === "/api/gif/upload" ? new Promise((r) => { go = () => r({ id: "up:c.mp4" }); }) : Promise.resolve(url === "/api/gif" ? { sources: [], gifs: [] } : []));
          for (const [name, stays, hash] of [["stayed", true, "#gif"], ["left", false, "#videos"], ["back", false, "#gif"]]) {
            document.kids = {}; location.hash = "#gif"; await pageGif(); const src = $("#gf-src"), file = $("#gf-file"); src.insertAdjacentHTML = (w, h) => { src.added = h; }; Object.defineProperty(src, "isConnected", { get: () => stays });
            file.files = [{ name: "my clip.mp4" }]; const run = file.onchange(); await 0; if (!stays) document.kids = {}; location.hash = hash; go(); await run;
            out.push([name, $("#toast").textContent, $("#gf-src").value || "", $("#gf-prev").innerHTML?.includes("blob:1") || false]);
          } return out;""", "gif.js")
        self.assertEqual(got, [["stayed", "Uploaded and picked", "up:c.mp4", True], ["left", "Your clip is uploaded. It's on the GIF page", "", False], ["back", "Uploaded and picked", "up:c.mp4", False]])

    def test_an_uploads_preview(self):
        with tempfile.TemporaryDirectory() as d:
            ups = Path(d) / "output/gifs/uploads"
            ups.mkdir(parents=True)
            (ups / "c.mp4").write_bytes(b"x")
            h = mock.Mock()
            ask = lambda *parts: gif_web.handle(h, "GET", list(parts), submit=None, Job=None, root=Path(d))      # noqa: E731
            ask()
            self.assertEqual(h.send_json.call_args.args[0]["sources"][0]["url"], "/api/gif/upload/c.mp4")
            ask("upload", "c.mp4")
            self.assertEqual(h.send_file.call_args.args[0], ups / "c.mp4")
            for bad in ("../c.mp4", "c.txt", "no.mp4"):
                with self.assertRaises(ValueError):
                    ask("upload", bad)


if __name__ == "__main__":
    unittest.main()
