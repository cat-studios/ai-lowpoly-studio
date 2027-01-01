"""Skits in Blender: every pose, act and picture a story may ask for can be filmed, decently and with the faces free. No pictures are made."""
import ast
import math
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tests")]
import skit_beats as B  # noqa: E402
import skit_story as T  # noqa: E402
import test_skit as K  # noqa: E402

# Two people of different sizes; film(scenes, seed) builds each scene and gives back what was measured in it.
K.CHECKS["scenes"] = '''
import skit_beats as B, skit_rooms, skit_scene, skit_story as T, skit_things
person(1, 1); person(1.15, .9)
K.setup()
stage = K.stage
stage.a, stage.b = (P.Person(f) for f in sorted(WORK.glob("person*.blend")))
stage.light, stage.rooms, stage.seed = skit_rooms.lights(stage), {}, 3
stage.things = {n: skit_things.find(n, "") for n in ("umbrella", "teapot")}

def part(pose, mood="flat", act="talk"):
    return {"pose": pose, "mood": mood, "act": act}

def thing(at, size="normal"):
    return {"name": "umbrella", "looks": "", "size": size, "alive": True, "at": at, "text": ""}

def picture(p):                                                            # where a place is in the picture: the edges at -1 and 1
    q = stage.camera.matrix_world.inverted() @ p
    return q.x / (-q.z * .2025), q.y / (-q.z * .36)

def film(scenes):
    out = []
    shots = T._shots(scenes)
    skit_scene.doors(shots)
    skit_scene.rests(shots, stage.seed)
    bones = "J_Bip_C_Head", "J_Bip_C_Hips", "J_Bip_L_Foot", "J_Bip_R_Foot", "J_Bip_L_Hand", "J_Bip_R_Hand"
    for shot in shots:
        story, dur = shot["scene"], shot["dur"]
        stage.at = [B.pieces_at(T._show(line["say"]), None, b - a) for line, (a, b) in zip(story["lines"], shot["v"])]
        mine = bpy.data.collections.new("things")
        stage.scene.collection.children.link(mine)
        K.into(mine)
        step = skit_scene.scene(stage, shot)
        people = [p for p in (stage.a, stage.b) if p]
        now = lambda: [where(p, b) for p in people if not p.arm.hide_render for b in bones]
        for p in people:
            p.loud = .4
        r ={"what": [story["view"], story["a"], story["b"], story["event"]], "rest": {p: [w, len(skit_scene.MOODS[story[p]["mood"]][1])] for p, w in shot["rest"].items()}, "eye": 9, "down": 1, "faces": [], "hips": [], "jump": 0}
        frames = round(dur * 30)
        for start in range(0, frames - 3, max(1, frames // 4)):
            last = None
            for f in range(start, start + 2):
                step(f / 30, dur, shot["v"])
                here = now()
                r["jump"] = max([r["jump"]] + [(a - b).length for a, b in zip(here, last or here)])
                last = here
            r["eye"] = min(r["eye"], stage.camera.matrix_world.translation.z)
            r["down"] = min(r["down"], stage.camera.matrix_world.to_3x3().col[2].z)       # its back looks up = it looks down
            for p, role in zip(people, "ab"):
                how = story[role]
                if not p.arm.hide_render:
                    if how["act"] not in ("walk_in", "walk_off"):
                        head = where(p, "J_Bip_C_Head")
                        r["faces"] += [picture(head + V((0, -.08, -.03))), picture(head + V((0, 0, .18)))]
                    r["hips"].append([how["pose"], where(p, "J_Bip_L_UpperLeg").z])
        step(.3, dur, shot["v"]); one = now()
        step(dur - .1, dur, shot["v"]); step(.3, dur, shot["v"])
        r["again"] = max([0] + [(a - b).length for a, b in zip(one, now())])
        out.append(r)
        for o in list(mine.objects):
            bpy.data.objects.remove(o)
    return out

def one(view, a=None, b=None, things=(), event="none", place="bedroom", silent=False):
    who = [w for w, x in (("a", a), ("b", b)) if x and view in ("both", "close_" + w, "one_" + w)] or ["a"]
    return {"place": place, "light": "day", "view": view, "a": a, "b": b, "things": list(things), "event": event,
            "beyond": "space" if event in ("open", "close") else None,
            "lines": [] if silent else [{"who": w, "say": "This is what we say here."} for w in who]}
'''
K.CHECKS["all poses"] = K.CHECKS["scenes"] + '''
scenes = []
moods = list(skit_scene.MOODS)
for i, pose in enumerate(T.CAN):
    for j, act in enumerate(T.CAN[pose]["acts"]):
        held = [thing("hands", "small")] if act == "hold" else []
        other = part(list(T.CAN)[(i + j) % len(T.CAN)], moods[(i + 2 * j) % len(moods)])
        me = part(pose, moods[(3 * i + j) % len(moods)], act)
        a, b = (me, other) if j % 2 else (other, me)
        scenes.append(one("both", a, b, held))
        w = "ab"[(i + j) % 2]
        view = ("one_" if act in T.WIDE_ACTS else "close_") + w
        if view in T.CAN[pose]["views"]:
            scenes.append(one(view, **{w: me}, things=held))
out = film(scenes)
'''
K.CHECKS["movement"] = K.CHECKS["scenes"] + '''
import random
HEAD, HANDS, HIPS = "J_Bip_C_Head", ("J_Bip_L_Hand", "J_Bip_R_Hand"), "J_Bip_C_Hips"
LINES = [{"who": "a", "say": "This is what we say here. It is a long line, with many words in it."}, {"who": "b", "say": "Yes, I have heard it."}]
FACES = {}
for p in (stage.a, stage.b):                                               # what it is given for its face, without the mouth's and eyes' own moves
    p.face = lambda base, closed=0, p=p, face=p.face: FACES.__setitem__(p, dict(base)) or face(base, closed)

def pose(p):
    turned = p.arm.matrix_world @ p.arm.pose.bones[HEAD].matrix @ p.rest[HEAD].inverted()
    feet = [where(p, f"J_Bip_{e}_Foot") for e in "LR"]
    front = p.arm.matrix_world.to_3x3() @ (p.arm.pose.bones[HIPS].matrix @ p.rest[HIPS].inverted()).to_3x3() @ V((0, -1, 0))
    return {"head": where(p, HEAD), "way": turned.to_quaternion(), "eyes": turned @ (p.rest[HEAD].translation + V((0, -.09, .06))),
            "hands": [where(p, b) for b in HANDS], "feet": feet, "sway": where(p, HIPS).x - (feet[0].x + feet[1].x) / 2,
            "front": math.atan2(front.x, -front.y), "face": FACES[p]}

def play(shot):
    skit_scene.doors([shot]); skit_scene.rests([shot], stage.seed)
    stage.at = [B.pieces_at(T._show(line["say"]), None, b - a) for line, (a, b) in zip(LINES, shot["v"])]
    step = skit_scene.scene(stage, shot)
    stage.a.loud = stage.b.loud = .4
    for f in range(round(shot["dur"] * 30)):
        step(f / 30, shot["dur"], shot["v"])
        yield [pose(p) for p in (stage.a, stage.b)]

def measured(rows):
    pairs = list(zip(rows, rows[1:]))
    return {"head": [(y["head"] - x["head"]).length for x, y in pairs], "turn": [x["way"].rotation_difference(y["way"]).angle for x, y in pairs],
            "hands": [max((q - p).length for p, q in zip(x["hands"], y["hands"])) for x, y in pairs],
            "feet": [max((q - p).length for p, q in zip(x["feet"], y["feet"])) for x, y in pairs], "far": min((h - r["eyes"]).length for r in rows for h in r["hands"]),
            "high": max(f.z for r in rows for f in r["feet"]) - min(f.z for r in rows for f in r["feet"]),
            "sway": [r["sway"] for r in rows], "front": [r["front"] for r in rows], "face": [r["face"] for r in rows]}

out = []
for mood in skit_scene.MOODS:
    shot, = T._shots([{**one("both", part("stand", mood), part("stand", mood)), "lines": LINES}])
    rows = list(play(shot))
    out.append({"mood": mood, "v": shot["v"], "at": stage.at, "a": measured([r[0] for r in rows]), "b": measured([r[1] for r in rows])})
LINES = []
shot, = T._shots([one("both", part("stand", "soft"), part("stand", "soft"), things=[thing("behind", "small")], event="fly_off", silent=True)])
flown = [measured([r[i] for r in play(shot)])["turn"] for i in (0, 1)]
shot, = T._shots([one("both", part("bed", "huffy", "look_away"), part("bed", "soft"))])
LINES = shot["scene"]["lines"]
away = [math.atan2(v.x, -v.y) for v in (r[0]["way"] @ V((0, -1, 0)) for r in play(shot))]
actor = skit_scene.Actor(stage.a, -1, part("stand", "happy", "point"), (0, 0), None, random.Random(1), "hang", True, True)
actor.target, points = lambda t: V((-.57, -.82, 1.4)), []
for actor.yaw_now in (0, .15):                                             # the body turned or not: the hand goes the same way
    actor._point(1, 0, lambda i, usual, *more: points.append(actor.yaw_now + math.atan2(usual[0] * (1, -1)[i], -usual[1])))
actor.yaw_now = .7                                                        # turned away from what goes past it to behind
out.append({"mood": "points", "ways": points, "flown": max(map(max, flown)), "away": max(map(abs, away)), "past": [actor.look(0, V((-.5, y / 10, 1.4)))[0] for y in range(-10, 11)],
            "across": [actor.look(0, V((x / 20, .6, 1.4)))[0] for x in range(-20, 21)]})
'''
K.CHECKS["on the couch"] = K.CHECKS["scenes"].replace("person(1, 1)", "person(.8, .85)") + r'''
BONES = {"hips": "UpperLeg", "knees": "LowerLeg", "ankles": "Foot"}
WAYS = [V(w).normalized() for w in ((0, -1, 0), (.6, -1, 0), (-.6, -1, 0), (0, -1, .5), (.4, -.4, 1), (-.4, -.4, 1), (0, 0, 1), (0, -1, -.15))]

def seated(scene):
    """One scene with somebody on the couch: where their legs are, whether they stay, and what hides their thighs."""
    shot, = T._shots([scene])
    skit_scene.doors([shot]); skit_scene.rests([shot], stage.seed)
    stage.at = [B.pieces_at(T._show(line["say"]), None, b - a) for line, (a, b) in zip(shot["scene"]["lines"], shot["v"])]
    mine = bpy.data.collections.new("things")
    stage.scene.collection.children.link(mine)
    K.into(mine)
    step = skit_scene.scene(stage, shot)
    room, out = stage.rooms[scene["place"]], []
    for role in "ab":
        p, how = getattr(stage, role), scene[role]
        if not how or how["pose"] != "sit" or role not in T.seen(scene):
            continue
        r = {"what": [role, how["mood"], how["act"], scene["view"]], "open": 0, "far": 0, "in lap": 9, "low": 9}
        first = None
        for f in range(0, round(shot["dur"] * 30), 4):
            step(f / 30, shot["dur"], shot["v"])
            now = {n: [where(p, f"J_Bip_{e}_{b}") for e in "LR"] for n, b in BONES.items()}
            first = first or now
            r["far"] = max([r["far"]] + [(a - b).length for n in BONES for a, b in zip(now[n], first[n])])
            graph = bpy.context.evaluated_depsgraph_get()
            blankets = [o for o in mine.objects if o.name.startswith("('blanket'")]
            def covered(q, way):
                return any(o.ray_cast(o.matrix_world.inverted() @ q, o.matrix_world.to_3x3().inverted() @ way)[0] for o in blankets)
            if f % 20 == 0:                                                # from the hips to just below the knees, before, above, beside it
                spots = [a.lerp(b, k) + V((0, 0, -.05 * d)) for a, b in zip(now["hips"], now["knees"]) for k in (.3, .5, .7, .9, 1) for d in (0, 1)]
                r["open"] += sum(not covered(q, w) for q in spots for w in WAYS)
            for e in "LR":
                for bone, end in (("Hand", "head"), ("Middle3", "tail")):
                    q = where(p, f"J_Bip_{e}_{bone}", end)
                    down = [q.z - (o.matrix_world @ hit[1]).z for o in blankets for hit in [o.ray_cast(o.matrix_world.inverted() @ V((q.x, q.y, 3)), V((0, 0, -1)))] if hit[0]]
                    r["in lap"] = min([r["in lap"]] + ([min(down)] if down else []))
            r["low"] = min(r["low"], *(where(p, f"J_Bip_{e}_Foot").z - p.body["ankle"] for e in "LR"))
        r.update({n: [list(q) for q in qs] for n, qs in first.items()}, ankle=p.body["ankle"],
                 couch=room.wall_couch.hide_render)
        out.append(r)
    for o in list(mine.objects):
        bpy.data.objects.remove(o)
    return out

out, moods = [], list(skit_scene.MOODS)
for i, act in enumerate(T.CAN["sit"]["acts"]):
    held = [thing("hands", "small")] if act == "hold" else [thing(("table", "between", "beside", "behind")[i % 4], "small")]
    a, b = part("sit", moods[i % len(moods)], act), part("sit", moods[(i + 5) % len(moods)])
    out += seated(one("both", a, b, held, place="living_room"))
    out += seated(one("one_b", part("stand"), part("sit", moods[(i + 3) % len(moods)], act), held, place="living_room"))
out += seated(one("both", part("sit", "shocked"), part("stand"), place="living_room"))
stand = seated(one("both", part("stand"), part("stand"), place="living_room"))
out = {"people": out, "wall couch is back": not stage.rooms["living_room"].wall_couch.hide_render}
'''
K.CHECKS["things round the couch"] = K.CHECKS["scenes"] + r'''
made, Thing = [], skit_scene.Thing
skit_scene.Thing = lambda *a: made.append(Thing(*a)) or made[-1]

def at_the_end(a, b, name, at, size="normal", event="none"):
    """The scene's last picture: (its step, how long, its lines, its first thing, its collection)."""
    made.clear()
    shot, = T._shots([one("both", a, b, [{**thing(at, size), "name": name}], event=event, place="living_room", silent=True)])
    skit_scene.doors([shot]); skit_scene.rests([shot], stage.seed)
    stage.at = []
    mine = bpy.data.collections.new("things")
    stage.scene.collection.children.link(mine)
    K.into(mine)
    step = skit_scene.scene(stage, shot)
    step(shot["dur"] - .1, shot["dur"], shot["v"])
    bpy.context.view_layer.update()
    return step, shot, made[0], mine

def clear(it, p):
    """How far a thing is from the middle of somebody's head."""
    head, box = where(p, "J_Bip_C_Head") + V((0, 0, .08)), skit_scene.corners(it)
    near = V([max(min(c[i] for c in box), min(max(c[i] for c in box), head[i])) for i in range(3)])
    return (near - head).length

sit, stand = part("sit"), part("stand")
out = {"head": [], "crowds": [], "legs": []}
for a, b in ((sit, stand), (stand, sit), (part("in_box"), sit), (sit, sit)):
    for event in ("none", "grow"):
        *_, it, _ = at_the_end(a, b, "teapot", "behind", event=event)
        out["head"].append([a["pose"], b["pose"], event, min(clear(it, p) for p, how in ((stage.a, a), (stage.b, b)) if how is sit)])
for a, b in ((sit, sit), (sit, stand), (stand, sit), (part("sit", act="hold"), sit)):
    for at in ("behind", "beside", "window", "between", "table") if a["act"] != "hold" else ("hands",):
        *_, it, _ = at_the_end(a, b, "teapot", at, event="multiply")
        shown = [c for c in it.copies if not c.shown[0].hide_render]
        out["crowds"].append([a["pose"], b["pose"], at, it.size, len(shown), min((c.root.location - it.root.location).length for c in shown)])
for mood in ("flat", "scared"):
    step, shot, *_ = at_the_end(part("sit", mood), sit, "teapot", "table")
    xs, h = [], math.pi / 55                                               # half a tremble
    for i in range(3):
        step((20.5 + i) * h, shot["dur"], shot["v"])
        xs.append(where(stage.a, "J_Bip_C_Head").x)
    out[mood] = abs(xs[0] - 2 * xs[1] + xs[2])
for mood in ("huffy", "flat"):
    *_, mine = at_the_end(part("sit", mood), part("sit", mood), "teapot", "table")
    for i, p in enumerate((stage.a, stage.b)):                             # the way from the hips to the knees, and to the blanket's hem
        hips, knees = (sum((where(p, f"J_Bip_{e}_{n}") for e in "LR"), V((0, 0, 0))) / 2 for n in ("UpperLeg", "LowerLeg"))
        spots = [q for o in mine.objects if o.name.startswith("('blanket'") for q in (o.matrix_world @ v.co for v in o.data.vertices) if (q - knees).length < .6]
        low = min(q.z for q in spots)
        hem = [q for q in spots if q.z < low + .05]
        hem = sum(hem, V((0, 0, 0))) / len(hem)
        out["legs"].append([mood, math.atan2(knees.x - hips.x, hips.y - knees.y), math.atan2(hem.x - hips.x, hips.y - hem.y), knees.z - low])
'''
K.CHECKS["touches"] = K.CHECKS["scenes"].replace("person(1, 1); person(1.15, .9)", "[person(legs, arms) for legs, arms in ((1, 1), (1.02, 1), (1.12, .95), (1.24, 1.1))]").replace(
    "stage.a, stage.b = (P", "people = [P").replace('person*.blend")))', 'person*.blend"))]; stage.a, stage.b, *_ = people') + r'''
Touch, made = skit_scene.Touch, []
skit_scene.Touch = lambda *a: made.append(Touch(*a)) or made[-1]

def palm(one, i):
    a, b = (where(one.who, f"J_Bip_{'LR'[i]}_{n}") for n in ("Hand", "Middle1"))
    turned = one.who.arm.matrix_world.to_3x3() @ (one.who.arm.pose.bones[f"J_Bip_{'LR'[i]}_Hand"].matrix @ one.who.rest[f"J_Bip_{'LR'[i]}_Hand"].inverted()).to_3x3()
    return a + (b - a).normalized() * .45 * one.who.body["hand"] + turned @ V((0, 0, -.012))

def apart(touch):
    a, b, by, other = touch.two["a"], touch.two["b"], touch.by, touch.other
    return {"kiss": lambda: (a.at("mouth") - b.at("mouth")).length, "cheek_kiss": lambda: (by.at("mouth") - other.at("cheek" + "LR"[other.inner])).length,
            "pat": lambda: (palm(by, by.inner) - other.at("crown")).length, "high_five": lambda: (palm(a, 0) - palm(b, 1)).length,
            "boop": lambda: (where(by.who, f"J_Bip_{'LR'[by.inner]}_Index3", "tail") - other.at("nose")).length, "hold_hands": lambda: (palm(a, 0) - palm(b, 1)).length
            }.get(touch.do, lambda: abs((a.at("head") - b.at("head")).length - a.who.head_wide - b.who.head_wide))()

def near(p, a, b):                                                         # how far p is from the line a to b
    k = max(0, min(1, (p - a).dot(b - a) / (b - a).length_squared))
    return (p - a.lerp(b, k)).length

out = []
for do in T.TOUCHES:
    for x, y in (0, 1), (2, 0), (0, 3):                                    # as tall as each other, 10 and 20 cm
        for by, pose in (("a", "stand"), ("b", "stand")) if y == 3 and do in ("cheek_kiss", "pat", "boop") else (("a", "stand"), ("a", "sit")) if do == "lean" else (("a", "stand"),):
            for p in people:
                p.show(False)
            stage.a, stage.b = people[x], people[y]
            scene = one("both", part(pose, "flat"), part(pose, "happy"), place="living_room", silent=True)
            shot, = T._shots([{**scene, "touch": {"do": do, "by": by}, "event": "hearts" if do in T.WARM else "none"}])
            skit_scene.doors([shot]); skit_scene.rests([shot], stage.seed)
            stage.at, stage.a.loud, stage.b.loud = [], 0, 0
            mine = bpy.data.collections.new("things"); stage.scene.collection.children.link(mine); K.into(mine)
            step = skit_scene.scene(stage, shot)
            touch, r, last = made[-1], {"what": [do, by, pose, x, y], "jump": 0, "head": 9, "body": 9, "low": 9, "off": 0, "faces": [], "ends": [], "eye": 9, "heart": 9}, None
            end = round(shot["dur"] * 30) - 1
            step(0, shot["dur"], shot["v"]); bpy.context.view_layer.update()
            r["look"] = [(V(one.actor.focus[0][1](0)) - stage.camera.matrix_world.translation).length for one in touch.two.values()]
            for f in (*range(11, 75 if touch.back else 50), end):
                step(f / 30, shot["dur"], shot["v"])
                bpy.context.view_layer.update()
                now, who = [], (stage.a, stage.b)
                for p in who:
                    now += [where(p, b, e) for b, e in (("J_Bip_C_Head", "head"), ("J_Bip_L_Hand", "head"), ("J_Bip_R_Hand", "head"), ("J_Bip_L_Middle3", "tail"), ("J_Bip_R_Middle3", "tail"))]
                    feet = [where(p, f"J_Bip_{e}_Foot").z - p.body["ankle"] for e in "LR"]
                    r["low"], r["off"] = min(r["low"], *feet), max(r["off"], min(feet))
                    head = where(p, "J_Bip_C_Head")
                    r["faces"] += [picture(head + V((0, -.08, -.03))), picture(head + V((0, 0, .18)))]
                r["jump"] = max([r["jump"]] + [(a - b).length for a, b in zip(now, last if last and f < end else now)])
                last = now
                for p in who:                                              # everybody's hands against everybody
                    ball, spine = where(p, "J_Bip_C_Head") + V((0, 0, .08)), (where(p, "J_Bip_C_Hips"), where(p, "J_Bip_C_Neck"))
                    r["head"] = min([r["head"]] + [(q - ball).length for i, q in enumerate(now) if i % 5])
                    r["body"] = min([r["body"]] + [near(q, *spine) for i, q in enumerate(now) if i % 5])
                eye = stage.camera.matrix_world.translation.z
                r["eye"] = min(r["eye"], eye - max(where(p, "J_Bip_L_UpperLeg").z for p in who))
                if f == round(T.TOUCHING * 30) or f == end:
                    r["ends"].append(apart(touch))
                r["heart"] = min([r["heart"]] + [o.location.z - max(where(p, "J_Bip_C_Head").z for p in who) for o in mine.objects if do in T.WARM and not o.hide_render and "heart" in o.name.lower()])
            out.append(r)
            for o in list(mine.objects):
                bpy.data.objects.remove(o)
'''
K.CHECKS["texting"] = K.CHECKS["scenes"] + r'''
out = []
for i, mood in enumerate(skit_scene.MOODS):
    for who, pose in (("a", "sit"), ("b", "stand")) if i % 2 else (("b", "sit"), ("a", "stand")):
        scene = one("one_" + who, **{who: part(pose, mood, "text")}, place="living_room", silent=i % 3 == 0)
        shot, = T._shots([scene])
        skit_scene.doors([shot]); skit_scene.rests([shot], stage.seed)
        stage.at = [B.pieces_at(T._show(line["say"]), None, b - a) for line, (a, b) in zip(scene["lines"], shot["v"])]
        mine = bpy.data.collections.new("things"); stage.scene.collection.children.link(mine); K.into(mine)
        step, p = skit_scene.scene(stage, shot), getattr(stage, who)
        r = {"what": [who, pose, mood], "chin": 1, "phone": [], "hands": 0, "near": 9}
        for f in range(0, round(shot["dur"] * 30), 6):
            step(f / 30, shot["dur"], shot["v"])
            bpy.context.view_layer.update()
            case = next(o for o in mine.objects if o.name.startswith("('box', 0.082"))
            corners = [case.matrix_world @ v.co for v in case.data.vertices]
            middle = sum(corners, V((0, 0, 0))) / 8
            head = where(p, "J_Bip_C_Head")
            r["chin"] = min(r["chin"], picture(head + V((0, -.08, -.03)))[1])
            r["phone"].append(picture(middle)[1])
            r["hands"] = max([r["hands"]] + [(where(p, f"J_Bip_{e}_Middle3", "tail") - middle).length for e in "LR"])
            r["near"] = min(r["near"], (head - middle).length)
        out.append(r)
        for o in list(mine.objects):
            bpy.data.objects.remove(o)
'''
K.CHECKS["all events"] = K.CHECKS["scenes"] + '''
two = {"a": part("stand", "shocked"), "b": part("stand", "happy")}
seats = {"a": part("sit", "shocked"), "b": part("sit", "happy")}
spots = [s for s in T.SPOTS if s not in ("hands", "in")]
scenes = []
for i, event in enumerate(T.EVENTS):
    things = [thing(spots[i % len(spots)], ("small", "big")[i % 2])]
    if event == "swallow":
        things.append({**things[0], "name": "teapot", "at": "floor", "size": "small"})
    place = "hallway" if event in ("open", "close") else "bedroom"
    scenes.append(one("both", **two, things=things, event=event, place=place))
    scenes.append(one("thing", things=things, event=event, place=place, silent=bool(i % 2)))
    if place != "hallway":
        scenes.append(one("both", **seats, things=things, event=event, place="living_room"))
    if event not in ("grow", "shrink", "multiply", "swallow", "open", "close"):           # one looks out of the other, whatever happens to them
        scenes.append(one("both", **two, things=[thing("table", "small"), {**thing("in", "small"), "name": "teapot"}], event=event, place="kitchen"))
out = film(scenes)
'''

