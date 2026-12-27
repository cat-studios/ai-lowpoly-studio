"""
Kokoro voices (the user, 2026-12-14: a cheaper voice that runs locally): Kokoro-82M, small and fast on the CPU,
~50 voices, Apache-2.0, no cloning. It runs in its OWN venv (tools/kokoro-venv, made by kokoro_setup.py) so it can
never break the Chatterbox one (tools/voice-venv).

    tools/kokoro-venv/Scripts/python.exe pipeline/kokoro_tts.py jobs.json
        jobs.json = [{"text", "out" (wav), "name" (voice id, e.g. af_heart), "speed" (0.5-2)}]
        -> each out wav (24 kHz) + out.words.json [[word, start, end], ...] for the captions

The VOICES table is plain data (the server imports it for the dropdown without Kokoro installed).
"""
import json
import os
import sys
import traceback
from pathlib import Path

# id -> label. The first letter is the language Kokoro reads it in (a = American, b = British English), the second
# the gender. Only the English ones: the studio writes in English (other languages use their Edge voice).
VOICES = {
    "af_heart": "Heart · Female · American", "af_bella": "Bella · Female · American",
    "af_nicole": "Nicole · Female · American (soft)", "af_aoede": "Aoede · Female · American",
    "af_kore": "Kore · Female · American", "af_sarah": "Sarah · Female · American",
    "af_nova": "Nova · Female · American", "af_sky": "Sky · Female · American", "af_alloy": "Alloy · Female · American",
    "af_jessica": "Jessica · Female · American", "af_river": "River · Female · American",
    "am_michael": "Michael · Male · American", "am_fenrir": "Fenrir · Male · American",
    "am_puck": "Puck · Male · American", "am_echo": "Echo · Male · American", "am_eric": "Eric · Male · American",
    "am_liam": "Liam · Male · American", "am_onyx": "Onyx · Male · American", "am_adam": "Adam · Male · American",
    "am_santa": "Santa · Male · American",
    "bf_emma": "Emma · Female · British", "bf_isabella": "Isabella · Female · British",
    "bf_alice": "Alice · Female · British", "bf_lily": "Lily · Female · British",
    "bm_george": "George · Male · British", "bm_fable": "Fable · Male · British",
    "bm_lewis": "Lewis · Male · British", "bm_daniel": "Daniel · Male · British",
}
DEFAULT = "af_heart"
RATE = 24000


def main(jobs_file):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    jobs = json.loads(Path(jobs_file).read_text(encoding="utf-8"))
    pipes = {}
    def one(i, job):
        take = job["out"] + ".take.wav"             # `out` is only ever a whole take
        name = job.get("name") if job.get("name") in VOICES else DEFAULT
        lang = name[0]
        if lang not in pipes:
            pipes[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
        speed = min(2.0, max(0.5, float(job.get("speed") or 1.0)))
        parts, words, t0 = [], [], 0.0
        for res in pipes[lang](job["text"], voice=name, speed=speed):
            audio = res.audio
            if audio is None:
                continue
            audio = audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio)
            for tok in getattr(res, "tokens", None) or []:   # word times (None on some tokens)
                if any(c.isalnum() for c in tok.text) and tok.start_ts is not None:
                    words.append([tok.text, round(t0 + tok.start_ts, 3), round(t0 + (tok.end_ts or tok.start_ts), 3)])
            parts.append(audio)
            t0 += len(audio) / RATE
        if not parts:
            raise SystemExit(f"Kokoro said nothing for: {job['text'][:60]}")
        sf.write(take, np.concatenate(parts), RATE)
        if words:
            Path(job["out"] + ".words.json").write_text(json.dumps(words), encoding="utf-8")
        os.replace(take, job["out"])
        print(f"[voice] kokoro {i}/{len(jobs)} {name}: {job['text'][:50]}", flush=True)

    failed = 0
    for i, job in enumerate(jobs, 1):
        try:
            one(i, job)
        except (SystemExit, Exception):             # the other lines are still spoken; the exit code says one is missing
            traceback.print_exc(file=sys.stdout)
            failed += 1
    if failed:
        sys.exit(f"{failed} of {len(jobs)} line(s) failed")


if __name__ == "__main__":
    main(sys.argv[1])
