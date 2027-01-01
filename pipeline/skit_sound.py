"""
Skits: all the sound of one video, made in code: music, effects, soft air and the voices. Runs in tools/voice-venv (numpy, soundfile):

    python skit_sound.py <work folder>

Reads sound.json there:
    {"seconds": length of the video, "turn": second when the song gets warmer (null = never, but "sneak" needs one),
     "song": one of SONGS (missing = "sneak", null = no music), "seed": whole number, the song's key and order (missing = 0; "sneak" has none),
     "places": [[name, start, end]] in seconds, one after the other: the recorded background of each place (sfx.py: "amb_room") instead
               of the soft air made in code (missing = that air). A name without a sound gets amb_room,
     "cues": [{"sound" (skit_beats.SOUNDS, skit_story.STORY_SOUNDS, or a recording of sfx.py like "step_wood"), "t" seconds in the video,
               "loud", "side" -1 left to 1 right, "long" seconds, only for what LASTS and for a recording that goes on}],
     "voices": [[key, wav file (from the work folder, or a full path), start in seconds]]}
Writes mix.wav (48 kHz stereo, exactly `seconds` long) and, last, sound_check.json:
    {"lines": [{"key", "above_db" (the voice against everything else), "whole" (all of it is heard)}], "peak" (dBFS)}

It promises: every line at the same level and dry, music (if any) and air from the first to the last second, the music steps back for a whole
line and not word by word, the same input gives the same sound. An unknown sound or song, or a voice that can't be used, stops with
its name. The loudness of the whole video is not made here.
"""
import functools
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import soundfile as sf

import sfx
from skit_beats import BEAT
from skit_story import RECORDED

SR = 48000
RNG = np.random.default_rng(5)
VOICE = .13                 # how loud the loud part of every line is
QUIET = .02                 # under this a voice sample is silence
PLACE = .19                 # how loud a place's background is: 21 dB under a voice, as the user liked it in She talks
GLIDE = .4                  # seconds in which one place's background goes over into the next one's
LEAD = .25                  # so much of a recording may be heard before its loudest moment, which lies on the picture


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


def together(*parts):
    """Several sounds as one: (seconds after the start, maker, its numbers)."""
    made = [(int(t * SR), maker(*numbers)) for t, maker, *numbers in parts]
    out = np.zeros(max(i + len(x) for i, x in made))
    for i, x in made:
        out[i:i + len(x)] += x
    return out


def chime(key, step, seconds, *notes):
    """Notes one after the other, `step` seconds apart. Written in C major; key = half notes up to where the song is."""
    return together(*((i * step, vibe, n + key, seconds) for i, n in enumerate(notes)))


def confetti(key):
    return together((0, boop, 900), (.08, chime, key, .08, .8, 79, 84))


def tremble(seconds):
    return together(*((i * .08, cling, (2300, 2390, 2480)[i % 3]) for i in range(max(1, round(seconds / .08)))))


def roll(seconds):
    t = times(seconds)
    return fade(noise(len(t), None, 300) * (1 + .3 * sine(7, t)), .1, .2)


def clap():
    t = times(.15)
    return fade(noise(len(t), 800, 5000) * np.exp(-t * 45), .001)


