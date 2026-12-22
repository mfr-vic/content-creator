"""A narrated 3D story. The script gives the words, the sounds and the notes; the page in stage/ gives the pictures."""
import numpy as np

from . import gameplay, mix, render, sfx, short, sound, voice

SR, FPS, W, H = voice.SR, render.FPS, render.W, render.H


def plan(film):
    t, lines = .30, []
    for x in film["lines"]:
        a, ws = voice.speak(x["id"], x["say"], film["voice"], film.get("slug", ""))
        lines.append(dict(id=x["id"], cues=x.get("cues", {}), at=t, end=t + len(a) / SR, look_at=t + len(a) / SR + x["after"] * .35, audio=a, words=[(w, float(s + t), float(e + t)) for w, s, e in ws], lean=short.leaned(x["say"])))
        t += len(a) / SR + x["after"]
    return lines, round(t * FPS) / FPS


def build(slug):
    film = short.script(slug)
    lines, seconds = plan(film)
    by = {x["id"]: x for x in lines}
    pictures = gameplay.scene(film["scene"], slug + "_scene", seconds, dict(lines=[{k: v for k, v in x.items() if k != "audio"} for x in lines], seconds=seconds), W, H)
    at = lambda line, word: short.when(by[line], word)
    hush = [(at(a, n) - .55, at(a, n) + long) for a, n, long in film.get("hush", [])]
    speech = voice.room(seconds)
    for x in lines:
        sound.add(speech, x["at"], voice.close(x["audio"]))
    desk = mix.Mix(speech)
    short.cue(desk, by, film.get("sounds", []))
    caps = short.Captions("round", 100, 1400, most=2, letters=12, upper=False)
    for x in lines:
        short.beats(desk, x["words"])
        caps.line(x["words"], x["lean"])
    notes = [(at(a, n), by[z]["at"] - .15, render.text(s, "plain", 34, 1560, (255, 255, 255), 960, 60, True, 4, False)) for a, n, z, s in film.get("notes", [])]

    tags = [(at(a, n), by[z]["at"] - .3, short.tag(s)) for a, n, z, s in film.get("tags", [])]
    hud = [(at(a, n), s and short.pill(s)) for a, n, s in film.get("hud", [])]
    back = [by[a]["at"] - .15 for a in film.get("rewind", [])]
    vote = []
    if film.get("choice"):
        a, *pairs = film["choice"]
        vote = [(at(a, pairs[i]), short.pill(pairs[i + 1], 300 + 85 * i, [(38, 110, 214), (226, 120, 24)][i // 2], 62)) for i in (0, 2)]
    for t in back:
        desk.add(t - .5, "rewind", sfx.play("rewind"), .35)

    def arrive(f, lay, age):
        k = short.bounce(age)
        (short.scaled(lay, k) if k != 1 else lay).on(f)

    def draw(t):
        f = np.ascontiguousarray(pictures.at(t)).copy()
        if any(b - .5 <= t < b for b in back):
            f = short.tape(f, t)
        now = [x for x in hud if x[0] <= t]
        if now and now[-1][1]:
            arrive(f, now[-1][1], t - now[-1][0])
        for a, b, lay in tags:
            if a <= t < b:
                arrive(f, lay, t - a)
        for a, lay in vote:
            if t >= a:
                arrive(f, lay, t - a)
        for a, b, lay in notes:
            if a <= t < b:
                lay.on(f, min(1, (t - a) * 6))
        caps.on(f, t)
        return f
    silent = render.Film(slug, seconds, 20).write(draw)
    short.finish(slug, silent, desk.render(short.tune(seconds, hush) * .13), caps.spoken, seconds, cover=lines[0]["words"][:4][-1][1])
