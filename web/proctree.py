"""
A job's whole process tree (the job's Python, and the Blender / ffmpeg / voice processes it starts): pause, resume,
stop. Used by the job panel's ⏸ / ⏹ buttons (web/server.py pause_job / stop_job). Stdlib only.

Windows: the tree comes from a Toolhelp snapshot (parent ids), pausing = NtSuspendProcess on each process (every
thread stops where it is; resume carries on from the same spot), stopping = taskkill /T /F.
Elsewhere: SIGSTOP / SIGCONT / kill on the job's own process only.
"""
import os
import subprocess

WINDOWS = os.name == "nt"
NO_WINDOW = 0x08000000 if WINDOWS else 0

if WINDOWS:
    import ctypes
    from ctypes import wintypes as W

    class _Entry(ctypes.Structure):
        _fields_ = [("dwSize", W.DWORD), ("cntUsage", W.DWORD), ("th32ProcessID", W.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", W.DWORD), ("cntThreads", W.DWORD),
                    ("th32ParentProcessID", W.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", W.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _nt = ctypes.WinDLL("ntdll")
    _user = ctypes.WinDLL("user32")
    _WindowFn = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    _user.EnumWindows.argtypes = [_WindowFn, W.LPARAM]
    _user.IsWindowVisible.argtypes = _user.GetWindowTextLengthW.argtypes = [W.HWND]
    _user.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
    _k32.CreateToolhelp32Snapshot.restype = W.HANDLE
    _k32.OpenProcess.restype = W.HANDLE
    _k32.Process32FirstW.argtypes = _k32.Process32NextW.argtypes = [W.HANDLE, ctypes.POINTER(_Entry)]
    _k32.CloseHandle.argtypes = [W.HANDLE]
    _k32.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]
    _nt.NtSuspendProcess.argtypes = _nt.NtResumeProcess.argtypes = [W.HANDLE]
    SNAP_PROCESSES, SUSPEND_RESUME, ASK_NAME = 0x2, 0x0800, 0x1000
    INVALID = W.HANDLE(-1).value


def _snapshot():
    """(pid, parent pid, exe name) of every process (Windows)."""
    snap = _k32.CreateToolhelp32Snapshot(SNAP_PROCESSES, 0)
    if not snap or snap == INVALID:
        return []
    out = []
    try:
        e = _Entry()
        e.dwSize = ctypes.sizeof(_Entry)
        ok = _k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.th32ParentProcessID, e.szExeFile))
            ok = _k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        _k32.CloseHandle(snap)
    return out


def _pairs():
    return [(pid, parent) for pid, parent, _ in _snapshot()]


def with_window():
    """The pids of the programs with a window open (a minimised one too), not of those only in the background."""
    out = set()

    @_WindowFn
    def one(hwnd, _):
        if _user.IsWindowVisible(hwnd) and _user.GetWindowTextLengthW(hwnd):
            pid = W.DWORD()
            _user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            out.add(pid.value)
        return True
    _user.EnumWindows(one, 0)
    return out


def programs():
    """The full path of every program with a window open; only its name where Windows doesn't say. Elsewhere than
    Windows: none."""
    out, shown = [], with_window() if WINDOWS else ()
    for pid, _, name in _snapshot() if WINDOWS else []:
        if pid not in shown:
            continue
        h = _k32.OpenProcess(ASK_NAME, False, pid)
        if h:
            buf, n = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
            if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                name = buf.value
            _k32.CloseHandle(h)
        out.append(name)
    return out


def tree(pid, pairs=None):
    """pid and every process below it, parents first."""
    pairs = _pairs() if pairs is None and WINDOWS else (pairs or [])
    kids = {}
    for p, parent in pairs:
        if p != parent:
            kids.setdefault(parent, []).append(p)
    out, todo, seen = [], [pid], set()
    while todo:
        p = todo.pop(0)
        if p in seen:
            continue
        seen.add(p)
        out.append(p)
        todo.extend(kids.get(p, []))
    return out


def _each(pid, fn):
    n = 0
    for p in tree(pid):
        h = _k32.OpenProcess(SUSPEND_RESUME, False, p)
        if not h:
            continue
        try:
            if fn(h) == 0:
                n += 1
        finally:
            _k32.CloseHandle(h)
    return n


def suspend(pid):
    """Pause the process and everything it started. Returns how many processes were paused."""
    if WINDOWS:
        return _each(pid, _nt.NtSuspendProcess)
    import signal
    os.kill(pid, signal.SIGSTOP)
    return 1


def resume(pid):
    if WINDOWS:
        return _each(pid, _nt.NtResumeProcess)
    import signal
    os.kill(pid, signal.SIGCONT)
    return 1


def kill(proc):
    """Stop the process and everything it started (a paused tree too)."""
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=NO_WINDOW)
    try:
        proc.kill()
    except OSError:
        pass
