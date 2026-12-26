"""
What is said in short pieces of a game recording, with Whisper on this PC.
Runs inside tools/voice-venv (Python 3.11). Called by gameplay.heard in one batch, so the model loads once:

    tools/voice-venv/Scripts/python.exe pipeline/listen.py jobs.json

jobs.json: [{"wav": "0.wav", "out": "0.json"}, ...]; each out = {"text": "..."}, written as soon as it's known.
It never prints what was said: that is personal.
"""
import json
import re
import sys
from pathlib import Path

# what Whisper writes when there is only music or silence
MADE_UP = re.compile(r"\bthank(s| you)( so| very)?( much)? for (watching|listening)|\bsubscribe\b|\bsubtitles by\b", re.I)


def _sure(s):
    # shortcut: base.en knows only English and writes nonsense for other languages; most of it is unsure (-0.8 isn't measured on
    # real recordings), take `small` and its language when the user speaks something else
    return s.avg_logprob > -0.8 and s.no_speech_prob < 0.6 and s.compression_ratio < 2.4 and not MADE_UP.search(s.text)


def main(path):
    import torch                                    # first: it brings the CUDA files Whisper needs
    from faster_whisper import WhisperModel
    jobs = json.loads(Path(path).read_text(encoding="utf-8"))
    cuda = torch.cuda.is_available()
    # the model the voices are checked with (local_tts.py); never a download from here
    asr = WhisperModel("base.en", device="cuda" if cuda else "cpu", compute_type="float16" if cuda else "int8", local_files_only=True)
    for job in jobs:
        segs, _ = asr.transcribe(job["wav"], language="en", beam_size=1, vad_filter=True, condition_on_previous_text=False)
        Path(job["out"]).write_text(json.dumps({"text": " ".join(s.text.strip() for s in segs if _sure(s))}), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
