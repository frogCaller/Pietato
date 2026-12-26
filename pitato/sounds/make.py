#!/usr/bin/env python3
"""The Soundboard's own sounds, made here: every one of them is worked out from sums in this file (sines, noise,
envelopes), so nothing in them is anyone else's recording. Run it to make them again:

    python3 pitato/sounds/make.py            (into this folder; needs numpy)

They're 48 kHz, 16-bit, one channel: what the Soundboard plays as it is (pitato/soundplay.py). CREDITS.txt says
whose they are (nobody's: CC0)."""
import os
import sys
import wave

import numpy as np

RATE = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
TAU = 2 * np.pi


# ---- what they're made with ---------------------------------------------------------------------------------------
def secs(n):
    """n seconds of time, a sample at a time."""
    return np.arange(int(round(RATE * n))) / RATE


def hiss(n, rng):
    return rng.uniform(-1.0, 1.0, int(n))


def band(x, low=None, high=None, soft=0.2):
    """x with only what's between low and high Hz left (either may be None), its edges this soft (of the edge's Hz)."""
    spec = np.fft.rfft(x)
    hz = np.fft.rfftfreq(len(x), 1 / RATE)
    gain = np.ones(len(hz))
    if low:
        gain *= 1 / (1 + np.exp(-(hz - low) / (soft * low)))
    if high:
        gain *= 1 / (1 + np.exp((hz - high) / (soft * high)))
    return np.fft.irfft(spec * gain, len(x))


