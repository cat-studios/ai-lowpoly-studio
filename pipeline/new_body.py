"""
One picture of a character's new model before it is used (Characters -> Replace model): a base dressed in what they wear, a
model with clothes as it is. The model waits in assets/characters/.new/; "Use this one" on the page puts it in place.

    python pipeline/new_body.py <character id>       -> assets/characters/.new/<character id>.picture.png
"""
import sys

import settings as S
import shown
from progress import report


def draw(cid):
    new = S.CHAR_DIR / ".new"
    model, out = new / f"{cid}.blend", new / f"{cid}.picture.png"
    out.unlink(missing_ok=True)
    answer = new / f"{cid}.clothes"                 # what the user said, when the closet couldn't tell
    clothes = answer.read_text(encoding="ascii") == "true" if answer.exists() else None
    base = shown.is_base(model, clothes=clothes)
    if base is None:
        raise RuntimeError("Can't tell whether this model has clothes, so it isn't drawn.")
    import character_preview as P
    from run_episode import BLENDER_DEFAULT, tool
    blender = tool("blender", "BLENDER", BLENDER_DEFAULT)
    if base:
        closet = shown.closet()
        vrm = closet.base_of({"model": str(model), "clothes": clothes})[1]
        outfit = closet.get(closet.default_for(cid))
        if not vrm or not outfit:
            raise RuntimeError("There is no outfit for this model yet.")
        report(0.1, f"Dressing it in {outfit['name']}")
        model = closet.fitted(vrm, outfit)
        if shown.is_base(model) is not False:
            raise RuntimeError("The outfit didn't hold, so it isn't drawn.")
        (new / f"{cid}.outfit").write_text(outfit["id"], encoding="utf-8")            # the picture is filed under this one
    report(0.6, "Taking a picture")
    tmp = new / f"{cid}.part.png"                    # a half made picture never counts as one
    if not P.preview(cid, blender, model=str(model), out=tmp, clothes=True):          # (sure by now: it's dressed, or the user said so)
        raise RuntimeError("There was nothing to draw.")
    tmp.replace(out)
    report(1.0, "Done")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        draw(sys.argv[1])
    except (SystemExit, Exception) as exc:
        sys.exit(str(exc))