SOUNDS = {                  # name: maker and its numbers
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

    # the stories (skit_story.STORY_SOUNDS describes each one)
    "s_appear": (chime, 0, .07, 1.0, 84, 88, 91), "s_vanish": (together, (0, boop, 1300), (.06, boop, 900)), "s_pop": (boop, 700),
    "s_drop": (slide, 1100, 330, .4), "s_thud": (thud, 90, .3), "s_grow": (slide, 220, 660), "s_shrink": (slide, 880, 294),
    "s_shake": (tremble,), "s_roll": (roll,), "s_fly": (slide, 400, 1600), "s_swallow": (together, (0, slide, 500, 160, .2), (.2, thud, 110, .2)),
    "s_switch": (together, (0, wood, 1900), (.03, wood, 1300)),
    "s_confetti": (confetti, 0), "s_hearts": (chime, 0, .12, 1.2, 76, 79, 84),
    "s_wave": (together, (0, slide, 500, 700, .12), (.12, slide, 700, 500, .12)), "s_point": (slide, 500, 900, .12),
    "s_hop": (slide, 420, 820, .18), "s_land": (thud, 120, .2),
    "s_shock": (together, (0, vibe, 63, .7), (0, vibe, 57, .7)), "s_turn": (slide, 600, 420, .1),
    "s_kiss": (boop, 1500), "s_boop": (boop, 1000), "s_clap": (clap,), "s_text": (boop, 820),
    "s_end": (chime, 0, .09, 1.4, 72, 76, 79, 84),
}
LASTS = ("hum", "s_grow", "s_shrink", "s_shake", "s_roll", "s_fly")     # they get the cue's `long` as their last number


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


def sneak(track, seconds, turn, _seed):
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


# ---- the songs of the stories: small tables, played by `play`
def ukulele(note):
    t, f = times(.6), hz(note)
    return fade(sum(sine(f * k, t) / k ** 1.4 * np.exp(-t * (3 + 2.5 * k)) for k in range(1, 6)), .002, .1)


def bell(note):
    t, f = times(1.3), hz(note)
    tone = sine(f, t) + .35 * sine(3 * f, t) * np.exp(-t * 6) + .12 * sine(5.4 * f, t) * np.exp(-t * 12)
    return fade(tone * np.exp(-t * 3), .002, .1)


def deep(note):
    t, f = times(1.5), hz(note)
    return fade((sine(f, t) + .35 * sine(2 * f, t)) * np.exp(-t * 1.5), .02, .3)


def tuba(note):
    t, f = times(.36), hz(note)
    return fade(sum(sine(f * k, t) / k ** 1.3 for k in range(1, 7)) * np.exp(-t * 4), .012, .05)


def piano(note):
    """A soft electric piano."""
    t, f = times(1.2), hz(note)
    tone = np.sin(2 * np.pi * f * t + 1.6 * np.exp(-t * 7) * sine(f, t)) + .2 * sine(2 * f, t)
    return fade(tone * np.exp(-t * 2.6), .003, .08)


def flute(note, seconds=.85):
    t, f = times(seconds), hz(note)
    tone = np.sin(2 * np.pi * f * t + .25 * sine(5, t)) + .2 * sine(2 * f, t) + .05 * noise(len(t), 1500, 5000)
    return fade(tone * np.exp(-t), .04, .25)


def whistle(note):
    return flute(note, .38)


def reed(note):
    """Something like a clarinet, short."""
    t, f = times(.42), hz(note)
    return fade(sum(sine(f * k, t) / k ** 1.2 for k in (1, 3, 5, 7)) * np.exp(-t * 3), .02, .12)


def kazoo(note):
    t, f = times(.24), hz(note)
    buzz = np.sign(np.sin(2 * np.pi * f * t + .5 * sine(7, t))) * (.8 + .2 * sine(31, t))
    return fade(band(buzz, 350, 2800), .015, .06)


def marimba(note):
    t, f = times(.3), hz(note)
    return fade((sine(f, t) + .3 * sine(3.9 * f, t) * np.exp(-t * 30)) * np.exp(-t * 14), .002, .05)


def brass(note):
    """It opens up: the high partials come later and go sooner."""
    t, f = times(1), hz(note)
    tone = sum(sine(f * k, t) / k ** 1.1 * (1 - np.exp(-t * 30 / k)) * np.exp(-t * .5 * k) for k in range(1, 9))
    return fade(tone, .03, .3)


def strings(note):
    t, f = times(2.3), hz(note)
    return fade(sum(sine(f * k * x, t) / k ** 1.6 for k in range(1, 6) for x in (.997, 1.003)) / 2, .35, .6)


