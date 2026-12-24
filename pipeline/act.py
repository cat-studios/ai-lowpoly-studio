"""Props that act (part 7 of "one method"): what a reacting prop (stock_act.py) does on its words. The states her shots
name (shot "act" = {"state", "word"}) become an explainer's moves (blender_cast.explain_moves), each only on its word in
its own shot. No AI, no Blender.

States: balance_scale "level" | "left" | "right" (the pan that is down, as the camera sees it); needle_gauge and
thermometer a share "0" to "1"; number_row "1" to "5"; act_globe "spin" (once round).
"""
import stock_act
import stock_props

ACT_H = 1.1                    # metres: how tall one is shown at most (she is about 1.66 m)
TILT = {"level": 0, "left": -16, "right": 16}
NAME_MAX = 6                   # letters: a longer name, or one on two lines, can't be read on a plate at 216x384


def moves_of(prop, states):
    """[(shot, state, word)] -> the moves that take the prop from one state to the next."""
    out, at, done = [], 0, set()

    def add(k, word, part, do, **how):
        pivot = stock_act.PIVOTS.get(prop, {}).get(part)
        out.append({"part": part, "do": do, "word": word, "shot": k, "strict": True, **how,
                    **({"pivot": pivot} if pivot else {})})
    for k, state, word in states:
        if prop in ("balance_scale", "needle_gauge"):
            part, to = ("beam", TILT[state]) if prop == "balance_scale" else ("needle", 160 * _share(state))
            if abs(to - at) > 0.05:
                add(k, word, part, "turn", axis="y", amount=round(to - at, 2))
                at = to
        elif prop == "number_row" and state not in done:        # (it stays up: a second time would lift it twice)
            done.add(state)
            add(k, word, f"item{state}", "slide", dir=[0, 0, 0.12])
            add(k, word, f"glow{state}", "slide", dir=[0, -0.03, 0.12])
        elif prop == "thermometer":                             # it rests half full: hot goes up, cold goes down
            add(k, word, "column", "fill", amount=_share(state), start=0.5)
        elif prop == "act_globe":
            add(k, word, "ball", "spin", axis="z", amount=0.5, seconds=2.0)
    return out


def _share(state):
    return max(0.0, min(1.0, float(state)))


def plates(names):
    """The scale's two name plates, or []: both names or neither, and only what can be read."""
    names = [str(n).strip().upper() for n in names or []]
    if len(names) != 2 or not all(0 < len(n) <= NAME_MAX for n in names):
        return []
    return stock_act.name_plates(*names)


def def_for(prop, shots, info):
    """The definition of the cast member `info` (cast "act" = prop) for these shots. Its own fields: "names" [left, right]
    (scale), "count" 3-5 (row), "left": True = it stands on the left of the picture (the row then runs the other way)."""
    states = [(k, str(s["act"]["state"]), s["act"].get("word") or "") for k, s in enumerate(shots) if s.get("act")]
    n = None
    if prop == "number_row":
        n = str(max(3, min(5, max([int(info.get("count") or 0)] + [int(st) for _, st, _ in states]))))
    d = stock_props.stock_def(prop, variant=n)
    if prop == "balance_scale":
        d["parts"] += plates(info.get("names"))
    if prop == "number_row" and info.get("left"):
        for p in d["parts"]:
            p["pos"][0] = -p["pos"][0]
    return dict(d, explainer=True, moves=moves_of(prop, states))


def in_place(cast, idxs):
    """The cast for a pass over only these shots (run_episode.segment_episode): the moves' shot numbers count from its
    first one; a move of another pass gets -1 and never plays (the next turn makes up for it: move_frames)."""
    def move(mv):
        return dict(mv, shot=idxs.index(mv["shot"]) if mv["shot"] in idxs else -1)
    return {w: dict(i, **{"def": dict(i["def"], moves=[move(mv) for mv in i["def"]["moves"]])}) if i.get("act") else i
            for w, i in cast.items()}
