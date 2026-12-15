"""Local 3D models from a drawing (the user, 2026-11-27: "generate 3D models with a local option").

ComfyUI does it all on this PC, with nodes it ships with (no add-ons):
  1. Z-Image draws the object (one thing, centred, plain background) - like a sprite, but for 3D
  2. TRELLIS 2 (Comfy-Org's repackage: trellis_2_int8_convrot + dino_v3 + its shape / texture VAEs, BiRefNet to cut
     the background) turns the drawing into a 3D shape and its colours
  3. the mesh is simplified to 30,000 faces with the colours on its corners, saved as a GLB
  4. Blender (blocky_model.py) makes that blocky and crisp: a few hundred flat faces, a few colours in a small pixel
     texture, and shape keys for things that move (a flying bird's wings, a fish's tail)
  5. the vision model looks at it: what isn't recognised is drawn once more, then not used
The GLB then joins the imported-model library as the "Made 3D" pack (imported.add_made), so it's matched, sized,
pictured, look-checked and reused like any imported model. Nothing here is required: no ComfyUI / no TRELLIS files
= None, and the prop maker carries on with its own shapes.
"""
import base64
import json
import math
import re
import subprocess
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import comfy

FILES = {"unet": "trellis_2_int8_convrot.safetensors", "clip_vision": "dino_v3_L_naf_fp32.safetensors",
         "shape_vae": "trellis_2_shape_vae_bf16.safetensors", "texture_vae": "trellis_2_texture_vae_bf16.safetensors",
         "bg": "birefnet.safetensors"}
# a 3D-looking render, never a flat drawing: "low poly game asset, flat colors" drew the snail as a flat outlined
# sticker, TRELLIS guessed its depth and painted the black outlines on as dark smudges (production, 2026-11-27);
# the duck drawn as a soft-shaded 3D toy came out clean
# a LOW-POLY 3D render (the user, 2026-11-28: "more low poly ... that is why some models look weird"): big flat
# facets and solid colours give TRELLIS clear shapes and clean colour areas, and the result already fits the
# studio's look before it's simplified. (A flat outlined drawing made smudged models; a smooth toy came out blobby.)
DRAW_PROMPT = ("a low poly 3D model of a single {name}, {looks}, made of a few large flat-shaded triangular facets, "
               "chunky simplified geometric shapes, sharp edges between faces, each part one solid color, {colors}, no "
               "textures, no small details, game asset style, soft even lighting, {view}, the whole "
               "object fully visible and centered with space around it, plain white "
               "background, no outlines, not a drawing, no shadow, no floor, nothing else in the picture, no text")
# "bright color" alone drew a golden pigeon (production, 2026-12-15); "natural colors" a sand one for a
# fire hydrant
NATURAL = "in the most typical, instantly recognisable real-life colors of a {name}"
LIGHTNESS = {"light", "dark", "bright", "pale"}
UNREAL = set("purple violet blue pink teal cyan turquoise magenta lilac lavender neon rainbow".split())
# animals with a colour in their name: that's what they are, not a colour somebody wants them in
SPECIES = {tuple(p.split()) for p in (
    "blue jay,blue tit,blue heron,blue macaw,blue whale,blue shark,blue tang,blue marlin,blue crab,blue morpho,"
    "purple martin,scarlet macaw,rainbow trout,rainbow lorikeet,red panda,red fox,red deer,red squirrel,"
    "red kangaroo,red snapper,red kite,black widow,black bear,black panther,black mamba,black swan,black rhino,"
    "white shark,white rhino,white tiger,white stork,brown bear,brown trout,gray wolf,grey wolf,gray whale,grey whale,"
    "gray squirrel,grey squirrel,grey heron,grey parrot,golden retriever,golden eagle,golden hamster,golden pheasant,"
    "green iguana,yellow jacket").split(",")}
VIEW = "three-quarter front view from slightly above"
# the moving parts must be clear in the drawing: wings out to both sides, a fish's whole length
MOVING_VIEW = {"flyer": "in flight with both wings stretched straight out level to the left and right, feet tucked in, "
                        "seen exactly from the front, perfectly symmetrical",
               "swimmer": "seen exactly from the side, its whole body and tail fin stretched out in a straight line"}