def bow(note):
    """A short stroke of the strings."""
    t, f = times(.22), hz(note)
    return fade(sum(sine(f * k, t) / k for k in range(1, 9)) * np.exp(-t * 9), .012, .06)


def snare():
    t = times(.18)
    return fade(noise(len(t), 900, 6000) * np.exp(-t * 24) + .5 * sine(190, t) * np.exp(-t * 30), .001, .02)


def shaker():
    t = times(.07)
    return fade(noise(len(t), 5000, 10000) * np.exp(-t * 45), .01, .02)


INSTRUMENTS = {             # maker, loudness, side
    "upright": (upright, .42, 0), "tuba": (tuba, .36, 0), "deep": (deep, .32, 0),
    "pluck": (pluck, .34, .35), "ukulele": (ukulele, .14, .3), "piano": (piano, .17, .3), "marimba": (marimba, .32, .35), "bow": (bow, .20, .3), "strings": (strings, .06, 0),
    "reed": (reed, .26, -.2), "vibe": (vibe, .20, -.2), "whistle": (whistle, .20, -.2), "flute": (flute, .20, -.2), "bell": (bell, .13, -.25),
    "kazoo": (kazoo, .20, -.2), "brass": (brass, .20, -.15),
}
DRUMS = {
    "kick": (kick, .40, 0), "snap": (snap, .40, .25), "brush": (lambda: brush(.12), .16, -.3), "snare": (snare, .14, .1),
    "shaker": (shaker, .13, .3), "tick": (lambda: wood(1700), .10, -.35), "block": (lambda: wood(760), .16, -.35),
    "timpani": (lambda: thud(62, .6), .32, 0),
}


def part(loud, chords, five, bass, comp, lead, a, b, drums, pad=0, swing=0):
    """Half a song. A pattern has one letter for every eighth of a bar, so its length says how many beats a bar has.
    chords: one a bar, (bass note, notes). five: the chord that leads to the first one.
    bass: (instrument, pattern): r = root, 5 = the fifth. comp: the same: x = the whole chord, 0 1 2 = one note of it, an octave up
    lead: instruments of the tune. a, b: its two phrases, one tuple of (beat, note) a bar. drums: {name: pattern}. pad: loudness of held strings"""
    return dict(loud=loud, chords=chords, five=five, bass=bass, comp=comp, lead=lead, a=a, b=b, drums=drums, pad=pad, swing=swing)


