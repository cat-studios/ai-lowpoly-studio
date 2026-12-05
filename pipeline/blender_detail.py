"""
Code-made materials (2026-12-05, ready places): small greyscale DETAIL textures drawn in code inside Blender (no
files, no ComfyUI) - wood planks, floor tiles, metal panels, plaster, brick, stone, grass, sand, snow, asphalt,
fabric. A material multiplies its own colour by the detail, so one texture serves every colour. They are tiny
(32-64 px) and filtered (Linear + the GPU's mipmaps), like the N64's blurry little textures: a shader pattern
(noise, brick nodes) would alias and shimmer at the studio's 1-sample 216x384 renders.

Used by blender_sets for floors, walls and outdoor ground when a recipe has "materials": {"floor": kind, "wall":
kind}. Values stay close to 1 (about 0.75-1.1) so the place keeps its colours.
"""
import math
import random

import bpy

# kind -> (width px, height px, metres the texture covers across, metres up)
SIZES = {"wood": (64, 32, 2.0, 1.0), "tile": (32, 32, 1.0, 1.0), "tile_small": (32, 32, 0.5, 0.5),
         "metal": (32, 32, 1.0, 1.0), "plaster": (32, 32, 2.5, 2.5), "brick": (64, 64, 2.0, 2.0),
         "stone": (64, 64, 2.4, 2.4), "grass": (64, 64, 3.0, 3.0), "sand": (64, 64, 3.0, 3.0),
         "snow": (64, 64, 3.0, 3.0), "asphalt": (64, 64, 3.0, 3.0), "fabric": (32, 32, 0.4, 0.4),
         "sugar": (64, 64, 2.0, 2.0)}
_IMAGES, _MATS = {}, {}


def _noise(w, h, rng, cells):
    """Smooth value noise, tiling, 0..1."""
    g = [[rng.random() for _ in range(cells)] for _ in range(cells)]

    def at(x, y):
        fx, fy = x / w * cells, y / h * cells
        x0, y0 = int(fx) % cells, int(fy) % cells
        x1, y1 = (x0 + 1) % cells, (y0 + 1) % cells
        tx, ty = fx - int(fx), fy - int(fy)
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        a = g[y0][x0] + (g[y0][x1] - g[y0][x0]) * tx
        b = g[y1][x0] + (g[y1][x1] - g[y1][x0]) * tx
        return a + (b - a) * ty
    return at