FACES = 500           # the final model: blocky, like the studio's own props
PAINTED = 30000       # what TRELLIS's mesh is simplified to before that: its colours sit on the corners, so many are
#                       needed for crisp borders
PLAIN = 3000          # ...and the whole model when Blender can't make it blocky (as before 2026-12-15)
PATIENCE = 300        # a refused model isn't drawn again when the first try took longer than this (seconds)
TIMEOUT = 600
REMESH = 160         # voxel grid of the clean-up remesh (256 ~ 100k faces)

FLYING_BUGS = set("butterfly moth bee bees wasp hornet dragonfly firefly fly housefly mosquito ladybug ladybird "
                  "cicada".split())
NO_FLIGHT = {"penguin", "ostrich", "emu", "kiwi", "cassowary", "dodo"}
# "a toy or game piece" names nothing, and the text model let it pass as a garage door opener
NAMES_NOTHING = set("a an the or of some small simple toy game piece object item thing shape figure model".split())
NO_TAIL = {"seahorse", "shrimp", "prawn", "stingray"}          # "fish" that don't swim with a swaying tail
NOT_ALIVE = set("fried grilled cooked baked roast roasted smoked raw sushi canned baseball cricket rubber plastic "
                "paper wooden origami gummy chocolate".split())


def motion(kind, looks=""):
    """How a thing's body can move, by its name: "flyer" (wings beat), "swimmer" (the tail sways), else "". The words
    said before it in its description count too ("grilled fish", "a wooden bat" - not "a pigeon on a wooden fence")."""
    import propgen
    ws = re.findall(r"[a-z]+", str(kind).lower())
    if not ws:
        return ""
    said = re.split(rf"\b({ws[-1]}|with|on|in|at|over|by|near|from|to|and|under|eating)\b",
                    str(looks).lower())[0]
    if set(ws) & (NOT_ALIVE | propgen.THING_WORDS) or set(re.findall(r"[a-z]+", said)) & NOT_ALIVE:
        return ""
    one = {ws[-1], re.sub(r"s$", "", ws[-1]), re.sub(r"ies$", "y", ws[-1])}
    if one & NO_FLIGHT:
        return ""
    fam = propgen.animal_family(kind)
    if fam == "bird" or one & (FLYING_BUGS | {"bat", "dragon"}):
        return "flyer"
    return "swimmer" if fam == "fish" and not one & NO_TAIL else ""


def flies(name, looks="", verbs=()):
    """Does this video make the thing fly (so it needs its flying version)? verbs = what the cast events have it do."""
    return motion(name, looks) == "flyer" and ("fly_by" in verbs or bool(
        re.search(r"\b(flying|flies|in flight|soaring|hovering|gliding)\b", f"{name} {looks}".replace("_", " "), re.I)))


def missing_files(url):
    """The TRELLIS 2 files ComfyUI doesn't have yet ([] = ready)."""
    have = set()
    for node, field in (("UNETLoader", "unet_name"), ("CLIPVisionLoader", "clip_name"), ("VAELoader", "vae_name"),
                        ("LoadBackgroundRemovalModel", "bg_removal_name")):
        have |= set(comfy._options(url, node, field) or [])
    return [f for f in FILES.values() if f not in have]


def ready(cfg):
    """(ComfyUI url, "") when local 3D can run, else (None, why)."""
    url = comfy.find_server((cfg or {}).get("url", "http://127.0.0.1:8666"))
    if not url:
        return None, "ComfyUI isn't running"
    miss = missing_files(url)
    if miss:
        return None, "ComfyUI is missing the TRELLIS 2 files: " + ", ".join(miss)
    return url, ""


def _upload(url, png_bytes, name):
    """POST /upload/image -> the name ComfyUI stored it under."""
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + png_bytes + \
        f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(url.rstrip("/") + "/upload/image", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read().decode("utf-8"))
    return (out.get("subfolder") + "/" if out.get("subfolder") else "") + out["name"]


