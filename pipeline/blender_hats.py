"""Silly hats on her head (2026-12-05, from a cosy life-sim Reel: a propeller beanie on the presenter).

Shot "hat" (direct_story.hats: "[hat: propeller]" carried on until "[hat: off]") -> one hat of each kind the video
uses, built from primitives on an empty parented to her head bone (like the emotes), sitting on the crown of her
head (measured from her mesh, between the cat ears). VRoidRig.write shows the shot's hat and spins a propeller.
"""
import math

HATS = ("propeller", "party", "crown", "top", "cowboy", "wizard", "chef", "bow")
CAP_R = 0.105          # about her head's half width with hair, metres


def crown_of(rig, B):
    """The top of her head in the rest pose: the highest vertex near the middle of the head (the ears stick up at
    the sides and are skipped), else the head bone + 0.2 m."""
    head = rig.arm.data.bones[B.B_HEAD].head_local
    hx, hy = head.x, head.y
    top = None
    try:
        for o in rig.arm.children:
            if o.type != "MESH":
                continue
            mw = o.matrix_world
            for v in o.data.vertices:
                w = mw @ v.co
                if abs(w.x - hx) < 0.035 and abs(w.y - hy) < 0.09 and w.z > head.z:
                    top = w.z if top is None or w.z > top else top
    except Exception:
        top = None
    if top is None or top - head.z > 0.4:
        top = head.z + 0.2
    return B.Vector((hx, hy + 0.01, top - 0.012))


