"""The Void (the method, sub-part D; planned by method.void / method.walk_off, timed by run_episode place_void / hold_walks).
On one word of a fake-out the place is gone: black, one spotlight, a few slow specks, and she carries on. A [walk_off]
line walks her out of the frame, the stage stands empty for a moment, and she walks back in on the next line.
The helpers at the top need no Blender (run_episode and the tests use them); the rest runs inside blender_build
(B = its globals).
"""
import math

WALK_S = 2.4                 # seconds she takes to walk off (or back in): ~3.2 m at a stroll
WIDE_K, WIDE_D = 0.36, 6.0   # the 9:16 wide shot sees about |x| < 0.36 (y + 6) beside her (CLAUDE.md, framing)
OFF_PAST = 1.0               # the "off" mark: this far past the frame's edge
BODY = 0.4                   # ...and at least her half-width + a little past it, or she's still in the picture
WALL_IN = 0.4                # a mark past a wall comes this far inside it
SPECKS = "void_specks"       # blender_fx.FX


def void_frame(shots, info, fps):
    """The frame the place goes (shot "void_t", seconds into its shot), None when no shot has one."""
    for s, i in zip(shots, info):
        if s.get("void_t") is not None:
            return min(i["f0"] + i["n"] - 1, i["f0"] + round(float(s["void_t"]) * fps))
    return None


def stage_keys(spans):
    """{frame: 1 = the spotlight is held on the empty stage, 0 = it's on her}, spans = the empty shots' (first, last frame). A key on both sides
    of every switch: Blender eases from key to key, whatever its preferences say, and the light slid after her."""
    keys = {1: 0.0}
    for f0, f1 in spans:
        keys |= {f0 - 1: keys.get(f0 - 1, 0.0), f0: 1.0, f1: 1.0, f1 + 1: 0.0}
    return {f: v for f, v in sorted(keys.items()) if f > 0}


def in_wide(dx, dy=0.0):
    """Is a point dx to her side (dy behind her) still in the wide shot (with her body)?"""
    return abs(dx) < WIDE_K * (dy + WIDE_D) + BODY


def off_mark(her, room_hw=0.0, blocks=(), wall=None):
    """Where she walks off to, (x, y), or None when no spot out of the frame is left: beside the wide frame on her side
    of the room (else the other), never past a side wall (room_hw: half the room's width, 0 = none), the things along
    the walls (blocks: (x0, x1, y0, y1) footprints) or a map wall (wall(a, b) -> metres from a to the first wall on the way
    to b, or None)."""
    hx, hy = her
    for side in ((1, -1) if hx >= 0 else (-1, 1)):
        x = hx + side * (WIDE_K * WIDE_D + OFF_PAST)
        if room_hw:
            x = max(WALL_IN - room_hw, min(room_hw - WALL_IN, x))
        for _ in range(len(blocks)):                    # (pulled in by one, she may meet the next)
            hit = [b for b in blocks if b[2] - WALL_IN < hy < b[3] + WALL_IN
                   and min(hx, x) < b[1] + WALL_IN and max(hx, x) > b[0] - WALL_IN]
            if not hit:
                break
            x = min(b[0] for b in hit) - WALL_IN if side > 0 else max(b[1] for b in hit) + WALL_IN
        d = wall((hx, hy), (x, hy)) if wall else None
        if d is not None and d - WALL_IN < abs(x - hx):
            x = hx + side * max(0.0, d - WALL_IN)
        if side * (x - hx) > 0 and not in_wide(x - hx):
            return (round(x, 3), hy)
    return None


# ---------------------------------------------------------------------------------------------------- inside Blender

def walk_acts(B, shot, acts, pos):
    """Her actions in a walk-off shot (the line, then out of the frame) or the shot she comes back in (in, then the
    line). B.WALK_OFF remembers where she stood ("home") and whether she could go ("ok")."""
    W = B.WALK_OFF
    if shot.get("walk_off"):
        W["home"] = pos.copy()
        mark = off_mark((pos.x, pos.y), _room_hw(B), _blocks(B), _wall(B))
        W["ok"] = mark is not None
        if not W["ok"]:
            print("[void] no way out of the frame here (walls, furniture) - she stays for the walk off")
            return acts
        print(f"[void] she walks off to ({mark[0]:.1f}, {mark[1]:.1f}) and back")
        return acts + [{"anim": "walk_to", "to": list(mark), "duration": WALK_S,
                        "face": "right" if mark[0] > pos.x else "left"}]
    if shot.get("walk_in") and W.get("ok"):
        return [{"anim": "walk_to", "to": [W["home"].x, W["home"].y], "duration": WALK_S}] + acts
    return acts


def _room_hw(B):
    """Half the room's width (as blender_build.ROOM_HW: a room with walls, not a map), 0 = no side walls."""
    rec = B.EP.get("set_recipe") or {}
    walls = any(o.get("room_wall") for o in B.scene.objects)
    return float((rec.get("room") or [14.0, 12.0])[0]) / 2 if walls and not rec.get("map") else 0.0


def _blocks(B):
    """The footprints of the things along the other walls (blender_rooms: no obstacles, but solid to look at)."""
    import blender_rooms
    B.bpy.context.view_layer.update()
    out = []
    for r in blender_rooms.ROOTS:
        pts = [o.matrix_world @ B.Vector(c) for o in r.children_recursive if o.type == "MESH" for c in o.bound_box]
        if pts:
            out.append((min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), max(p.y for p in pts)))
    return out