def graph(image_name, seed, prefix, faces=PAINTED, upsample=False):
    """ComfyUI's own "Pixal3D & TRELLIS.2: Image to Model" template, TRELLIS 2 path only, ending in a simplified
    mesh painted with the voxel colours (instead of 4K PBR textures + normal / AO bakes) -> SaveGLB."""
    S = lambda n, k, steps, cfg, sch: {"class_type": "KSampler", "inputs": {  # noqa: E731
        "model": n, "seed": seed + k, "steps": steps, "cfg": cfg, "sampler_name": "euler", "scheduler": sch,
        "positive": None, "negative": None, "latent_image": None, "denoise": 1}}
    g = {
        "img": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "bgm": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": FILES["bg"]}},
        "bg": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["bgm", 0], "image": ["img", 0]}},
        "crop": {"class_type": "ImageCropToMask", "inputs": {"images": ["img", 0], "masks": ["bg", 0], "width": 1024,
                                                               "height": 1024, "pad_factor": 1.0, "grow_mask": 0,
                                                               "background": "#000000"}},
        "cv": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": FILES["clip_vision"]}},
        "cond": {"class_type": "Trellis2Conditioning", "inputs": {"clip_vision_model": ["cv", 0], "image": ["crop", 0]}},
        "unet": {"class_type": "UNETLoader", "inputs": {"unet_name": FILES["unet"], "weight_dtype": "default"}},
        "svae": {"class_type": "VAELoader", "inputs": {"vae_name": FILES["shape_vae"]}},
        "tvae": {"class_type": "VAELoader", "inputs": {"vae_name": FILES["texture_vae"]}},
        # structure (the template's CFG tweaks, kept "to match the original default pipeline behaviour")
        "m1a": {"class_type": "CFGOverride", "inputs": {"model": ["unet", 0], "cfg": 1, "start_percent": 0.667,
                                                        "end_percent": 1}},
        "m1b": {"class_type": "RescaleCFG", "inputs": {"model": ["m1a", 0], "multiplier": 0.7}},
        "m1": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["m1b", 0], "shift": 5}},
        "m2a": {"class_type": "CFGOverride", "inputs": {"model": ["unet", 0], "cfg": 1, "start_percent": 0.769,
                                                        "end_percent": 1}},
        "m2": {"class_type": "RescaleCFG", "inputs": {"model": ["m2a", 0], "multiplier": 0.5}},
        "empty": {"class_type": "EmptyTrellis2LatentStructure", "inputs": {"batch_size": 1}},
        "k_struct": S(["m1", 0], 0, 12, 7.5, "normal"),
        "struct": {"class_type": "VaeDecodeStructureTrellis2", "inputs": {"samples": ["k_struct", 0],
                                                                          "vae": ["svae", 0], "resolution": "32"}},
        "shape_stage": {"class_type": "Trellis2ShapeStage", "inputs": {"positive": ["cond", 0], "negative": ["cond", 1],
                                                                       "voxel": ["struct", 0]}},
        "k_shape": S(["m2", 0], 1, 20, 7.5, "normal"),
        "up_stage": {"class_type": "Trellis2UpsampleStage", "inputs": {"positive": ["shape_stage", 0],
                                                                       "negative": ["shape_stage", 1],
                                                                       "shape_latent": ["k_shape", 0], "vae": ["svae", 0],
                                                                       "target_resolution": 1024}},
        "k_up": S(["m2", 0], 2, 12, 7.5, "simple"),
        "shape": {"class_type": "VaeDecodeShapeTrellis", "inputs": {"samples": ["k_up", 0], "vae": ["svae", 0]}},
        "tex_stage": {"class_type": "Trellis2TextureStage", "inputs": {"positive": ["up_stage", 0],
                                                                       "negative": ["up_stage", 1],
                                                                       "shape_latent": ["k_up", 0]}},
        "k_tex": S(["unet", 0], 3, 12, 1, "normal"),
        "colours": {"class_type": "VaeDecodeTextureTrellis", "inputs": {"samples": ["k_tex", 0], "vae": ["tvae", 0],
                                                                         "shape_subdivides": ["shape", 1]}},
        # a closed, clean surface first: simplified straight from TRELLIS's raw mesh it fell apart into loose
        # triangles (the first duck); the template remeshes before it decimates too
        "clean": {"class_type": "RemeshMesh", "inputs": {"mesh": ["shape", 0], "resolution": REMESH,
                                                          "sign_mode": "solid", "sign_mode.fill": 20.0,
                                                          "sign_mode.qef": False, "band": 1.0, "project_back": 0.0,
                                                          "fix_poles": False, "smooth_iters": 2,
                                                          "drop_small_components": 0.01,
                                                          "precluster_max_verts": 20000000}},
        "low": {"class_type": "DecimateMesh", "inputs": {"mesh": ["clean", 0], "target_face_count": int(faces),
                                                          "placement_mode": "midpoint"}},
        "paint": {"class_type": "PaintMesh", "inputs": {"mesh": ["low", 0], "voxel_colors": ["colours", 0]}},
        "save": {"class_type": "SaveGLB", "inputs": {"mesh": ["paint", 0], "filename_prefix": prefix}},
    }
    g["k_struct"]["inputs"].update(positive=["cond", 0], negative=["cond", 1], latent_image=["empty", 0])
    g["k_shape"]["inputs"].update(positive=["shape_stage", 0], negative=["shape_stage", 1], latent_image=["shape_stage", 2])
    g["k_up"]["inputs"].update(positive=["up_stage", 0], negative=["up_stage", 1], latent_image=["up_stage", 2])
    g["k_tex"]["inputs"].update(positive=["tex_stage", 0], negative=["tex_stage", 1], latent_image=["tex_stage", 2])
    if not upsample:          # the 512-voxel shape is plenty for a few thousand faces: skip the 1024 upsample pass
        for k in ("up_stage", "k_up"):
            g.pop(k)
        g["shape"]["inputs"]["samples"] = ["k_shape", 0]
        g["tex_stage"]["inputs"].update(positive=["shape_stage", 0], negative=["shape_stage", 1],
                                        shape_latent=["k_shape", 0])
    return g


