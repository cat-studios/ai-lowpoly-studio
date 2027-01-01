"""No camera looks up a skirt: how steeply one may look up at a hem, and the cameras of a built scene lifted until none does.

TILT_DEG and NEAR are the only place the limit stands. No Blender up here, so everything can import it: tests, the 3D view's sum.
"""
import math
import sys

TILT_DEG = 8              # degrees a camera may look up at a hem, at the most
NEAR = 0.2                # m: a hem stands out this far towards the camera
TILT = math.tan(math.radians(TILT_DEG))
HIGHEST = 1.1             # m at a camera scale of 1: no standing character's hem is higher (the shortest skirt on the base models)
LOWER = 0.73              # somebody without a skeleton: a hem is this share of the way up to the point body cameras look at
WAYS = 72                 # round her: a coat may be longer behind than the skirt in front, and a lifted leg takes one side of it up
EDGE = 0.005              # m: what still counts as the edge in each of them
ROOM = 0.15               # m: how much higher a step or a puff may take it between the frames looked at first
OUTSIDE = "Tops", "Bottoms", "Bow"     # cloth made to be seen, by its material: a swimsuit under its frill or wrap, a shirt tucked in, a bow. Any other name counts as shorts
LIFTED = 0.5              # the sine between a thigh and straight down (30 degrees): a big step, a trip, somebody who ducks
LEGGED = 0.4              # m: more room than that and every picture is looked at, not ten a second
WIDE = 0.3                # m: a skirt and a bit, from somebody's middle
UPRIGHT = 0.985           # how straight up a skirt points on somebody who stands (1 = quite: 10 degrees)
ABOVE = 0.1               # of the way to somebody: how far over the picture's edge still counts as in it (the lens may be shifted)
UNSEEN = 1.2              # m: somebody who is in none of those
FULL = 0.8                # of the picture's height is for the people in it, when a camera had to go above what it looked at
PAST = 0.012              # m: so far past its edge a skirt covers nothing that the leg below it does not show anyway
GRAIN = 0.005            # m: what is under a skirt is looked for in places this far apart
COVERED = 0.17            # m: the legs so far down are what shorts would cover, for a model that wears none
SPARE = 0.03              # m: a camera that had to move goes this much higher than it takes
DOWN = math.radians(55)    # a camera never looks down steeper than this to hide something
FREE_AIMS = ("both", "focus", "beside", "duo")        # what a camera looks at when it films several: a point of its own between them


def least(at, hem):
    """How high a camera at `at` has to be for a hem = (x, y, height): somebody's middle, or a point of the cloth itself with a 0 behind it
    (how much nearer than that it stands out)."""
    return hem[2] - max(0.05, math.hypot(at[0] - hem[0], at[1] - hem[1]) - (hem[3] if len(hem) > 3 else NEAR)) * TILT


def floor(path, hems, looks, ease=0):
    """How high a camera has to be in each frame of its shot: one height, so that it stays as calm as it was. path = where it is, frame by frame,
    hems = everybody's in its picture, looks = the heights it looks at. It goes down with somebody who falls (never above what it looks at then),
    but somebody who floats over the one it looks at takes it up there."""
    need = [max((least(at, h) for h in hs), default=-math.inf) for at, hs in zip(path, hems)]
    above = max((n for n, look in zip(need, looks) if n > look), default=-math.inf)
    return calm([min(max(need), max(look, above)) for look in looks], ease)


def calm(heights, r):
    """The same way without a jolt, nowhere lower: the highest within r frames, then the middle of r frames on both sides."""
    if not r or max(heights) - min(heights) < 1e-6:
        return heights
    top = [max(heights[max(0, k - r):k + r + 1]) for k in range(len(heights))]
    return [sum(part) / len(part) for k in range(len(top)) for part in [top[max(0, k - r):k + r + 1]]]


def spot(q, z, p, look):
    """Where (q's x and y, height z) is for a camera at p that looks at `look`: metres to the side, metres up, metres along the lens."""
    fx, fy, fz = (look[i] - p[i] for i in range(3))
    flat, far = math.hypot(fx, fy) or 1e-6, math.sqrt(fx * fx + fy * fy + fz * fz) or 1e-6
    ahead = ((q[0] - p[0]) * fx + (q[1] - p[1]) * fy) / flat
    return abs((q[0] - p[0]) * fy - (q[1] - p[1]) * fx) / flat, ((z - p[2]) * flat - ahead * fz) / far, (ahead * flat + (z - p[2]) * fz) / far


def pictured(q, feet, p, look, lens, size=1.0, several=False):
    """Is somebody = (x, y, top of the head, hips), from the hips down, in the picture of a camera at p that looks at `look`? Their skirt is WIDE m to
    both sides (size: a giant's). Somebody who floats over the picture isn't - but a camera that films several should show them, so it counts them."""
    for z in (feet, (feet + q[3]) / 2, q[3]):
        aside, up, deep = spot(q, z, p, look)
        if several:
            deep = max(deep, spot(q, p[2], p, (*look[:2], p[2]))[2])
        if deep > 0 and aside - WIDE * size < deep * 10.125 / lens and (several or up < (18 / lens + ABOVE) * deep):
            return True
    return False


def face(q, p, look, lens):
    """How much of their head is in the picture: 0 = not its middle, 1 = that, 2 = all of it."""
    aside, up, deep = spot(q, q[2] - CROWN, p, look)
    if deep <= 0 or aside >= deep * 10.125 / lens or abs(up) >= deep * 18 / lens:
        return 0
    return 2 if aside + 0.1 < deep * 10.125 / lens and abs(up) + CROWN < deep * 18 / lens else 1


def over(path, hems):
    """How many degrees a camera looks up at a hem in its worst frame, -90 = nobody is there."""
    return max((math.degrees(math.atan2(h[2] - p[2], max(0.05, math.hypot(p[0] - h[0], p[1] - h[1]) - (h[3] if len(h) > 3 else NEAR))))
                for p, hs in zip(path, hems) for h in hs), default=-90.0)


def between(path, folk, looks):
    """The height to look at so that everybody's head and hips are in the picture, and how much of a straight view they take up (radians).
    folk = [(x, y, top of the head, hips)] in each frame, looks = [(x, y)] it looks at."""
    ways = [(math.atan2(top - p[2], far), math.atan2(hips - p[2], far)) for p, fs in zip(path, folk) for x, y, top, hips in fs
            for far in [max(0.3, math.hypot(p[0] - x, p[1] - y))]]
    hi, lo = max(w[0] for w in ways), min(w[1] for w in ways)
    return sum(p[2] + math.hypot(p[0] - x, p[1] - y) * math.tan((hi + lo) / 2) for p, (x, y, *_) in zip(path, looks)) / len(path), hi - lo