BANDS = {                   # name: (from the start, from the turn on)
    "sneaky": (             # tiptoes: short low reed, plucks between the beats, a ticking block. Then a warm walk
        part(1.05, ((38, (62, 65, 69)), (43, (62, 67, 70)), (39, (63, 67, 70)), (33, (61, 64, 69))), (33, (61, 64, 67)),
             ("upright", "r...5.r."), ("pluck", "..x...x."), ("reed",),
             (((0, 69), (.5, 70), (1, 69), (2.5, 65)), ((.5, 67), (1, 70), (2, 67)), ((0, 70), (.5, 69), (1, 67), (2.5, 63)), ((1, 64), (1.5, 67), (2, 69))),
             (((0, 62), (1, 65), (1.5, 69), (2.5, 74)), ((0, 74), (1.5, 70), (2, 67)), ((0, 75), (1, 74), (1.5, 70), (3, 67)), ((0, 73), (.5, 69), (1.5, 64))),
             {"tick": "x.x.x.xx", "brush": "...x...x"}, swing=.16),
        part(0.95, ((41, (60, 65, 69)), (38, (62, 65, 69)), (43, (62, 67, 70)), (36, (60, 64, 70))), (36, (60, 64, 70)),
             ("upright", "r.5.r.5."), ("piano", "x..x..x."), ("vibe",),
             (((0, 77), (1, 81), (1.5, 79), (2.5, 77)), ((0, 74), (1.5, 77), (2, 81)), ((0, 82), (1, 79), (2, 74), (3, 77)), ((0, 76), (1.5, 72), (2, 79))),
             (((0, 81), (1.5, 77), (2, 72)), ((0, 77), (1, 74), (2.5, 69)), ((0, 74), (1, 79), (2, 82)), ((0, 79), (1, 76), (2.5, 74))),
             {"kick": "x...x...", "snap": "..x...x.", "brush": "x.xxx.xx"}, pad=.5, swing=.16)),
    "happy": (              # a strummed skip with a whistle. Then bells on top and a full strum
        part(1.1, ((43, (59, 62, 67)), (36, (60, 64, 67)), (45, (57, 60, 64)), (38, (57, 62, 66))), (38, (60, 62, 66)),
             ("upright", "r...5..."), ("ukulele", "..x.x.xx"), ("whistle",),
             (((0, 74), (.5, 76), (1, 79), (2.5, 74)), ((0, 76), (1, 72), (2, 76), (2.5, 79)), ((0, 81), (1, 76), (1.5, 79), (2.5, 81)), ((0, 78), (1, 74), (2, 81))),
             (((0, 83), (1.5, 81), (2, 79)), ((.5, 79), (1, 76), (2, 84)), ((0, 84), (.5, 81), (1.5, 76), (3, 72)), ((0, 74), (.5, 78), (1, 81), (3, 78))),
             {"kick": "x...x...", "snap": "..x...x.", "shaker": "xxxxxxxx"}, swing=.08),
        part(0.88, ((43, (59, 62, 67)), (47, (59, 62, 66)), (36, (60, 64, 67)), (38, (57, 62, 66))), (38, (60, 62, 66)),
             ("upright", "r.5.r.55"), ("ukulele", "x.xxx.xx"), ("whistle", "bell"),
             (((0, 79), (1, 83), (1.5, 86)), ((0, 83), (.5, 81), (1, 78), (2.5, 83)), ((0, 84), (1, 88), (2, 84), (3, 79)), ((0, 81), (1.5, 78), (2, 86))),
             (((0, 86), (.5, 83), (1.5, 79), (2.5, 83)), ((0, 78), (1.5, 81), (2, 83)), ((0, 88), (1.5, 84), (2, 79), (2.5, 76)), ((0, 78), (.5, 81), (1, 86))),
             {"kick": "x...x...", "snap": "..x...x.", "snare": "..x...x.", "shaker": "xxxxxxxx"}, swing=.08)),
    "dreamy": (             # three beats a bar: a rolling soft piano, held strings, a slow flute, no drums. Then bells and a brush
        part(0.87, ((36, (59, 64, 67)), (45, (60, 64, 67)), (41, (60, 64, 69)), (43, (60, 62, 67))), (43, (59, 62, 65)),
             ("deep", "r....."), ("piano", "012121"), ("flute",),
             (((0, 79), (2, 76)), ((0, 72), (1, 76)), ((0, 81), (2, 79)), ((0, 74),)),
             (((0, 83), (1, 79)), ((0, 76), (2, 84)), ((0, 81), (1, 77)), ((1, 79), (2, 74))),
             {}, pad=1),
        part(0.74, ((41, (60, 64, 69)), (43, (59, 62, 67)), (45, (60, 64, 67)), (36, (60, 64, 67))), (43, (59, 62, 65)),
             ("deep", "r...5."), ("piano", "x.1.2."), ("flute", "bell"),
             (((0, 84), (1, 81), (2, 79)), ((0, 83), (2, 79)), ((0, 84), (1, 88), (2, 84)), ((0, 79),)),
             (((0, 81), (1.5, 84)), ((0, 86), (1, 83)), ((0, 81), (2, 76)), ((0, 84), (1, 79), (2, 76))),
             {"brush": "..x.x."}, pad=1.2)),
    "silly": (              # tuba and marimba take turns, a kazoo stumbles over half notes. Then a polka
        part(1.22, ((41, (57, 60, 65)), (42, (57, 60, 66)), (43, (58, 62, 67)), (36, (58, 60, 64))), (36, (58, 60, 64)),
             ("tuba", "r...5..."), ("marimba", "..x...x."), ("kazoo",),
             (((0, 72), (.5, 71), (1, 72), (2, 77), (3, 69)), ((0, 72), (.5, 71), (1, 72), (2, 78)),
              ((0, 79), (.5, 78), (1, 79), (2, 74), (2.5, 70)), ((0, 72), (1, 70), (1.5, 67), (2, 64))),
             (((0, 65), (.5, 69), (1, 72), (1.5, 75), (2.5, 72)), ((1, 75), (1.5, 74), (2, 72), (3, 66)),
              ((0, 74), (1.5, 70), (2, 67), (2.5, 74)), ((0, 76), (.5, 75), (1, 76), (3, 72))),
             {"block": "x..x..x.", "tick": "....x.x."}),
        part(0.92, ((41, (57, 60, 65)), (34, (58, 62, 65)), (36, (58, 60, 64)), (41, (57, 60, 65))), (36, (58, 60, 64)),
             ("tuba", "r.5.r.5."), ("marimba", "0x1x2x1x"), ("kazoo", "bell"),
             (((0, 77), (.5, 81), (1, 84), (2, 81), (3, 77)), ((0, 82), (.5, 81), (1, 82), (2.5, 77)),
              ((0, 79), (.5, 78), (1, 79), (2, 84), (3, 82)), ((0, 81), (1, 77), (1.5, 80), (2, 81))),
             (((0, 84), (1, 81), (1.5, 80), (2, 81)), ((0, 86), (1, 82), (2, 77), (2.5, 74)),
              ((0, 76), (.5, 79), (1, 82), (2.5, 79)), ((0, 77), (.5, 76), (1, 77), (3, 84))),
             {"kick": "x...x...", "snare": "..x...x.", "block": "x..x..x.", "shaker": ".x.x.x.x"})),
    "grand": (              # short strokes of strings, long brass, timpani and a small march drum. Then the same hall in major
        part(0.9, ((36, (60, 63, 67)), (44, (60, 63, 68)), (39, (58, 63, 67)), (43, (59, 62, 67))), (43, (59, 62, 65)),
             ("tuba", "r..r..r."), ("bow", "01210121"), ("brass",),
             (((0, 67), (1.5, 72), (2, 75)), ((0, 72), (2, 68)), ((0, 70), (1.5, 75), (2, 79)), ((0, 74), (2, 71))),
             (((0, 75), (1, 74), (2, 72)), ((0, 68), (1.5, 72), (2, 75)), ((0, 79), (2, 75)), ((0, 77), (1, 74), (2, 79))),
             {"timpani": "x.....x.", "snare": "..x...xx"}, pad=1),
        part(0.82, ((36, (60, 64, 67)), (41, (60, 65, 69)), (45, (60, 64, 69)), (43, (59, 62, 67))), (43, (59, 62, 65)),
             ("tuba", "r.r.r.r."), ("bow", "01210121"), ("brass", "bell"),
             (((0, 72), (1, 74), (1.5, 76), (3, 79)), ((0, 77), (1.5, 72), (2, 81)), ((0, 76), (1, 81), (2, 84)), ((0, 83), (1.5, 79), (2, 74))),
             (((0, 79), (1.5, 76), (2, 84)), ((0, 81), (2, 77)), ((0, 84), (1, 83), (2, 81)), ((0, 79), (1, 74), (2, 83))),
             {"timpani": "x...x...", "snare": "..x.xxx."}, pad=1.4)),
}
HOME = {"sneaky": 5, "happy": -5, "dreamy": 0, "silly": 5, "grand": 0}       # half notes from C to where each table is at home
ORDERS = ("aaba", "abab", "abba", "bbab")   # the two phrases, four bars each