def swell(n, up, down, hold=1.0):
    """An envelope n samples long: up in `up` seconds, down in `down` at its end, `hold` in between."""
    env = np.full(int(n), float(hold))
    a, d = min(int(up * RATE), int(n)), min(int(down * RATE), int(n))
    if a:
        env[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if d:
        env[-d:] *= np.cos(np.linspace(0, np.pi / 2, d)) ** 2
    return env


def turn(hz):
    """Where a wave is in its turn, sample by sample, for a pitch that may change (hz: a number or an array)."""
    return TAU * np.cumsum(np.broadcast_to(hz, np.shape(hz) or (1,)).astype(float)) / RATE


def after(parts, n=None):
    """Sounds laid down each at its own time: [(seconds in, the sound)...], as long as the last one ends."""
    n = n or max(int(at * RATE) + len(x) for at, x in parts)
    out = np.zeros(n)
    for at, x in parts:
        i = int(at * RATE)
        out[i:i + len(x)] += x[:max(0, n - i)]
    return out


def loud(x, peak=0.89, tail=0.05):
    """As loud as `peak` at its loudest, starting at nothing and dying away over its last `tail` seconds (no click,
    and nothing cut off short)."""
    x = x - np.mean(x)
    x = x * swell(len(x), 0.003, min(tail, len(x) / RATE / 2))
    return x * (peak / max(1e-9, np.abs(x).max()))


def squash(x, hard=1.5):
    """Its peaks pressed down a little (a bit of grit, as a loud thing has)."""
    return np.tanh(x * hard / max(1e-9, np.abs(x).max()))


# ---- the drums ----------------------------------------------------------------------------------------------------
def kick(rng, low=48.0, drop=130.0, ring=0.18, n=0.45):
    t = secs(n)
    ph = turn(low + drop * np.exp(-t / 0.03))
    body = (np.sin(ph) + 0.4 * np.sin(2 * ph) * np.exp(-t / 0.08)) * np.exp(-t / ring)   # (its overtone: a small
    tap = band(hiss(len(t), rng), 1200, 5000) * np.exp(-t / 0.006) * 0.6                 #  speaker has no bass)
    return squash(body + tap, 1.4)


def snare(rng, n=0.3):
    t = secs(n)
    skin = np.sin(turn(185 + 60 * np.exp(-t / 0.02))) * np.exp(-t / 0.06) + 0.5 * np.sin(TAU * 330 * t) * np.exp(-t / 0.04)
    wires = band(hiss(len(t), rng), 1400, 9500) * np.exp(-t / 0.085)
    return squash(0.55 * skin + 0.9 * wires, 1.3)


def metal(t):
    """The six clashing tones a drum machine's cymbals are made of."""
    return sum(np.sign(np.sin(TAU * hz * t + k)) for k, hz in enumerate((205.3, 304.4, 369.6, 522.7, 540.0, 800.0)))


def hat(rng, ring=0.03, n=0.12):
    t = secs(n)
    return band(metal(t) + 2.0 * hiss(len(t), rng), 6200, 12500) * np.exp(-t / ring)


def clap(rng, n=0.36):
    t = secs(n)
    hands = sum(np.where(t >= at, np.exp(-(t - at) / 0.006), 0.0) for at in (0.0, 0.011, 0.023))
    hands = hands + np.where(t >= 0.03, 0.8 * np.exp(-(t - 0.03) / 0.07), 0.0)
    return band(hiss(len(t), rng), 800, 4200) * hands


def tom(rng, low=105.0, n=0.5):
    t = secs(n)
    ph = turn(low + 70 * np.exp(-t / 0.05))
    return squash((np.sin(ph) + 0.35 * np.sin(2 * ph) * np.exp(-t / 0.1)) * np.exp(-t / 0.2)
                  + 0.35 * band(hiss(len(t), rng), 900, 4000) * np.exp(-t / 0.012), 1.2)


def cowbell(rng, n=0.45):
    t = secs(n)
    ring = band(np.sign(np.sin(TAU * 540 * t)) + np.sign(np.sin(TAU * 800 * t)), 450, 3400)
    return ring * (0.8 * np.exp(-t / 0.05) + 0.3 * np.exp(-t / 0.25))


def crash(rng, n=1.6, ring=0.45):
    t = secs(n)
    wash = band(0.6 * metal(t) + 3.0 * hiss(len(t), rng), 3000, 13500) * (np.exp(-t / ring) + 0.6 * np.exp(-t / 0.03))
    return squash(wash, 1.6)


# ---- the calm bank ------------------------------------------------------------------------------------------------
# Soft things, struck, plucked or held, and all in one key (C, its five-note scale: C D E G A), so any of them sound
# right together. Each is a few overtones added up, every one dying away at its own pace: nothing in them is sharp.
C3, G3, C4, E4, A4, D5, G5 = 130.81, 196.0, 261.63, 329.63, 440.0, 587.33, 783.99


def rung(hz, n, parts, rise=0.002):
    """Something struck or plucked, ringing for n seconds: its overtones (each: times the note or a list of them, how
    loud, seconds to die away to a third or so), softer the higher they are, none above 9 kHz; in over `rise`."""
    t = secs(n)
    out = np.zeros(len(t))
    for ratio, how, ring in parts:
        if hz * ratio < 9000.0:
            out += how / (1 + (hz * ratio / 5000.0) ** 2) * np.sin(TAU * hz * ratio * t) * np.exp(-t / ring)
    a = min(len(t), int(rise * RATE))
    out[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    return out


def sooner(hz):
    """How much sooner a higher note dies away than middle C (a lower one: later)."""
    return (C4 / hz) ** 0.35


def kalimba(rng, hz=A4, n=1.8):
    """A metal tine: nearly pure, with a short high ting as it's let go."""
    k = sooner(hz)
    return rung(hz, n, ((1, 1.0, 0.8 * k), (2, 0.1, 0.35 * k), (3, 0.04, 0.2 * k), (6.27, 0.12, 0.06 * k)))


def marimba(rng, hz=C4, n=1.3):
    """A wooden bar: the note, and a knock two octaves up that's gone at once."""
    k = sooner(hz)
    return rung(hz, n, ((1, 1.0, 0.42 * k), (2, 0.04, 0.2 * k), (4, 0.22, 0.08 * k), (10, 0.05, 0.025 * k)))


def soft_bell(rng, hz=G5, n=2.4):
    """A small bell: its overtones a little out of tune, two pairs of them beating slowly."""
    k = sooner(hz)
    return rung(hz, n, ((1, 1.0, 1.0 * k), (1 + 0.6 / hz, 0.3, 1.0 * k), (2, 0.4, 0.55 * k),
                        (2 + 0.9 / hz, 0.1, 0.55 * k), (2.76, 0.2, 0.32 * k), (4.07, 0.09, 0.2 * k),
                        (5.4, 0.035, 0.12 * k)))


def glass(rng, hz=D5, n=3.0):
    """A wet finger round a glass's rim: slow to speak, long, shimmering."""
    k = sooner(hz)
    return rung(hz, n, ((1, 1.0, 1.3 * k), (1 + 0.4 / hz, 0.4, 1.3 * k), (2.003, 0.18, 0.8 * k), (3.01, 0.07, 0.5 * k),
                        (4.2, 0.03, 0.2 * k)), rise=0.03)


def pluck(rng, hz=E4, n=1.9):
    """A string plucked a quarter of the way along: its higher overtones gone first."""
    k = sooner(hz)
    return rung(hz, n, [(j * np.sqrt(1 + 0.00025 * j * j), np.sin(j * np.pi * 0.28) / j ** 1.1,
                         0.9 * k / (1 + 0.45 * j)) for j in range(1, 15)])


def pad(rng, notes=(C3, G3, E4), n=3.6):
    """A chord held softly: each note three times over, a few cents apart, coming up slowly and going as slowly."""
    t = secs(n)
    out = np.zeros(len(t))
    for hz, how in zip(notes, (1.0, 0.8, 0.6)):
        for cents in (-6.0, 0.0, 7.0):
            f = hz * 2.0 ** (cents / 1200.0)
            out += how * sum(a * np.sin(TAU * f * j * t + j * cents)
                             for j, a in ((1, 1.0), (2, 0.32), (3, 0.12), (4, 0.05)))
    return out * swell(len(t), 0.35, 1.5) * np.exp(-t / 3.0)


def bowl(rng, hz=G3, n=4.0):
    """A singing bowl, struck with a soft stick: a deep note, and overtones that aren't its own as a string's are
    (a bowl's: here an octave and a fourth up, and that again, so they're in the key too), each one two a hair
    apart, so it swells and sinks as it rings."""
    return rung(hz, n, ((1, 1.0, 2.6), (1 + 0.55 / hz, 0.6, 2.6), (8 / 3, 0.18, 1.7), (8 / 3 + 0.9 / hz, 0.1, 1.7),
                        (16 / 3, 0.08, 0.9), (16 / 3 + 1.4 / hz, 0.04, 0.9), (8, 0.03, 0.45)), rise=0.012)


def chime(rng, n=3.7):
    """Wind chimes: a few tubes of the scale touched one after another, each when the wind likes, some harder."""
    tubes = (1046.5, 1174.66, 1318.51, 1567.98, 1760.0, 2093.0)
    at, parts = 0.0, []
    for k in rng.permutation(len(tubes)):
        hz = tubes[k]
        ring = rung(hz, n - at, ((1, 1.0, 0.9), (1 + 1.1 / hz, 0.3, 0.9), (2.76, 0.3, 0.4), (5.4, 0.1, 0.18),
                                 (8.93, 0.03, 0.09)), rise=0.001)
        parts.append((at, rng.uniform(0.45, 1.0) * ring))
        at += rng.uniform(0.14, 0.5)
    return after(parts, int(n * RATE))


# ---- all of them: the file each goes in, how it's made, how loud ---------------------------------------------------
SOUNDS = (   # (each: its dice, its name, how it's made, how loud)
    (1008, "Kick", kick, 0.89), (1009, "Snare", snare, 0.89), (1010, "Hi-hat", hat, 0.7),
    (1011, "Open hat", lambda rng: hat(rng, ring=0.22, n=0.6), 0.7), (1012, "Clap", clap, 0.85),
    (1013, "Tom", tom, 0.89), (1014, "Cowbell", cowbell, 0.8), (1015, "Crash", crash, 0.8),
    (1024, "Kalimba", kalimba, 0.47), (1025, "Marimba", marimba, 0.8), (1026, "Bell", soft_bell, 0.36),
    (1027, "Glass", glass, 0.32), (1028, "Pluck", pluck, 0.72), (1029, "Pad", pad, 0.65), (1030, "Bowl", bowl, 0.72),
    (1031, "Chime", chime, 0.34),
)   # (the calm ones: each about as loud to the ear as the drums, and softer)
TAILS = {"Kick": 0.12, "Tom": 0.14, "Cowbell": 0.12, "Crash": 0.3, "Open hat": 0.12, "Kalimba": 0.3, "Marimba": 0.15,
         "Bell": 0.5, "Glass": 0.6, "Pluck": 0.3, "Pad": 0.3, "Bowl": 0.9,
         "Chime": 0.7}                                 # (the ones that ring on: their last moments die away this long)


def make(folder=HERE):
    os.makedirs(folder, exist_ok=True)
    made = []
    for dice, name, how, peak in SOUNDS:
        x = loud(how(np.random.default_rng(dice)), peak, TAILS.get(name, 0.05))   # (each from its own dice: made
                                                                                  #  again, it's the same)
        pcm = np.round(x * 32767).astype("<i2")
        path = os.path.join(folder, name + ".wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm.tobytes())
        made.append((name, len(pcm) / RATE, os.path.getsize(path)))
    return made


if __name__ == "__main__":
    for name, length, size in make(sys.argv[1] if len(sys.argv) > 1 else HERE):
        print(f"{name + '.wav':16} {length:5.2f} s  {size / 1024:6.0f} KB")