K.CHECKS["solo"] = K.CHECKS["scenes"] + r'''
stage.b.show(False)
stage.b = None
stage.things = {n: skit_things.find(n, "") for n in ("umbrella", "teapot", "fridge", "moon", "tree")}
made, Thing = [], skit_scene.Thing
skit_scene.Thing = lambda *a: made.append(Thing(*a)) or made[-1]

def wide(points):
    xs = [picture(p)[0] for p in points]
    return min(xs), max(xs)

moods, measured = list(skit_scene.MOODS), []
scenes = [one(view, part(pose, moods[(i + j) % len(moods)], act), things=[thing("hands", "small")] if act == "hold" else [], place="living_room" if pose == "sit" else "bedroom")
          for i, pose in enumerate(T.CAN) for j, act in enumerate(T.CAN[pose]["acts"]) for view in (("one_a",) if act in T.WIDE_ACTS else ("one_a", "close_a"))]
out = {"scenes": film(scenes)}
places = {"stand": "garden", "counter": "kitchen", "sit": "living_room", "in_box": "hallway", "bed": "bedroom"}
n = 0
for name in stage.things:
    for size, event in (("big", "none"), ("giant", "none"), ("normal", "grow"), ("big", "grow")):
        for pose, place in places.items():
            n += 1
            made.clear()
            shot, = T._shots([one("one_a", part(pose), things=[{**thing(("behind", "beside")[n % 2], size), "name": name, "alive": False}], event=event, place=place)])
            shot["id"], stage.seed = f"s{1 + n % 7:02d}", n % 6
            skit_scene.doors([shot]); skit_scene.rests([shot], stage.seed)
            stage.at, stage.a.loud = [[0]], 0
            mine = bpy.data.collections.new("things"); stage.scene.collection.children.link(mine); K.into(mine)
            step = skit_scene.scene(stage, shot)
            step(shot["dur"] - .1, shot["dur"], shot["v"])
            head, it = where(stage.a, "J_Bip_C_Head"), made[0]
            bones = [stage.a.arm.matrix_world @ end for b in stage.a.arm.pose.bones if "Foot" not in b.name for end in (b.head, b.tail)]
            her = wide([p + V((s * .05, 0, 0)) for p in bones for s in (-1, 1)] + [head + V((s * .11, 0, .08)) for s in (-1, 1)])
            box = skit_scene.corners(it)
            measured.append([[name, size, event, pose], her, wide(box), min(p.y for p in box) < head.y - .05, it.size])
            for o in list(mine.objects):
                bpy.data.objects.remove(o)
out["measured"] = measured

def orbs(room):
    shine = stage.glows["orb"]
    return sum(o.type == "MESH" and o.material_slots[0].material == shine for o in room.collection.all_objects)
out["orbs"] = []
for stage.orb in (True, False):
    rooms = [skit_rooms.build(stage, name, 5) for name in skit_rooms.PLACES]
    out["orbs"].append([orbs(r) for r in rooms])
'''