def play(name, track, seconds, turn, seed):
    """One of BANDS from the first to the last beat. The seed picks the key and the order of the phrases.
    Gives the key back, in half notes from C."""
    luck = np.random.default_rng(seed)
    shift, order = int(luck.integers(-3, 4)), ORDERS[luck.integers(len(ORDERS))]
    first, second = BANDS[name]
    last = int(seconds / BEAT + .001) - 1
    home = last - 1                         # the end: the first chord once more, and its lowest note on the last beat
    change = home if turn is None else min(max(round(turn / BEAT), 0), home)
    ending = second if change < home else first
    made = {}                               # every note is made once

    def sound(table, what, beat, loud, *note):
        maker, own, side = table[what]
        if (what, *note) not in made:
            made[what, *note] = maker(*note)
        put(track, made[what, *note], beat * BEAT, own * loud, side)

    def note(what, pitch, beat, loud):
        sound(INSTRUMENTS, what, beat, loud, pitch + shift)

    for start, stop, p, five in ((0, change, first, ending["five"]), (change, home, second, second["five"])):
        steps = len(p["bass"][1])
        for step in range((stop - start) * 2):
            bar, eighth = divmod(step, steps)
            beat = start + step / 2 + (p["swing"] if step % 2 else 0)
            leading = start + step // 2 >= stop - 2         # the last two beats lead to what comes next
            low, chord = five if leading else p["chords"][bar % 4]
            loud = p["loud"]
            what, pattern = p["bass"]
            if pattern[eighth] != "." or leading and step % 2 == 0:
                fifth = 7 if pattern[eighth] == "5" and (low + 7) % 12 in [n % 12 for n in chord] else 0
                note(what, low + fifth, beat, loud * (.6 if pattern[eighth] == "." else 1))
            what, pattern = p["comp"]
            if pattern[eighth] != ".":
                for n in chord if pattern[eighth] == "x" else (chord[int(pattern[eighth])],):
                    note(what, n + 12, beat, loud * (.6 if pattern[eighth] == "x" else 1))
            for drum, pattern in p["drums"].items():
                if pattern[eighth] == "x":
                    sound(DRUMS, drum, beat, loud * (.7 if eighth % 2 else 1))
            if p["pad"] and eighth == 0:
                for n in chord:
                    note("strings", n, beat, loud * p["pad"])
            for x, n in () if leading else p[order[bar // 4 % 4]][bar % 4]:
                if x * 2 == eighth:
                    for what in p["lead"]:
                        note(what, n, beat, loud)

    low, chord = ending["chords"][0]
    note(ending["bass"][0], low, home, ending["loud"])
    note(ending["bass"][0], low, last, ending["loud"])
    for n in chord:
        for what in (ending["comp"][0], *ending["lead"]):
            note(what, n + 12, home, .6 * ending["loud"])
    return HOME[name] + shift


SONGS = {"sneak": sneak, **{name: functools.partial(play, name) for name in BANDS}}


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


def background(name):
    """One place's recording, mono: the user's own one first. None, or it can't be read = amb_room: theirs, the studio's, and if
    even that is gone the soft air. It never stops a video."""
    for path in (sfx.path_for(name), sfx.path_for("amb_room"), sfx.builtin_file("amb_room")):
        try:
            y, sr = sf.read(sfx.seamless(path), always_2d=True) if path else ([], SR)
            if len(y):
                return at_mix_rate(y.mean(1), sr)
        except sf.LibsndfileError as e:
            print(f"  (can't be read: {e})")
        print(f"  (no background for {name} in {path.name if path else 'the studio'})")
    return noise(20 * SR, 150, 900) * .018 / PLACE


def recorded(name, turn, long=None):
    """(one recording, mono, its loudest tenth of a second at 1, the second in it that lies on the cue). long: seconds of one that goes on,
    even loud at 1. None when it isn't there: a sound less, never a video less."""
    for path in (sfx.path_for(name, turn), sfx.builtin_file(name, turn)):           # the user's own one first
        try:
            y, sr = sf.read(sfx.seamless(path) if long else path, always_2d=True) if path else ([], SR)
        except sf.LibsndfileError:
            continue
        if len(y) and np.abs(y).max() > 1e-4:
            break
    else:
        print(f"  (no sound called {name})")
        return None
    y = at_mix_rate(y.mean(1), sr)
    if long:
        y = np.resize(y, max(1, int(long * SR)))
        return fade(y / rms(y), .3, .3), 0
    w = np.ones(SR // 10) / (SR // 10)
    loud = np.sqrt(np.convolve(y ** 2, w, "same").clip(0))
    hit = int(np.abs(y).argmax())
    start = max(0, hit - int(LEAD * SR))
    return fade(y[start:] / loud.max(), .02 if start else .002, .03), (hit - start) / SR


def backgrounds(count, places):
    """Every place's background from its start to the next one's, without a hole: the same one goes on over a cut, two
    different ones glide into each other. Each recording runs on all the time, heard or not: coming back isn't its start again."""
    track, parts = np.zeros(count), []
    for name, start, _ in sorted(places, key=lambda p: p[1]):
        a = max(0, round(start * SR)) if parts else 0
        if a < count and (not parts or parts[-1][0] != name):
            parts.append((name, a))
    for i, (name, a) in enumerate(parts):
        b = parts[i + 1][1] if i + 1 < len(parts) else count
        n = min(int(GLIDE * SR), count - b)
        y = background(name)
        x = np.resize(np.roll(y, -(a % len(y))), b + n - a)
        up = np.sin(np.linspace(0, np.pi / 2, int(GLIDE * SR)))[:len(x)]
        if i:
            x[:len(up)] *= up
        if n:
            x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n))
        track[a:b + n] += x
    return track[:, None] * PLACE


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
    song, turn = job.get("song", "sneak"), job.get("turn")
    if song is not None and song not in SONGS:
        sys.exit(f"Skit sound: there is no song called {song}")
    for cue in job["cues"]:
        if cue["sound"] not in SOUNDS and cue["sound"] not in RECORDED:
            sys.exit(f"Skit sound: there is no sound called {cue['sound']}")
    for key, _, start in job["voices"]:
        if not 0 <= start < job["seconds"]:
            sys.exit(f"Skit sound: the line {key} starts outside the video")
    voices = [(key, *read_voice(work / wav), start) for key, wav, start in job["voices"]]

    count = round(job["seconds"] * SR)
    music, effects, voice = (np.zeros((count, 2)) for _ in range(3))
    key = song and SONGS[song](music, job["seconds"], turn, job.get("seed", 0)) or 0
    played = Counter()
    for cue in sorted(job["cues"], key=lambda c: c["t"]):
        if cue["sound"] in RECORDED:
            take = recorded(cue["sound"], played[cue["sound"]], cue.get("long"))
            played[cue["sound"]] += 1
            if take:
                put(effects, take[0], max(0, cue["t"] - take[1]), cue["loud"], cue["side"])
            continue
        maker, *numbers = SOUNDS[cue["sound"]]
        if cue["sound"] in LASTS:
            numbers.append(max(.1, cue["long"]))
        if maker in (chime, confetti):
            numbers[0] = key
        put(effects, maker(*numbers), cue["t"], cue["loud"], cue["side"])
    places = job.get("places")
    air = backgrounds(count, places) if places else noise(count, 150, 900)[:, None] * .018
    for _, y, sr, start in voices:
        put(voice, at_mix_rate(levelled(y), sr), start)

    duck = ducking(count, [(start, start + len(y) / sr) for _, y, sr, start in voices])
    if places:
        air = air * (.5 + .5 * duck)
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
