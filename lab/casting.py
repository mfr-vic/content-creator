"""One passage, several readers, so a person can choose by ear. Software can measure a voice but not tell you if it is pleasant."""
import numpy as np
import soundfile as sf

from . import DIST, WORK, render, short, sound, voice

LINE = "In nineteen ninety two, / a storm knocked a box of *bath* toys into the Pacific. // And that little accident / helped map the *whole* ocean."
CAST = [("Bella", "American", dict(voice="af_bella", speed=1.06, range=1.3)), ("Heart", "American", dict(voice="af_heart", speed=1.06, range=1.12)),
        ("Michael", "American", dict(voice="am_michael", speed=1.08, range=1.08)), ("Fenrir", "American", dict(voice="am_fenrir", speed=1.0, range=.95)),
        ("George", "British", dict(voice="bm_george", speed=1.08, range=1.2)), ("Emma", "British", dict(voice="bf_emma", speed=1.03, range=1.45))]  # Bella reads every example film


def build():
    t, rows, caps = .4, [], short.Captions("round", 92, 1180, upper=False)
    for i, (name, accent, style) in enumerate(CAST, 1):
        a, ws = voice.speak(f"cast{i}", LINE, style)
        rows.append((t, a, render.text(f"{i}. {name}", "loud", 170, 640, (255, 222, 48), 960, 60, True, 0, False), render.text(f"{accent}   {style['voice']}", "plain", 44, 880, (190, 194, 202), 960, 60, True, 0, False)))
        caps.add([(w, s + t, e + t) for w, s, e in ws], stress=short.leaned(LINE))
        t += len(a) / voice.SR + 1.1
    mix = voice.room(t)
    for at, a, *_ in rows:
        sound.add(mix, at, voice.close(a))

    def draw(now):
        f = np.full((render.H, render.W, 3), (26, 20, 18), np.uint8)
        row = [r for r in rows if r[0] - .25 <= now]
        for lay in row[-1][2:] if row else ():
            lay.on(f)
        caps.on(f, now)
        return f
    silent = render.Film("voices", t, 24).write(draw)
    DIST.mkdir(exist_ok=True)
    sf.write(WORK / "voices.wav", np.clip(mix, -1, 1), voice.SR)
    out = DIST / "voices.mp4"
    short.join(silent, WORK / "voices.wav", out)
    print("Listen to:", out)
