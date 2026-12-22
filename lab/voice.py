"""The reader. Kokoro speaks, and every line can be directed.

Kokoro decides on its own how long each sound lasts and how high it sits. The stock model
keeps both to itself, so the first films got one flat delivery for everything. `open_up` edits a copy of
the model file so that those two decisions can be read and nudged:

    *word*   lean on this word: a little higher, a little longer
    /        wait a moment           //   wait longer           ///  let it hang
    <text>   say this part faster, thrown away
    [plop]   say nothing, and leave a gap for that sound. [plop:0.9] makes the gap 0.9 seconds
"""
import hashlib
import json
import re
import urllib.request

import numpy as np
import scipy.signal as sg
import soundfile as sf

from . import ROOT, WORK, gather, keep, unfinished

SR, HOP = 24000, 600
LONGEST = 510  # sounds in one line: the model has no room for more
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL = {"kokoro-v1.0.onnx": "kokoro-full.onnx", "voices-v1.0.bin": "voices.bin"}
CANORA = "https://huggingface.co/empiriolabsai/canora-portuguese/resolve/31b9c7c904c196c84c530df7d3211e64dc8cd4b4/"
SHA256 = {  # what each model file has to be. Change these together with the address it comes from
    "kokoro-full.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
    "canora-full.onnx": "b0c55f6b4125b551159bc13b6d27a31750f670392dacf0c7e829b1a7b304d1c7",
    "beatriz.bin": "2de1d337b1c2083ce6f2968f25899b87e2f3befd7c13046d47b4b1fd23c6e783",
    "rafael.bin": "124e865dee641d8887094fe7ecc1c043e0ee8b38341290a3bb12329902a61a23",
}
PORTUGUESE = {"beatriz", "rafael"}  # Canora: Kokoro retrained for Brazil, with the same insides, so it is directed the same way
RESPELL = {"fresnel": "frenél"}  # names that Portuguese spelling rules get wrong. Captions keep the real spelling
HOLD = {"/": .22, "//": .5, "///": 1.0}
BEAT = re.compile(r"\[([\w-]+)(?::([\d.]+))?\]")
MARKS = re.compile(r"""[-–—.,;:!?…"'()«»“”]*""")  # a "word" that is only this has no sound of its own
_engine, _g2p = {}, {}


def language(film):
    """The language follows the voice, so the two cannot disagree."""
    return "pt" if film.get("voice", {}).get("voice") in PORTUGUESE else "en"


def swap(graph, old, new):
    """Rename a value everywhere it is read, also inside the branches of an If."""
    for n in graph.node:
        for k, name in enumerate(n.input):
            if name == old:
                n.input[k] = new
        for a in n.attribute:
            if a.HasField("g"):
                swap(a.g, old, new)


def open_up(source, target):
    """Save a copy of Kokoro that reports its timing and pitch, and takes a pace per sound and a pitch per frame."""
    import onnx
    from onnx import TensorProto, helper
    m = onnx.load(str(source))
    g = m.graph
    pace = next(i for i in g.input if i.name == "speed")
    pace.CopyFrom(helper.make_tensor_value_info("speed", TensorProto.FLOAT, ["sounds"]))
    made = lambda end: next((k, o) for k, n in enumerate(g.node) for o in n.output if o.endswith(end))
    at, f0 = made("/F0_proj/Conv_output_0")
    _, frames = made("/Clip_output_0")
    swap(g, f0, "f0_directed")
    g.node.insert(at + 1, helper.make_node("Mul", [f0, "pitch"], ["f0_directed"], name="direct_pitch"))
    g.input.append(helper.make_tensor_value_info("pitch", TensorProto.FLOAT, ["frames"]))
    g.output.append(helper.make_tensor_value_info(frames, TensorProto.FLOAT, None))
    g.output.append(helper.make_tensor_value_info(f0, TensorProto.FLOAT, None))
    part = unfinished(target)
    onnx.save(m, str(part))
    keep(part, target)


