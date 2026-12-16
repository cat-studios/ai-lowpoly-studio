"""Pictures on cue inside Blender: where a floating one hangs beside her. bpy is only imported inside the functions that
need it, so the tests can import this."""

FRAME = 9 / 16               # the video's width : height
EDGE, GAP = 0.04, 0.02       # shares of the width: the strip kept free at the frame's edge, and round a face


def float_box(faces, aspect, smallest, side=None):
    """(left, top, right, bottom) in shares of the frame for something `aspect` wide : high: beside or above the heads, in the
    top half, as big as fits (at least `smallest` wide), on the side with more room unless `side` ("left" / "right" of them)
    says; None = no room. faces: blender_faces' {who: [[frame, left, ear top, forehead top, right, chin], ...]}: pass only
    the frames it is shown in, each one's whole path is kept free."""
    heads = [(min(f[1] for f in pts) - GAP, min(f[2] for f in pts) - GAP * FRAME,
              max(f[4] for f in pts) + GAP, max(f[5] for f in pts) + GAP * FRAME) for pts in faces.values() if pts]
    left, right = min((h[0] for h in heads), default=0.5), max((h[2] for h in heads), default=0.5)
    middle, level = (left + right) / 2, sum((h[1] + h[3]) / 2 for h in heads) / len(heads) if heads else 0.3
    for at in [side] if side else ["left", "right"] if left > 1 - right + 0.02 else ["right", "left"]:      # (even = right)
        for k in range(round(80 * smallest), -1, -1):                 # from 1.8 times the smallest down, a hundredth at a time
            w = smallest + k / 100
            h = w / aspect * FRAME
            x0, x1, y0, y1 = EDGE, 1 - EDGE - w, EDGE, 0.5 - h
            if x1 < x0 or y1 < y0:
                continue
            if at == "left":
                want, x1 = (EDGE + left - w) / 2, min(x1, max(x0, middle - w / 2))
            else:
                want, x0 = (right + 1 - EDGE - w) / 2, max(x0, min(x1, middle - w / 2))
            xs = {min(max(x, x0), x1) for x in (want, x0, x1, *(v for a, _, b, _ in heads for v in (a - w, b)))}
            ys = {min(max(y, y0), y1) for y in (level - h / 2, y0, y1, *(v for _, a, _, b in heads for v in (a - h, b)))}
            free = [(x, y) for x in xs for y in ys
                    if not any(x < r - 1e-9 and x + w > l + 1e-9 and y < b - 1e-9 and y + h > t + 1e-9 for l, t, r, b in heads)]
            if free:
                x, y = min(free, key=lambda p: (abs(p[0] - want) + abs(p[1] + h / 2 - level), p))
                return x, y, x + w, y + h
    return None
