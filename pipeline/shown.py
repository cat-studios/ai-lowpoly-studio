"""
May a picture of this model be shown? A base model (no clothes) never is, and what can't be told counts as one: no closet.py,
a missing .blend, an error. Used by every place that shows a picture of a VRoid model (characters and rigged actors).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def closet():
    """pipeline/closet.py, or None while it isn't there or doesn't load."""
    try:
        import closet as c
        return c
    except Exception as exc:
        if not isinstance(exc, ModuleNotFoundError) or exc.name != "closet":
            print(f"[closet] can't be used: {exc}")
        return None


def _told(model, root):
    """What closet.py says about a model that is there: True, False or None (it looked and can't tell); "" = nobody could look."""
    c, model = closet(), str(model or "")
    if not c or not model or model == "placeholder" or not (Path(root) / model).is_file():
        return ""
    try:
        said = c.base_of({"model": str(Path(root) / model)})[0]
        return None if said is None else bool(said)
    except Exception as exc:
        print(f"[closet] {Path(model).name}: can't tell if this is a base model ({exc})")
        return ""


def is_base(model, root=ROOT, clothes=None):
    """True / False, None = can't be told (or there is no such file). `model`: a path, from the studio's folder or whole.
    `clothes`: the user's own answer (the profile's "clothes"), which counts only when closet.py looked and couldn't tell."""
    said = _told(model, root)
    if said is None and isinstance(clothes, bool):
        return not clothes
    return said if isinstance(said, bool) else None


def ask(model, root=ROOT, clothes=None):
    """True when only the user can say whether this model has clothes, and hasn't yet."""
    return _told(model, root) is None and not isinstance(clothes, bool)


def own_picture(model, picture, root=ROOT, clothes=None):
    """True when `picture` (a preview made of this model) may be shown: the model has clothes, and the picture isn't older than
    it. An older one is of the model before, and that one may have been a base."""
    try:
        return is_base(model, root, clothes) is False and Path(picture).stat().st_mtime >= (Path(root) / model).stat().st_mtime
    except OSError:
        return False