def _find_file(outputs, ext=".glb"):
    """The first output file with this ending in a /history entry (SaveGLB's output key isn't "images")."""
    for node in (outputs or {}).values():
        for v in node.values() if isinstance(node, dict) else []:
            for f in v if isinstance(v, list) else []:
                if isinstance(f, dict) and str(f.get("filename", "")).lower().endswith(ext):
                    return f
    return None


def run(url, png_bytes, out_glb, seed=None, faces=PAINTED, log=print, timeout=TIMEOUT):
    """A drawing (PNG bytes) -> out_glb through TRELLIS 2. Returns out_glb, or raises."""
    seed = seed if seed is not None else int(time.time()) % 100000
    name = _upload(url, png_bytes, f"lowpoly_{uuid.uuid4().hex[:8]}.png")
    pid = comfy._json(url, "/prompt", {"prompt": graph(name, seed, f"3d/lowpoly_studio/{Path(out_glb).stem}", faces),
                                       "client_id": uuid.uuid4().hex}, timeout=30)["prompt_id"]
    t0 = time.time()
    while time.time() - t0 < timeout:
        hist = comfy._json(url, f"/history/{pid}", timeout=30)
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") == "error":
                msg = next((m[1].get("exception_message", "") for m in st.get("messages", [])
                            if m and m[0] == "execution_error"), "")
                raise RuntimeError(f"ComfyUI couldn't make the 3D model: {str(msg)[:200]}")
            f = _find_file(hist[pid].get("outputs"))
            if f:
                q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""),
                                            "type": f.get("type", "output")})
                Path(out_glb).parent.mkdir(parents=True, exist_ok=True)
                Path(out_glb).write_bytes(comfy._get(url, f"/view?{q}", timeout=120))
                log(f"[3d] made a 3D model in {time.time() - t0:.0f}s -> {Path(out_glb).name}")
                return out_glb
            if st.get("completed"):
                raise RuntimeError("ComfyUI finished but saved no GLB")
        time.sleep(2.0)
    comfy.cancel(url, pid)
    raise TimeoutError("TRELLIS 2 took too long")


