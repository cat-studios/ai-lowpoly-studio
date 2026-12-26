"""
Gameplay: where a game shows other players' names, and the blur over them.

    boxes   the places for a game: the user's own (recordings/boxes.json), else the ready ones, else the usual corners
    save    the places the user marked for a game
    chain   the ffmpeg filters that turn those places into big blocks, on the full picture (before any crop)

A box is {"x", "y", "w", "h"}, shares (0-1) of the picture. Fixed places only: name tags over heads, scoreboards, menus and
end screens aren't covered.
"""
import copy
import math
import re
from pathlib import Path

import settings


# no alpha: where a picture is see-through the blocks would be too, and the name under them stays
SOLID = "yuv420p|yuv422p|yuv444p|yuv420p10le|yuv422p10le|yuv444p10le"


def _box(x, y, w, h):
    return {"x": x, "y": y, "w": w, "h": h}


TOP_RIGHT, TOP_LEFT, BOTTOM_LEFT = _box(.70, .02, .29, .28), _box(.01, .02, .29, .28), _box(.01, .58, .34, .34)
USUAL = [TOP_RIGHT, TOP_LEFT, BOTTOM_LEFT]
MOST = 12                   # places a user can mark for one game
# only Call of Duty was checked against real frames (one title, 1920x1080, 2026-12-26), the others are guesses
READY = {
    "minecraft": [BOTTOM_LEFT, _box(.30, .02, .40, .45)],       # chat, player list
    "roblox": [TOP_LEFT, TOP_RIGHT],
    "fortnite": [TOP_RIGHT, BOTTOM_LEFT],
    "valorant": [TOP_RIGHT, BOTTOM_LEFT],
    "counter strike 2": [TOP_RIGHT, BOTTOM_LEFT],
    "call of duty": [
        _box(.01, .49, .30, .24),       # kill feed, quick messages
        _box(.37, .81, .23, .07),       # the killer's card, also in the best play
        _box(.77, .12, .22, .06),       # announcements, whispers
        _box(.68, .265, .12, .115),     # after a death: who hit you
        _box(.68, .59, .12, .17),       # and whom you hit
        _box(.855, .405, .135, .045),   # who is talking
    ],
}


def key(game):
    """A game's name without case and signs."""
    return re.sub(r"[\W_]+", " ", str(game or "").lower()).strip()


def usable(box):
    """True = numbers, and at least partly inside the picture."""
    if not isinstance(box, dict):
        return False
    x, y, w, h = (box.get(k) for k in "xywh")
    return (all(type(v) in (int, float) for v in (x, y, w, h))
            and 0 <= x < 1 and 0 <= y < 1 and 0 < w < 99 and 0 < h < 99)


def known(game):
    """(the studio's own boxes for this game, "ready" / "usual")"""
    name = key(game)
    ready = next((b for k, b in READY.items() if f" {k} " in f" {name} "), None)
    return copy.deepcopy(ready or USUAL), "ready" if ready else "usual"


def save(game, boxes, root):
    """The user's own places for this game, instead of the ones it had, also under another spelling. ValueError = nothing saved."""
    name = key(game)
    if not name:
        raise ValueError("type the game's name first")
    if not isinstance(boxes, list) or len(boxes) > MOST:
        raise ValueError(f"at most {MOST} places")
    if not all(usable(b) and b["w"] <= 1 and b["h"] <= 1 for b in boxes):
        raise ValueError("a place has to be inside the picture")
    mine = [_box(b["x"], b["y"], min(b["w"], 1 - b["x"]), min(b["h"], 1 - b["y"])) for b in boxes]
    path = Path(root) / "recordings" / "boxes.json"
    with settings.locked(path):
        saved = settings.read_json(path, {}, must=True)     # (damaged = refused: the other games' places would be lost)
        settings.write_json(path, {**{k: v for k, v in saved.items() if key(k) != name}, name: mine})


def boxes(game, root):
    """(the boxes for this game, "yours" / "ready" / "usual"). Yours may be empty = nothing to blur. With "usual" the
    video needs a look: nobody knows this game's places, or some of yours can't be used."""
    name = key(game)
    own, where = known(game)
    saved = settings.read_json(Path(root) / "recordings" / "boxes.json", {})
    for k, mine in saved.items():
        if name and key(k) == name:
            good = [b for b in mine if usable(b)] if isinstance(mine, list) else []
            if isinstance(mine, list) and len(good) == len(mine):
                return good, "yours"
            print(f"!! some of the places marked for {game} can't be used, the {where} ones are blurred too")
            return good + own, "usual"
    return own, where


def block(h):
    """Pixels a block is wide and high. At 24 of 1080 a name in big letters could still be read, at 1/22 none was."""
    return max(2, 2 * round(h / 44))


def chain(label_in, label_out, boxes, w, h):
    """The filters from [label_in] to [label_out] that blur these boxes; w and h = the picture as seen."""
    if not all(usable(b) for b in boxes):
        raise ValueError("a place to blur can't be used")       # never a video without its blur
    # a recording can change its size on the way: brought to this one, or the boxes would sit in the wrong place
    start = f"[{label_in}]scale={w}:{h}"
    if not boxes:
        return f"{start}[{label_out}]"
    out = [f"{start},format={SOLID},split={len(boxes) + 1}[{label_out}_0]" + "".join(f"[{label_out}_c{k}]" for k in range(len(boxes)))]
    size = block(h)
    for k, b in enumerate(boxes):
        # even corners and outwards: colour is stored for 2x2 pixels
        x, y = int(b["x"] * w) // 2 * 2, int(b["y"] * h) // 2 * 2
        right, bottom = (min(full, max(low + 2, 2 * math.ceil(min(1, at + long) * full / 2)))
                         for low, at, long, full in ((x, b["x"], b["w"], w), (y, b["y"], b["h"], h)))
        end = label_out if k == len(boxes) - 1 else f"{label_out}_{k + 1}"
        out.append(f"[{label_out}_c{k}]crop={right - x}:{bottom - y}:{x}:{y}:exact=1,pixelize={size}:{size}[{label_out}_p{k}];"
                   f"[{label_out}_{k}][{label_out}_p{k}]overlay={x}:{y}:format=auto[{end}]")
    return ";".join(out)
