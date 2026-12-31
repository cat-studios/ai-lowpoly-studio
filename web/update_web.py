"""⬇ Update (Settings -> This PC -> Maintenance): what `git pull` would bring, and the pull itself. Only ever fetch and
pull --ff-only, with fixed arguments: nothing here resets, stashes, cleans, switches branch or deletes (but its own
note that a pull stopped halfway)."""
import os
import subprocess
import threading

import proctree

LOCK = threading.Lock()                              # one git at a time (two open Settings pages)
# no password / login window, and English messages
ENV = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "", "SSH_ASKPASS": "", "LC_ALL": "C"}
RUNNING = ""                                         # the commit this app was started from
PULLED = ""                                          # set once this process pulled: a restart is on its way


class JobsOpen(Exception):
    """Jobs are running or waiting; the argument is how many."""


def remember(root):
    """At the start of the app: which version its code is."""
    global RUNNING
    try:
        RUNNING = _git(root, "rev-parse", "HEAD")
    except ValueError:
        RUNNING = ""                                 # no git / no checkout: check() says so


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


def _in_the_way(root):
    """Files in the folder at a path only the new version has (--no-renames: a moved file is a new path too)."""
    new = _git(root, "diff", "--name-only", "--no-renames", "--diff-filter=A", "HEAD", "origin/main").splitlines()
    return [f for f in new if (root / f).exists()]


def _mixed(root):
    """Files that aren't as in this version: changed ones, files only the new version has, git's leftover lock."""
    return (_git(root, "diff", "--name-only", "HEAD").splitlines() + _in_the_way(root)
            + [f for f in (".git/index.lock",) if (root / f).exists()])


def _note(root):
    return root / "build" / "update_halfway"         # there = the last pull stopped halfway (kept over a restart)


def _halfway(files):
    lock = ".git/index.lock" in files
    return ("The update stopped halfway: some files are new, some old (" + ", ".join(files[:10])
            + (f" and {len(files) - 10} more" if len(files) > 10 else "") + "). Don't restart the app or start jobs "
            "before it's repaired: 1) open PowerShell in the studio's folder, 2) run "
            + ("Remove-Item .git/index.lock -Force and then " if lock else "")
            + "git reset --hard origin/main, 3) press Restart the app (if the app doesn't answer: start-studio.bat). Your videos, characters and settings aren't touched.")


def _check(root):
    st = {"branch": "", "commit": "", "behind": 0, "changes": [], "reason": "", "restart": False}
    if not (root / ".git").exists():
        st["reason"] = "This folder isn't a git checkout (made with git clone), so it can't update itself."
        return st
    try:
        st["branch"] = _git(root, "branch", "--show-current")
        st["commit"] = _git(root, "rev-parse", "--short", "HEAD")
        if _note(root).exists():
            files = _mixed(root)
            if files:
                st["reason"] = _halfway(files)
                return st
            _note(root).unlink()                     # repaired
        st["restart"] = bool(RUNNING) and _git(root, "rev-parse", "HEAD") != RUNNING
        changed = _git(root, "diff", "--name-only", "HEAD").splitlines()
        try:
            _git(root, "fetch", "origin", "main")
        except ValueError as exc:
            raise ValueError(f"Couldn't get the list of updates from GitHub. Git says: {exc}") from None
        st["behind"] = int(_git(root, "rev-list", "--count", "HEAD..origin/main"))
        st["changes"] = _git(root, "log", "--format=%s", "-n15", "HEAD..origin/main").splitlines()
        own = _in_the_way(root)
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
    elif own:                                        # git pull would write over an ignored one without a word
        st["reason"] = ("The new version brings files where you have your own: " + ", ".join(own[:10])
                        + (f" and {len(own) - 10} more" if len(own) > 10 else "") + ". Move or rename yours first.")
    return st


def check(root):
    with LOCK:
        return _check(root)


def _pull(root):
    before = _mixed(root)
    try:
        _git(root, "pull", "--ff-only", "origin", "main", timeout=120)
    except ValueError as exc:
        files = [f for f in _mixed(root) if f not in before]
        if files:
            _note(root).parent.mkdir(exist_ok=True)
            _note(root).touch()
            print(f"[update] stopped halfway: {exc}")
            raise ValueError(_halfway(files)) from None
        if _git(root, "rev-list", "--count", "HEAD..origin/main") != "0":
            raise ValueError(f"The update didn't work, the app keeps running as it was. Git says: {exc}") from None
        # everything came in, only git's tidying up afterwards failed


def update(root, open_jobs):
    """Pull; returns how many updates came in (0 = already up to date), None = an earlier click did it and the app is
    restarting. ValueError = not updated, JobsOpen = open_jobs() gave some right before the pull."""
    global PULLED
    with LOCK:
        if PULLED:
            return None
        st = _check(root)
        if st["reason"]:
            raise ValueError(st["reason"])
        if st["behind"]:
            jobs = open_jobs()
            if jobs:
                raise JobsOpen(len(jobs))
            _pull(root)
            PULLED = "yes"
        return st["behind"]
