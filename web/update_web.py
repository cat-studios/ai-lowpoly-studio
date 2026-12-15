"""⬇ Update (Settings -> Maintenance): what `git pull` would bring, and the pull itself. Only ever fetch and
pull --ff-only, with fixed arguments: nothing here resets, stashes, cleans, switches branch or deletes."""
import os
import subprocess
import threading

import proctree

LOCK = threading.Lock()                              # one git at a time (two open Settings pages)
# no password / login window, and English messages
ENV = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "LC_ALL": "C"}


def _git(root, *args, timeout=30):
    """git's output; ValueError with its message when it fails."""
    try:
        p = subprocess.Popen(["git", "-c", "core.quotepath=off", *args], cwd=root, env={**os.environ, **ENV},
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding="utf-8", errors="replace", creationflags=proctree.NO_WINDOW)
    except FileNotFoundError:
        raise ValueError("Git isn't installed on this PC (or not on its PATH).") from None
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proctree.kill(p)                             # the whole tree: git's own helper would keep the pipes open
        p.communicate()
        raise ValueError(f"git {args[0]} took longer than {timeout} seconds.") from None
    if p.returncode:
        raise ValueError((err or out).strip()[-600:] or f"git {args[0]} failed.")
    return out.strip()


def _check(root):
    st = {"branch": "", "commit": "", "behind": 0, "changes": [], "reason": ""}
    if not (root / ".git").exists():
        st["reason"] = "This folder isn't a git checkout (made with git clone), so it can't update itself."
        return st
    try:
        st["branch"] = _git(root, "branch", "--show-current")
        st["commit"] = _git(root, "rev-parse", "--short", "HEAD")
        changed = _git(root, "diff", "--name-only", "HEAD").splitlines()
        try:
            _git(root, "fetch", "origin", "main")
        except ValueError as exc:
            raise ValueError(f"Couldn't get the list of updates from GitHub. Git says: {exc}") from None
        st["behind"] = int(_git(root, "rev-list", "--count", "HEAD..origin/main"))
        st["changes"] = _git(root, "log", "--format=%s", "-n15", "HEAD..origin/main").splitlines()
        ahead = int(_git(root, "rev-list", "--count", "origin/main..HEAD"))
    except ValueError as exc:
        st["reason"] = str(exc)
        return st
    if st["branch"] != "main":
        st["reason"] = f"This folder is on the branch {st['branch'] or '(none)'}, not main."
    elif changed:
        st["reason"] = ("Files of the app were changed in this folder: " + ", ".join(changed[:10])
                        + (f" and {len(changed) - 10} more" if len(changed) > 10 else "") + ".")
    elif ahead:
        st["reason"] = f"This folder has {ahead} commit{'s' if ahead > 1 else ''} of its own that GitHub doesn't have."
    return st


def check(root):
    with LOCK:
        return _check(root)


def update(root):
    """Pull; returns how many updates came in (0 = already up to date). ValueError = nothing was updated."""
    with LOCK:
        st = _check(root)
        if st["reason"]:
            raise ValueError(st["reason"])
        if st["behind"]:
            try:
                _git(root, "pull", "--ff-only", "origin", "main", timeout=120)
            except ValueError as exc:
                raise ValueError(f"The update didn't work, the app keeps running as it was. Git says: {exc}") from None
        return st["behind"]
