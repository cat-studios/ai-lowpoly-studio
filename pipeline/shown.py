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


def is_base(model, root=ROOT):
    """True / False, None = can't be told (or there is no such file). `model`: a path, from the studio's folder or whole."""
    c, model = closet(), str(model or "")
    if not c or not model or model == "placeholder" or not (Path(root) / model).is_file():
        return None
    try:
        return bool(c.base_of({"model": str(Path(root) / model)})[0])
    except Exception as exc:
        print(f"[closet] {Path(model).name}: can't tell if this is a base model ({exc})")
        return None


def own_picture(model, picture, root=ROOT):
    """True when `picture` (a preview made of this model) may be shown: the model has clothes, and the picture isn't older than
    it. An older one is of the model before, and that one may have been a base."""
    try:
        return is_base(model, root) is False and Path(picture).stat().st_mtime >= (Path(root) / model).stat().st_mtime
    except OSError:
        return False
