"""
Install the Kokoro voices: tools/kokoro-venv (its own venv - never touches tools/voice-venv), CPU PyTorch, kokoro and
soundfile from PyPI, then one test line (which also downloads the ~330 MB model from Hugging Face, hexgrad/Kokoro-82M).
About 1 GB in all. Run by the web app (Settings / any voice picker: ⬇ Install Kokoro) or by hand:

    python pipeline/kokoro_setup.py
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / "tools" / "kokoro-venv"
PY = VENV / "Scripts" / "python.exe"
OK_VERSIONS = ("3.12", "3.11", "3.10")             # Kokoro's own range (3.13+ has no wheels for its parts)


def base_python():
    """A Python 3.10-3.12 to make the venv from: the one the Chatterbox venv was made from, else the py launcher's."""
    cfg = ROOT / "tools" / "voice-venv" / "pyvenv.cfg"
    if cfg.exists():
        m = re.search(r"^home\s*=\s*(.+)$", cfg.read_text(encoding="utf-8", errors="replace"), re.M)
        exe = Path(m.group(1).strip()) / "python.exe" if m else None
        if exe and exe.exists():
            return str(exe)
    for v in OK_VERSIONS:
        try:
            r = subprocess.run(["py", f"-{v}", "-c", "import sys; print(sys.executable)"], capture_output=True,
                               text=True, timeout=30)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
        except Exception:
            pass
    return None


def run(cmd):
    print("> " + " ".join(str(c) for c in cmd), flush=True)
    p = subprocess.run([str(c) for c in cmd])
    if p.returncode != 0:
        raise SystemExit(f"failed: {' '.join(str(c) for c in cmd[:6])}")


def progress(f, stage):
    print(f"PROGRESS {f:.2f} {stage}", flush=True)


def main():
    base = base_python()
    if not base:
        raise SystemExit("Kokoro needs Python 3.10, 3.11 or 3.12 next to the studio's own (install one from python.org "
                         "with the 'py launcher' ticked, then try again).")
    progress(0.05, "Making the Kokoro venv")
    if not PY.exists():
        if VENV.exists():
            shutil.rmtree(VENV)                      # a half-made venv from a failed try (ours, under tools/)
        run([base, "-m", "venv", VENV])
    progress(0.15, "Installing PyTorch (CPU)")
    run([PY, "-m", "pip", "install", "--upgrade", "pip"])
    run([PY, "-m", "pip", "install", "torch", "--index-url", "https://download.pytorch.org/whl/cpu"])
    progress(0.6, "Installing Kokoro")
    run([PY, "-m", "pip", "install", "kokoro>=0.9", "soundfile"])
    progress(0.8, "Downloading the voice model and saying a test line")
    out = ROOT / "build" / "kokoro_test.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    jf = ROOT / "build" / "kokoro_test.json"
    jf.write_text(json.dumps([{"text": "Hi! Kokoro is ready.", "out": str(out), "name": "af_heart"}]), encoding="utf-8")
    run([PY, ROOT / "pipeline" / "kokoro_tts.py", jf])
    progress(1.0, "Done")
    print(f"Kokoro is installed: {VENV}")


if __name__ == "__main__":
    sys.exit(main())