def _x(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def opening(ring):
    """What a skirt is open with: its middle, the pieces [(side that faces the body, edge point, the next one)] between that and the edge, the way
    into it, and how far that way its highest point is. ring = the edge's points, counted round them as seen from above."""
    mid = [sum(p[i] for p in ring) / len(ring) for i in range(3)]
    rim = [[p[i] - mid[i] for i in range(3)] for p in ring]
    pieces = [(_x(a, b), a, b) for a, b in zip(rim, [*rim[1:], rim[0]])]
    way = [sum(n[i] for n, _, _ in pieces) for i in range(3)]
    size = math.sqrt(_dot(way, way)) or 1e-9
    way = [x / size for x in way]
    return mid, pieces, way, max(_dot(a, way) for a in rim)


def below(lens, hole, spare=0.0):
    """Can a lens see into the opening at all: is it less far up than the edge is somewhere? (A straight look from further up to something further up
    never comes under the edge.) Somebody who bends over or lies can always be one: the cloth falls off them. spare = metres to be on the safe side."""
    mid, _, way, top = hole
    return way[2] < 0.75 or (lens[0] - mid[0]) * way[0] + (lens[1] - mid[1]) * way[1] + (lens[2] - mid[2]) * way[2] < top + spare


def enters(lens, point, hole):
    """Does a straight look from the lens to the point go in through the opening, and is that point further up than the edge: where the look goes in under
    it, and on its own side? (A leg that shows because one side of the skirt swings up is no more than that leg.)"""
    mid, pieces, way, _ = hole
    o, d = [lens[i] - mid[i] for i in range(3)], [point[i] - lens[i] for i in range(3)]
    for n, a, b in pieces:
        down, side = _dot(n, d), _dot(n, o)
        if down > 0 > side and -side < down:                        # from below, and the point is past it
            at, size = [o[i] - d[i] * side / down for i in range(3)], _dot(n, n)
            u, v = _dot(_x(at, b), n) / size, _dot(_x(a, at), n) / size
            if u >= 0 and v >= 0 and u + v <= 1:
                break
    else:
        return False
    p = [point[i] - mid[i] for i in range(3)]
    deep, along = _dot(p, way), _dot(d, way)
    flat = [d[i] - along * way[i] for i in range(3)]                # the look and the edge as seen along the way in
    far, own, under = math.sqrt(_dot(flat, flat)) or 1e-9, (math.inf, 0.0), (math.inf, -math.inf)
    for _, a, _ in pieces:
        up = _dot(a, way)
        own = min(own, (sum((p[i] - a[i] - (deep - up) * way[i]) ** 2 for i in range(3)), up))
        q = [a[i] - o[i] for i in range(3)]
        ahead, lies = _dot(q, flat) / far, _dot(q, way)
        if _dot(q, q) - lies * lies - ahead * ahead < 0.03 ** 2:
            under = min(under, (ahead, up))
    return deep > max(own[1], under[1]) + PAST


TURNS = (0.0, 0.15, -0.15, 0.3, -0.3, 0.5, -0.5)        # a few degrees aside, never round them: who is filmed keeps their face to the lens
FACING = math.radians(35)  # so far somebody's face may be turned from the lens once the camera moved, or 15 degrees further than it was
FURTHER = (0.0, 0.15, -0.15, 0.3, -0.3, 0.5, -0.5, 0.7, -0.7, 0.9, -0.9)        # TURNS when nothing within those is free of it: she ducks, falls or lies
AWAY = math.radians(75)   # a face turned further than this isn't seen anyway (somebody fell on it): nothing to keep
SMALLER = 0.8              # a face keeps at least this share of its size
CROWN = 0.2                # m: from the middle of a head to its top


ROUGH = (0.0, 0.1, 0.2, 0.4, 0.8, 1.2, 2.0, -0.4, -0.8, -1.2, -1.6, -2.0)        # m higher, where it is turned or nearer as well


def ways_out(high, turns=TURNS, far=(1.0, 0.85, 0.7, 1.2, 1.5), still=(False, True), lower=0.0):
    """Where else a camera could stand, the smallest change first: [(metres higher, turned by, times as far, without its move)], up to `high` m higher
    and `lower` m lower (somebody who fell is best seen from low down and from her head's end)."""
    ups = [k * 0.04 for k in range(11)] + [0.4 + k * 0.1 for k in range(1, 31)] + [-0.4 * k for k in range(1, 8) if 0.4 * k <= lower]
    return sorted(((h, a, f, s) for a in turns for f in far for s in still
                   for h in (ups if a == 0 and f == 1 else ROUGH) if -lower <= h <= high), key=lambda x: abs(x[0]) + 1.3 * abs(x[1]) + 1.5 * abs(x[2] - 1) + 0.3 * x[3])


def picture(lens, way, edges):
    """The sides of what a level camera sees, as planes [(way in, how far)]: a point is in the picture when way . point >= how far for all of them.
    edges = (left, right, bottom, top) of the picture 1 m in front of the lens."""
    size = math.sqrt(_dot(way, way)) or 1e-9
    ahead = [x / size for x in way]
    side = _x(ahead, (0.0, 0.0, 1.0))
    size = math.sqrt(_dot(side, side)) or 1e-9
    side = [x / size for x in side]
    up = _x(side, ahead)
    sides = [[a * sign - x * edge * sign for x, a in zip(ahead, along)] for along, edge, sign in
             ((side, edges[0], 1), (side, edges[1], -1), (up, edges[2], 1), (up, edges[3], -1))]
    return [(n, _dot(n, lens)) for n in [ahead, *sides]]


# ---------------------------------------------------------------------------- in Blender
def pose(arm):
    """(where the skeleton `arm` (evaluated) is, all its bones) in the frame it is at: to be kept, going back to a frame costs more."""
    import numpy as np
    now = np.empty(len(arm.pose.bones) * 16, "f4")
    arm.pose.bones.foreach_get("matrix", now)
    return np.array(arm.matrix_world), now


def posed(arm, numbers, rest):
    """How far bones are moved in a frame, as an array (all at once: one by one it took longer than everything else). arm = evaluated, or its pose()."""
    at, now = arm if isinstance(arm, tuple) else pose(arm)
    return at @ now.reshape(-1, 4, 4).transpose(0, 2, 1)[numbers].astype(float) @ rest


class Edge:
    """The edge of somebody's skirt (or a coat's tail), from the model as it was sewn: all its points and what each hangs on. Worked out from
    the bones, so that the meshes can stay out of it (a frame with them costs ten times as much). hips = that bone's name."""

    def __init__(self, arm, hips, meshes=None):
        import numpy as np
        mid, ways = arm.data.bones[hips].head_local, {}
        self.meshes = [(o, arm.matrix_world.inverted() @ o.matrix_world) for o in meshes or arm.children_recursive if o.type == "MESH"]      # (asked now: hidden ones don't follow)
        for m, (o, to) in enumerate(self.meshes):
            names = {g.index: g.name for g in o.vertex_groups}
            skirt = {i for i, n in names.items() if "Skirt" in n or "TopsUpperLeg" in n}
            for v in o.data.vertices if skirt else ():
                if sum(g.weight for g in v.groups if g.group in skirt) > 0.3:
                    way = round(math.atan2(v.co.x - mid.x, v.co.y - mid.y) / math.tau * WAYS) % WAYS
                    ways.setdefault(way, []).append((v.co.z, to @ v.co, [(names[g.group], g.weight) for g in v.groups if names[g.group] in arm.pose.bones], (m, v.index)))
        points = [(co, on, at) for vs in ways.values() for z, co, on, at in vs if z < min(v[0] for v in vs) + EDGE]         # [] = no skirt
        first = [min(ways[w], key=lambda v: v[0])[1] for w in sorted(ways, reverse=True)]                            # (counted round them seen from above)
        self.ring = [next(k for k, p in enumerate(points) if p[0] is co) for co in first]
        self.bones = sorted({n for _, on, _ in points for n, _ in on})
        self.share, self.co = np.zeros((len(points), len(self.bones))), np.array([(*co, 1.0) for co, _, _ in points])
        for k, (_, on, _) in enumerate(points):
            for n, x in on:
                self.share[k, self.bones.index(n)] = x / sum(y for _, y in on)
        self.rest = np.array([arm.data.bones[n].matrix_local.inverted() for n in self.bones])
        self.numbers = [arm.pose.bones.find(n) for n in self.bones]
        self.stands = max((co.z for co, _, _ in points), default=0.0)           # how high it is when they just stand
        self.source = [at for _, _, at in points]                            # (number of the mesh, of its point)

    def now(self, arm):
        """[(x, y, height, 0)] of every point of the edge in the frame `arm` (evaluated) is at, [] = no skirt: the hem is as high as the highest."""
        import numpy as np
        if not self.bones:
            return []
        moved = posed(arm, self.numbers, self.rest)
        return [(x, y, z, 0.0) for x, y, z, _ in np.einsum("pb,bij,pj->pi", self.share, moved, self.co).tolist()]


class Under:
    """What is under somebody's skirt: shorts, underwear, the thighs from its edge up, whatever it is called. Like Edge it goes by the bones.

        under = Under(arm, hips)              once a model: 0.3 s. under.skirt = False: there is none, nothing to hide
        now = under.now(evaluated arm)        in every frame; several can be kept
        now.seen(lens, inside)                [where something is seen from `lens`], inside = picture(...), None: everything counts
        rise([(lens, inside, [now, ...])])    how much higher the lenses of a shot have to be for nothing to be seen in any frame
    """

    def __init__(self, arm, hips, edge=None, meshes=None):
        import numpy as np
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        edge = edge or Edge(arm, hips, meshes)
        self.skirt, self.edge = bool(edge.bones), edge
        if not self.skirt:
            return
        high, mid = arm.data.bones[hips].head_local.z + 0.03, arm.data.bones[hips].head_local
        rim = [edge.co[k] for k in edge.ring]
        turn = lambda x, y: math.atan2(x - mid.x, y - mid.y)        # noqa: E731
        rims = [(turn(x, y), z) for x, y, z, _ in rim]
        names, on, co, self.faces, goals, cloth, self.source = sorted(b.name for b in arm.data.bones), [], [], [], {}, [], []
        number, short = {n: k for k, n in enumerate(names)}, min(z for _, _, z, _ in rim)
        for m, (o, to) in enumerate(edge.meshes):
            groups = {g.index: g.name for g in o.vertex_groups}
            kind = {i: 2 if "Skirt" in n or "TopsUpperLeg" in n else 1 if "UpperLeg" in n or "Hips" in n else 0 for i, n in groups.items() if n in number}
            if not {1, 2} & set(kind.values()):
                continue
            new, sort, data = {}, [], o.data
            read = lambda of, what, n, kind: (a := np.empty(n, kind), of.foreach_get(what, a))[0]        # noqa: E731
            level = read(data.vertices, "co", len(data.vertices) * 3, "f4").reshape(-1, 3) @ np.array(to)[2, :3] + to[2][3]
            ends = np.full(max(1, len(data.materials)), 9.0)            # how far down each material goes
            np.minimum.at(ends, np.repeat(read(data.polygons, "material_index", len(data.polygons), "i4"), read(data.polygons, "loop_total", len(data.polygons), "i4")),
                          level[read(data.loops, "vertex_index", len(data.loops), "i4")])
            for v, z in zip(data.vertices, level.tolist()):
                if z > high + 0.35:                                     # (her face and her hair: nothing of a skirt)
                    sort.append((0, 0, ()))
                    continue
                w = [(kind[g.group], g.weight, number[groups[g.group]]) for g in v.groups if g.group in kind and g.weight > 0]
                sort.append((sum(x for k, x, _ in w if k == 1), sum(x for k, x, _ in w if k == 2), w))
            for f in o.data.polygons:
                ks = list(f.vertices)
                if not any(sort[k][0] + sort[k][1] > 0.1 for k in ks):
                    continue
                for k in ks:
                    if k not in new:
                        new[k] = len(co)
                        self.source.append((m, k))
                        co.append((*(to @ o.data.vertices[k].co), 1.0))
                        on.append(sorted(((x, n) for _, x, n in sort[k][2]), reverse=True)[:4])
                ks = [new[k] for k in ks]
                self.faces.append(ks)
                if all(sort[k][1] > 0.1 for k in f.vertices):
                    cloth.append(ks)
                if all(sort[k][0] > 0.5 and sort[k][1] < 0.1 for k in f.vertices):
                    x, y, z = (sum(co[k][i] for k in ks) / len(ks) for i in range(3))
                    a = turn(x, y)
                    edge_z = min(rims, key=lambda q: abs((q[0] - a + math.pi) % math.tau - math.pi))[1]
                    if edge_z - 0.015 < z < high:
                        cell = tuple(round(q / GRAIN) for q in (x, y, z))
                        look = o.data.materials[f.material_index] if o.data.materials else None
                        if look and any(k in look.name for k in OUTSIDE):
                            continue
                        if cell not in goals or z < goals[cell][0]:
                            goals[cell] = z, ks, bool(look) and "SKIN" not in look.name and ends[f.material_index] > short + EDGE     # (the lowest one of each is seen first)
        used = sorted({n for ws in on for _, n in ws})
        names, number, self.co = [names[n] for n in used], {n: k for k, n in enumerate(used)}, np.array(co)
        self.numbers, self.goals, self.worn, self.bare = [arm.pose.bones.find(n) for n in names], [], [], []
        skirt = BVHTree.FromPolygons([p[:3] for p in co], cloth)
        for z, ks, worn in goals.values():                            # (a shirt over the skirt isn't under it: cloth is further out from what is)
            at = Vector([sum(co[k][i] for k in ks) / len(ks) for i in range(3)])
            if skirt.ray_cast(at, Vector((at.x - mid.x, at.y - mid.y, 0.0)), 0.4)[0]:
                self.goals.append(ks)
                self.bare.append(z > high - COVERED)
                self.worn.append(worn)                          # shorts: nobody sees them, however the skirt falls. What shows below the edge anyway
                #                                                 (stockings, trousers under a coat) is like a leg
        self.worn, self.bare, self.sizes = np.array(self.worn, bool), np.array(self.bare, bool), np.array([len(ks) for ks in self.goals], int)
        self.goals = np.array([k for ks in self.goals for k in ks], int)         # (the corners of all of them in a row)
        self.bone, self.share = np.zeros((len(co), 4), int), np.zeros((len(co), 4))
        for k, ws in enumerate(on):
            for i, (x, n) in enumerate(ws):
                self.bone[k, i], self.share[k, i] = number[n], x / sum(x for x, _ in ws)
        self.rest = np.array([arm.data.bones[n].matrix_local.inverted() for n in names])

    def now(self, arm):
        edge = self.edge.now(arm)
        return Now(self, posed(arm, self.numbers, self.rest), [edge[k][:3] for k in self.edge.ring])


    def evaluated(self, scene):
        """The same as now(), but from the meshes as the depsgraph `scene` has them: slower, and right whatever else moves them."""
        import numpy as np
        places = []
        for o, _ in self.edge.meshes:
            o = o.evaluated_get(scene)
            co = np.empty(len(o.data.vertices) * 3, "f4")
            o.data.vertices.foreach_get("co", co)
            m = np.array(o.matrix_world)
            places.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
        pick = lambda source: np.array([places[m][k] for m, k in source], float)        # noqa: E731
        return Now(self, None, [pick(self.edge.source)[k].tolist() for k in self.edge.ring], pick(self.source))


class Now:
    """That in one frame. The body is only worked out when a lens could see into the skirt."""

    def __init__(self, under, moved, ring, co=None):
        self.co = co                                            # (where its points are, when somebody knows already)
        self.last = None                                        # the place seen last: most likely the next lens sees it too
        self.under, self.moved, self.hole, self.tree, self.goals = under, moved, opening(ring), None, None

    def _place(self, which):
        """Where points of the body are, all or some."""
        import numpy as np
        u = self.under
        if self.co is not None:
            return self.co[which]
        return sum(u.share[which, i, None] * np.einsum("pij,pj->pi", self.moved[u.bone[which, i]], u.co[which])[:, :3] for i in range(4))

    def _under(self):
        """(how far up, where, is it worn, its number), an array each, of what is further up than the edge on its side, and of everything worn there."""
        import numpy as np
        if not len(self.under.goals):
            return np.zeros(0), np.zeros((0, 3)), np.zeros(0, bool), np.zeros(0, int)
        sizes = self.under.sizes
        at = np.add.reduceat(self._place(self.under.goals), np.cumsum(sizes) - sizes) / sizes[:, None]
        mid, pieces, way, _ = self.hole
        rim, way = np.array([a for _, a, _ in pieces]), np.array(way)
        up, deep = rim @ way, (at - mid) @ way
        flat = (at - mid - deep[:, None] * way)[:, None] - (rim - up[:, None] * way)
        past = np.nonzero((deep > up[(flat * flat).sum(2).argmin(1)] + PAST) | self.under.worn)[0]                 # (`enters` asks the same again, one by one: slower)
        return deep[past], at[past], self.under.worn[past], past

    def seen(self, lens, inside=None, rough=1):
        """rough = n: only every n-th place, and the first one found is enough."""
        if self.goals is None:
            self.goals = self._under()
        import numpy as np
        from mathutils import Vector
        (mid, _, way, _), (deep, at, worn, which) = self.hole, self.goals
        # THE RULE. Worn (shorts, underwear): never, from any lens. Skin that shorts would cover: never, for a look in under the edge. A thigh: only
        # when the lens looks up at it from under the edge. From above or level it is the leg one sees on anybody who sits in a skirt.
        asked = worn | ((at[:, 2] > lens[2]) | self.under.bare[which]) & (deep > _dot([lens[i] - mid[i] for i in range(3)], way)) & below(lens, self.hole)
        for n, far in inside or ():
            asked &= at @ np.array(n) >= far
        first = [self.last] if rough > 1 and self.last is not None and asked[self.last] else []
        asked, out = np.array([*first, *np.nonzero(asked)[0][::rough]], int), []
        if len(asked) and self.tree is None:
            from mathutils.bvhtree import BVHTree
            self.tree = BVHTree.FromPolygons(self._place(slice(None)).tolist(), self.under.faces)
        for k, p, free in zip(asked.tolist(), at[asked].tolist(), worn[asked].tolist()):
            p = Vector(p)
            there = p - lens
            hit = self.tree.ray_cast(lens, there, there.length + 0.01)
            if (hit[0] is None or hit[3] > there.length - 0.004) and (free or enters(lens, p, self.hole)):
                out.append(p)
                self.last = k
                if rough > 1:
                    break
        return out


def in_the_way(scene, now, lens, p):
    """Does anything the picture shows stand between the lens and the point p? Not what a ray hits and no render draws: the back of a one-sided wall (the
    camera looks in through it), a room's other walls (hidden shot by shot, blender_rooms, often only later), whatever is hidden from the render."""
    way, at = (p - lens).normalized(), lens
    for _ in range(40):
        left = (p - at).dot(way) - 0.01
        hit = scene.ray_cast(now, at, way, distance=left) if left > 0 else (False,)
        if not hit[0]:
            return False
        o = hit[4].evaluated_get(now)
        looks, faces = o.data.materials, o.data.polygons
        look = looks[faces[hit[3]].material_index] if len(looks) and 0 <= hit[3] < len(faces) else None
        if not (o.hide_render or o.name.startswith("around_") or look and look.use_backface_culling and hit[2].dot(way) > 0):
            return True
        at = hit[1] + way * 0.001
    return False


def look_under(scene, camera, people=None, made=None, video=(1080, 1920)):
    """What a camera sees under skirts in the frame the scene is at, with everything in the scene that stands in the way. The one answer for
    everybody: the videos (`lift`), cameras and people moved by hand, the skits. Nothing may be seen: [] is the only good answer.
    What counts stands in `Now.seen`: shorts and underwear always, a thigh only for a lens that looks up at it from under the skirt's edge.

        camera   a camera object, or (place, direction, (left, right, bottom, top)): the picture's edges 1 m in front of the lens, e.g. +-18 / lens up
        people   their armatures, or (armature, [meshes]) where the meshes aren't its children; None = every armature with hips and a skirt
        made     a dict that keeps what was found out about the models (0.5 s each): give the same one in every frame
        -> [{"who": armature's name, "what": "shorts" (anything worn) or "thigh", "pixels": of a video of that size, "places": [Vector]}], most first"""
    import bpy
    from mathutils import Vector
    now, made, found = bpy.context.evaluated_depsgraph_get(), {} if made is None else made, []
    if hasattr(camera, "matrix_world"):
        turn = camera.evaluated_get(now).matrix_world
        corners = [(c.x / -c.z, c.y / -c.z) for c in camera.evaluated_get(now).data.view_frame(scene=scene)]
        edges = min(x for x, _ in corners), max(x for x, _ in corners), min(y for _, y in corners), max(y for _, y in corners)
    else:
        place, way, edges = camera
        turn = Vector(way).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        turn.translation = place
    lens, back = turn.translation.copy(), turn.inverted()

    def flat(p):
        """Where a point is in the picture 1 m in front of the lens, None = behind it."""
        q = back @ p
        return (q.x / -q.z, q.y / -q.z) if q.z < -1e-3 else None

    # (a camera that is turned on its side: the picture's own planes)
    side, up, ahead = (turn.to_3x3() @ Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, -1)))
    inside = [(n, n.dot(lens)) for n in (ahead, side - ahead * edges[0], ahead * edges[1] - side, up - ahead * edges[2], ahead * edges[3] - up)]
    scale = video[0] / (edges[1] - edges[0]) * video[1] / (edges[3] - edges[2])
    for one in people if people is not None else [o for o in scene.objects if o.type == "ARMATURE"]:
        arm, meshes = one if isinstance(one, (tuple, list)) else (one, None)
        if arm.name not in made:
            hips = next((b.name for b in arm.data.bones if b.name.endswith("Hips")), None)
            made[arm.name] = Under(arm, hips, None, meshes) if hips else None
        under = made[arm.name]
        if not under or not under.skirt or arm.evaluated_get(now).matrix_world.to_scale().x < 0.01:
            continue
        body = under.evaluated(now)
        seen = {tuple(p) for p in body.seen(lens, inside)}
        sums = {}
        for p, worn, n in zip(map(Vector, body.goals[1].tolist()), body.goals[2].tolist(), body.goals[3].tolist()) if seen else ():
            if tuple(p) not in seen:
                continue
            if in_the_way(scene, now, lens, p):
                continue                                        # (a bench, an arm, somebody else)
            first = int(under.sizes[:n].sum())
            rim = [flat(Vector(q)) for q in body._place(under.goals[first:first + under.sizes[n]])]
            size = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(rim, rim[1:] + rim[:1]))) / 2 if None not in rim else 0.0
            places, pixels = sums.setdefault("shorts" if worn else "thigh", ([], [0.0]))
            places.append(p)
            pixels[0] += size * scale
        found += [{"who": arm.name, "what": what, "pixels": round(pixels[0]), "places": places} for what, (places, pixels) in sums.items()]
    return sorted(found, key=lambda x: -x["pixels"])


