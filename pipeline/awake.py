"""Time limits that don't count a pause. A paused job (⏸, 🎮 gaming mode) is frozen for hours, and every "it took too
long" would come true the moment it carries on: a drawing dropped, a copy not made."""
import subprocess
import time

GAP = 60                # more than this between two looks = the job was frozen (the loops that ask look at least every 35 s)
_T = {"last": None, "total": 0.0}


def clock():
    """Seconds this process has been awake, for loops that look at it again and again."""
    now = time.time()
    if _T["last"] is not None:
        _T["total"] += max(0.0, min(GAP, now - _T["last"]))
    _T["last"] = now
    return _T["total"]


def run(args, timeout, **kw):
    """subprocess.run(args, capture_output=True, timeout=..., **kw) whose timeout stands still during a pause."""
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw) as p:
        t0 = clock()
        try:
            while True:
                try:
                    out, err = p.communicate(timeout=min(10, timeout))
                    return subprocess.CompletedProcess(args, p.returncode, out, err)
                except subprocess.TimeoutExpired:
                    if clock() - t0 >= timeout:
                        raise
        except BaseException:
            p.kill()
            raise