class SlowDrawing(TimeoutError):
    """The drawing (normally 16-45 s) wasn't done in comfy.txt2img's 300 s: a full card, not a broken ComfyUI."""


def free_card(ollama):
    """Ollama keeps its last model on the graphics card for 5 minutes. Beside another render that left no
    room: a pigeon's drawing took 421 s, 305 of them until gemma3:12b (8 GB) was gone. Only this PC's; Ollama finishes an
    answer first."""
    import llm
    url = (ollama or {}).get("url") or ""
    if urllib.parse.urlparse(url).hostname not in ("127.0.0.1", "localhost"):
        return
    try:
        for m in llm._req(url, "/api/ps", timeout=4).get("models", []):
            llm._req(url, "/api/generate", {"model": m["name"], "keep_alive": 0}, timeout=60)
    except Exception:
        pass


def like_colours(mine, theirs):
    """The colours of one model as another one of the same thing has them; both [(rgb, share of its texture)]. A small
    colour of theirs (a beak, black eyes) goes to the nearest small one of mine, every other one becomes their big
    colour of the nearest brightness: a golden wing a grey one, never beak-pink."""
    big = [c for c, share in theirs if share >= 0.1] or [c for c, _ in theirs]
    small = [c for c, share in mine if share < 0.1]

    def light(c):
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    out = {tuple(c): min(big, key=lambda t: abs(light(t) - light(c))) for c, _ in mine}
    for t in [c for c, _ in theirs if c not in big]:
        near = min(small, key=lambda c: math.dist(c, t), default=None)
        if near and math.dist(near, t) < 0.3:
            out[tuple(near)] = t
    return [out[tuple(c)] for c, _ in mine]


def colours_asked(name, looks):
    """Real-life colours, except what the words name ("a red comb", "a white rooster" keeps its red one). A thing in a
    made-up colour, "a purple pigeon", is that all over: the model gave it red feet unless the words say so. A "blue
    whale" is a kind of animal: its colour word asks for nothing."""
    import propgen
    import propwords as PW
    thing, real = name.split()[-1], NATURAL.format(name=name)
    said = PW.words(f"{name} {looks}")
    for i, w in enumerate(said):
        if tuple(said[i:i + 2]) in SPECIES:
            animal = f"{w} {said.pop(i + 1)}"
            said[i] = thing
            real = NATURAL.format(name=name if animal in name else animal)   # a "bear", "a black bear"
    named = [w for w in said if w in PW.COLOURS - LIGHTNESS - {thing}]     # (an orange, a rose, a traffic light)
    own = []                                                               # the ones right before the thing itself
    for i in (i for i, w in enumerate(said) if w == thing):
        while i and said[i - 1] in PW.DESCRIBING:
            i -= 1
            own.append(said[i])
    if named and set(named) <= set(own) & UNREAL:
        legs = " from head to toe, the legs and feet too" if propgen.animal_family(name) not in (None, "fish") else ""
        return f"entirely {' and '.join(dict.fromkeys(named))}{legs}"
    return ("in the colors named, everything else " if named else "") + real


def draw(url, name, looks, cfg, seed=None, view=VIEW):
    """The object drawn by Z-Image (the same image model as the sprites), 1024 px, plain background."""
    st = comfy.status(url)
    if not st.get("ok") or not st.get("models"):
        raise RuntimeError("ComfyUI has no image model to draw with")
    model = next((m for m in st["models"] if m["name"] == (cfg or {}).get("checkpoint")), None) or st["models"][0]
    name = name.replace("_", " ")
    prompt = DRAW_PROMPT.format(looks=looks or name, name=name, view=view, colors=colours_asked(name, looks))
    return comfy.txt2img(url, prompt, model, 1024, 1024, steps=int((cfg or {}).get("steps", 20)),
                         cfg=float((cfg or {}).get("cfg", 6.5)), seed=seed)