class FromSceneToScene(unittest.TestCase):
    @staticmethod
    def alone(name, **space):
        """A function of skit_scene by itself: the module needs Blender."""
        source = (ROOT / "pipeline" / "skit_scene.py").read_text(encoding="utf-8")
        made = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
        exec(compile(ast.Module([made], []), name, "exec"), space)
        return space[name]

    def test_weather_and_what_has_multiplied_stay(self):
        def shots(*scenes):
            made = [{"scene": {"place": p, "event": e, "things": [{"name": n}] if n else []}} for p, e, n in scenes]
            self.alone("stays", WEATHER=T.WEATHER)(made)
            return made
        made = shots(("garden", "rain", ""), ("garden", "none", ""), ("kitchen", "none", ""), ("garden", "none", ""), ("street", "snow", ""),
                     ("street", "shake", ""))
        self.assertEqual([s["wet"] for s in made], ["rain", "rain", None, None, "snow", None])
        made = shots(("street", "multiply", "egg"), ("street", "none", "egg"), ("street", "none", "cup"), ("street", "vanish", "egg"), ("street", "none", "egg"))
        self.assertEqual([s["many"] for s in made], [0, 8, 0, 8, 0])
        self.assertEqual([s["bare"] for s in shots(("garden", "none", ""), ("garden", "vanish", "house"))], [True, True])

    def test_the_front_door_stays_as_it_was_left(self):
        shots = [{"scene": {"place": place, "event": event, "beyond": beyond}} for place, event, beyond in (
            ("hallway", "none", None), ("hallway", "open", "space"), ("hallway", "none", None), ("hallway", "close", "space"),
            ("hallway", "open", "garden"), ("kitchen", "none", None), ("hallway", "none", None))]
        self.alone("doors", DOOR_EVENTS=T.DOOR_EVENTS)(shots)
        self.assertEqual([s["door"] for s in shots], [None, None, "space", "space", None, None, None])