def _blur(px, w, h):
    out = [[0.0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            s = 0.0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    s += px[(y + dy) % h][(x + dx) % w] * (2 if dx == dy == 0 else 1)
            out[y][x] = s / 10.0
    return out


def draw(kind, seed=7):
    """The detail of `kind` as rows of values (row 0 = the bottom, like Blender's pixels)."""
    w, h = SIZES[kind][:2]
    rng = random.Random(f"{kind}{seed}")
    px = [[1.0] * w for _ in range(h)]
    if kind == "wood":                     # two rows of planks (16 px = 0.5 m each), grain along them, a joint each
        streak = _noise(w, h, rng, 8)
        for row, joint in ((0, 20), (1, 52)):
            for y in range(row * 16, row * 16 + 16):
                for x in range(w):
                    v = 0.93 + 0.1 * streak(x * 0.25, y * 3.0)
                    v += 0.03 * math.sin((y + 3 * streak(x, y)) * 1.7)
                    if y == row * 16:
                        v = 0.74                 # the gap between planks
                    if x in (joint, (joint + 1) % w):
                        v = 0.8                  # the end of a plank
                    px[y][x] = v
    elif kind in ("tile", "tile_small"):   # grout round each tile, a little speckle
        for y in range(h):
            for x in range(w):
                v = 1.0 + rng.uniform(-0.03, 0.03)
                if x == 0 or y == 0:
                    v = 0.78
                elif x == 1 or y == 1:
                    v = 0.9
                px[y][x] = v
        px = _blur(px, w, h) if kind == "tile_small" else px
    elif kind == "metal":                  # a panel: dark seams, rivets in the corners, faint brushing
        for y in range(h):
            for x in range(w):
                v = 0.98 + 0.03 * math.sin((x + y * 0.3) * 1.9) + rng.uniform(-0.015, 0.015)
                if x == 0 or y == 0:
                    v = 0.72
                px[y][x] = v
        for cx, cy in ((4, 4), (w - 5, 4), (4, h - 5), (w - 5, h - 5)):
            px[cy][cx], px[cy][cx + 1], px[cy + 1][cx], px[cy + 1][cx + 1] = 0.8, 1.12, 0.85, 1.05
    elif kind in ("brick", "stone"):       # courses of bricks (8 px) / bigger rough stones, light mortar
        course, length = (8, 16) if kind == "brick" else (16, 24)
        n = _noise(w, h, rng, 6)
        for y in range(h):
            r = y // course
            shift = (length // 2) * (r % 2)
            tone = {}
            for x in range(w):
                b = ((x + shift) // length, r)
                if b not in tone:
                    tone[b] = rng.uniform(0.9, 1.06)
                v = tone[b] + 0.05 * (n(x, y) - 0.5)
                if y % course == 0 or (x + shift) % length == 0:
                    v = 0.78 if kind == "brick" else 0.72
                px[y][x] = v
    elif kind == "plaster":
        n = _noise(w, h, rng, 4)
        for y in range(h):
            for x in range(w):
                px[y][x] = 0.97 + 0.06 * n(x, y)
    elif kind == "fabric":                 # a woven criss-cross
        for y in range(h):
            for x in range(w):
                px[y][x] = 0.95 + 0.05 * ((x // 2 + y // 2) % 2) + rng.uniform(-0.02, 0.02)
    else:                                  # grass / sand / snow / asphalt / sugar: speckles over soft patches
        amp, patch = {"grass": (0.14, 0.1), "sand": (0.07, 0.06), "snow": (0.035, 0.04),
                      "asphalt": (0.12, 0.05), "sugar": (0.08, 0.04)}[kind]
        n = _noise(w, h, rng, 4)
        for y in range(h):
            for x in range(w):
                px[y][x] = 1.0 + patch * (n(x, y) - 0.5) * 2 + rng.uniform(-amp, amp)
        px = _blur(px, w, h)
        if kind == "sand":                 # faint wind ripples
            for y in range(h):
                for x in range(w):
                    px[y][x] += 0.03 * math.sin((y + 2.5 * math.sin(x * 0.2)) * 0.9)
    return px


def image(kind):
    if kind in _IMAGES:
        return _IMAGES[kind]
    w, h = SIZES[kind][:2]
    px = draw(kind)
    img = bpy.data.images.new(f"detail_{kind}", w, h, alpha=False)
    try:            # BEFORE the pixels: changing the colour space of a generated image wipes them
        img.colorspace_settings.name = "Non-Color"
    except Exception:
        pass
    flat = []
    for row in px:
        for v in row:
            v = max(0.0, min(1.0, v / 1.15))       # stored up to 1.15 (the material scales it back)
            flat += (v, v, v, 1.0)
    img.pixels = flat
    try:
        img.pack()
    except Exception:
        pass
    _IMAGES[kind] = img
    return img


def material(color, kind, add_fog):
    """A lit material: `color` x the detail of `kind`, fogged like the rest of the set."""
    key = (tuple(round(c, 4) for c in color[:3]), kind)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(f"detail_{kind}_{len(_MATS)}")
    if m.node_tree is None:
        m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    tex = N.new("ShaderNodeTexImage")
    tex.image = image(kind)
    tex.interpolation = "Linear"
    gain = N.new("ShaderNodeMath")
    gain.operation, gain.inputs[1].default_value = "MULTIPLY", 1.15
    mul = N.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = tuple(color[:3])
    diff = N.new("ShaderNodeBsdfDiffuse")
    L.new(tex.outputs["Color"], gain.inputs[0])
    L.new(gain.outputs[0], mul.inputs[0])
    L.new(mul.outputs[0], diff.inputs["Color"])
    L.new(add_fog(N, L, diff.outputs[0]), out.inputs["Surface"])
    m.diffuse_color = (*color[:3], 1.0)
    _MATS[key] = m
    return m


def apply(o, kind, add_fog, origin=(0.0, 0.0, 0.0)):
    """Give every material slot of `o` the detail of `kind` (keeping each slot's colour), mapped in world space."""
    if kind not in SIZES:
        return False
    sx, sy = SIZES[kind][2:]
    try:
        bpy.context.view_layer.update()
        mw = o.matrix_world
        for slot in o.material_slots:
            if slot.material is not None:
                col = tuple(slot.material.diffuse_color)
                slot.material = material(col, kind, add_fog)
        uv = o.data.uv_layers.active or o.data.uv_layers.new()
        ox, oy, oz = origin
        for poly in o.data.polygons:
            n = mw.to_3x3() @ poly.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for li in poly.loop_indices:
                v = mw @ o.data.vertices[o.data.loops[li].vertex_index].co
                a, b = [(v.y - oy, v.z - oz), (v.x - ox, v.z - oz), (v.x - ox, v.y - oy)][ax]
                uv.data[li].uv = (a / sx, b / sy)
        return True
    except Exception as exc:
        print(f"[sets] {kind} detail failed: {exc}")
        return False
