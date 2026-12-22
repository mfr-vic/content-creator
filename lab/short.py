"""What the short formats share: captions that land on the word, a place for each sound, and the finished file."""
import json
import re
import subprocess

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

from . import DIST, ROOT, WORK, render, sfx, sound, voice

SR, FPS, W, H = voice.SR, render.FPS, render.W, render.H


def script(slug):
    try:
        film = json.loads((ROOT / "films" / f"{slug}.json").read_text("utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"films/{slug}.json is not valid JSON: {e}")
    default = dict(voice="af_heart", speed=1.06, range=1.12)
    return {**film, "voice": {**default, **film.get("voice", {})}, "slug": slug}


def scaled(layer, k):
    """The same picture, larger or smaller about its own middle."""
    h, w = layer.a.shape[:2]
    out = object.__new__(render.Layer)
    size = (max(1, round(w * k)), max(1, round(h * k)))
    out.bgr, out.a = cv2.resize(layer.bgr, size, interpolation=cv2.INTER_LINEAR), cv2.resize(layer.a, size, interpolation=cv2.INTER_LINEAR)
    out.x, out.y = layer.x - (size[0] - w) // 2, layer.y - (size[1] - h) // 2
    x0, y0, x1, y1 = max(0, -out.x), max(0, -out.y), max(0, out.x + size[0] - W), max(0, out.y + size[1] - H)
    out.bgr, out.a = out.bgr[y0:size[1] - y1, x0:size[0] - x1].copy(), out.a[y0:size[1] - y1, x0:size[0] - x1].copy()
    out.x, out.y = out.x + x0, out.y + y0
    return out


class Captions:
    """One to three words at a time, on the exact moment they are said, with a small bounce."""

    def __init__(self, face, size, y, most=3, letters=13, slant=0.0, upper=True, tilt=0):
        self.face, self.size, self.y, self.most, self.letters, self.slant, self.upper = face, size, y, most, letters, slant, upper
        self.items, self.spoken = [], []

    def picture(self, word, colour):
        lay = render.text(word, self.face, self.size, self.y - self.size * .66, colour, 1000, 40, True, max(6, self.size // 10), False)
        if self.slant:
            im = np.dstack([lay.bgr[:, :, ::-1], lay.a[:, :, 0]])
            h, w = im.shape[:2]
            im = cv2.warpAffine(im, np.float32([[1, -self.slant, self.slant * h / 2], [0, 1, 0]]), (w, h), flags=cv2.INTER_LINEAR)
            lay = render.Layer(im, lay.x, lay.y)
        return lay

    def add(self, words, colour=(255, 255, 255), stress=(), accent=(255, 226, 40)):
        """words: [(word, start, end)] in film time. stress: indexes said with weight, drawn in the accent colour alone."""
        for i in range(0, len(words), 8):
            g = words[i:i + 8]
            self.spoken.append((g[0][1], g[-1][2], " ".join(w[0] for w in g)))
        i = 0
        while i < len(words):
            g, hot = [words[i]], i in stress
            while not hot and len(g) < self.most and g[-1][0].rstrip('"')[-1] not in ".,!?:" and i + len(g) < len(words) and i + len(g) not in stress and len(" ".join(w[0] for w in g + [words[i + len(g)]])) <= self.letters:
                g.append(words[i + len(g)])
            i += len(g)
            s = " ".join(w[0] for w in g).strip('".,:').replace('."', "").replace("...", "")
            nxt = words[i][1] if i < len(words) else 1e9
            self.items.append((g[0][1] - .03, min(nxt - .03, g[-1][2] + .30), self.picture(s.upper() if self.upper else s, accent if hot else colour), {}))

    def line(self, words, stress=()):
        """A line with sounds in it. The sounds go into the subtitle file, for people who cannot hear them, and not on the picture."""
        said = [w for w in words if w[0][0] != "["]
        self.add(said, stress=stress)
        if len(said) < len(words):  # subtitles have to break where the sound falls
            del self.spoken[len(self.spoken) - -(-len(said) // 8):]
            part = []
            for w in [*words, None]:
                if w is None or w[0][0] == "[" or len(part) == 8:
                    if part:
                        self.spoken.append((part[0][1], part[-1][2], " ".join(x[0] for x in part)))
                    part = []
                if w and w[0][0] == "[":
                    self.spoken.append((w[1], w[2], w[0]))
                elif w:
                    part.append(w)

    def on(self, f, t):
        for a, b, lay, made in self.items:
            if a <= t < b:
                n = round((t - a) * FPS)
                k = {0: .80, 1: 1.07, 2: 1.03}.get(n, 1)
                if k not in made:
                    made[k] = scaled(lay, k) if k != 1 else lay
                made[k].on(f)
                return


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def leaned(line):
    """Which words of a directed line carry the weight."""
    return [i for i, m in enumerate(voice.directions(line)[1]) if m["lean"]]


def loudness(wav):
    """Measured once, then one fixed gain: automatic levelling would pump the quiet parts up between words."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])


def join(silent, wav, out):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", wav, "-c:v", "copy", "-af", f"aresample=48000,volume={-14 - loudness(wav):.2f}dB,alimiter=limit=0.72:level=false",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", out], check=True)


def finish(slug, silent, mix, spoken, seconds, used=(), credit=None, cover=1.0, more=None):
    """Join sound to picture, then write the cover, the captions and the posting package."""
    heard = sfx.taken()
    if render.BOARD is not None:
        folder = WORK / "board" / slug
        sf.write(folder / "sound.wav", np.clip(mix, -1, 1), SR)
        (folder / "words.json").write_text(json.dumps(dict(seconds=seconds, spoken=spoken)))
        return
    out = DIST / slug
    out.mkdir(parents=True, exist_ok=True)
    wav = WORK / f"{slug}.wav"
    sf.write(wav, mix, SR, subtype="FLOAT")  # peaks are the limiter's job, not a hard clip
    video = out / f"{slug}.mp4"
    join(silent, wav, video)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(cover), "-i", video, "-frames:v", "1", "-q:v", "2", out / "cover.jpg"], check=True)
    if spoken:
        (out / f"captions.{voice.language(script(slug))}.srt").write_text("\n".join(f"{n}\n{stamp(a)} --> {stamp(b)}\n{s}\n" for n, (a, b, s) in enumerate(sorted(spoken), 1)), "utf-8")
    (out / "film.json").write_text(json.dumps(dict(video=video.name, used=sorted(used), credit=credit["credit"] if credit else None, seconds=seconds, sounds=heard, **(more or {}))))
    print(f"Finished: {video} ({seconds:.1f} s)")
    from . import package
    package.package(slug)


# ---------------------------------------------------------------- when things happen
def find(words, key):
    """Which word a cue means: a number (0 is the first, -1 the last), the word itself, or "plop#2" for its second time."""
    if isinstance(key, int):
        return range(len(words))[key]
    name, _, nth = key.partition("#")
    hits = [i for i, w in enumerate(words) if re.sub(r"[^\w']", "", w).lower() == name.lower()]
    if len(hits) < int(nth or 1):
        raise ValueError(f"'{key}' is not said in: {' '.join(words)}")
    return hits[int(nth or 1) - 1]


def when(line, key):
    """The moment a word is said."""
    return line["words"][find([w[0] for w in line["words"]], key)][1]


def cue(desk, lines, sounds):
    """Place [line, word, name, gain, seconds later] from a film script on the mixing desk."""
    for line, word, name, gain, *late in sounds:
        desk.add(when(lines[line], word) + (late[0] if late else 0), name, sfx.play(name), gain)


def beats(desk, words, gain=.55):
    """Play the sounds a line leaves room for."""
    for name, start, _ in words:
        if name[0] == "[":
            desk.add(start, name[1:-1], sfx.play(name[1:-1]), gain, beat=True)


def tune(d, gaps=()):
    """A plucked, bouncy loop. gaps: [(from, to)] where it holds its breath."""
    bed, beat = np.zeros(int(d * SR)), 60 / 112
    bass, top = [98, 82.4, 65.4, 73.4], [392, 493.9, 587.3, 493.9, 659.3, 587.3, 493.9, 440]

    def pluck(f, long=.4):
        x = sound.t(long)
        return (np.sin(2 * np.pi * f * x) + .35 * np.sin(2 * np.pi * 3.93 * f * x) * np.exp(-x * 40)) * np.exp(-x * 12) * np.minimum(1, x / .002)
    for i in range(int(d / beat * 2)):
        at, bar = i * beat / 2 + sound.rng.normal(0, .004) + .01, i // 8
        if any(a <= at < b for a, b in gaps):
            continue
        if i % 4 == 0:
            sound.add(bed, at, pluck(bass[bar % 4] * 2, .5), .5)
        if i % 4 == 2:
            sound.add(bed, at, sound.smooth(sound.rng.normal(size=1700), 3) * np.exp(-np.arange(1700) / 300), .10)
        if i % 8 in (0, 2, 3, 5, 6):
            sound.add(bed, at, pluck(top[(i + bar * 3) % 8]), .18 * sound.rng.uniform(.7, 1))
    return bed


# ---------------------------------------------------------------- things written over the picture
def tag(s, y=330):
    """A big yellow name tag, a little crooked, for a part that has just earned its name."""
    lay = render.text(s, "round", 92, y, (255, 214, 40), 980, 50, True, 14, False)
    im = np.dstack([lay.bgr[:, :, ::-1], lay.a[:, :, 0]])
    h, w = im.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), 3.2, 1)
    return render.Layer(cv2.warpAffine(im, m, (w, h), flags=cv2.INTER_LINEAR), lay.x, lay.y)


def pill(s, y=170, colour=(204, 44, 40), size=46, x=None, face="round"):
    """Text in a rounded box: a running count, or a choice."""
    f = render.font(face, size)
    w, h = round(f.getlength(s)) + size * 2, round(size * 2)
    im = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, w + 4, h + 4), h / 2, fill=colour + (255,), outline=(255, 255, 255, 255), width=5)
    d.text((w / 2 + 4, h / 2 + 3), s, font=f, anchor="mm", fill=(255, 255, 255, 255))
    return render.Layer(np.array(im), (W - w) // 2 if x is None else x, y)


def bounce(age):
    """How big something is, just after it arrives."""
    return 1 + .5 * np.exp(-age * 11) * np.cos(age * 20) if age < .5 else 1


def tape(f, t):
    """The picture as if somebody were holding down rewind."""
    g = cv2.addWeighted(f, .55, cv2.cvtColor(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), .55, 6)
    n = int(t * FPS)
    for k in range(5):
        y = (n * 173 + k * 401) % (H - 90)
        g[y:y + 26 + k * 9] = np.roll(g[y:y + 26 + k * 9], (-1) ** (n + k) * (40 + 22 * k), axis=1)
        g[y:y + 3] = 235
    g[::6] = (g[::6] * .72).astype(np.uint8)
    for x in (92, 146):
        cv2.fillPoly(g, [np.int32([[x + 54, 150], [x, 190], [x + 54, 230]])], (255, 255, 255), cv2.LINE_AA)
    return g