@unittest.skipUnless(K.BLENDER.exists(), "needs Blender")
class Scenes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ThreadPoolExecutor(2) as pool:
            cls.poses, cls.events, cls.moves, cls.couch, cls.round = pool.map(K.blender, ("all poses", "all events", "movement", "on the couch", "things round the couch"))

    def check(self, made):
        last = {}
        for r in made:
            with self.subTest(r["what"]):
                self.assertLess(r["again"], 1e-5)                         # a picture doesn't depend on the ones before it
                self.assertLess(r["jump"], .13)
                if r["hips"]:                                             # people in the picture: from above, never from near the floor
                    self.assertGreaterEqual(r["eye"], 1.0)
                    self.assertGreater(r["down"], 0)
                for x, y in r["faces"]:                                   # nobody's head is cut off, no caption on a mouth
                    self.assertTrue(-1 < x < 1 and -.57 < y < 1, (x, y))
                for p, (way, ways) in r["rest"].items():                  # the hands rest in another way than in the scene before
                    self.assertTrue(ways < 3 or way != last.get(p), way)
                    last[p] = way
                for pose, z in r["hips"]:                                 # legs are in the bed, the box; on the couch they aren't sunk
                    if pose in ("in_box", "bed"):
                        self.assertLess(z, .5)

    def test_every_pose_with_every_act(self):
        self.assertEqual({(x["pose"], x["act"]) for r in self.poses for x in r["what"][1:3] if x},
                         {(pose, act) for pose, can in T.CAN.items() for act in can["acts"]})
        self.check(self.poses)

    def test_every_event(self):
        self.assertEqual(len(self.events), 3 * len(T.EVENTS) - 2 + len(T.EVENTS) - 6)            # + the pairs
        self.check(self.events)

    def test_who_sits_is_all_there(self):
        self.assertTrue(self.couch["wall couch is back"])
        for r in self.couch["people"]:
            with self.subTest(r["what"]):
                for hip, knee, ankle in zip(r["hips"], r["knees"], r["ankles"]):
                    self.assertAlmostEqual(hip[2], .51, delta=.02)        # on the seat, .42 high
                    self.assertGreater(hip[1] - knee[1], .25)             # thighs forward
                    self.assertAlmostEqual(knee[2], hip[2], delta=.12)
                    self.assertAlmostEqual(ankle[1], knee[1], delta=.03)  # shins down
                self.assertLess(r["low"], .06)                            # the feet on the floor, or little above it
                self.assertGreater(r["low"], -.001)
                self.assertLess(math.dist(*r["knees"]), .17)              # knees together
                self.assertLess(r["far"], .003)                           # nothing slides or hops, whatever they do
                self.assertEqual(r["open"], 0)                            # the blanket hides the thighs from every side
                self.assertGreater(r["in lap"], 0)                        # hands lie on it, not in it
                self.assertTrue(r["couch"])                               # there is one couch: not another one at the wall

    def test_things_round_the_couch(self):
        for *what, far in self.round["head"]:
            with self.subTest(what):
                self.assertGreater(far, .18)                              # not in the head of who sits
        for *what, size, count, near in self.round["crowds"]:
            with self.subTest(what):
                self.assertGreater(size, .24)
                self.assertGreaterEqual(count, 8)
                self.assertGreater(near, .25)                             # no copy in the one it comes from

    def test_who_is_scared_trembles_on_the_couch_too(self):
        self.assertLess(self.round["flat"], .003)
        self.assertGreater(self.round["scared"], .004)

    def test_the_blanket_goes_with_the_legs(self):
        self.assertGreater(max(abs(knees) for _, knees, *_ in self.round["legs"]), .15)       # who is huffy has turned away
        for mood, knees, hem, below in self.round["legs"]:
            with self.subTest(mood):
                self.assertAlmostEqual(knees, hem, delta=.06)
                self.assertGreater(below, .24)

    def test_one_alone(self):
        """stage.b is None: every pose and act can be filmed, a big thing isn't behind her, and no second sun or moon."""
        r = K.blender("solo")
        self.check(r["scenes"])
        for what, (left, right), (a, z), before, size in r["measured"]:
            with self.subTest(what):
                if not before:                                            # at most a third of it is covered
                    self.assertLessEqual(min(right, z) - max(left, a), (z - a) / 3)
                self.assertTrue(-1.08 < left < right < 1, (left, right))  # (an elbow may touch the edge)
                self.assertTrue(-1 < a < z < 1, (a, z))                   # all of it is in the picture, and it is still large
                self.assertGreater(size, {"giant": 1.3, "big": .7, "normal": .4}[what[1]])
        #                             living room, bedroom, kitchen, office, hallway (the street behind its door), street, garden, space
        self.assertEqual(r["orbs"], [[1] * 7 + [0], [0] * 8])

    def test_every_touch(self):
        out = K.blender("touches")
        self.assertEqual({r["what"][0] for r in out}, set(T.TOUCHES))
        for r in out:
            do = r["what"][0]
            with self.subTest(r["what"]):
                there, end = r["ends"]
                self.assertLess(there, .02)                               # mouth on mouth, hand in hand, head at head
                (self.assertGreater if do in ("boop", "high_five") else self.assertLess)(end, .02)
                self.assertLessEqual(r["jump"], .06)
                self.assertGreater(r["head"], .1)                         # no hand in a head, none in a body
                self.assertGreater(r["body"], .025 if do == "hug" else .07)          # (the dummies have no back: a hug's hands lie where it would be)
                self.assertGreater(r["low"], -.005)
                self.assertLess(r["off"], .051)                           # on the toes at most
                self.assertGreater(r["eye"], .2)
                self.assertGreater(min(r["look"]), .8)                    # at each other, not into the camera
                self.assertLess(max(abs(x) for x, y in r["faces"]), .95)
                self.assertLess(max(abs(y) for x, y in r["faces"]), .95)
                self.assertGreater(r["heart"], .15)                       # over the faces

    def test_who_texts_has_the_phone_and_no_message_on_the_face(self):
        top = 1 - B.CHAT[0] / 192                                         # messages begin here
        for r in K.blender("texting"):
            with self.subTest(r["what"]):
                self.assertGreater(r["chin"], top + .05)
                self.assertGreater(min(r["phone"]), top)                  # the phone is to be seen too
                self.assertLess(r["hands"], .10)                          # in both hands
                self.assertGreater(r["near"], .2)

    def test_every_movement_has_its_moment(self):
        *moods, points = self.moves
        still = lambda who: sum(d < .003 for d in who["turn"]) / len(who["turn"])
        for r in moods:
            mood, says, hears, (a, b), (c, _) = r["mood"], r["a"], r["b"], *r["v"]
            with self.subTest(mood):
                for who in (says, hears):
                    self.assertLess(max(who["head"] + who["hands"]), .13)
                    self.assertGreater(who["far"], .15)                   # no hand before the eyes
                    self.assertLess(who["high"], .065)
                if mood == "asleep":
                    continue
                if mood in ("happy", "pleading", "huffy", "amazed"):      # what it says goes through the head
                    self.assertGreater(max(says["head"][round(30 * a):round(30 * a) + 15]), .002)
                if mood in ("flat", "soft", "pleading"):                  # hands go with the caption pieces, and down after the line
                    moments = [a + p for p in r["at"][0]] + [b]
                    moving = [f / 30 for f, d in enumerate(says["hands"]) if d > .012]
                    self.assertTrue(moving)
                    self.assertEqual([t for t in moving if not any(-.15 < t - m < .75 for m in moments)], [])
                if mood not in ("happy", "amazed", "shocked", "scared"):            # the weight goes from foot to foot, the feet stay
                    self.assertGreater(max(says["sway"]) - min(says["sway"]), .04)
                    self.assertLess(max(says["feet"]), .002)
                if mood != "huffy":                                       # it has turned away
                    self.assertGreater(max(hears["front"]) - min(hears["front"]), .1)     # the body turns too
                # who has heard it shows so before it answers: half a second with the full face
                heard = hears["face"][round(30 * (a + .4))]
                other = [max(abs(face.get(k, 0) - heard.get(k, 0)) for k in {**face, **heard}) for face in hears["face"][:round(30 * c)]]
                self.assertGreaterEqual(sum(d > .95 * max(other) for d in other), 15)
                self.assertGreater(max(other), .2)
        by_mood = {r["mood"]: r for r in moods}
        flat, happy = by_mood["flat"], by_mood["happy"]
        self.assertGreater(min(still(flat["a"]), still(flat["b"])), .5)   # who is calm holds still between two movements
        a, b = (round(30 * t) for t in happy["v"][0])
        self.assertGreater(sum(d > .002 for d in happy["a"]["head"][a:b]) / (b - a), .6)      # who is happy doesn't
        self.assertGreater(happy["a"]["high"], .04)                       # one can see it from further away
        self.assertAlmostEqual(*points["ways"], delta=.05)
        self.assertLess(points["flown"], .4)                              # no jerk back when it has flown away
        self.assertLess(points["away"], .8)                               # huffy and looking away: still a face
        self.assertLess(max(points["past"]), 0)
        self.assertLess(max(abs(y - x) for x, y in zip(points["across"], points["across"][1:])), .2)   # from side to side behind it


if __name__ == "__main__":
    unittest.main()
