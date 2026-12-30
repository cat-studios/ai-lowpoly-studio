"""
Skits: all the sound of one video, made in code: music, effects, soft air and the voices. Runs in tools/voice-venv (numpy, soundfile):

    python skit_sound.py <work folder>

Reads sound.json there:
    {"seconds": length of the video, "turn": second when the song goes from sneaky to cosy, "song": "sneak",
     "cues": [{"sound" (skit_beats.SOUNDS), "t" seconds in the video, "loud", "side" -1 left to 1 right, "long" only for a hum}],
     "voices": [[key, wav file (from the work folder, or a full path), start in seconds]]}
Writes mix.wav (48 kHz stereo, exactly `seconds` long) and, last, sound_check.json:
    {"lines": [{"key", "above_db" (the voice against everything else), "whole" (all of it is heard)}], "peak" (dBFS)}

It promises: every line at the same level and dry, music and air from the first to the last second, the music steps back for a whole
line and not word by word, the same input gives the same sound. An unknown sound or song, or a voice that can't be used, stops with
its name. The loudness of the whole video is not made here.
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from skit_beats import BEAT

SR = 48000
RNG = np.random.default_rng(5)
VOICE = .13                 # how loud the loud part of every line is
QUIET = .02                 # under this a voice sample is silence


# ---- small tools
def times(seconds):
    return np.arange(int(seconds * SR)) / SR


def sine(f, t):
    return np.sin(2 * np.pi * f * t)


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def band(x, low=None, high=None):
    """Only what lies between low and high Hz, with soft edges."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    gain = np.ones_like(f)
    if low:
        gain /= np.sqrt(1 + (low / np.maximum(f, 1)) ** 6)
    if high:
        gain /= np.sqrt(1 + (f / high) ** 6)
    return np.fft.irfft(np.fft.rfft(x) * gain, len(x))


def noise(count, low=None, high=None):
    return band(RNG.normal(size=count), low, high)


def fade(x, a=.004, b=.01):
    """Straight in over a seconds and out over b: no clicks."""
    n = np.arange(len(x))
    return x * np.minimum(1, n / (a * SR)) * np.minimum(1, n[::-1] / (b * SR))


def put(track, x, t, loud=1, side=0):
    """Adds a sound to a track at second t; what is past the end is cut."""
    i = round(t * SR)
    if not 0 <= i < len(track):
        return
    x = x[:len(track) - i] * loud
    track[i:i + len(x), 0] += x * min(1, 1 - side)
    track[i:i + len(x), 1] += x * min(1, 1 + side)


# ---- the effects (skit_beats describes each one)
def wood(f):
    t = times(.18)
    knock = (sine(f, t) + .5 * sine(f * 2.71, t)) * np.exp(-t * 42)
    return fade(knock + .25 * noise(len(t), 600, 4000) * np.exp(-t * 90), .0008)


def slide(f0, f1, seconds):
    t = times(seconds)
    f = f0 * (f1 / f0) ** (t / seconds) * (1 + .012 * sine(7, t))
    return fade(np.sin(2 * np.pi * np.cumsum(f) / SR), .03, .03)


def thud(f, seconds):
    t = times(seconds)
    drop = np.sin(2 * np.pi * (f * t + f * .9 * (1 - np.exp(-t * 18)) / 18))
    return fade(drop * np.exp(-t * 7) + .5 * noise(len(t), None, 260) * np.exp(-t * 14))


def vibe(note, seconds=1.4):
    t, f = times(seconds), hz(note)
    tone = (sine(f, t) + .25 * sine(f * 4, t) * np.exp(-t * 9)) * np.exp(-t * 2.6)
    return fade(tone * (1 + .35 * sine(5.5, t)), .003, .08)


def boop(f):
    t = times(.12)
    return fade(np.sin(2 * np.pi * (f * t + 240 * t * t)) * np.exp(-t * 24))


def cling(f):
    t = times(.12)
    return fade(sine(f, t) * np.exp(-t * 45), .001)


def hum(seconds):
    t = times(seconds)
    return fade((sine(110, t) + .5 * sine(220.7, t) + .3 * sine(331, t)) * (1 + .3 * sine(9, t)), .15, .2)


def air_puff(seconds):
    count = int(seconds * SR)
    return noise(count, 120, 900) * np.hanning(count)


