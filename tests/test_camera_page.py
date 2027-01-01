"""What the page does with a camera placed by hand (web/js/shot3d_cam.js, byhand.js, vtimeline.js, method.js), in node, without a browser."""
import json
import math
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import byhand as H  # noqa: E402

JS = ROOT / "web" / "js"


def node(code, *files):
    src = "".join((JS / f).read_text(encoding="utf-8") + "\n" for f in files)
    out = subprocess.run(["node", "-"], input=src + code, capture_output=True, text=True, encoding="utf-8", timeout=30)
    if out.returncode:
        raise AssertionError(out.stderr[-1500:])
    return json.loads(out.stdout)


def cut(f, a, b):
    s = (JS / f).read_text(encoding="utf-8")
    return s[s.index(a):s.index(b, s.index(a))]


# a shot of 61 pictures in which Tom walks 2 m to the right; `off` = he waits off stage at the start
STAGE = """const esc = (x) => x, titleCase = (x) => x.replace(/^./, (c) => c.toUpperCase()), S3_NEAREST = 0.6;
const N = 61, at = (k) => [OFFSET + k / 30, 0, 0], said = [];
const S = { who: [{ who: "tom", label: "Tom" }], frames: N, fps: 30, meta: { room: [[-9, -9, 0], [9, 9, 5]], below: [] }, lens: null,
  get lost() { return !S.lens ? "" : !byhand.okCamera(S.lens) ? "broken" : S.lens.follow && S.lens.follow !== "tom" ? "gone" : ""; },
  get way() { if (!S.lens || S.lost) return null; const own = Array(N).fill([0, -4, 1.8]), none = Array(N).fill(typeof people === "undefined" ? [] : people); return byhand.way(S.lens, N, own.map((_, k) => at(k)), own, none, S.meta.room, null); },
  get told() { return [0, 0, 0]; },
  view: (k) => { const w = S.way?.[k]; return w ? { pos: w.pos, look: w.look } : { pos: [0, -4.3, 1.5], look: [0, 0, 1] }; } };
let mine = CAMERA; S.lens = mine;
const v = { tell: (t) => said.push(t), draw: () => {}, around: () => null, o: { next: () => [] }, seek: () => {}, look: () => {} };
const cam = shot3dCam(S, v, { camera: () => mine, use: (c) => { S.lens = c; }, keep: (c) => { mine = S.lens = c; }, spot: (i, k) => ({ p: at(k) }), name: () => "Tom", seen: () => true, people: [0] });
const ends = () => [S.view(0).pos, S.view(N - 1).pos];
"""
VIEW = {"pos": [0.5, -2.5, 1.4], "look": [0, 0, 1]}


