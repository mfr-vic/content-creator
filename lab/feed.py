"""Cards read aloud over gameplay: facts, posts, captions on paintings, and comment threads."""
import json
import subprocess

import cv2
import numpy as np
import scipy.signal as sg
from PIL import Image

from . import ROOT, WORK, gameplay, gather, render, sfx, short, sound, voice

SR, FPS, W, H = voice.SR, render.FPS, render.W, render.H
TOP = 1060  # cards above this line, gameplay below


def check(items):
    """Stop before any work starts if a card asks for something that cannot be done."""
    for x in items:
        if x["kind"] == "thread":
            n = len(x.get("voices", []))
            if not 1 <= n <= 4 or n != len(x.get("replies", [])):
                raise SystemExit(f"Item {x['id']}: a thread needs one to four voices, and one reply for each")
        elif "[[" in x["text"]:
            hidden = x.get("hide") or x["text"].split("[[")[1].count(" ") + 1
            said = len(voice.directions(x["say"])[0].split())
            if hidden > said:
                raise SystemExit(f"Item {x['id']}: {hidden} words are blurred but only {said} are said. Shorten the blur or set 'hide'")


def plan(film):
    """Read every post and place it. A post and the remark after it are one breath, so the tone carries over."""
    check(film["items"])
    t, items = .10, []
    for x in film["items"]:
        x = dict(x)
        said, quip = x["say"], x.get("quip")
        chorus = x["kind"] == "thread"
        line = said if chorus or not quip else f"{said} {quip}"
        a, ws = voice.speak(x["id"], line, film["voice"], film.get("slug", ""))
        x["beats"] = [(w, s + t, e + t) for w, s, e in ws if w[0] == "["]
        ws = [w for w in ws if w[0][0] != "["]
        lines = [(t, a)]
        at = [(w, s + t, e + t) for w, s, e in ws]
        cut = len(voice.directions(said)[1])
        x.update(at=t, said=at[:cut], lean=short.leaned(said), quip_words=at[cut:], quip_lean=[i - cut for i in short.leaned(line) if i >= cut])
        t += len(a) / SR
        if chorus:  # four accounts, four voices, one sentence, each heard to the end
            t += .30
            x["reply_at"], x["others"] = [], []
            for i, v in enumerate(x["voices"]):
                b, bw = voice.speak(f"{x['id']}r{i}", x["chorus"], dict(voice=v, speed=(1.0, 1.08, .97, 1.04)[i], range=1.15), film.get("slug", ""))
                x["reply_at"].append(t)
                x["others"].append([(w, s + t, e + t) for w, s, e in bw])
                lines.append((t, b))
                t += len(b) / SR + (.10, .04, .02, 0)[i]
            t += .35
            c, cw = voice.speak(x["id"] + "q", quip.lstrip("/ "), film["voice"], film.get("slug", ""))
            x["quip_words"], x["quip_lean"] = [(w, s + t, e + t) for w, s, e in cw], []
            lines.append((t, c))
            t += len(c) / SR
        x["lines"] = lines
        x["look_at"] = t - .12
        t += x.get("after", .4)
        x["end"] = t
        items.append(x)
    return items, round(t * FPS) / FPS