SOUNDS = {                  # name: maker and its numbers; a hum gets the cue's `long`
    "tick": (wood, 1200), "tock": (wood, 1500),
    "target_1": (vibe, 69, 1.3), "target_2": (vibe, 72, 1.3), "target_3": (vibe, 76, 1.3), "target_4": (vibe, 81, 1.3),
    "target_thud": (thud, 60, .5),
    "popup_low": (slide, 340, 612, .16), "popup_high": (slide, 460, 828, .16),
    "hand_up": (slide, 500, 900, .12),
    "hum": (hum,),
    "step_low": (wood, 210), "step_high": (wood, 250),
    "hop_up": (slide, 330, 760, .3), "hop_land": (thud, 120, .25),
    "dot_in": (slide, 1800, 900, .35),
    "pounce_up": (slide, 420, 820, .18), "pounce_land": (thud, 110, .22), "pounce_miss": (boop, 1300),
    "pointer_click": (wood, 2400),
    "fridge_air": (air_puff, .6),
    "glow_1": (vibe, 72, 1.2), "glow_2": (vibe, 76, 1.2), "glow_3": (vibe, 79, 1.2), "glow_4": (vibe, 84, 1.2),
    "oh_no_1": (vibe, 63, .9), "oh_no_2": (vibe, 60, .9), "oh_no_3": (vibe, 57, .9),
    "click_high": (wood, 1900), "click_low": (wood, 1300),
    "sweet_1": (vibe, 84, 1.0), "sweet_2": (vibe, 88, 1.0), "sweet_3": (vibe, 91, 1.0),
    "rattle_1": (cling, 2300), "rattle_2": (cling, 2390), "rattle_3": (cling, 2480),
}


# ---- the instruments
def upright(note):
    """A plucked double bass."""
    t, f = times(.55), hz(note)
    tone = sine(f, t) + .45 * sine(2 * f, t) * np.exp(-t * 5) + .18 * sine(3 * f, t) * np.exp(-t * 9)
    return fade(tone * np.exp(-t * 3.2) + .12 * noise(len(t), 200, 1500) * np.exp(-t * 60), .004, .05)


def snap():
    t = times(.12)
    return fade(noise(len(t), 1400, 5200) * np.exp(-t * 70) + .4 * sine(2100, t) * np.exp(-t * 90), .001)


def brush(seconds):
    t = times(seconds)
    return fade(noise(len(t), 3500, 9000) * np.exp(-t * 26), .008, .02)