@unittest.skipUnless(shutil.which("node"), "needs node")
class Page(unittest.TestCase):
    def cam(self, camera, code, off=0):
        return node(STAGE.replace("CAMERA", json.dumps(camera)).replace("OFFSET", str(off)) + code, "byhand.js", "shot3d_cam.js")

    def near(self, a, b, d=0.002):
        for p, q in zip(a, b, strict=True):
            self.assertLess(sum((x - y) ** 2 for x, y in zip(p, q)) ** 0.5, d, (a, b))

    def test_follow_off_moves_nothing(self):
        to = {"pos": [-0.8, -2.2, 1.6], "look": [0, 0, 1]}
        for camera in ({"from": VIEW, "to": to, "follow": "tom"}, {"from": VIEW, "to": to, "follow": "tom", "part": [0.4, 1]}, {"from": VIEW, "to": to, "part": [0, 0.3]}):
            was, now, kept = self.cam(camera, 'const was = ends(); cam.act("cam-follow", { dataset: { i: 0 } }); console.log(JSON.stringify([was, ends(), mine]));', off=1.3)
            self.near(was, now)
            self.assertEqual("follow" in kept, "follow" not in camera)
            self.assertNotIn("part", kept if "part" in camera else {})

    def test_not_through_somebody(self):
        """It would have to jump round them (0.35 m between two pictures): the page doesn't take that way."""
        code = """S.meta.below = [0]; globalThis.people = [[0.01, 0, 0.66, 0]]; const tap = (x, y) => { v.around = () => ({ to: { toArray: () => [0, 9, 1] } }); v.cam = () => ({ matrixWorld: { elements: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, x, y, 1.2] } }); };
          tap(0, -1.5); cam.act("cam-from"); const one = mine; tap(0, 1.5); cam.act("cam-to"); const two = mine, no = said.at(-1); tap(1.5, 1.5); cam.act("cam-to"); console.log(JSON.stringify([one === two, no, !!mine.to]));"""
        self.assertEqual(self.cam(None, code), [True, "Tom is in between: the camera would have to jump round them", True])

    def test_it_says_when_the_video_s_camera_had_to_go_higher(self):
        """Blender's rays found it, for exactly these changes (shot3d.js: S.found)."""
        self.assertIn("In the video it stands 12 cm higher here", self.cam({"from": VIEW}, "S.found = { up: 0.12, aside: 0 }; console.log(JSON.stringify(cam.html()));"))
        self.assertNotIn("higher here", self.cam({"from": VIEW}, "S.found = null; console.log(JSON.stringify(cam.html()));"))

    def test_higher_is_the_same_in_the_page_and_in_blender(self):
        views = [[[0.5, -2.5, 0.6], [0, 0, 1], None, 0.3], [[1, -2, 0.9], [0.2, 0.1, 1.1], [1, -2, 0.7], 0.5, -0.3], [[1, -2, 0.9], [0.2, 0.1, 1.1], [1, -2, 0.7], 0]]
        got = self.cam(None, f"console.log(JSON.stringify({json.dumps(views)}.map((v) => byhand.lifted(...v))));")
        for v, (at, turn) in zip(views, got, strict=True):
            pos, mine = H.lifted(*v)
            self.near([at, turn[:3], turn[3:6], turn[6:]], [pos, mine[:3], mine[3:6], mine[6:]], 1e-9)
        self.near([got[0][1][:3]], [H.arc([-0.5, 2.5, 0.4], [-0.5, 2.5, 0.1])[:3]], 1e-9)         # (still at the same point)
        self.assertAlmostEqual(math.dist(got[1][0][:2], [0.2, 0.1]), math.dist([1, -2], [0.2, 0.1]))            # (aside = as far off)
        self.near([got[2][1]], [[1, 0, 0, 0, 1, 0, 0, 0, 1]], 1e-9)                                     # (not higher = not turned)

    def test_only_for_the_changes_it_was_found_for(self):
        a = {"moves": [{"who": "main", "by": [0, 0.5, 0], "at": 0}], "whole": [], "camera": {"from": VIEW}}
        b = {"camera": {"from": {"look": VIEW["look"], "pos": VIEW["pos"]}}, "whole": [], "moves": [{"at": 0.0, "who": "main", "by": [0, 0.5, 0]}]}
        c = {**a, "moves": [{**a["moves"][0], "by": [0, 0.51, 0]}]}
        self.assertEqual(self.cam(None, f"console.log(JSON.stringify([byhand.same({json.dumps(a)}, {json.dumps(b)}), byhand.same({json.dumps(a)}, {json.dumps(c)}), byhand.same({json.dumps(a)}, {json.dumps({**a, 'camera': None})})]));"), [True, False, False])

    def test_who_it_follows_is_not_here(self):
        html, was, now, kept = self.cam({"from": VIEW, "follow": "rosie"}, 'const was = ends(), html = cam.html(); cam.act("cam-nearer"); console.log(JSON.stringify([html, was, ends(), mine]));')
        self.assertIn("Rosie isn't in this shot, so the studio's own camera films it, not yours", html)
        self.near(was, [[0, -4.3, 1.5]] * 2)
        self.near(now, [[0, -3.655, 1.425]] * 2)                # (nearer than what is seen, not than hers)
        self.assertNotIn("follow", kept)

    def test_what_can_t_be_read_is_the_same_on_both_sides(self):
        cases = [{"from": VIEW}, {"from": VIEW, "to": VIEW, "part": [0.2, 0.5]}, {"from": VIEW, "follow": "tom"}, {}, {"from": 1}, {"from": {"pos": [1, 2]}}, {"from": {"pos": [0, 0, 1], "look": [0, 0, 1]}},
                 {"from": {"pos": [1, 2, None], "look": [0, 0, 1]}}, {"from": VIEW, "to": "x"}, {"from": VIEW, "part": [0.6, 0.2]}, {"from": VIEW, "part": [0, 2]}, {"from": VIEW, "part": 5}]
        self.assertEqual(node(f"console.log(JSON.stringify({json.dumps(cases)}.map((c) => byhand.okCamera(c))))", "byhand.js"), [H.sound_camera(c) is not None for c in cases])
        html, said = self.cam({"from": 1}, 'const html = cam.html(); cam.act("cam-own"); console.log(JSON.stringify([html, mine]));')
        self.assertIn("can't be read", html)
        self.assertIsNone(said)
        node('const s = { hand: { camera: { from: 1, part: 5 } } }, b = {}; byhand.split(s, b, 0.5, 2); byhand.merge(s, b, 1, 1); console.log("1")', "byhand.js")

    def test_every_change_of_a_field_is_one_undo(self):
        code = """let heard = {}; const ep = { shots: [{ camera: "waist", line: "Hi", hand: { camera: 1 } }] }, T = { undo: [], sel: 0 }, c = { TL: {} }, toast = () => {}, refresh = () => {}, tag = () => {}, VT_DIRECTED = [];
          const el = { addEventListener: (n, f, first) => { if (!first) throw Error("heard too late"); heard[n] = f; } };
          """ + cut("vtimeline.js", "  const point = (now)", "  const html = () =>") + """
          fields(el);
          const pick = (k, x) => { heard.input(); heard.change(); ep.shots[0][k] = x; }, type = (x) => { heard.input(); ep.shots[0].line = x; }, out = [], see = () => out.push([ep.shots[0].camera, ep.shots[0].line, T.undo.length]);
          pick("camera", "low"); delete ep.shots[0].hand; pick("camera", "high"); type("H"); type("He"); heard.change(); see();
          undo(); see(); undo(); see(); undo(); see(); out.push(ep.shots[0].hand);
          type("Hey"); settle(); see(); type("Heyo"); undo(); see(); undo(); see(); heard.input(); settle(); see(); console.log(JSON.stringify(out));"""
        self.assertEqual(node(code), [["high", "He", 3], ["high", "Hi", 2], ["low", "Hi", 1], ["waist", "Hi", 0], {"camera": 1}, ["waist", "Hey", 1], ["waist", "Hey", 1], ["waist", "Hi", 0], ["waist", "Hi", 0]])

    def test_the_phone_s_popup_has_them_too(self):
        popup = cut("videos.js", "const openShotFix", "// what saving costs")
        self.assertIn("VT.fields(body)", popup)
        self.assertIn("VT.settle()", popup)

    def test_a_message_never_takes_a_tap(self):
        css = (ROOT / "web" / "style.css").read_text(encoding="utf-8")
        self.assertIn(".toast { pointer-events: none; } .toast button { pointer-events: auto; }", css)      # (Undo twice on a phone: "Undone" lay over the button)

    def test_a_feeling_s_close_up_takes_the_camera_by_hand_off_and_says_so(self):
        code = """const info = { jobs: { feeling: "A feeling", her: "Her" } }, said = [], toast = (t) => said.push(t), META = { settings: { captions: {} } }, paint = () => {}, mpShots = (ep) => JSON.parse(JSON.stringify(ep.shots));
          const ep = { title: "T", shots: [{ camera: "waist", hand: { v: 1, moves: [{ who: "main" }], camera: { from: 1 } } }] }, points = [], o = { undoPoint: () => points.push(JSON.stringify(ep.shots)), redraw: () => {} };
          let answer; const api = async () => ({ shots: [answer], note: "" });
          """ + cut("method.js", "  const setJob = async", "  const setStaging = async") + """
          (async () => { answer = { job: "her", camera: "waist" }; await setJob(0, { value: "her" }); const same = JSON.stringify(ep.shots[0].hand);
            answer = { job: "feeling", job_cam: "waist", camera: "closeup" }; await setJob(0, { value: "feeling" }); console.log(JSON.stringify([same, ep.shots[0].hand, said, points[1].includes('"from":1')])); })();"""
        same, hand, said, point = node(code, "byhand.js")
        self.assertIn("camera", same)
        self.assertEqual(hand, {"v": 1, "moves": [{"who": "main"}]})
        self.assertEqual(said, ["Shot 1: Her", "Shot 1: A feeling. The camera by hand was taken off. Undo brings it back"])
        self.assertTrue(point)


if __name__ == "__main__":
    unittest.main()