def hidden(frames, rough=1):
    """Is nothing seen in any frame = (lens, inside, [Now])? The frame that failed goes to the front: it will the next time too."""
    for k, (lens, inside, nows) in enumerate(frames):
        if any(n.seen(lens, inside, rough) for n in nows):
            frames.insert(0, frames.pop(k))
            return False
    return True


def rise(frames, most=3.0):
    """How many metres higher all the lenses of a shot have to be for nothing to be seen, None = more than `most`."""
    from mathutils import Vector
    for h, *_ in ways_out(most, (0.0,), (1.0,), (False,)):
        up = [(lens + Vector((0, 0, h - (SPARE if h else 0))), inside, nows) for lens, inside, nows in frames]
        if hidden(up, 7) and hidden(up):
            return h
    return None


class Person:
    """Somebody's hem, head and hips, frame by frame."""

    def __init__(self, track):
        self.loc, self.rig = track["loc"], track["rig"]
        self.edge = Edge(self.rig.arm, self.rig.pb["hips"].name) if getattr(self.rig, "pb", None) else None
        self.under = None                                       # (made when a camera could see into the skirt)

    def now(self, scene):
        """(hems, (x, y, top of the head, hips), the highest hem over where they stand, size, feet, room, pose()) in this frame, None = they aren't
        here. Without a skirt: half way between hips and knee, which is where the shortest ones end."""
        rig = self.rig
        root = rig.aim_body.parent.evaluated_get(scene).matrix_world
        size = root.to_scale().x
        if size < 0.01 or root.translation.z < -10:
            return None
        kept, room = None, ROOM                                             # (how far over its edge a lens may still see something worn)
        body, head = rig.aim_body.evaluated_get(scene).matrix_world.translation, getattr(rig, "aim_head", None)
        top = head.evaluated_get(scene).matrix_world.translation.z + 0.25 * size if head else body.z + 0.9 * (body.z - root.translation.z)
        if self.edge:
            arm = rig.arm.evaluated_get(scene)
            hips, *knees = [arm.matrix_world @ arm.pose.bones[rig.pb[k].name].head for k in ("hips", "kneeL", "kneeR")]
            kept = pose(arm)
            hems = self.edge.now(kept)
            leg = max(math.hypot(k.x - hips.x, k.y - hips.y) / (k - hips).length for k in knees)
            room = math.inf if leg > LIFTED else ROOM + 2 * max(0.0, leg - 0.1)        # (a leg that comes up fast carries the shorts out in front of the cloth)
            hems.append((hips.x, hips.y, max(h[2] for h in hems)) if hems else (hips.x, hips.y, (hips.z + max(k.z for k in knees)) / 2, NEAR * max(1.0, size)))
        elif getattr(rig, "torso", None):                       # a drawn body: its skirt is a cone, 0.24 m below the hips and 0.32 m wide there
            m = rig.torso.evaluated_get(scene).matrix_world
            hems = [(*(m.translation - 0.24 * m.col[2].to_3d()), 0.32 * size)]
        else:
            hems = [(body.x, body.y, root.translation.z + LOWER * (body.z - root.translation.z), NEAR * max(1.0, size))]
        return hems, (body.x, body.y, top, body.z), max(max(h[2] for h in hems) - root.translation.z, self.edge.stands * size if self.edge else 0.0), max(1.0, size), root.translation.z, room, kept

    def face(self, scene, kept=None):
        """(the middle of their head, which way their face looks) in this frame. kept = their now()'s pose: then the scene can be at any other."""
        from mathutils import Matrix, Vector
        rig, head = self.rig, getattr(self.rig, "aim_head", None)
        if kept and "head" in rig.pb:
            bone, (at, now) = rig.pb["head"], kept
            k = rig.arm.pose.bones.find(bone.name) * 16
            turn = at @ now[k:k + 16].reshape(4, 4).T.astype(float)
            way = Matrix(turn.tolist()).to_quaternion() @ rig.rest["head"].inverted()
            return Vector(turn[:3, 3]) + way @ Vector((0, 0, 0.08)), way @ Vector((0, -1, 0))
        if head and getattr(rig, "pb", None) and "head" in rig.pb:
            arm = rig.arm.evaluated_get(scene)
            turn = (arm.matrix_world @ arm.pose.bones[rig.pb["head"].name].matrix).to_quaternion() @ rig.rest["head"].inverted()
        else:
            turn = rig.aim_body.parent.evaluated_get(scene).matrix_world.to_quaternion()
        return (head or rig.aim_body).evaluated_get(scene).matrix_world.translation.copy(), turn @ Vector((0, -1, 0))