def kick():
    t = times(.25)
    return fade(np.sin(2 * np.pi * (50 * t + 70 * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 12), .001, .03)


def pluck(note):
    """A plucked string: a short noise that goes round and round and gets softer."""
    n, y = int(SR / hz(note)), np.zeros(int(.7 * SR))
    y[:n] = band(np.pad(RNG.uniform(-1, 1, n), (0, 64)), None, 3900)[:n]
    for i in range(n, len(y), n):
        last = y[i - n:i]
        y[i:i + n] = (.5 * (last + np.roll(last, 1)) * .985)[:len(y) - i]
    return fade(y, .001, .05)


# ---- the song: 4 bars of 4 beats, round and round. A sneaking walk in A minor; from the turn on C major and a warm beat
SNEAKY_BASS = (45, 48, 52, 51, 50, 53, 57, 56, 52, 56, 59, 53, 45, 43, 40, 44)
SNEAKY_CHORDS = ((60, 64, 67), (62, 65, 69), (59, 62, 68), (60, 64, 67))
COSY_BASS = (48, 52, 55, 57, 53, 57, 60, 57, 55, 59, 62, 59, 48, 55, 52, 47)
COSY_CHORDS = ((64, 67, 71), (65, 69, 72), (65, 67, 71), (64, 67, 72))
RIFF = {0: ((0, 76), (1.66, 75), (2, 76)), 2: ((0, 80), (1, 77), (1.66, 76), (3, 71))}      # bar: (beat, note)
OFF = .66 * BEAT            # the swung off-beat


def sneak(track, seconds, turn):
    for i in range(round(seconds / BEAT)):
        t = i * BEAT
        if turn - .6 < t < turn - .01:
            continue                    # only a held chord before the light goes on (below)
        cosy = t >= turn - .01
        step = i - round(turn / BEAT) if cosy else i
        bar, beat = step // 4 % 4, step % 4
        chord = (COSY_CHORDS if cosy else SNEAKY_CHORDS)[bar]
        put(track, upright((COSY_BASS if cosy else SNEAKY_BASS)[step % 16]), t, .55)
        if beat % 2:
            put(track, snap(), t, .50, .25)
        put(track, brush(.12), t, .16, -.3)
        put(track, brush(.07), t + OFF, .13 if beat % 2 else .06, -.3)
        if beat == 0:
            for note in chord:
                put(track, vibe(note), t + OFF, .06, .2)
        if beat == 0 and not cosy:
            for x, note in RIFF.get(bar, ()):
                put(track, vibe(note, 1.0), t + x * BEAT, .10, -.2)
        if cosy:
            if beat % 2 == 0:
                put(track, kick(), t, .40)
            put(track, pluck(chord[step % 3] + 12), t + OFF, .10, .35)
    for note in (57, 60, 64, 68):
        put(track, vibe(note, 1.2), turn - .5, .10)


SONGS = {"sneak": sneak}


# ---- the voices
def read_voice(path):
    if not path.is_file() or not path.stat().st_size:
        sys.exit(f"Skit sound: the voice file is missing or empty: {path}")
    try:
        y, sr = sf.read(path, always_2d=True)
    except sf.LibsndfileError as e:
        sys.exit(f"Skit sound: the voice file can't be read: {path} ({e})")
    y = y.mean(1)
    if not (np.abs(y) > QUIET).any():
        sys.exit(f"Skit sound: nothing is heard in the voice file: {path}")
    return y, sr


def levelled(y):
    """Every line at the same level: its loud part, peaks rounded off softly, tiny fades against clicks."""
    y = y / rms(y[np.abs(y) > QUIET]) * VOICE
    y = np.tanh(y * 1.1) / 1.1
    a, b = min(120, len(y)), min(900, len(y))
    y[:a] *= np.linspace(0, 1, a)
    y[-b:] *= np.linspace(1, 0, b)
    return y


def at_mix_rate(y, sr):
    # sr / SR first: sample numbers times a rate don't fit in the 32-bit integers of numpy on Windows (it once cut a voice off)
    return np.interp(np.arange(int(len(y) * SR / sr)) * (sr / SR), np.arange(len(y)), y)


def ducking(count, spans):
    """How loud the music may be: it steps back from just before to just after each line."""
    talk = np.zeros(count)
    for a, b in spans:
        talk[max(0, int((a - .1) * SR)):int((b + .15) * SR)] = 1
    w = int(.12 * SR)       # and goes there and back over about a quarter of a second
    total = np.cumsum(np.pad(talk, (w, w)))
    return 1 - .78 * ((total[2 * w:] - total[:-2 * w]) / (2 * w))[:count, None]


def rms(x):
    return np.sqrt((x ** 2).mean())


def whole(y, sr, start, mix):
    """Is every tenth of a second of the voice file really in the finished mix, in its place?
    Goes back from the mix to the file's own samples, so a mistake in at_mix_rate can't hide itself."""
    heard = np.interp(start + np.arange(len(y)) / sr, np.arange(len(mix)) / SR, mix.mean(1), right=0)
    step, loud = sr // 10, rms(y[np.abs(y) > QUIET])
    for i in range(0, len(y), step):
        a, b = y[i:i + step], heard[i:i + step]
        if rms(a) < .1 * loud:
            continue        # a pause: only music there
        # how much of the voice is in there, 1 = as loud as it was put in. Music hardly counts: it doesn't move like the voice.
        # Real lines had .66 to 1.05, the same places without the voice .16 at most
        if (a * b).sum() / (a ** 2).sum() * loud / VOICE < .4:
            return False
    return True


def db(x):
    return round(float(20 * np.log10(x)), 2)


def main(work):
    job = json.loads((work / "sound.json").read_text(encoding="utf-8"))
    if job["song"] not in SONGS:
        sys.exit(f"Skit sound: there is no song called {job['song']}")
    for cue in job["cues"]:
        if cue["sound"] not in SOUNDS:
            sys.exit(f"Skit sound: there is no sound called {cue['sound']}")
    for key, _, start in job["voices"]:
        if not 0 <= start < job["seconds"]:
            sys.exit(f"Skit sound: the line {key} starts outside the video")
    voices = [(key, *read_voice(work / wav), start) for key, wav, start in job["voices"]]

    count = round(job["seconds"] * SR)
    music, effects, voice = (np.zeros((count, 2)) for _ in range(3))
    SONGS[job["song"]](music, job["seconds"], job["turn"])
    for cue in job["cues"]:
        maker, *numbers = SOUNDS[cue["sound"]]
        put(effects, maker(*numbers, *([cue["long"]] if maker is hum else [])), cue["t"], cue["loud"], cue["side"])
    air = noise(count, 150, 900)[:, None] * .018
    for _, y, sr, start in voices:
        put(voice, at_mix_rate(levelled(y), sr), start)

    duck = ducking(count, [(start, start + len(y) / sr) for _, y, sr, start in voices])
    rest = np.tanh(effects * .9) * .5 * (.25 + .75 * duck) + air + np.tanh(music * 1.2) * .36 * duck
    mix = voice + rest
    end = int(.6 * SR)
    mix[-end:] *= np.linspace(1, 0, end)[:, None]
    mix = np.tanh(mix * .9)
    sf.write(work / "mix.wav", mix, SR, subtype="FLOAT")

    lines = []
    for key, y, sr, start in voices:
        part = slice(round(start * SR), round((start + len(y) / sr) * SR))
        lines.append({"key": key, "above_db": db(rms(voice[part]) / rms(rest[part])), "whole": whole(y, sr, start, mix)})
    (work / "sound_check.json").write_text(json.dumps({"lines": lines, "peak": db(np.abs(mix).max())}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