def _blender(script, *args):
    import imported
    r = subprocess.run([imported.BLENDER, "-b", "--factory-startup", "--python",
                        str(Path(__file__).resolve().parent / script), "--", *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return r.stdout or ""


def blocky(painted, drawing, out_glb, faces, moves, log=print):
    """The painted mesh -> the blocky final model (blocky_model.py). Returns the motion it can do ("" = none), or
    None when Blender couldn't make it."""
    try:
        Path(out_glb).unlink(missing_ok=True)
        said = _blender("blocky_model.py", painted, drawing, out_glb, faces, moves)
        for line in said.splitlines():
            if line.startswith("[blocky]"):
                log(line)
        if Path(out_glb).exists():
            return moves if f"MOTION={moves}" in said and moves else ""
        why = next((x for x in reversed(said.splitlines()) if "Error" in x), "no file")
    except Exception as exc:
        why = exc.__class__.__name__
    log(f"[3d] couldn't make it blocky ({why[:160]}) - using the plain mesh")
    return None


def can_look(ollama):
    """Does the picture model answer at all? Asked before minutes of drawing for a model nobody could check."""
    import llm
    try:
        pics = Path(__file__).resolve().parent.parent / "assets" / "stock" / "previews"
        png = next(pics.glob("*.png")).read_bytes()
        return bool(llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                                  'You look at a picture. Reply with JSON only: {"thing": "what it is, 1-3 words"}',
                                  "What is this?", 0.1, images=[base64.b64encode(png).decode("ascii")]))
    except Exception:
        return False


def _same(made_as, saw, ollama):
    """Would someone who said they see `saw` accept it as the thing it was made as? The text model's answer, from the
    two names only: with the description in here the small model compared that with the guess and forgot what was asked
    for (a pyramid passed as a garage door opener)."""
    import llm
    return llm.chat_json(
        ollama["url"], ollama["model"],
        "A game artist made a simple low-poly model of ONE thing. A viewer who wasn't told what it is said what they "
        "see. Would the viewer accept it as the thing it was made as? Yes for the same thing, a broader or narrower "
        "word or a close relative (a bird for a pigeon, a puppy for a dog, a sofa for an armchair). No for another kind of "
        "object, even one of a similar shape (a box for a radio, a rock for a snail). Reply with JSON only, in this "
        'order: {"made_as": "the thing it was made as", "viewer_saw": "what the viewer saw", "verdict": "same" or '
        '"different", "show": "the 2-4 visible parts that make the thing it was made as recognisable, a few words"}',
        f"Made as: {made_as}\nThe viewer saw: {saw}", 0.1)


def judge(glb, name, ollama, log=print):
    """(True / False / None = nobody could look, what it needs to show more clearly). Blind, like wall_pictures.check:
    the vision model isn't told what it should be, the text model compares. (That check's own questions - lettering, a
    white box, does it suit the wall - don't apply to a model.)"""
    import llm
    name = name.replace("_", " ")
    try:
        pic = Path(glb).with_suffix(".look.json")
        pic.write_text(json.dumps([{"id": Path(glb).stem + ".look", "path": str(glb), "format": "glb", "solid": True}]),
                       encoding="utf-8")
        _blender("imported_preview.py", pic, Path(glb).parent)
        png = Path(glb).with_suffix(".look.png").read_bytes()
        seen = llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                             "You look at one simple, blocky low-poly 3D model from a cartoon game. Reply with JSON "
                             'only, in this order: {"parts": "its shape, parts and colours, one sentence", "thing": '
                             '"what it most likely is, 1-4 words", "or": ["two other things it could be"], "readable": '
                             '"clear" or "shapeless" (a lump or a plain box that could be anything)}',
                             "What is this a model of?", 0.1, images=[base64.b64encode(png).decode("ascii")])
        saw = str(seen.get("thing") or "").strip()
        if not saw:
            raise ValueError("it saw nothing")
        also = ", ".join(map(str, seen["or"][:3])) if isinstance(seen.get("or"), list) else ""
        # a lump or a plain box is refused whatever anyone calls it (the owner's complaint), and then its "could also
        # be" guesses mean nothing
        clear = (str(seen.get("readable") or "clear").strip().lower() != "shapeless"
                 and not set(re.findall(r"[a-z]+", saw.lower())) <= NAMES_NOTHING)
        r = _same(name, saw, ollama)
        if r.get("verdict") != "same" and clear and also:
            r = dict(_same(name, also, ollama), show=r.get("show"))
    except Exception as exc:                     # no vision model / Ollama / picture
        log(f"[3d] nobody could look at the model of '{name}' ({exc.__class__.__name__})")
        return None, ""
    ok = clear and r.get("verdict") == "same"
    log(f"[3d] the picture model sees: {saw}{f' / {also}' if also else ''}{'' if clear else ' (shapeless)'} - "
        f"{'fine' if ok else 'not'} for '{name}'")
    show = r.get("show") or ""
    return ok, (", ".join(map(str, show)) if isinstance(show, list) else str(show))[:100]