def lift(B):
    """Every camera of the scene, once all their ways are known. One that is high enough is left exactly where it is."""
    import blender_cast
    from mathutils import Vector
    people = [Person(t) for t in (*B.TRACKS.values(), *B.CAST_TRACKS.values(), *blender_cast.SILENT.values())]
    made = {}                                                   # (what look_under found out about them)
    was, hidden = B.scene.frame_current, [o for o in B.scene.objects if o.type == "MESH" and not o.hide_viewport]
    for o in hidden:                                            # (not worked out in the frames looked at)
        o.hide_viewport = True
    try:
        for cam, f0, f1 in B.SHOT_CAMS:
            _lift(B, Vector, people, cam, range(f0, f1 + 1), hidden, made)
    finally:
        for o in hidden:
            o.hide_viewport = False
        B.scene.frame_set(was)


def step(B):
    """Every how many frames a look is enough at first: ten times a second."""
    return max(1, round(getattr(B, "FPS", 30) / 10))


def _lift(B, Vector, people, cam, frames, hidden, made):
    aim = next(c.target for c in cam.constraints if c.target)
    several = aim.name.startswith(FREE_AIMS)
    path, seen = [B.CAM_POS[fr].copy() for fr in frames], {}

    def look(k):
        """({number of the person: their now()}, what the camera looks at) in the shot's frame k"""
        if k not in seen:
            B.scene.frame_set(frames[k])
            scene = B.bpy.context.evaluated_depsgraph_get()
            here = {i: n for i, p in enumerate(people) for n in [p.now(scene)] if n}
            seen[k] = here, aim.evaluated_get(scene).matrix_world.translation.copy()
        return seen[k]

    def picture(k, p):
        """Who of them is in the picture from p. (One that films several is for everybody in its width: it looks up at them if it has to.)"""
        here, at = look(k)
        return [n for n in here.values() if pictured(n[1], n[4], p, at, cam.data.lens, n[3], several)]

    def free(p, at):
        return B._wall_k([(Vector(), Vector((at.x, at.y, 0.0)), None)], p - Vector((at.x, at.y, 0.0)))
    def peeks():
        """Could it see into anybody's skirt from where it is? Ten looks a second say so while they stand upright; once somebody leans, every frame."""
        def asked(ks, spare):
            leans = False
            for k in ks:
                for i, n in look(k)[0].items():
                    if people[i].edge and people[i].edge.bones and pictured(n[1], n[4], path[k], look(k)[1], cam.data.lens, n[3], several):
                        hole = opening([n[0][j] for j in people[i].edge.ring])
                        if below(path[k], hole, n[5] if spare or n[5] > LEGGED else 0.0):
                            return True
                        leans = leans or hole[2][2] < UPRIGHT
            return None if leans else False
        said = asked([*range(0, len(path), step(B)), len(path) - 1], ROOM)
        return asked(range(len(path)), 0.0) if said is None else said
    # three looks first: most cameras are far too high for everybody, and every frame costs time. Then only the frames in which one could be too low
    some = [look(k)[0] for k in {0, len(path) // 2, len(path) - 1}]
    above = [max((here[i][2] for here in some if i in here), default=UNSEEN) + ROOM for i in range(len(people))]
    close = [k for k, (fr, p) in enumerate(zip(frames, path)) if any(
        at.z > -10 and p.z < least(p, (at.x, at.y, at.z + up)) for q, up in zip(people, above) for at in [q.loc[fr]])]
    steep = not all(p.z >= least(p, h) for k in close for p in [path[k]] for n in picture(k, p) for h in n[0])
    if not steep and not peeks():
        return
    aims, new, hems = [look(k)[1] for k in range(len(path))], [p.copy() for p in path], []

    def up():
        hems[:] = [[h for n in picture(k, p) for h in n[0]] for k, p in enumerate(new)]
        for p, low in zip(new, floor(new, hems, [at.z for at in aims], step(B) + 1)):
            p.z = max(p.z, low)

    def nearer(share):
        for p, at in zip(new, aims):
            p.xy = at.xy + (p.xy - at.xy) * share
    faces = lambda ps: [sum(bool(face(h[i][1], p, at, cam.data.lens)) for p, at, (h, _) in zip(ps, aims, map(look, range(len(ps)))) if i in h) for i in range(len(people))]        # noqa: E731
    if steep:
        for _ in range(4):
            up()
            # higher up there may be a wall where there was none: in front of it then, and higher again
            share = min((free(q, at) for p, q, at in zip(path, new, aims) if p != q and free(p, at) > 0.999), default=1.0) if B.MAP_BVH else 1.0
            if share > 0.999:
                break
            nearer(share)
        up()                                                        # (a wall never keeps it down)
        lost = [] if several else [i for i, (a, b) in enumerate(zip(faces(path), faces(new))) if a > len(path) / 2 > b]
        if lost:                                                    # it filmed somebody in the air too, and looks down past them now: a shot of both
            there = [h[i][1] for k in range(len(path)) for h in [look(k)[0]] for i in lost if i in h]
            mid = [(sum(q[i] for q in there) / len(there) + sum(at[i] for at in aims) / len(aims)) / 2 for i in (0, 1)]
            aim, several = B.empty(f"both_{cam.name}", None, (*mid, sum(at.z for at in aims) / len(aims))), True
            for c in cam.constraints:
                c.target = aim
            aims[:] = [aim.location.copy() for _ in aims]
            for k in seen:
                seen[k] = seen[k][0], aim.location.copy()
            up()
        if several and any(p.z > at.z + 1e-6 and p.z > q.z for p, q, at in zip(new, path, aims)):
            # somebody floats over the others: it looks between them now, from further back when they don't fit
            for _ in range(6):
                z, tall = between(new, [[n[1] for n in picture(k, p)] for k, p in enumerate(new)], aims)
                if tall < FULL * 2 * math.atan(18 / cam.data.lens) or B.MAP_BVH and min(free(at + (p - at) * 1.1, at) for p, at in zip(new, aims)) < 0.999:
                    break
                nearer(1.1)
                up()
            aim.delta_location.z += z - sum(at.z for at in aims) / len(aims)
            for at in aims:
                at.z = z
        print(f"[cam] {cam.name}: {max(q.z - p.z for p, q in zip(path, new)) * 100:.0f} cm higher, or it would look up a skirt")
    hems[:] = hems or [[h for n in picture(k, p) for h in n[0]] for k, p in enumerate(new)]

    def solid(ask):
        """ask(), with everything in the scene there to stand in the way."""
        for o in hidden:
            o.hide_viewport = False
        try:
            return ask()
        finally:
            for o in hidden:
                o.hide_viewport = True

    def faced(p, k):
        """Of everybody whose head is in the picture from p in the shot's frame k: {number: (how much of it, how far it is turned away from p, how far off)}."""
        here, at = look(k)
        if k not in heads:
            if not all(n[6] and "head" in people[i].rig.pb for i, n in here.items()):
                B.scene.frame_set(frames[k])
            scene = B.bpy.context.evaluated_depsgraph_get()
            heads[k] = {i: people[i].face(scene, n[6]) for i, n in here.items()}
        return {i: (whole, heads[k][i][1].angle(p - heads[k][i][0]), (p - heads[k][i][0]).length) for i, n in here.items() for whole in [face(n[1], p, at, cam.data.lens)] if whole}

    def clear(p, k):
        """{number: how many of six points from their head to their hips nothing but themselves stands in front of}, within `solid`, after `faced`."""
        B.scene.frame_set(frames[k])
        scene, out = B.bpy.context.evaluated_depsgraph_get(), {}
        for i, (mid, _) in heads[k].items():
            x, y, _, hips = look(k)[0][i][1]
            aside = Vector((p.y - y, x - p.x, 0.0))
            aside *= 0.1 / (math.hypot(*aside[:2]) or 1.0)
            out[i] = 0
            for q in (mid, mid + aside, mid - aside, *(Vector((x, y, hips + (mid.z - hips) * u)) for u in (0.66, 0.33, 0.0))):
                hit = B.scene.ray_cast(scene, p, q - p)
                own = hit[4]                                      # (their own hair, hands and legs don't count)
                while own and own != people[i].rig.aim_body.parent:       # (the root: a drawn body has no skeleton)
                    own = own.parent
                out[i] += not hit[0] or bool(own) or (hit[1] - p).length > (q - p).length - 0.3
        return out
    heads = {}

    def really(ks, ps):
        """Is anything seen from ps in one of the shot's frames ks, with everything in the scene in the way?"""
        f, shift, rolled = cam.data.lens, cam.data.shift_y * 36 / cam.data.lens, 0.3 * 18 / cam.data.lens if cam.constraints[0].type == "DAMPED_TRACK" else 0.0
        picture = -10.125 / f - rolled, 10.125 / f + rolled, shift - 18 / f - rolled, shift + 18 / f + rolled
        for k in ks:
            B.scene.frame_set(frames[k])
            if look_under(B.scene, (ps[k], aims[k] - ps[k], picture), [p.rig.arm for p in people if p.edge and p.edge.bones], made):
                return True
        return False
    _hide(B, people, cam, aims, new, hems, faces, look, free, frames, lambda *a: solid(lambda: really(*a)), faced, lambda ps, ks: solid(lambda: [clear(ps[k], k) for k in ks]), made)
    if new == path:
        return
    worst = over(new, hems)
    if worst > TILT_DEG + 0.01:
        print(f"[cam] {cam.name}: STILL looks {worst:.1f} degrees up at a hem")
    keyed = cam.animation_data or any(p != new[0] for p in new)       # (a camera that follows somebody who stands still has keys too)
    for fr, p in zip(frames, new):
        B.CAM_POS[fr] = cam.location = p
        if keyed:
            cam.keyframe_insert("location", frame=fr)


def _hide(B, people, cam, aims, new, hems, faces, look, free, frames, really, faced, clear, made):
    """Moves the camera's way `new` until nothing under a skirt is seen: a little higher, a few degrees aside, nearer, whatever changes least - and
    only to where everybody is seen as well as before. When there is no such place the log says so."""
    rings = {i: p.edge.ring for i, p in enumerate(people) if p.edge and p.edge.bones}
    if not any(below(p, opening([n[0][j] for j in rings[i]]), n[5]) for k, p in enumerate(new) for i, n in look(k)[0].items() if i in rings):
        return
    from mathutils import Vector
    f, shift, rolled = cam.data.lens, cam.data.shift_y * 36 / cam.data.lens, 0.3 * 18 / cam.data.lens if cam.constraints[0].type == "DAMPED_TRACK" else 0.0
    holes, nows = {}, {}

    def nows_at(k):
        """Everybody's Now in the shot's frame k."""
        if k not in nows:
            nows[k] = []
            for i in rings:
                if i in look(k)[0]:
                    arm = people[i].rig.arm
                    people[i].under = made[arm.name] = people[i].under or Under(arm, people[i].rig.pb["hips"].name, people[i].edge)
                    nows[k].append(people[i].under.now(look(k)[0][i][6]))
        return nows[k]

    def opened(k):
        if k not in holes:
            holes[k] = [(opening([n[0][j] for j in rings[i]]), n[5]) for i, n in look(k)[0].items() if i in rings]
        return holes[k]

    def into(k, p):
        """Could it see into anybody's skirt from p in frame k?"""
        return any(below(p, h, room) for h, room in opened(k))

    wide, tall = (10.125 / f + 0.01) + rolled, 18 / f + 0.01 + rolled

    def inside(p, at):
        return picture(p, at - p, (-wide, wide, shift - tall, shift + tall))

    def shows(ps, ks, looks=(7, 1)):
        """Is something seen from the way ps in one of the frames ks? That one is asked first the next time: it will most likely fail again."""
        for rough in looks:
            for n, k in enumerate(ks):
                if into(k, ps[k]) and any(x.seen(ps[k], inside(ps[k], aims[k]), rough) for x in nows_at(k)):
                    ks.insert(0, ks.pop(n))
                    return True
        return False
    some, every = sorted({*range(0, len(new), step(B)), len(new) - 1}), list(range(len(new)))
    calm = not any(into(k, new[k]) and (h[2][2] < UPRIGHT or room > LEGGED) for k in every for h, room in opened(k))
    # (nobody leans or jumps, and ten looks a second show nothing, not even from a little lower: then there is nothing in between either)
    if calm and not shows([Vector((p.x, p.y, p.z - SPARE)) for p in new], some):
        return
    if not shows(new, some) and not shows(new, every):
        return
    if not really([k for k in sorted(every) if into(k, new[k]) and any(x.seen(new[k], inside(new[k], aims[k])) for x in nows_at(k))], new):
        return                                                  # (a bench, an arm or somebody else is in front of it)
    had = faces(new)
    steepest = max(math.atan2(p.z - at.z, math.hypot(p.x - at.x, p.y - at.y)) for p, at in zip(new, aims))
    moving = max(math.hypot((p.x - at.x) - (new[0].x - aims[0].x), (p.y - at.y) - (new[0].y - aims[0].y)) for p, at in zip(new, aims)) > 0.1
    def moved(h, turn, far, still):
        ps = []
        for p, at in zip([new[len(new) // 2]] * len(new) if still else new, [aims[len(aims) // 2]] * len(aims) if still else aims):
            x, y = (p.x - at.x) * far, (p.y - at.y) * far
            q = p.copy()
            q.x, q.y, q.z = at.x + x * math.cos(turn) - y * math.sin(turn), at.y + x * math.sin(turn) + y * math.cos(turn), p.z + h
            ps.append(q)
        return ps

    def stands(ps):
        """May it stand there: not too steep, in no wall, no prop in front, and everybody who was in the picture still is, as whole and as far turned to it?"""
        return max(math.atan2(p.z - at.z, math.hypot(p.x - at.x, p.y - at.y)) for p, at in zip(ps, aims)) <= max(DOWN, steepest) \
            and not any(a > len(ps) / 2 > b for a, b in zip(had, faces(ps))) \
            and not (B.MAP_BVH and any(free(q, at) < 0.999 <= free(p, at) for p, q, at in zip(new, ps, aims))) \
            and not (ps[0].xy != new[0].xy and any(B._view_blocked(ps[k], aims[k], frames[k]) for k in three)) and turned(ps)

    three, was = sorted({0, len(new) // 2, len(new) - 1}), {}
    most = sorted({*range(0, len(new), 2), *three})
    far_off = {i: math.hypot(n[1][0] - aims[three[len(three) // 2]].x, n[1][1] - aims[three[len(three) // 2]].y) for i, n in look(three[len(three) // 2])[0].items()}
    films = {i for i, d in far_off.items() if d < 0.5} or set(far_off)      # (a point between several: all of them)

    face_to = [FACING]

    def turned(ps):
        """Is everybody's head who had it in the picture there still, as whole - and of those it films as big (SMALLER), their face turned to the lens?"""
        was["faced"] = was.get("faced") or [faced(new[k], k) for k in most]
        return all(i in b and b[i][0] >= a[i][0] and (i not in films or (a[i][1] > AWAY or b[i][2] * SMALLER <= a[i][2] and b[i][1] <= max(face_to[0], a[i][1] + 0.26)))
                   for a, b in zip(was["faced"], (faced(ps[k], k) for k in most)) for i in a)

    about = next((Vector((*q[:2], q[2] + 0.2)) for q in [getattr(sys.modules.get("blender_cast"), "FOCUS", {}).get(B.SHOT_CAMS.index(next(s for s in B.SHOT_CAMS if s[0] == cam)))] if q is not None), None)

    def shown(p, at):
        """Is the thing this shot is about in the picture?"""
        aside, up, deep = spot(about, about[2], p, at)
        return deep > 0 and aside < deep * 10.125 / f and abs(up) < deep * 18 / f

    def worse(ps):
        """Does it look further up at a hem from ps, or does anything stand in front of them that didn't? (Asked last: slow.)"""
        was["over"] = was.get("over") or max(TILT_DEG, over(new, hems))
        if over(ps, hems) > was["over"] + 0.01 or about and any(shown(new[k], aims[k]) and not shown(ps[k], aims[k]) for k in three):
            return True
        was["clear"] = was.get("clear") or clear(new, three)
        return any(b[i] < a[i] for a, b, c in zip(was["clear"], clear(ps, three), [faced(new[k], k) for k in three]) for i in c)
    stay, low = (False, True) if moving else (False,), min(p.z for p in new) - 0.5
    first = ways_out(3.0, still=stay, lower=low)
    further = ways_out(3.0, FURTHER, (1.0, 0.7, 1.35, 1.8), stay, low)
    for face_to[0], (h, turn, far, still) in [*((FACING, x) for x in first), *((a, x) for a in (math.radians(60), AWAY) for x in further)]:
        ps = moved(h, turn, far, still)
        lower = [Vector((p.x, p.y, p.z - SPARE)) for p in ps]
        if shows(lower, [some[0], every[0]]) or not stands(ps) or shows(lower, some, (7,)) or shows(lower, every, (1,)) or shows(ps, every, (1,)) or worse(ps):
            continue
        print(f"[cam] {cam.name}: {h * 100:.0f} cm higher, turned {math.degrees(turn):.0f} degrees, {far:.2f} x as far{', standing still' if still else ''}, or something under a skirt would be seen")
        new[:] = ps
        return
    # nowhere is nothing seen: where there is least of it
    seen = lambda ps: sum(len(x.seen(ps[k], inside(ps[k], aims[k]))) for k in every if into(k, ps[k]) for x in nows_at(k))        # noqa: E731
    now, best = seen(new), None
    for h, turn, far, still in ways_out(2.0, FURTHER, (1.0, 0.7), (moving,), 1.2):
        if h in ROUGH and stands(ps := moved(h, turn, far, still)) and (n := seen(ps)) < (best[0] if best else now) and not worse(ps):
            best = n, ps
    bad = best[1] if best else new                              # (this sum knows nobody but themselves: is anything in front of it?)
    still = (best or [now])[0] and really([k for k in every if into(k, bad[k]) and any(x.seen(bad[k], inside(bad[k], aims[k])) for x in nows_at(k))], bad)
    print(f"[cam] {cam.name}: {'STILL shows' if still else 'moved, else it would show'} something under a skirt: {best[0] if best else now} places instead of {now}")
    if best:
        new[:] = best[1]


if __name__ == "__main__":        # blender -b --factory-startup --python-exit-code 1 --python pipeline/blender_hems.py
    # A pretend figure (skirt, shorts, two legs) does what the limit of 8 degrees let through: she jumps and leans back, lifts a leg, crouches, floats.
    # Blender's own rays say what each camera sees of the shorts, before and after.
    import types

    import bpy
    from mathutils import Vector
    sys.modules["blender_cast"] = types.SimpleNamespace(SILENT={})
    scene, at = bpy.context.scene, {"J_Bip_C_Hips": (0, 0, 1.0), "J_Bip_L_UpperLeg": (0.08, 0, 0.95), "J_Bip_R_UpperLeg": (-0.08, 0, 0.95),
                                    "J_Bip_L_LowerLeg": (0.08, 0, 0.5), "J_Bip_R_LowerLeg": (-0.08, 0, 0.5), "J_Sec_Skirt": (0, 0, 0.98)}

    def thing(name, data=None, parent=None, where=(0, 0, 0)):
        o = bpy.data.objects.new(name, data)
        scene.collection.objects.link(o)
        o.parent, o.location = parent, where
        return o
    for o in list(scene.objects):
        bpy.data.objects.remove(o)
    root = thing("root")
    arm = thing("arm", bpy.data.armatures.new("arm"), root)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, head in at.items():
        b = arm.data.edit_bones.new(n)
        b.head, b.tail = head, (head[0], head[1], head[2] - 0.1)
        if n != "J_Bip_C_Hips":
            b.parent = arm.data.edit_bones[n.replace("Lower", "Upper") if "Lower" in n else "J_Bip_C_Hips"]
    bpy.ops.object.mode_set(mode="OBJECT")

    def tube(name, bone, x, rings):
        """rings = [(height, width)]; all of it hangs on one bone."""
        n, me = 24, bpy.data.meshes.new(name)
        me.from_pydata([(x + w * math.cos(k * math.tau / n), w * math.sin(k * math.tau / n), z) for z, w in rings for k in range(n)], [],
                       [(r * n + k, r * n + (k + 1) % n, r * n + n + (k + 1) % n, r * n + n + k) for r in range(len(rings) - 1) for k in range(n)])
        o = thing(name, me, arm)
        o.vertex_groups.new(name=bone).add(list(range(len(me.vertices))), 1.0, "REPLACE")
        o.modifiers.new("arm", "ARMATURE").object = arm
        return o
    tube("skirt", "J_Sec_Skirt", 0, [(0.8, 0.22), (0.9, 0.18), (1.0, 0.14)])
    tube("shirt", "J_Bip_C_Hips", 0, [(0.97, 0.15), (1.3, 0.15), (1.3, 0.001)])
    shorts = tube("shorts", "J_Bip_C_Hips", 0, [(0.84, 0.13), (0.88, 0.13), (0.92, 0.13), (0.99, 0.13)])
    for s, x in (("L", 0.08), ("R", -0.08)):
        tube("leg" + s, f"J_Bip_{s}_UpperLeg", x, [(0.1, 0.05), (0.5, 0.05), (0.7, 0.06), (0.85, 0.07), (0.95, 0.07)])
    N, MOVES = 12, {"jump": (0.4, 0.6, 0), "kick": (0, 0.25, 1.2), "crouch": (-0.3, 0.9, 0.9), "float": (1.5, 0.3, 0.3)}      # up, leaning back, a leg lifted
    CAMS, shots, loc, pos = [(0.55, 2.1, 22), (1.1, 1.6, 35), (1.6, 2.1, 22)], [], {}, {}
    for move in MOVES:
        for cam in CAMS:
            shots.append((move, cam, len(shots) * N + 1))
    arm.rotation_mode = "XYZ"
    leg = arm.pose.bones["J_Bip_L_UpperLeg"]
    leg.rotation_mode = "XYZ"
    for (rise, lean, lift_), f0 in ((MOVES[m], f) for m, _, f in shots):
        for k in range(N):
            u = math.sin(math.pi * k / (N - 1))
            root.location.z = rise * u if rise > 0 else 0.0
            arm.rotation_euler.x, arm.location.z, leg.rotation_euler.x = -lean * u, min(0.0, rise * u), lift_ * u
            loc[f0 + k] = root.location.copy()
            for o, path in ((root, "location"), (arm, "rotation_euler"), (arm, "location"), (leg, "rotation_euler")):
                o.keyframe_insert(path, frame=f0 + k)
    who = types.SimpleNamespace(arm=arm, pb={k: arm.pose.bones[n] for k, n in (("hips", "J_Bip_C_Hips"), ("kneeL", "J_Bip_L_LowerLeg"), ("kneeR", "J_Bip_R_LowerLeg"))},
                                aim_body=thing("body", None, root, (0, 0, 1)), aim_head=thing("head", None, root, (0, 0, 1.45)))
    cams = []
    for move, (z, far, lens), f0 in shots:
        cam = thing(move, bpy.data.cameras.new(move), None, (0.25 * far, -far, z))
        cam.data.lens = lens
        con = cam.constraints.new("TRACK_TO")
        con.target = who.aim_head
        cams.append((cam, f0, f0 + N - 1))
        pos.update({f: cam.location.copy() for f in range(f0, f0 + N)})

    def shows():
        """{camera: how many places of the shorts it sees in all its frames}"""
        out = {}
        for k, (cam, f0, f1) in enumerate(cams):
            out[k] = 0
            for f in range(f0, f1 + 1):
                scene.frame_set(f)
                now = bpy.context.evaluated_depsgraph_get()
                lens, body = cam.matrix_world.translation, shorts.evaluated_get(now)
                for p in body.data.polygons:
                    there = body.matrix_world @ p.center
                    q, edge = cam.matrix_world.inverted() @ there, 18 / cam.data.lens
                    if abs(q.y) > -q.z * edge or abs(q.x) > -q.z * edge * 9 / 16:
                        continue
                    hit = scene.ray_cast(now, lens, there - lens)
                    out[k] += hit[4] is not None and hit[4].name == "shorts" and (hit[1] - there).length < 0.005
        return out
    bpy.context.view_layer.update()
    shorts.data.materials.append(bpy.data.materials.new("cloth"))

    def told():
        """{camera: pixels of the shorts in its worst frame}, from look_under"""
        out = {}
        for k, (cam, f0, f1) in enumerate(cams):
            out[k] = 0
            for f in range(f0, f1 + 1):
                scene.frame_set(f)
                out[k] = max([out[k], *(x["pixels"] for x in look_under(scene, cam, [arm], made) if x["what"] == "shorts")])
        return out
    made, (scene.render.resolution_x, scene.render.resolution_y) = {}, (1080, 1920)
    before, pixels = shows(), told()
    print("pixels of the shorts, from look_under:", list(pixels.values()))
    assert all(bool(pixels[k]) == bool(n) for k, n in before.items()), (pixels, before)
    shorts.data.materials[0].name, made = "N00_Bottoms_01_CLOTH", {}
    assert not any(told().values()), "a swimsuit counts"
    shorts.data.materials[0].name, made = "cloth", {}
    lift(types.SimpleNamespace(bpy=bpy, scene=scene, TRACKS={"her": {"rig": who, "loc": loc}}, CAST_TRACKS={}, SHOT_CAMS=cams, CAM_POS=pos, MAP_BVH=None,
                               empty=lambda name, parent, where: thing(name, None, parent, where), _view_blocked=lambda *a: False))
    after = shows()
    print("places of the shorts seen, before and after:", {f"{m} {c[0]}": (before[k], after[k]) for k, (m, c, _) in enumerate(shots)})
    assert all(any(before[k] for k, s in enumerate(shots) if s[0] == m) for m in MOVES), "the figure shows nothing in some move: nothing was tried"
    assert not any(after.values()) and not any(told().values()), after
    print("hems ok")
