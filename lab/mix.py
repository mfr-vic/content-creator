"""Stage 4: the mix. A film says when a sound happens; this decides how loud it may be, next to the voice.

Levels are in decibels against the voice. A sound has one ceiling while somebody is talking and a higher one
in a gap, and slides between them, so it steps back when the next line starts. The loudness a script asks
for can make a sound quieter than its ceiling, never louder.
"""
import numpy as np
import scipy.signal as sg

from . import sound

SR = sound.SR
BEDS = {"waves", "wind", "crackle", "crickets"}  # weather and places: they run on, they are not events
WATER = {"splash", "plop", "thunder", "quack"}  # broad or sharp enough to bury a sentence
#           (while talking, in a gap)
CEILING = dict(bed=(-28, -21), water=(-18, -10), effect=(-14, -7), beat=(-4, -2))


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-9))


def amp(d):
    return 10 ** (np.asarray(d) / 20)


def speaking(voice):
    """0 in a gap, 1 under speech. It gets out of the way in 50 ms, a little early, and comes back over 350 ms."""
    step = SR // 100
    loud = np.array([np.sqrt(np.mean(voice[i:i + step] ** 2)) for i in range(0, len(voice), step)])
    on = (loud > .1 * np.percentile(loud[loud > 1e-4], 90)) if (loud > 1e-4).any() else loud > 1
    on = np.convolve(on, np.ones(9), "same") > 0  # start 40 ms early, and do not breathe between syllables
    out, v = np.zeros(len(on)), 0.
    for i, x in enumerate(on):
        v += (x - v) * (.6 if x > v else .085)
        out[i] = v
    return np.interp(np.arange(len(voice)), np.arange(len(out)) * step, out)


def level(voice):
    """How loud the voice is while it is speaking."""
    loud = voice[np.abs(voice) > .01]
    return float(np.sqrt(np.mean(loud ** 2))) if len(loud) else .12


def carve(a, top=5200, dip=2300, cut=-6.0):
    """Equalisation: take the hiss off the top and dip the band where consonants live, so words come through."""
    a = sg.sosfilt(sg.butter(2, top, "lp", fs=SR, output="sos"), a)
    A, w = 10 ** (cut / 40), 2 * np.pi * dip / SR  # a peaking filter (R. Bristow-Johnson's cookbook), Q = 0.8
    alpha = np.sin(w) / 1.6
    b, c = np.array([1 + alpha * A, -2 * np.cos(w), 1 - alpha * A]), np.array([1 + alpha / A, -2 * np.cos(w), 1 - alpha / A])
    return sg.lfilter(b / c[0], c / c[0], a)


def looped(a, n, cross=1.0):
    """A recording for as long as it is needed, each pass crossfading into the next at equal power."""
    x = min(int(cross * SR), len(a) // 3)
    up = np.sin(np.linspace(0, np.pi / 2, x))
    out, at = np.zeros(n + len(a)), 0
    body = a.copy()
    body[:x] *= up
    body[-x:] *= up[::-1]
    while at < n:
        out[at:at + len(a)] += body
        at += len(a) - x
    out[:x] = a[:x] if n > x else out[:x]
    return out[:n]


def repitch(a, ratio):
    """Higher and shorter above 1, lower and longer below it."""
    return a if ratio == 1 else np.interp(np.arange(0, len(a) - 1, ratio), np.arange(len(a)), a)


class Mix:
    def __init__(self, voice):
        self.voice, self.talk, self.ref = voice, speaking(voice), level(voice)
        self.events, self.beds, self.seen = [], {}, {}

    def add(self, at, name, sig, gain=1.0, beat=False):
        at = max(0., at)
        if name in BEDS and not beat:
            self.beds.setdefault(name, []).append((at, at + len(sig) / SR, gain, sig))
            return
        if at >= len(self.voice) / SR:
            print(f"Left out '{name}': {at:.1f} s is after the end of the film")
            return
        k = self.seen[name] = self.seen.get(name, -1) + 1
        sig = repitch(sig, (1, 1.05, .95, 1.02, .97)[k % 5])  # the same file twice should not sound like the same file
        kind = "beat" if beat else "water" if name in WATER else "effect"
        self.events.append((at, name, carve(sig, 7000, 2500, -4) if name in WATER else sig, gain, kind))

    def ceiling(self, kind, a, b):
        talk, gap = CEILING[kind]
        return gap + (talk - gap) * self.talk[a:b]

    def event(self, at, sig, gain, kind):
        """(first sample, the sound as it will be heard)"""
        a = int(at * SR)
        x = sig[:len(self.voice) - a] * gain
        if not len(x):
            return a, x
        hop = min(len(x), int(.08 * SR))
        peak = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same").max())  # its loudest 80 ms
        over = db(peak / self.ref) - self.ceiling(kind, a, a + len(x))
        return a, x * amp(-np.maximum(over, 0))

    def bed(self, spans):
        """Overlapping or nearly touching spans of one place become one long take, never two on top of each other."""
        out, spans = np.zeros(len(self.voice)), sorted(spans, key=lambda s: s[0])
        joined = [list(spans[0])]
        for s in spans[1:]:
            if s[0] <= joined[-1][1] + 1.5:
                joined[-1][1] = max(joined[-1][1], s[1])
            else:
                joined.append(list(s))
        for start, end, _, sig in joined:
            a, b = int(start * SR), min(len(out), int(end * SR))
            if b - a < SR // 2:
                continue
            x = looped(carve(sig), b - a)
            x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * self.ref * amp(self.ceiling("bed", a, b))
            out[a:b] += sound.fade(x, min(.8, (b - a) / SR / 3), min(1.4, (b - a) / SR / 2))
        return out

    def render(self, music=None):
        out = self.voice.copy()
        if music is not None:
            out += sound.fade(music * amp(-4 * self.talk), .25, 2.0)  # ducked under speech, faded at both ends
        for spans in self.beds.values():
            out += self.bed(spans)
        for at, _, sig, gain, kind in self.events:
            a, x = self.event(at, sig, gain, kind)
            out[a:a + len(x)] += x
        return sound.fade(out, .03, .5)
