"""Keeps the server from freezing silently.

- Windows consoles have "Quick Edit": a click in the black window starts a text selection, and until it is ended
  every print to that window waits - the whole server can stop answering. `no_quick_edit()` turns it off for the
  studio's own console.
- `start(port)`: a thread asks the server's own /api/health every minute; when two asks in a row get no answer it
  writes every thread's stack to logs/hang-<time>.txt (once per freeze), so the next freeze says where it hung.
"""
import faulthandler
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

LOGS = Path(__file__).resolve().parent.parent / "logs"
EVERY = 60          # seconds between checks
TIMEOUT = 20        # seconds an answer may take


def no_quick_edit():
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-10)                 # the console's input
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(h, ctypes.byref(mode)):
            return
        new = (mode.value & ~0x0040) | 0x0080   # no QUICK_EDIT, keep EXTENDED_FLAGS
        k.SetConsoleMode(h, new)
    except Exception:
        pass


def _alive(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=TIMEOUT) as r:
            return r.status < 500
    except urllib.error.HTTPError:
        return True                             # any answer (even "not found") means it isn't frozen
    except Exception:
        return False


def dump(why="no answer"):
    LOGS.mkdir(parents=True, exist_ok=True)
    path = LOGS / f"hang-{time.strftime('%Y%m%d-%H%M%S')}.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"The server stopped answering ({why}). Every thread's stack:\n\n")
        f.flush()
        faulthandler.dump_traceback(file=f, all_threads=True)
    return path


def _loop(port):
    misses, dumped = 0, False
    while True:
        time.sleep(EVERY)
        if _alive(port):
            misses, dumped = 0, False
            continue
        misses += 1
        if misses >= 2 and not dumped:
            try:
                dump(f"{misses} health checks without an answer")
            except Exception:
                pass
            dumped = True


def start(port):
    threading.Thread(target=_loop, args=(port,), daemon=True, name="watchdog").start()
