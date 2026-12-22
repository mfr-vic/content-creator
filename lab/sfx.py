"""Sound effects: recordings from sounds/, each with its maker and terms written down in sounds/sounds.json."""
import hashlib
import json

import numpy as np
import scipy.signal as sg
import soundfile as sf

from . import ROOT, sound

FOLDER = ROOT / "sounds"
FREE, CREDIT, VIDEO_ONLY = {"CC0-1.0", "public-domain"}, {"CC-BY-3.0", "CC-BY-4.0"}, "video-only"
_kept, _used = {}, []


class Refused(Exception):
    pass


def ledger():
    return json.loads((FOLDER / "sounds.json").read_text("utf-8"))["sounds"]


def check(x):
    """Raise Refused unless the entry may be used in a video that earns money."""
    name = x.get("file", "?")
    if x.get("rights") not in FREE | CREDIT | {VIDEO_ONLY}:
        raise Refused(f"{name}: '{x.get('rights')}' does not allow this use, or is unknown")
    for field in ("title", "creator", "page", "sha256"):
        if not x.get(field):
            raise Refused(f"{name}: no {field} recorded")
    if x["rights"] == VIDEO_ONLY and not name.startswith("local/"):
        raise Refused(f"{name}: these terms allow the sound in a video but not the file in a public project. Keep it in sounds/local/")
    return x


def denoise(a, floor=-14):
    """Spectral gate: what is in the quietest tenth of each frequency is background, and is turned down."""
    _, _, z = sg.stft(a, nperseg=512, noverlap=384)
    mag = np.abs(z)
    back = np.percentile(mag, 12, axis=1, keepdims=True)
    keep = np.clip((mag - 1.5 * back) / (mag + 1e-9), 10 ** (floor / 20), 1)
    for k in (-1, 1):  # smooth over time, or what is left warbles
        keep = np.maximum(keep, .6 * np.roll(keep, k, axis=1))
    return sg.istft(z * keep, nperseg=512, noverlap=384)[1][:len(a)].astype("float32")


def load(file):
    """One recording: cut to the part in use, and brought to the same loudness as all the others."""
    if file not in _kept:
        x = check(next((x for x in ledger() if x["file"] == file), dict(file=file)))
        raw = (FOLDER / file).read_bytes()
        if hashlib.sha256(raw).hexdigest() != x["sha256"]:
            raise Refused(f"{file}: the file does not match its recorded checksum")
        a, sr = sf.read(FOLDER / file, dtype="float32", always_2d=True)
        lo, hi = x.get("use", (0, len(a) / sr))
        a = a[int(lo * sr):int(hi * sr)].mean(axis=1)
        k = np.gcd(sound.SR, sr)
        a = sg.sosfilt(sg.butter(2, 45, "hp", fs=sound.SR, output="sos"), sg.resample_poly(a, sound.SR // k, sr // k))
        loud = np.sqrt(np.convolve(a ** 2, np.ones(1920) / 1920, "same").max())  # its loudest 80 ms
        if x.get("denoise"):  # field recordings with something going on behind them
            a = denoise(a)
        long = len(a) > 3 * sound.SR
        _kept[file] = sound.fade(a * min(.25 / loud, 1.3 / np.abs(a).max()), .4 if long else .002, .9 if long else .02)
    _used.append(file)
    return _kept[file].copy()


def together(*parts):
    """[(file, seconds later, loudness)] as one sound."""
    parts = [(load(f), at, gain) for f, at, gain in parts]
    a = np.zeros(max(int(at * sound.SR) + len(x) for x, at, _ in parts))
    for x, at, gain in parts:
        sound.add(a, at, x, gain)
    return a


def shower(files, count, gap, seed=5):
    """Many small ones, never quite evenly."""
    r = np.random.default_rng(seed)
    return together(*[(files[k * 3 % len(files)], k * gap * r.uniform(.7, 1.3), r.uniform(.4, 1)) for k in range(count)])


GLASS, POPS = [f"glass_0{n}.ogg" for n in (1, 2, 4, 5)], [f"pop_{n}.wav" for n in (1, 2, 3)]
PLOPS = [[("plop_01.ogg", 0, 1.2), ("drops_01.ogg", .01, .6)], [("plop_02.ogg", 0, 1), ("drops_02.ogg", .02, .45)]]  # a stone goes in, then the water settles
SOUNDS = {
    "crunch": lambda: together(("wood_breaking_01.ogg", 0, 1), ("wood_hit_05.ogg", 0, .8), ("wood_cracking_03.ogg", .34, .5), ("wood_cracking_03.ogg", .55, .3)),
    "plop": lambda: together(*PLOPS[sum(f.startswith("plop") for f in _used) % 2]),  # two takes, in turn
    "poof": lambda: load("poof.wav"), "splash": lambda: load("big_splash.ogg"), "waves": lambda: load("waves.ogg"), "wind": lambda: load("wind.ogg"), "thunder": lambda: load("thunder.ogg"),
    "crackle": lambda: load("fire.ogg"), "crickets": lambda: load("cricket.ogg"), "flap": lambda: load("wings.ogg"), "caw": lambda: load("crow.ogg"), "gulls": lambda: load("gulls.ogg"),
    "quack": lambda: together(("duck.ogg", 0, 1), ("duck.ogg", .27, .8)), "whoosh": lambda: load("whoosh.ogg"), "rewind": lambda: load("vhs.ogg"), "thud": lambda: load("wood_hit_05.ogg"),
    "ticks": lambda: together(*[("clock.ogg", k * .31, 1 - k * .08) for k in range(6)]), "clinks": lambda: shower(GLASS, 9, .07), "pops": lambda: shower(POPS, 16, .07),
    "pop": lambda: load("pop_1.wav"), "ding": lambda: load("ding.wav"), "fanfare": lambda: load("fanfare.wav"), "slide": lambda: load("fall.wav"),
}


def play(name):
    """A sound by the name used in scripts, or any file you have added, without its ending."""
    if name in SOUNDS:
        return SOUNDS[name]()
    for x in ledger():
        if x["file"].removeprefix("local/").rsplit(".", 1)[0] == name:
            return load(x["file"])
    raise KeyError(f"No sound called '{name}'. Add it to sounds/ and to sounds/sounds.json")


def known():
    return set(SOUNDS) | {x["file"].removeprefix("local/").rsplit(".", 1)[0] for x in ledger()}


def taken():
    """Which files this film used, for its credits. Starts a new list."""
    files = sorted(set(_used))
    _used.clear()
    return files


def credits(files):
    """(the lines a licence demands, a thank-you to everyone else)"""
    rows = [x for x in ledger() if x["file"] in files]
    must = [f"\"{x['title']}\" by {x['creator']}, {x['rights'].replace('CC-BY-', 'CC BY ')}, shortened: {x['page']}" for x in rows if x["rights"] in CREDIT]
    return must, sorted({x["creator"] for x in rows if x["rights"] not in CREDIT}, key=str.lower)