def _wall(B):
    """The map's and the room's walls as a ray test, None when there are none."""
    from mathutils.bvhtree import BVHTree
    objs = [o for o in B.scene.objects if (o.get("map_mesh") or o.get("room_wall")) and o.type == "MESH"]
    if not objs:
        return None
    B.bpy.context.view_layer.update()
    vs, ps = [], []
    for o in objs:
        base = len(vs)
        vs += [o.matrix_world @ v.co for v in o.data.vertices]
        ps += [[base + i for i in p.vertices] for p in o.data.polygons]
    tree = BVHTree.FromPolygons(vs, ps)

    def hit(a, b):
        way = B.Vector((b[0] - a[0], b[1] - a[1], 0.0))
        if way.length < 1e-3:
            return None
        got = tree.ray_cast(B.Vector((a[0], a[1], 1.0)), way.normalized(), way.length + WALL_IN)
        return got[3] if got[0] is not None else None
    return hit


def _keys(info, f_from):
    """Every shot's first and last frame from f_from on (where other modules key what's seen), and f_from itself."""
    return sorted({f_from} | {f for i in info for f in (i["f0"], i["f0"] + i["n"] - 1) if f >= f_from})


def _hide_from(B, objs, f_from, until=None):
    """objs as they were until f_from - 1, hidden from f_from on (over the keys rooms, lamps and windows put there);
    until: seen again from that frame."""
    if f_from > 1:
        B.scene.frame_set(f_from - 1)
        for o in objs:
            o.hide_render = o.hide_render          # (its own state there, animated or not)
            o.keyframe_insert("hide_render", frame=f_from - 1)
    for o in objs:
        o.hide_render = True
        for f in _keys(B.shot_info, f_from):
            if until is None or f < until:
                o.keyframe_insert("hide_render", frame=f)
        if until is not None:
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=until)


def thing_plan(shots, cast, k):
    """{thing: the shot it's back in (None = never)} for the cast things that stand on the stage when shot k loses its
    place: not the ones she holds then (they stay in her hand); one whose line comes again later is back from there."""
    held = set()
    for s in shots[:k + 1]:
        for e in s.get("events") or []:
            (held.add if e.get("do") == "hold" else held.discard)(e.get("who"))
    out = {}
    for who, info in (cast or {}).items():
        if isinstance(info, dict) and info.get("type") == "thing" and who not in held:
            out[who] = next((j for j in range(k + 1, len(shots)) if any(e.get("who") == who
                                                                       for e in shots[j].get("events") or [])), None)
    return out


def _things(B, vf):
    """[(objects, frame it's back or None)] of the cast things thing_plan hides."""
    k = next((i for i, s in enumerate(B.SHOTS) if s.get("void_t") is not None), None)
    out = []
    for who, back in thing_plan(B.SHOTS, B.EP.get("cast"), k).items() if k is not None else ():
        root = B.bpy.data.objects.get(f"cast_{who}")
        if root is not None:
            out.append(([root, *root.children_recursive], B.shot_info[back]["f0"] if back is not None else None))
    return out


def apply(B):
    """From the void frame on: the place gone (every object the set built, the other walls, every light but the sun,
    whose light key is "stage" from there, and the stage spotlight), the spotlight on her. In the empty shot the
    spotlight stays where she stood."""
    import blender_lights
    bpy = B.bpy
    stage = blender_lights.practicals(B.EP.get("set_recipe"))["stage"]
    spots = [o for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith("stage_light")]
    vf = B.VOID_F
    if vf:
        gone = [o for o in (bpy.data.objects.get(n) for n in B.SET_OBJS) if o is not None
                and not (o.type == "LIGHT" and o.name.startswith("sun"))]
        gone += [o for o in bpy.data.objects if o.type == "LIGHT" and o not in gone
                 and not o.name.startswith(("sun", "stage_light"))]
        gone += [o for o in bpy.data.objects if o.name.startswith(("flame_", "fire_spot")) and o not in gone]   # [fire:]
        _hide_from(B, gone, vf)
        for objs, back in _things(B, vf):            # things beside her: gone with the place, until their line again
            _hide_from(B, objs, vf, back)
        B.scene.frame_set(max(1, vf - 1))
        for o in spots:
            n = int(o.name[len("stage_light"):] or 0)
            if vf > 1:
                o.data.keyframe_insert("energy", frame=vf - 1)
            o.data.energy = stage[min(n, len(stage) - 1)][2]
            for f in _keys(B.shot_info, vf):
                o.data.keyframe_insert("energy", frame=f)
        print(f"[void] the place is gone from frame {vf}: {len(gone)} things and lights")
    home = B.WALK_OFF.get("home") if B.WALK_OFF.get("ok") else None
    empty = [i for s, i in zip(B.SHOTS, B.shot_info) if s.get("empty")]
    if home is None or not empty or not spots:
        return
    tgt = B.empty("void_home", None, (home.x, home.y, 0.9))
    for o in spots:                                     # the light stays on the empty stage, not on her offstage
        n = int(o.name[len("stage_light"):] or 0)
        off = B.Vector(stage[min(n, len(stage) - 1)][3])
        con = o.constraints.new("TRACK_TO")
        con.target, con.track_axis, con.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
        spans = [(i["f0"], i["f0"] + i["n"] - 1) for i in empty]
        for f, v in stage_keys(spans).items():
            con.influence = v
            con.keyframe_insert("influence", frame=f)
        for f0, f1 in spans:
            for f in range(f0, f1 + 1):
                o.location = (home.x + off.x, home.y + off.y, off.z)
                o.keyframe_insert("location", frame=f)
