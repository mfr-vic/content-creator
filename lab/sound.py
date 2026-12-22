"""Stage 3: the tools the music is made with. Sound effects are recordings: see sfx.py."""
import numpy as np

SR = 24000
rng = np.random.default_rng(1845)


def t(d):
    return np.arange(int(d * SR)) / SR


def add(bed, at, sig, gain=1.0):
    i = int(at * SR)
    if 0 <= i < len(bed):
        n = min(len(sig), len(bed) - i)
        bed[i:i + n] += sig[:n] * gain


def smooth(x, n):
    c = np.cumsum(np.concatenate([np.zeros(n), x]))
    return (c[n:] - c[:-n]) / n


def felt(f, d=5.0):
    x = t(d)
    return sum(a * np.sin(2 * np.pi * f * k * x) * np.exp(-x * (0.8 + 0.7 * k)) for k, a in ((1, 1), (2, .35), (3, .12))) * np.minimum(1, x / .012)


def dull(x, n=9):
    return smooth(smooth(x, n), n)


def fade(x, a=.08, b=.08):
    n, m = min(len(x), int(a * SR)), min(len(x), int(b * SR))  # a very short clip fades all the way
    x[:n] *= np.linspace(0, 1, n)
    x[-m:] *= np.linspace(1, 0, m)
    return x