def build(rig, B):
    """{kind: (holder, spinner or None)} for the hats the video's shots use."""
    used = {s.get("hat") for s in B.SHOTS} & set(HATS)
    if not used or B.B_HEAD not in rig.arm.pose.bones:
        return {}
    at = crown_of(rig, B)
    prim, out = B.prim, {}
    for n in sorted(used):
        h = B.empty(f"hat_{n}")
        B.attach_to_bone(h, rig.arm, B.B_HEAD, at)
        spin = None
        R = CAP_R
        if n == "propeller":       # a striped half-ball cap, a stem, two blades on a spinner, a button on top
            cap = prim("uv", "hat_cap", (0, 0, -0.01), (R, R, R * 0.8), color="#ff4a5a", parent=h, segments=8,
                       ring_count=5)
            for c in ("#ffd23f", "#3aa0ff", "#5fd36a"):       # four coloured quarters (faces by their angle)
                cap.data.materials.append(B.mat(c))
            for poly in cap.data.polygons:
                a = math.atan2(poly.center.y, poly.center.x) % math.tau
                poly.material_index = int(a / (math.pi / 2)) % 4
            prim("cyl", "hat_brim", (0, -R * 0.55, -0.005), (R * 0.55, R * 0.45, 0.008), color="#3aa0ff",
                 parent=h, vertices=10)
            prim("cyl", "hat_stem", (0, 0, R * 0.8 + 0.012), (0.007, 0.007, 0.014), color="#333344", parent=h,
                 vertices=6)
            spin = B.empty(f"hat_spin_{n}", h, (0, 0, R * 0.8 + 0.028))
            for a in (0, math.pi):
                prim("cube", "hat_blade", (math.cos(a) * 0.075, math.sin(a) * 0.075, 0), (0.07, 0.018, 0.004),
                     rot=(0.15 if a else -0.15, 0, a), color="#ff4a5a" if a else "#ffd23f", parent=spin)
            prim("uv", "hat_button", (0, 0, 0.008), (0.014,) * 3, color="#ffffff", parent=spin, segments=8, ring_count=4)
        elif n == "party":         # a striped cone + a pompom, tilted a little
            prim("cone", "hat_cone", (0.01, 0, 0.1), (0.075, 0.075, 0.12), rot=(0, 0.15, 0), color="#ff5ab4",
                 parent=h, vertices=12)
            for z, c in ((0.04, "#ffe14a"), (0.1, "#5ad6ff"), (0.16, "#ffe14a")):
                prim("cyl", "hat_stripe", (0.01 + z * 0.15, 0, z), (0.075 * (1 - z / 0.24) + 0.004,) * 2 + (0.008,),
                     rot=(0, 0.15, 0), color=c, parent=h, vertices=12)
            prim("uv", "hat_pom", (0.045, 0, 0.225), (0.024,) * 3, color="#ffffff", parent=h, segments=8, ring_count=5)
        elif n == "crown":         # a gold band with five points and red gems
            prim("cyl", "hat_band", (0, 0, 0.02), (R * 0.82, R * 0.82, 0.03), color="#ffc928", parent=h, vertices=10)
            for k in range(5):
                a = k * math.tau / 5 - math.pi / 2
                prim("cone", "hat_point", (math.cos(a) * R * 0.78, math.sin(a) * R * 0.78, 0.075), (0.022, 0.022, 0.03),
                     color="#ffc928", parent=h, vertices=4)
                if k in (0, 2, 3):
                    prim("ico", "hat_gem", (math.cos(a) * R * 0.86, math.sin(a) * R * 0.86, 0.022), (0.012,) * 3,
                         color="#e8304a", parent=h, subdivisions=1)
        elif n == "top":           # a black top hat with a red band
            prim("cyl", "hat_brim", (0, 0, 0.0), (R * 1.35, R * 1.35, 0.008), color="#1c1a22", parent=h, vertices=14)
            prim("cyl", "hat_body", (0, 0, 0.085), (R * 0.82, R * 0.82, 0.085), color="#1c1a22", parent=h, vertices=14)
            prim("cyl", "hat_band", (0, 0, 0.025), (R * 0.84, R * 0.84, 0.018), color="#c8283a", parent=h, vertices=14)
        elif n == "cowboy":        # a wide brown brim turned up a little, a dented crown
            prim("cyl", "hat_brim", (0, 0, 0.0), (R * 1.9, R * 1.6, 0.008), color="#8a5a2e", parent=h, vertices=16)
            for x in (-1, 1):
                prim("cube", "hat_curl", (x * R * 1.75, 0, 0.022), (0.03, R * 1.1, 0.006), rot=(0, -x * 0.6, 0),
                     color="#8a5a2e", parent=h)
            prim("cyl", "hat_crown", (0, 0, 0.06), (R * 0.8, R * 0.72, 0.06), color="#9c6a38", parent=h, vertices=12)
            prim("cyl", "hat_band", (0, 0, 0.012), (R * 0.82, R * 0.74, 0.012), color="#3a2414", parent=h, vertices=12)
        elif n == "wizard":        # a tall purple cone, floppy tip, stars
            prim("cyl", "hat_brim", (0, 0, 0.0), (R * 1.5, R * 1.5, 0.008), color="#5a2a9a", parent=h, vertices=14)
            prim("cone", "hat_cone", (0, 0, 0.14), (R * 0.85, R * 0.85, 0.15), color="#5a2a9a", parent=h, vertices=12)
            prim("cone", "hat_tip", (0.04, 0, 0.3), (0.03, 0.03, 0.05), rot=(0, 0.9, 0), color="#5a2a9a", parent=h,
                 vertices=8)
            for x, z in ((-0.03, 0.08), (0.035, 0.15), (0.0, 0.21)):
                prim("ico", "hat_star", (x, -R * 0.75 + z * 0.33, z), (0.014,) * 3, color="#ffe14a", parent=h,
                     unlit=True, subdivisions=1)
        elif n == "chef":          # a white band + a puffy top
            prim("cyl", "hat_band", (0, 0, 0.04), (R * 0.85, R * 0.85, 0.045), color="#f4f4f0", parent=h, vertices=12)
            for x, y in ((0, 0), (0.045, 0.02), (-0.045, 0.02), (0.0, -0.045), (0.0, 0.05)):
                prim("uv", "hat_puff", (x, y, 0.11), (0.06,) * 3, color="#ffffff", parent=h, segments=8, ring_count=5)
        else:                      # a big pink bow on top
            prim("uv", "hat_knot", (0, -0.02, 0.025), (0.032,) * 3, color="#ff5aa0", parent=h, segments=8, ring_count=5)
            for x in (-1, 1):
                prim("cone", "hat_loop", (x * 0.075, -0.02, 0.03), (0.06, 0.045, 0.07), rot=(0, x * math.pi / 2, 0),
                     color="#ff7ab4", parent=h, vertices=6)
        h.scale = (1e-4,) * 3
        out[n] = (h, spin)
    print(f"[hats] {', '.join(sorted(used))} on her head")
    return out


def write(hats, kind, fr):
    """Show this frame's hat (the others hidden), the propeller turning."""
    for n, (h, spin) in hats.items():
        h.scale = (1.0 if n == kind else 1e-4,) * 3
        h.keyframe_insert("scale", frame=fr)
        if spin is not None:
            spin.rotation_euler = (0, 0, fr * 0.55)
            spin.keyframe_insert("rotation_euler", frame=fr)