def fetch(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print("Downloading", url.rsplit("/", 1)[1])
        part = unfinished(path)
        try:
            urllib.request.urlretrieve(url, part)
            got = hashlib.sha256()
            with part.open("rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    got.update(block)
            if got.hexdigest() != SHA256[path.name]:
                raise gather.Refused(f"{path.name}: the download does not match its recorded checksum")
            keep(part, path)
        finally:
            part.unlink(missing_ok=True)  # a stopped download is 300 MB nobody will use


def engine(name="af_heart"):
    """(session, voices, letter table) for the model this voice belongs to."""
    model = "canora" if name in PORTUGUESE else "kokoro"
    if model not in _engine:
        import onnxruntime as rt
        from kokoro_onnx.config import DEFAULT_VOCAB
        folder = WORK / "model"
        if model == "canora":
            fetch(CANORA + "onnx/model.onnx", folder / "canora-full.onnx")
            for v in PORTUGUESE:
                fetch(f"{CANORA}voices/{v}.bin", folder / f"{v}.bin")
            voices = {v: np.fromfile(folder / f"{v}.bin", "float32").reshape(-1, 256) for v in PORTUGUESE}
        else:
            for remote, local in MODEL.items():
                fetch(BASE + remote, folder / local)
            voices = np.load(folder / "voices.bin")
        directed = folder / f"{model}-directed.onnx"
        if not directed.exists():
            open_up(folder / f"{model}-full.onnx", directed)
        _engine[model] = rt.InferenceSession(str(directed), providers=["CPUExecutionProvider"]), voices, DEFAULT_VOCAB
    return _engine[model]


def sounds(text, british=False):
    """Pronunciation in the alphabet Kokoro was trained on, as (written, phonemes, space after) per word."""
    if british not in _g2p:
        from misaki import en, espeak
        _g2p[british] = en.G2P(trf=False, british=british, fallback=espeak.EspeakFallback(british=british))
    return [(t.text, t.phonemes or "", t.whitespace) for t in _g2p[british](text)[1]]


def sons(text):
    """The same for Brazilian Portuguese. The line is read whole, because words lean on their neighbours, and then shared out."""
    if "pt" not in _g2p:
        from misaki import espeak
        _g2p["pt"] = espeak.EspeakG2P(language="pt-br")
    read = lambda s: _g2p["pt"](re.sub(r"\w+", lambda m: RESPELL.get(m[0].lower(), m[0]), s))[0].split()
    words = text.split()
    ph = read(text)
    if len(ph) != len(words):  # two words were read as one, so take them one by one
        ph = ["".join(read(w)) for w in words]
    return [(w, p, " " if i < len(words) - 1 else "") for i, (w, p) in enumerate(zip(words, ph))]


def directions(script):
    """Split a directed line into plain text and, for each written word, how to say it."""
    plain, marks, lean, quick = [], [], False, False
    for bit in BEAT.sub(lambda m: f" {m[0]} ", script).split():  # "stone. [plop]." is a sound, not a word
        if bit in HOLD:
            if marks:
                marks[-1]["hold"] += HOLD[bit]
            continue
        beat = BEAT.fullmatch(bit)
        if beat:
            if marks:
                d = float(beat[2] or .6)
                marks[-1]["beats"].append((f"[{beat[1]}]", marks[-1]["hold"], d))
                marks[-1]["hold"] += d
            continue
        quick |= bit.startswith("<")
        lean |= bit.lstrip("<\"(").startswith("*")
        word = re.sub(r"[*<>]", "", bit)
        if MARKS.fullmatch(word):  # a dash or a lone "..." joins the word before it
            mark = re.sub(r"""["'()«»“”]""", "", word)
            if mark and plain and re.search(r"\w$", plain[-1]):
                plain[-1] += "," if mark[0] in "-–—" else mark
        else:
            plain.append(word)
            marks.append(dict(lean=lean, quick=quick, hold=0, beats=[]))
        if re.search(r"\*\W*$", bit) and not re.match(r"^\W*\*\W*$", bit):
            lean = False
        if ">" in bit:
            quick = False
    return " ".join(plain), marks


def tokens(script):
    """Everything in a line that has a moment of its own: its words, and its beats as "[plop]"."""
    first = re.match(r"(?:\s*(?:\[[\w:.-]+\]|/+))*", script)[0]
    out = [f"[{b[0]}]" for b in BEAT.findall(first)]
    for word, m in zip(directions(script)[0].split(), directions(script)[1]):
        out += [word, *(b[0] for b in m["beats"])]
    return out


def perform(script, style):
    """Say one passage in a single breath of the model, then shape it. Returns (audio, [(word, start, end)])."""
    name, base, lift = style["voice"], style.get("speed", 1.0), style.get("range", 1.0)
    net, voices, table = engine(name)
    plain, marks = directions(script)
    words = plain.split()
    ids, owner, pause, w, eaten = [], [], [], 0, ""
    for written, ph, space in sons(plain) if name in PORTUGUESE else sounds(plain, name[0] == "b"):
        for c in ph + (" " if space else ""):
            if c in table:
                ids.append(table[c])
                owner.append(w)
                pause.append(c in " .,!?;:—…")
        eaten += written
        if space:
            if eaten != words[w]:
                raise ValueError(f"Lost my place at {words[w]!r} in: {plain}")
            w, eaten = w + 1, ""
    if not ids or w != len(words) - 1:
        raise ValueError(f"Lost my place reading: {plain}")
    if len(ids) > LONGEST:
        raise ValueError(f"This line is too long for the voice model ({len(ids)} sounds, at most {LONGEST}). Split it in two: {plain[:60]}...")
    owner, pause = np.array(owner), np.array(pause)
    rng = np.random.default_rng(int(hashlib.sha1(script.encode()).hexdigest()[:8], 16))
    # nobody keeps one pace: each sentence drifts a little, and leaned-on words stretch
    sentence = np.cumsum([0] + [bool(re.search(r"[.!?]\W*$", x)) for x in words[:-1]])
    drift, tilt = rng.normal(0, .035, sentence[-1] + 1), rng.normal(0, .45, sentence[-1] + 1)
    pace = np.array([base * (1 + drift[sentence[k]]) * (.86 if marks[k]["lean"] else 1.16 if marks[k]["quick"] else 1) for k in owner])
    pace = np.concatenate([[base], pace, [base]]).astype("float32")
    v = voices[name]
    row = min(max(len(ids), style.get("row", 60)), len(v)) - 1  # very short lines borrow the delivery of a longer one
    feed = dict({net.get_inputs()[0].name: np.array([[0, *ids, 0]], "int64")}, style=v[row].reshape(1, 256).astype("float32"), speed=pace)
    frames, f0 = net.run(None, dict(feed, pitch=np.ones(1, "float32")))[-2:]
    frames, f0 = frames.ravel().astype(int), f0.ravel()
    edge = np.concatenate([[0], np.cumsum(frames)])  # where each sound starts, in frames
    k = len(f0) // edge[-1]
    bend = np.zeros(len(f0))  # semitones
    for i, o in enumerate(owner):
        a, b = edge[i + 1] * k, edge[i + 2] * k
        bend[a:b] += tilt[sentence[o]] + (0 if pause[i] else 2.1 * marks[o]["lean"] - .5 * marks[o]["quick"])
    bend = np.convolve(np.pad(bend, 6, "edge"), np.hanning(13) / np.hanning(13).sum(), "valid")
    voiced = f0 > 55
    mid = np.median(f0[voiced])
    bend[voiced] += (lift - 1) * 12 * np.log2(f0[voiced] / mid)
    a = net.run(None, dict(feed, pitch=(2 ** (bend / 12)).astype("float32")))[0].ravel()
    # holds go into the middle of the silence that is already there, so no sound is cut
    out, times, beats, done, late = [], [], [], 0, 0.0
    for n, word in enumerate(words):
        own = np.flatnonzero((owner == n) & ~pause)
        if not len(own):
            raise ValueError(f"Nothing to say for {word!r}. Write it as words, or leave it out: {plain}")
        s, e = edge[own[0] + 1] * HOP, edge[own[-1] + 2] * HOP
        times.append((word, s / SR + late, e / SR + late))
        if marks[n]["hold"] and n < len(words) - 1:
            nxt = edge[np.flatnonzero((owner == n + 1) & ~pause)[0] + 1] * HOP
            lo, hi = e, max(e + 1, nxt)
            soft = np.convolve(np.abs(a[lo - 600:hi + 600]), np.ones(480) / 480, "same")
            cut = lo - 600 + int(np.argmin(soft))
            piece = a[done:cut].copy()
            piece[-120:] *= np.linspace(1, 0, 120)
            out += [piece, np.zeros(int(marks[n]["hold"] * SR), "float32")]
            a[cut:cut + 120] *= np.linspace(0, 1, 120)
            beats += [(b, cut / SR + late + off, cut / SR + late + off + d) for b, off, d in marks[n]["beats"]]
            done, late = cut, late + marks[n]["hold"]
    out.append(a[done:])
    a = np.concatenate(out)
    loud = np.flatnonzero(np.abs(a) > .003)
    lo, hi = max(0, loud[0] - 1100), min(len(a), loud[-1] + 2400)
    a = a[lo:hi].copy()
    a[-900:] *= np.linspace(1, 0, 900)
    said = [(x, max(0, s - lo / SR), min(len(a) / SR, e - lo / SR)) for x, s, e in times + beats]
    if marks[-1]["beats"]:  # the line ends on a sound
        said += [(b, len(a) / SR + off, len(a) / SR + off + d) for b, off, d in marks[-1]["beats"]]
        a = np.concatenate([a, np.zeros(int(marks[-1]["hold"] * SR))])
    return a.astype("float32"), sorted(said, key=lambda x: x[1])


def recorded(line_id, film=""):
    """Your own recording of a line, if there is one. Each film has its own folder, because films can share line ids."""
    path = ROOT / "voice" / film / f"{line_id}.wav"
    if not path.exists():
        return None
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    a = a.mean(axis=1)
    if sr != SR:
        a = sg.resample_poly(a, SR // np.gcd(SR, sr), sr // np.gcd(SR, sr)).astype("float32")
    loud = np.flatnonzero(np.abs(a) > .003)
    return a[max(0, loud[0] - 1100): loud[-1] + 1800] if len(loud) else a


def guess(text, length):
    """Word times for a human recording: share the length out by letters, with a pause after punctuation."""
    parts = text.split()
    weight = [len(w) + 1.5 + (4 if w[-1] in ".,;:!?" else 0) for w in parts]
    ends = np.cumsum(weight) * length / sum(weight)
    return list(zip(parts, [0, *ends[:-1]], ends))


def speak(line_id, script, style, film=""):
    """One passage: (audio, [(word, start, end)]). A beat is listed like a word, as "[plop]", and nobody says it."""
    first = re.match(r"\s*((?:/+\s+)*)\[([\w-]+)(?::([\d.]+))?\]\s*", script)
    if first:
        wait, d, rest = sum(HOLD.get(x, 0) for x in first[1].split()), float(first[3] or .6), script[first.end():]
        a, ws = speak(line_id, rest, style, film) if tokens(rest) else (np.zeros(0, "float32"), [])
        lead = wait + d
        return np.concatenate([np.zeros(int(lead * SR), "float32"), a]), [(f"[{first[2]}]", wait, lead)] + [(w, s + lead, e + lead) for w, s, e in ws]
    own = recorded(line_id, film)
    if own is not None:
        return own, guess(" ".join(tokens(script)), len(own) / SR)
    key = hashlib.sha1(f"directed4|{script}|{sorted(style.items())}".encode()).hexdigest()[:16]
    path = WORK / "speech" / f"{key}.wav"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        a, times = perform(script, style)
        for target, write in ((path.with_suffix(".json"), lambda p: p.write_text(json.dumps(times))), (path, lambda p: sf.write(p, a, SR))):
            part = unfinished(target)
            write(part)
            keep(part, target)  # the sound goes last: once it is there, both are whole
    return sf.read(path, dtype="float32")[0], [tuple(x) for x in json.loads(path.with_suffix(".json").read_text())]


def close(a):
    """A person near a decent microphone in a small room. Light handling only: squashing it is what made it uncanny."""
    if not np.any(np.abs(a) > .01):  # a line that is only a sound
        return a
    a = sg.sosfilt(sg.butter(2, 70, "hp", fs=SR, output="sos"), a)
    env = np.sqrt(sg.sosfiltfilt(sg.butter(1, 4, "lp", fs=SR, output="sos"), a ** 2).clip(1e-8))
    a = a * (np.maximum(env, .05) / .1) ** -.18
    r = np.random.default_rng(9)
    n = int(.13 * SR)
    wall = r.normal(size=n) * np.exp(-np.arange(n) / SR * 42)
    wall[:int(.004 * SR)] = 0
    wall = sg.sosfilt(sg.butter(1, [250, 4200], "bp", fs=SR, output="sos"), wall)
    wall *= .085 / np.sqrt((wall ** 2).sum())
    a = np.concatenate([a, np.zeros(n)])
    a = a + sg.fftconvolve(a, wall)[:len(a)]
    return a * .13 / np.sqrt(np.mean(a[np.abs(a) > .01] ** 2))


def room(d):
    """The sound of nobody talking. Digital silence between words is one of the things that gives a machine away."""
    r = np.random.default_rng(3)
    x = sg.sosfilt(sg.butter(1, [60, 1400], "bp", fs=SR, output="sos"), r.normal(size=int(d * SR)))
    return x / np.sqrt(np.mean(x ** 2)) * .0013