def make(kind, looks, comfy_cfg, out_glb, seed=None, faces=FACES, log=print, ollama=None, flying=False):
    """Draw it, make it 3D and blocky, look at it (a model nobody would recognise is drawn once more, another way).
    Returns {"motion", "checked": True, or None when nobody could look} with the model at out_glb (+ "plain": not
    blocky, worth making again), {"checked": False} = nobody would recognise it, or None (not set up / failed). Raises
    TimeoutError: ComfyUI hangs, so the caller doesn't ask it for the next thing."""
    url, why = ready(comfy_cfg)
    if not url:
        log(f"[3d] no local 3D model for '{kind}': {why}")
        return None
    moves, t0 = motion(kind, looks), time.time()
    if moves == "flyer" and not flying:          # standing birds keep their wings folded
        moves = ""
    seed = seed if seed is not None else int(time.time()) % 100000
    looks = looks or kind.replace("_", " ")
    out_glb = Path(out_glb)
    drawing, painted = out_glb.with_suffix(".drawing.png"), out_glb.with_suffix(".painted.glb")
    asked = looks
    try:
        out_glb.parent.mkdir(parents=True, exist_ok=True)
        for attempt in (1, 2):
            free_card(ollama)
            try:
                png = draw(url, kind, asked, comfy_cfg, seed, MOVING_VIEW.get(moves, VIEW))
            except TimeoutError as exc:
                raise SlowDrawing(str(exc))
            drawing.write_bytes(png)
            run(url, png, painted, seed, log=log)
            can = blocky(painted, drawing, out_glb, faces, moves, log)
            if can is None:
                run(url, png, out_glb, seed, faces=PLAIN, log=log)
            ok, show = judge(out_glb, f"flying {kind}" if flying else kind, ollama or {}, log)
            if ok is not False:
                return {"motion": can or "", "checked": ok, **({"plain": True} if can is None else {})}
            if time.time() - t0 > PATIENCE:
                break
            if attempt == 1:                     # said as what to show: a picture model ignores "not"
                seed += 7919
                asked = f"{looks}, instantly recognisable as a {kind.replace('_', ' ')}" + \
                    (f", clearly showing {show}" if show else "")
        log(f"[3d] nobody would recognise the model of '{kind}' - not used")
        return {"checked": False}
    except TimeoutError:
        raise
    except Exception as exc:
        log(f"[3d] couldn't make a 3D model of '{kind}' ({exc.__class__.__name__}: {str(exc)[:160]}) - "
            "making it from shapes instead")
    return None


if __name__ == "__main__":                       # python pipeline/model3d.py "rubber duck" "a yellow rubber duck" out.glb
    import sys
    import settings as S
    cfg = S.load_settings()
    print(make(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "", cfg.get("comfy"),
               sys.argv[3] if len(sys.argv) > 3 else f"{sys.argv[1].replace(' ', '_')}.glb", ollama=cfg.get("ollama")))