def music(d, stop):
    """A soft loop that nobody is meant to notice, until it is gone."""
    bed, beat = np.zeros(int(d * SR)), 60 / 82
    x = sound.t(.3)
    kick = np.sin(2 * np.pi * (48 * x + 5 * (1 - np.exp(-x * 28)))) * np.exp(-x * 11)
    hat = sound.rng.normal(size=int(.04 * SR)) * np.exp(-sound.t(.04) * 110)
    ch = [(220, 261.6, 329.6, 392), (174.6, 220, 261.6, 329.6), (146.8, 220, 261.6, 349.2), (164.8, 207.7, 293.7, 329.6)]
    for i in range(int(d / beat) + 1):
        at = i * beat + sound.rng.normal(0, .006) + .01
        if i % 4 == 0:
            for k, f in enumerate(ch[i // 4 % 4]):
                sound.add(bed, at + k * .03, sound.felt(f, 3), .10)
        sound.add(bed, at, kick if i % 2 == 0 else sound.dull(sound.rng.normal(size=3600), 3) * np.exp(-sound.t(.15) * 30), .5 if i % 2 == 0 else .30)
        sound.add(bed, at + beat * .56, hat, .06)
    n = int(stop * SR)
    bed[n:] = 0
    bed[n - 2400:n] *= np.linspace(1, 0, 2400)
    return sg.sosfilt(sg.butter(2, 3200, "lp", fs=SR, output="sos"), bed)


def steps(d):
    """Landing thuds from the game, quiet."""
    bed, at = np.zeros(int(d * SR)), .64 * 4 - 2
    while at < d - .2:
        sound.add(bed, at, sfx.play("thud"), sound.rng.uniform(.6, 1))
        at += .64
    return bed


def build(slug):
    film = short.script(slug)
    paths = gather.gather()
    items, seconds = plan(film)
    by = {x["id"]: x for x in items}
    mine = WORK / "cards" / slug  # a folder of its own, so two builds cannot mix their cards
    pics = mine / "pics"
    pics.mkdir(exist_ok=True, parents=True)
    for x in items:
        if x["kind"] == "meme":
            cv2.imwrite(str(pics / f"{x['id']}.jpg"), render.Painting(paths[x["picture"]]).view(*x["look"], 900, 860), [1, 95])
    (mine / "feed.json").write_text(json.dumps(dict(language=voice.language(film), items=[{k: v for k, v in x.items() if k != "lines"} for x in items])))
    for old in mine.glob("*.png"):
        old.unlink()
    subprocess.run(["node", ROOT / "stage" / "cards.mjs", mine / "feed.json", pics, mine], check=True)
    clip, credit = gameplay.background(film.get("gameplay"), seconds, W, H - TOP, slug)

    calm = by.get(film.get("quiet_at"))  # the music leaves just before the last line of this item, not after it
    quiet = (calm["quip_words"] or calm["said"][-1:])[0][1] - .75 if calm else seconds
    mix = music(seconds, quiet) * .13 + steps(seconds) * .10 + voice.room(seconds)
    caps = short.Captions("loud", 108, TOP)
    for x in items:
        for at, a in x["lines"]:
            sound.add(mix, at, voice.close(a))
        for name, start, _ in x["beats"]:
            sound.add(mix, start, sfx.play(name[1:-1]), .4)
        caps.spoken += [(s, e, w) for w, s, e in x["beats"]]
        caps.add(x["said"], stress=x["lean"])
        for ws in x.get("others", []):
            caps.add(ws, (150, 226, 255))
        if x["quip_words"]:
            caps.add(x["quip_words"], (255, 226, 40))
    for x in items[1:]:
        sound.add(mix, x["at"] - .16, sfx.play("whoosh"), .16 if x["at"] < quiet else 0)
        for t in x.get("reply_at", []):
            sound.add(mix, t - .03, sfx.play("pop"), .16)

    cards = {}
    for x in items:
        cards[x["id"]] = []
        for f in sorted(mine.glob(f"{x['id']}_*.png")):
            im = Image.open(f).convert("RGBA")
            k = min(1, (TOP - 90) / im.height)
            a = np.array(im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS))
            cards[x["id"]].append(cv2.cvtColor(a, cv2.COLOR_RGBA2BGRA))

    def place(f, im, z, dy):
        """Draw a card at any size and height, without the tiny jumps that whole pixels give."""
        h, w = im.shape[:2]
        m = np.float32([[z, 0, W / 2 - z * w / 2], [0, z, (TOP - 36) / 2 - z * h / 2 + dy]])
        q = cv2.warpAffine(im, m, (W, TOP), flags=cv2.INTER_LINEAR)
        a = cv2.merge([q[:, :, 3]] * 3)
        f[:TOP] = cv2.add(cv2.multiply(q[:, :, :3], a, scale=1 / 255), cv2.multiply(f[:TOP], cv2.bitwise_not(a), scale=1 / 255))

    def draw(t):
        f = np.empty((H, W, 3), np.uint8)
        f[:TOP] = 250
        f[TOP:] = clip.at(t)
        i = max(k for k, x in enumerate(items) if x["at"] - .06 <= t or k == 0)
        x = items[i]
        age, k = t - x["at"] + .06, 0
        if x["kind"] == "thread":
            k = sum(a <= t for a in x["reply_at"])
        elif len(cards[x["id"]]) > 1:
            shown = x.get("hide") or x["text"].split("[[")[1].count(" ") + 1
            k = int(t >= x["said"][-shown][1])
        still = x["kind"] == "end"
        hit = bool(x["quip_words"]) and t >= x["quip_words"][0][1] - .05 and x["kind"] != "thread"
        e = min(1, age / .20)
        slide = 0 if still or i == 0 else (1 - e) ** 3 * 520 - np.sin(np.pi * min(1, max(0, (age - .14) / .2))) * 9
        z = .985 if still else (.965 + .006 * age + (.045 if hit and x["kind"] == "meme" else .022 if hit else 0))
        place(f, cards[x["id"]][k], z, slide)
        caps.on(f, t)
        return f
    silent = render.Film(slug, seconds, 20).write(draw)
    short.finish(slug, silent, mix, caps.spoken, seconds, [x["picture"] for x in items if x["kind"] == "meme"], credit, 1.0,
                 dict(items=[(x["id"], round(x["at"], 2)) for x in items]))
